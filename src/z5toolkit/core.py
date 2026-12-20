# -*- coding: utf-8 -*-
"""NextZ5 Toolkit core: verify the official Z 5 C 1.50 package, rebuild a
firmware profile (mainline C140, B113 or legacy 1.9.2), build the stock-MAIN restore
module and lay out the card files.

No network access, no third-party packages, no local web server.
"""
from __future__ import annotations

import binascii
import hashlib
import json
import shutil
import struct
import sys
from datetime import datetime
from pathlib import Path

from . import fontrepack

APP_NAME = 'NextZ5 Toolkit'
VERSION = '2.1.0'
ROOT_DIR = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parents[2]))
DATA_DIR = ROOT_DIR / 'data'
DOCS_DIR = ROOT_DIR / 'docs'
MANIFEST_PATH = ROOT_DIR / 'firmware-manifest.json'

DOC_PATHS = {
    'FLASH-GUIDE.md': '01-usage/FLASH-GUIDE.md',
    '使用说明.txt': '01-usage/使用说明.txt',
    'FAQ.md': '01-usage/FAQ.md',
    'RISK.md': '02-safety/RISK.md',
    'RESTORE-STOCK.md': '02-safety/RESTORE-STOCK.md',
    'SAPP-RESCUE.md': '02-safety/SAPP-RESCUE.md',
    'CUSTOM_LOADOUT.md': '03-features/CUSTOM_LOADOUT.md',
    'TECHNICAL.md': '04-development/TECHNICAL.md',
    'SYNC_STATUS.md': None,
}

PERIOD = 1 << 24
HEADER = 0x20
BODY_HEADER = 0x20
DIR_BASE = 0x30


class ToolkitError(Exception):
    """A user-facing error; the message is shown verbatim."""


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def crc16(data):
    """CRC-16/CCITT (poly 0x1021, init 0, no reflection; the XMODEM variant)."""
    return binascii.crc_hqx(data, 0)


def _load_json(path):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8'))
    except OSError as e:
        raise ToolkitError('无法读取内置数据：%s（%s）' % (path, e))
    except ValueError as e:
        raise ToolkitError('内置数据损坏：%s（%s）' % (path, e))


# ---------------------------------------------------------------------------
# profiles
# ---------------------------------------------------------------------------

def _need(obj, key, where):
    if not isinstance(obj, dict) or key not in obj:
        raise ToolkitError('清单缺少字段：%s.%s' % (where, key))
    return obj[key]


def _sha_field(obj, key, where, optional=False):
    value = obj.get(key)
    if value is None and optional:
        return
    if not isinstance(value, str) or len(value) != 64:
        raise ToolkitError('清单哈希格式不对：%s.%s' % (where, key))
    try:
        int(value, 16)
    except ValueError:
        raise ToolkitError('清单哈希不是十六进制：%s.%s' % (where, key))


def _int_field(obj, key, where):
    value = _need(obj, key, where)
    if not isinstance(value, int) or value <= 0:
        raise ToolkitError('清单尺寸不对：%s.%s' % (where, key))
    return value


def validate_profile(manifest, profile_id=None):
    """Validate one profile pack before any byte is written.

    This is deliberately stricter than "the JSON parses": a wrong restore size
    or a missing card hash must fail here, not halfway through a build.
    """
    where = profile_id or (manifest.get('profile') if isinstance(manifest, dict) else None) or 'profile'
    if not isinstance(manifest, dict):
        raise ToolkitError('%s 数据不是对象。' % where)
    stock = _need(manifest, 'stock', where)
    target = _need(manifest, 'target', where)
    restore = _need(manifest, 'restore', where)
    layout = _need(manifest, 'layout', where)
    edits = _need(manifest, 'edits', where)
    card = _need(manifest, 'card', where)

    _int_field(stock, 'package_size', where + '.stock')
    _int_field(stock, 'main_size', where + '.stock')
    _sha_field(stock, 'package_sha256', where + '.stock')
    _sha_field(stock, 'main_sha256', where + '.stock')

    _int_field(target, 'size', where + '.target')
    _sha_field(target, 'sha256', where + '.target')
    if not str(target.get('filename', '')).upper().endswith('.BIN'):
        raise ToolkitError('目标固件文件名不是 .BIN：%s.target.filename' % where)

    _int_field(restore, 'size', where + '.restore')
    _sha_field(restore, 'sha256', where + '.restore', optional=True)
    if not str(restore.get('filename', '')).upper().endswith('.BIN'):
        raise ToolkitError('回原厂文件名不是 .BIN：%s.restore.filename' % where)

    _int_field(layout, 'payload_size', where + '.layout')
    _int_field(layout, 'appends_size', where + '.layout')
    _sha_field(layout, 'appends_sha256', where + '.layout')
    if not isinstance(layout.get('appends_file'), str) or not layout['appends_file']:
        raise ToolkitError('清单缺少字段：%s.layout.appends_file' % where)
    if layout['payload_size'] != stock['main_size'] - 2:
        raise ToolkitError('清单尺寸矛盾：%s.layout.payload_size 应为 stock.main_size - 2' % where)
    if target['size'] != stock['main_size'] + layout['appends_size']:
        raise ToolkitError('清单尺寸矛盾：%s.target.size 应为 stock.main_size + appends_size' % where)
    restore_mode = restore.get('mode', 'appends')
    expected_restore = stock['main_size'] if restore_mode == 'stock' else stock['main_size'] + layout['appends_size']
    if restore['size'] != expected_restore:
        raise ToolkitError('清单尺寸矛盾：%s.restore.size 与生成模式不一致' % where)
    align = layout.get('appends_align', 4)
    if not isinstance(align, int) or align < 1 or align & (align - 1):
        raise ToolkitError('清单对齐值不对：%s.layout.appends_align' % where)
    if layout['payload_size'] % align:
        raise ToolkitError('清单追加区需要补零，当前生成器不支持：%s' % where)

    if not isinstance(edits, list):
        raise ToolkitError('清单 edits 不是数组：%s' % where)
    last_end = 0
    for index, edit in enumerate(edits):
        ew = '%s.edits[%d]' % (where, index)
        name = _need(edit, 'name', ew)
        try:
            offset = int(str(_need(edit, 'offset', ew)), 16)
            expected = bytes.fromhex(str(_need(edit, 'expected', ew)))
            replacement = bytes.fromhex(str(_need(edit, 'replacement', ew)))
        except (TypeError, ValueError):
            raise ToolkitError('补丁偏移或字节不是合法十六进制：%s (%s)' % (name, ew))
        if len(expected) != len(replacement) or not expected:
            raise ToolkitError('补丁长度不一致或为空：%s (%s)' % (name, ew))
        if offset < last_end or offset + len(expected) > layout['payload_size']:
            raise ToolkitError('补丁越界或重叠：%s (%s)' % (name, ew))
        last_end = offset + len(expected)

    if not isinstance(card, dict):
        raise ToolkitError('清单 card 不是对象：%s' % where)
    _int_field(card, 'module_size', where + '.card')
    _sha_field(card, 'module_sha256', where + '.card')
    files = _need(card, 'files', where + '.card')
    if not isinstance(files, dict) or not files:
        raise ToolkitError('清单 card.files 为空：%s' % where)
    for rel, info in files.items():
        if not isinstance(rel, str) or not rel or '..' in rel.replace('\\', '/').split('/'):
            raise ToolkitError('卡文件路径不合法：%s (%s)' % (rel, where))
        if not isinstance(info, dict):
            raise ToolkitError('卡文件条目不对：%s' % rel)
        _int_field(info, 'size', '%s.card.files[%s]' % (where, rel))
        _sha_field(info, 'sha256', '%s.card.files[%s]' % (where, rel))
    if 'Z5APP.BIN' in files:
        module = files['Z5APP.BIN']
        if module['size'] != card['module_size'] or module['sha256'] != card['module_sha256']:
            raise ToolkitError('卡模块尺寸/哈希与 files 不一致：%s' % where)

    slots = card.get('slots')
    if slots is not None:
        if not isinstance(slots, dict):
            raise ToolkitError('清单 card.slots 不是对象：%s' % where)
        for kind, prefix, suffix in (('lut', 'LUT/', None), ('sound', 'SHUTTER/', '.WAV')):
            keys = slots.get(kind)
            if not isinstance(keys, list) or not keys:
                raise ToolkitError('清单 card.slots.%s 不是数组：%s' % (kind, where))
            for key in keys:
                key = str(key)
                if not key.isdigit() or int(key) < 1:
                    raise ToolkitError('清单资源项不是正整数：%s.%s' % (kind, key))
                if kind == 'lut':
                    matches = [rel for rel in files if rel.startswith(prefix) and
                               Path(rel).stem == key]
                else:
                    matches = [rel for rel in files if rel == prefix + key + suffix]
                if not matches:
                    raise ToolkitError('清单资源项没有对应卡文件：%s %s' % (kind, key))

    if 'font_repack' in manifest:
        font = manifest['font_repack']
        if not isinstance(font, dict):
            raise ToolkitError('清单 font_repack 不是对象：%s' % where)
        _sha_field(font, 'stock_region_sha256', where + '.font_repack')
        _sha_field(font, 'glyphs_sha256', where + '.font_repack')
        if not isinstance(font.get('glyphs_file'), str) or not font['glyphs_file']:
            raise ToolkitError('清单缺少字段：%s.font_repack.glyphs_file' % where)
    return manifest


def load_firmware_manifest():
    data = _load_json(MANIFEST_PATH)
    if data.get('schema') != 1 or not isinstance(data.get('profiles'), list) or not data['profiles']:
        raise ToolkitError('firmware-manifest.json 格式不对。')
    ids = []
    for profile in data['profiles']:
        pid = profile.get('id')
        if not pid or not isinstance(pid, str):
            raise ToolkitError('firmware-manifest.json 有配置缺少 id。')
        if pid in ids:
            raise ToolkitError('firmware-manifest.json 配置 id 重复：%s' % pid)
        ids.append(pid)
        for key in ('label', 'data_pack', 'firmware', 'card', 'restore', 'capabilities'):
            _need(profile, key, pid)
        _sha_field(profile['firmware'], 'sha256', pid + '.firmware')
        _int_field(profile['firmware'], 'size', pid + '.firmware')
        _sha_field(profile['card'], 'sha256', pid + '.card')
        _int_field(profile['card'], 'size', pid + '.card')
        _sha_field(profile['restore'], 'sha256', pid + '.restore', optional=True)
        _int_field(profile['restore'], 'size', pid + '.restore')
    default = data.get('default_profile')
    if default not in ids:
        raise ToolkitError('firmware-manifest.json 的 default_profile 不存在：%s' % default)
    return data


def list_profiles():
    """Return the profile list from firmware-manifest.json."""
    return load_firmware_manifest()['profiles']


def default_profile_id():
    return load_firmware_manifest().get('default_profile') or list_profiles()[0]['id']


def get_profile(profile_id=None):
    manifest = load_firmware_manifest()
    wanted = profile_id or manifest.get('default_profile') or manifest['profiles'][0]['id']
    for profile in manifest['profiles']:
        if profile['id'] == wanted:
            return profile
    raise ToolkitError('未知固件配置：%s（可选：%s）' % (
        wanted, ', '.join(p['id'] for p in manifest['profiles'])))


def profile_data_dir(profile_id=None):
    profile = get_profile(profile_id)
    pack = profile.get('data_pack', '')
    if pack.startswith('data/'):
        pack = pack[5:]
    return DATA_DIR / pack


def load_manifest(profile_id=None):
    manifest = _load_json(profile_data_dir(profile_id) / 'patches.json')
    return validate_profile(manifest, profile_id)


def load_appends(manifest=None, profile_id=None):
    manifest = manifest or load_manifest(profile_id)
    data_dir = profile_data_dir(profile_id) if profile_id else profile_data_dir(manifest.get('profile'))
    path = data_dir / manifest['layout']['appends_file']
    try:
        data = path.read_bytes()
    except OSError as e:
        raise ToolkitError('无法读取内置固件代码块：%s' % e)
    if len(data) != manifest['layout']['appends_size'] or sha256(data) != manifest['layout']['appends_sha256']:
        raise ToolkitError('内置固件代码块校验失败，文件可能损坏。')
    return data


def load_masks():
    raw = _load_json(DATA_DIR / 'masks.json')
    key = {}
    for name in ('T1', 'T2', 'T3'):
        value = bytes.fromhex(raw.get(name, ''))
        if len(value) != 256:
            raise ToolkitError('内置解码头表损坏（%s）。' % name)
        key[name] = value
    return key


_MASK_CACHE = None


def build_mask(key=None):
    """Build the 16 MiB XOR mask from the three 256-byte tables (cached)."""
    global _MASK_CACHE
    if _MASK_CACHE is not None:
        return _MASK_CACHE
    t1, t2, t3 = key['T1'], key['T2'], key['T3']
    base = bytes(t1[j & 0xFF] ^ t2[(j >> 8) & 0xFF] for j in range(0x10000))
    base_int = int.from_bytes(base, 'big')
    repunit = (1 << (8 * len(base))) - 1
    repunit //= 255
    blocks = [(base_int ^ (t3[h] * repunit)).to_bytes(len(base), 'big') for h in range(256)]
    _MASK_CACHE = b''.join(blocks)
    return _MASK_CACHE


def _xor(data, start, mask):
    out = bytearray(len(data))
    step = 1 << 20
    for off in range(0, len(data), step):
        chunk = data[off:off + step]
        pos = (start + off) % PERIOD
        if pos + len(chunk) <= PERIOD:
            m = mask[pos:pos + len(chunk)]
        else:
            cut = PERIOD - pos
            m = mask[pos:] + mask[:len(chunk) - cut]
        out[off:off + len(chunk)] = (int.from_bytes(chunk, 'big') ^ int.from_bytes(m, 'big')).to_bytes(len(chunk), 'big')
    return bytes(out)


def parse_modules(body):
    if len(body) < 0x40:
        raise ToolkitError('文件太短，不是 Z 5 固件包。')
    if body[:BODY_HEADER] != b' ' * BODY_HEADER:
        raise ToolkitError('解密失败：没有找到固件包标记。请确认文件是尼康 Z 5 C 1.50 的 Z_5_0150.bin。')
    count, dsize = struct.unpack_from('>II', body, BODY_HEADER)
    if count > 64 or dsize != 48 + 32 * count:
        raise ToolkitError('固件包目录结构不对，文件可能损坏。')
    modules = []
    for i in range(count):
        p = DIR_BASE + 32 * i
        name = body[p:p + 16].split(b'\0', 1)[0].decode('latin1')
        off, length = struct.unpack_from('>II', body, p + 16)
        if off + length > len(body):
            raise ToolkitError('固件包模块越界：%s' % name)
        modules.append({'name': name, 'offset': off, 'length': length})
    if body[-14:] != bytes(14) or crc16(body) != 0:
        raise ToolkitError('固件包 CRC 校验失败，文件可能损坏。')
    return modules


def decrypt_package(raw):
    """Return the plaintext body of the official package."""
    if len(raw) < 0x40:
        raise ToolkitError('文件太短，不是 Z 5 固件包。')
    body = bytearray(raw[HEADER:])
    body[BODY_HEADER:] = _xor(bytes(body[BODY_HEADER:]), BODY_HEADER, build_mask(load_masks()))
    return bytes(body)


def extract_stock_main(raw, manifest=None):
    """Verify the official package and return its MAIN module (34,603,578 B)."""
    manifest = manifest or load_manifest()
    if len(raw) != manifest['stock']['package_size']:
        raise ToolkitError(
            '文件大小不对：%d 字节，应为 %d 字节。请使用尼康官网 Z 5 C 1.50 的 Z_5_0150.bin。'
            % (len(raw), manifest['stock']['package_size']))
    digest = sha256(raw)
    if digest != manifest['stock']['package_sha256']:
        raise ToolkitError(
            '这不是指定的原厂文件：SHA-256 为 %s…，应为 %s…。\n'
            '请从尼康官网下载 Z 5 C 1.50 固件（Z_5_0150.bin），不要使用其他版本或修改过的文件。'
            % (digest[:16], manifest['stock']['package_sha256'][:16]))
    body = decrypt_package(raw)
    modules = parse_modules(body)
    main = None
    for module in modules:
        if module['name'].startswith('eg1650'):
            main = body[module['offset']:module['offset'] + module['length']]
            break
    if main is None:
        raise ToolkitError('固件包里没有找到 MAIN 模块（eg1650_*）。')
    if len(main) != manifest['stock']['main_size'] or sha256(main) != manifest['stock']['main_sha256']:
        raise ToolkitError('MAIN 模块校验失败：不是 Z 5 C 1.50 的 MAIN。')
    if crc16(main) != 0:
        raise ToolkitError('MAIN 模块 CRC 校验失败，文件可能损坏。')
    return main, modules, body


def verify_source(path, profile_id=None):
    """Check a user-supplied official package against one profile."""
    profile = get_profile(profile_id)
    manifest = load_manifest(profile['id'])
    path = Path(path)
    if not path.is_file():
        raise ToolkitError('找不到原厂固件文件：%s' % path)
    raw = path.read_bytes()
    main, modules, body = extract_stock_main(raw, manifest)
    warnings = []
    if not profile.get('firmware', {}).get('camera_verified'):
        warnings.append('该固件组合尚未实机验证。')
    if profile['restore'].get('sha256') is None:
        warnings.append('回原厂文件没有固定哈希，属于本地生成候选。')
    elif not profile['restore'].get('camera_verified'):
        warnings.append('回原厂文件已固定哈希，但尚未实机验证。')
    return {
        'path': str(path),
        'package_size': len(raw),
        'package_sha256': sha256(raw),
        'main_size': len(main),
        'main_sha256': sha256(main),
        'modules': [m['name'] for m in modules],
        'profile': profile['id'],
        'profile_label': profile['label'],
        'target_filename': profile['firmware']['filename'],
        'target_size': profile['firmware']['size'],
        'target_sha256': profile['firmware']['sha256'],
        'target_version': profile['firmware'].get('version'),
        'target_camera_verified': profile['firmware'].get('camera_verified', False),
        'warnings': warnings,
    }


def check_compatibility(source, profile_id=None):
    """Return a status dict for the status band: ok / mismatch / error."""
    try:
        info = verify_source(source, profile_id)
        return {'status': 'ok', 'info': info, 'message': '原厂包与 %s 匹配' % info['profile_label']}
    except ToolkitError as e:
        return {'status': 'error', 'info': None, 'message': str(e)}


def apply_patches(stock_main, manifest, appends, data_dir=None):
    """Rebuild the profile's camera-verified firmware."""
    data_dir = data_dir or profile_data_dir(manifest.get('profile'))
    layout = manifest['layout']
    payload = bytearray(stock_main[:-2])
    if len(payload) != layout['payload_size']:
        raise ToolkitError('原厂 MAIN 长度不符合预期。')
    if sha256(stock_main) != manifest['stock']['main_sha256']:
        raise ToolkitError('原厂 MAIN 哈希不符合预期。')
    if crc16(stock_main) != 0:
        raise ToolkitError('原厂 MAIN CRC 不对。')
    if 'font_repack' in manifest:
        try:
            fontrepack.repack_fonts_in_place(payload, manifest['font_repack'],
                                            data_dir / manifest['font_repack']['glyphs_file'])
        except ValueError as e:
            raise ToolkitError('字体重排失败：%s' % e)
    for edit in sorted(manifest['edits'], key=lambda e: int(e['offset'], 16)):
        offset = int(edit['offset'], 16)
        expected = bytes.fromhex(edit['expected'])
        replacement = bytes.fromhex(edit['replacement'])
        if len(expected) != len(replacement):
            raise ToolkitError('内置补丁数据不一致：%s' % edit['name'])
        if payload[offset:offset + len(expected)] != expected:
            raise ToolkitError('原厂字节与补丁不匹配：%s（文件版本不对？）' % edit['name'])
        payload[offset:offset + len(replacement)] = replacement
    align = layout.get('appends_align', 4)
    start = (len(payload) + align - 1) & ~(align - 1)
    payload += bytes(start - len(payload)) + appends
    payload += crc16(bytes(payload)).to_bytes(2, 'big')
    result = bytes(payload)
    if len(result) != manifest['target']['size'] or sha256(result) != manifest['target']['sha256']:
        raise ToolkitError('生成结果与已验证固件不一致，已停止（内置数据可能损坏）。')
    return result


def build_restore(stock_main, manifest, appends):
    """Wrap the stock MAIN into a single-module restore file."""
    if sha256(stock_main) != manifest['stock']['main_sha256']:
        raise ToolkitError('原厂 MAIN 哈希不符合预期。')
    restore = manifest['restore']
    if restore.get('mode') == 'stock':
        result = bytes(stock_main)
    else:
        out = bytearray(stock_main + appends[2:])
        out += crc16(bytes(out)).to_bytes(2, 'big')
        result = bytes(out)
    if len(result) != restore['size']:
        raise ToolkitError('回原厂文件大小与清单不一致，已停止。')
    if restore.get('sha256') and sha256(result) != restore['sha256']:
        raise ToolkitError('回原厂文件哈希与清单不一致，已停止。')
    return result


# ---------------------------------------------------------------------------
# output helpers
# ---------------------------------------------------------------------------

def write_new_file(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise ToolkitError('目标文件已存在，不覆盖：%s' % path)
    path.write_bytes(data)


def new_output_dir(parent, prefix):
    parent = Path(parent)
    if not parent.exists():
        parent.mkdir(parents=True, exist_ok=True)
    if not parent.is_dir():
        raise ToolkitError('输出位置不是文件夹：%s' % parent)
    stem = '%s-%s' % (prefix, datetime.now().strftime('%Y%m%d-%H%M%S'))
    for i in range(1000):
        candidate = parent / (stem if not i else '%s-%d' % (stem, i))
        if not candidate.exists():
            return candidate
    raise ToolkitError('无法创建不重名的输出文件夹。')


def card_selection(include_lut=True, include_np3=True, include_sounds=True, profile_id=None):
    manifest = load_manifest(profile_id)
    files = manifest['card']['files']
    selected = []
    for rel in sorted(files):
        if rel.startswith('LUT/') and not include_lut:
            continue
        if rel.startswith('NIKON/') and not include_np3:
            continue
        if rel.startswith('SHUTTER/') and rel.upper().endswith('.WAV') and not include_sounds:
            continue
        selected.append(rel)
    return selected


def write_card(dest, include_lut=True, include_np3=True, include_sounds=True, log=None,
               profile_id=None, loadout=None):
    """Copy the verified card payload, add Z5LOG placeholders and checksums.

    loadout is optional and duck-typed: it must provide summary(profile_id) and
    resolve_slot_asset(kind, slot, profile_id, target_rel).  Built-in resources
    are still hash-checked; custom resources are validated by loadout.py.
    """
    profile = get_profile(profile_id)
    manifest = load_manifest(profile['id'])
    data_dir = profile_data_dir(profile['id'])
    card = Path(dest)
    card.mkdir(parents=True, exist_ok=False)
    files = manifest['card']['files']
    selected = card_selection(include_lut, include_np3, include_sounds, profile['id'])
    for rel in selected:
        info = files[rel]
        rel_path = Path(rel)
        kind = slot = None
        if rel.startswith('LUT/') and rel_path.suffix.upper() in ('.WL3', '.WL3L', '.L84'):
            kind, slot = 'lut', rel_path.stem
        elif rel.startswith('SHUTTER/') and rel_path.suffix.upper() == '.WAV':
            kind, slot = 'sound', rel_path.stem
        if loadout and kind:
            resolved = loadout.resolve_slot_asset(kind, slot, profile['id'], rel)
            if resolved.custom:
                try:
                    data = resolved.source.read_bytes()
                except OSError as e:
                    raise ToolkitError('读取自定义资源失败：%s（%s）' % (resolved.name, e))
                target = card / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
                if log:
                    log('  自定义 %s' % rel)
                continue
        source = data_dir / 'card' / rel
        try:
            data = source.read_bytes()
        except OSError as e:
            raise ToolkitError('缺少内置卡文件：%s（%s）' % (rel, e))
        if len(data) != info['size'] or sha256(data) != info['sha256']:
            raise ToolkitError('内置卡文件校验失败：%s' % rel)
        target = card / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        if log:
            log('  卡文件 %s' % rel)
    if include_sounds and not any(rel.upper().endswith('.WAV') for rel in selected):
        raise ToolkitError('内置快门音效缺失。')
    (card / 'Z5LOG').mkdir(parents=True, exist_ok=True)
    for i in range(1, 21):
        (card / 'Z5LOG' / ('DIAG%02d.BIN' % i)).write_bytes(bytes(0x40000))
    listing = '\r\n'.join('  ' + rel.replace('/', '\\') for rel in selected)
    (card / 'SD_CARD.txt').write_text(
        '把本目录下的全部内容复制到相机存储卡的根目录：\r\n'
        + listing +
        '\r\n\r\nZ5LOG\\DIAG01.BIN ... DIAG20.BIN 由程序生成。\r\n'
        '相机自己新建的文件留不住，所以 MENU.DAT 和 Z5LOG 里的 20 个文件必须事先放好。\r\n'
        '没有 Z5APP.BIN 时相机按原厂逻辑运行。\r\n',
        encoding='utf-8-sig', newline='')
    write_checksums(card)
    return card


def write_docs(dest):
    """Copy the offline guides next to the generated files."""
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    for name, rel in DOC_PATHS.items():
        if rel is None:
            source = ROOT_DIR / name
        else:
            source = DOCS_DIR / rel
        if source.is_file():
            shutil.copyfile(source, dest / name)


def write_checksums(root):
    root = Path(root)
    lines = []
    for path in sorted(root.rglob('*')):
        if path.is_file() and path.name != 'SHA256SUMS.txt':
            lines.append('%s  %s' % (sha256(path.read_bytes()), path.relative_to(root).as_posix()))
    (root / 'SHA256SUMS.txt').write_text('\r\n'.join(lines) + '\r\n', encoding='utf-8-sig', newline='')


def _guide_text(profile_id=None):
    profile = get_profile(profile_id)
    for name in ('使用说明.txt', 'FLASH-GUIDE.txt'):
        path = DOCS_DIR / name
        if path.exists():
            return path.read_text(encoding='utf-8-sig')
    return ('%s：写入有风险。请阅读 docs/01-usage/FLASH-GUIDE.md 与 docs/02-safety/RISK.md。\r\n' % profile['label'])


def build_all(source, output_parent, include_lut=True, include_np3=True, include_sounds=True,
              log=None, profile_id=None, loadout=None):
    """One-shot build for one profile: firmware + restore + card folder."""
    log = log or (lambda text: None)
    profile = get_profile(profile_id)
    manifest = load_manifest(profile['id'])
    data_dir = profile_data_dir(profile['id'])
    raw = Path(source).read_bytes()
    log('配置：%s' % profile['label'])
    if loadout:
        log('配装：%s' % loadout.summary(profile['id'])['text'])
    log('校验原厂固件包……')
    stock_main, modules, body = extract_stock_main(raw, manifest)
    log('  MAIN SHA-256 %s' % sha256(stock_main))
    appends = load_appends(manifest, profile['id'])
    log('重建 %s 固件（%d 处补丁%s）……' % (
        profile['firmware'].get('version') or '', len(manifest['edits']),
        ' + 字体重排' if 'font_repack' in manifest else ''))
    patched = apply_patches(stock_main, manifest, appends, data_dir)
    log('  %s  %s' % (manifest['target']['filename'], sha256(patched)))
    log('生成回原厂模块……')
    restore = build_restore(stock_main, manifest, appends)
    log('  %s  %s%s' % (manifest['restore']['filename'], sha256(restore),
                        '' if profile['restore'].get('camera_verified') else '（未实机校验）'))

    out = new_output_dir(output_parent, 'NextZ5-%s' % profile['id'])
    out.mkdir(parents=True)
    (out / 'firmware').mkdir()
    (out / 'firmware' / manifest['target']['filename']).write_bytes(patched)
    (out / 'restore').mkdir()
    (out / 'restore' / manifest['restore']['filename']).write_bytes(restore)
    log('生成卡上文件……')
    write_card(out / 'card', include_lut, include_np3, include_sounds, log, profile['id'],
               loadout=loadout)
    write_docs(out / 'docs')
    (out / (manifest['target']['filename'] + '.sha256')).write_text(
        '%s  %s\r\n' % (sha256(patched), manifest['target']['filename']), encoding='ascii', newline='')
    (out / (manifest['restore']['filename'] + '.sha256')).write_text(
        '%s  %s\r\n' % (sha256(restore), manifest['restore']['filename']), encoding='ascii', newline='')
    guide = _guide_text(profile['id']).replace('\r\n', '\n').replace('\n', '\r\n')
    (out / '使用说明.txt').write_text(guide, encoding='utf-8-sig', newline='')
    info = {
        'tool': APP_NAME,
        'tool_version': VERSION,
        'profile': profile['id'],
        'profile_label': profile['label'],
        'generated_at': datetime.now().astimezone().isoformat(timespec='seconds'),
        'source_package_sha256': sha256(raw),
        'stock_main_sha256': sha256(stock_main),
        'firmware': {'file': manifest['target']['filename'], 'size': len(patched), 'sha256': sha256(patched)},
        'restore': {'file': manifest['restore']['filename'], 'size': len(restore), 'sha256': sha256(restore),
                    'camera_verified': profile['restore'].get('camera_verified', False)},
        'card_module_sha256': manifest['card']['module_sha256'],
        'options': {'lut': include_lut, 'np3': include_np3, 'sounds': include_sounds},
    }
    (out / 'build-info.json').write_text(json.dumps(info, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    write_checksums(out)
    log('完成：%s' % out)
    return out


def build_card_only(output_parent, include_lut=True, include_np3=True, include_sounds=True,
                    log=None, profile_id=None, loadout=None):
    profile = get_profile(profile_id)
    if log and loadout:
        log('配装：%s' % loadout.summary(profile['id'])['text'])
    out = new_output_dir(output_parent, 'NextZ5-%s-card' % profile['id'])
    write_card(out, include_lut, include_np3, include_sounds, log, profile['id'], loadout=loadout)
    write_docs(out / 'docs')
    guide = _guide_text(profile['id']).replace('\r\n', '\n').replace('\n', '\r\n')
    (out / '使用说明.txt').write_text(guide, encoding='utf-8-sig', newline='')
    write_checksums(out)
    log('完成：%s' % out)
    return out


def build_restore_only(source, output_parent, log=None, profile_id=None):
    log = log or (lambda text: None)
    profile = get_profile(profile_id)
    manifest = load_manifest(profile['id'])
    raw = Path(source).read_bytes()
    log('配置：%s' % profile['label'])
    log('校验原厂固件包……')
    stock_main, modules, body = extract_stock_main(raw, manifest)
    appends = load_appends(manifest, profile['id'])
    log('生成回原厂模块……')
    restore = build_restore(stock_main, manifest, appends)
    out = new_output_dir(output_parent, 'NextZ5-%s-restore' % profile['id'])
    out.mkdir(parents=True)
    (out / manifest['restore']['filename']).write_bytes(restore)
    (out / (manifest['restore']['filename'] + '.sha256')).write_text(
        '%s  %s\r\n' % (sha256(restore), manifest['restore']['filename']), encoding='ascii', newline='')
    (out / '回原厂说明.txt').write_text(
        '刷回原厂（只重写 MAIN）：\r\n'
        '1. 电量充满，卡上只放这一个 %s；\r\n'
        '2. 设定菜单 → 固件版本 → 更新，按提示完成；\r\n'
        '3. 完成后版本页应为 C 1.50；\r\n'
        '4. 删除卡上本文件，并删除卡根 Z5APP.BIN。\r\n'
        '\r\n'
        '绝对不要用尼康官网整包 Z_5_0150.bin 做恢复：整包会重写副处理器等子模块，\r\n'
        '在第 1 格停顿后取电池可能导致相机无法开机。\r\n'
        '\r\n'
        'SHA-256 %s\r\n' % (manifest['restore']['filename'], sha256(restore)),
        encoding='utf-8-sig', newline='')
    write_checksums(out)
    log('完成：%s' % out)
    return out
