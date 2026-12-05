# -*- coding: utf-8 -*-
"""NextZ5 Toolkit core: verify the official Z 5 C 1.50 package, rebuild the
camera-verified 1.99 MAIN module, build the stock-MAIN restore module and lay
out the card files.

No network access, no third-party packages, no local web server.
"""
from __future__ import annotations

import binascii
import hashlib
import json
import os
import shutil
import struct
import sys
import tempfile
from datetime import datetime
from pathlib import Path

APP_NAME = 'NextZ5 Toolkit'
VERSION = '1.0.0'
DATA_DIR = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent.parent)) / 'data'
DOCS_DIR = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent.parent)) / 'docs'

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


def load_manifest():
    return _load_json(DATA_DIR / 'patches.json')


def load_appends(manifest=None):
    manifest = manifest or load_manifest()
    path = DATA_DIR / manifest['layout']['appends_file']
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


def verify_source(path):
    """Check a user-supplied official package; returns a summary dict."""
    path = Path(path)
    if not path.is_file():
        raise ToolkitError('找不到原厂固件文件：%s' % path)
    raw = path.read_bytes()
    main, modules, body = extract_stock_main(raw)
    manifest = load_manifest()
    return {
        'path': str(path),
        'package_size': len(raw),
        'package_sha256': sha256(raw),
        'main_size': len(main),
        'main_sha256': sha256(main),
        'modules': [m['name'] for m in modules],
        'expected_target': manifest['target']['sha256'],
    }


def apply_patches(stock_main, manifest, appends):
    """Rebuild the camera-verified 1.99 module."""
    layout = manifest['layout']
    payload = stock_main[:-2]
    if len(payload) != layout['payload_size']:
        raise ToolkitError('原厂 MAIN 长度不符合预期。')
    if sha256(stock_main) != manifest['stock']['main_sha256']:
        raise ToolkitError('原厂 MAIN 哈希不符合预期。')
    if crc16(stock_main) != 0:
        raise ToolkitError('原厂 MAIN CRC 不对。')
    out = bytearray(payload)
    for edit in manifest['edits']:
        offset = int(edit['offset'], 16)
        expected = bytes.fromhex(edit['expected'])
        replacement = bytes.fromhex(edit['replacement'])
        if len(expected) != len(replacement):
            raise ToolkitError('内置补丁数据不一致：%s' % edit['name'])
        if out[offset:offset + len(expected)] != expected:
            raise ToolkitError('原厂字节与补丁不匹配：%s（文件版本不对？）' % edit['name'])
        out[offset:offset + len(replacement)] = replacement
    out += appends
    out += crc16(bytes(out)).to_bytes(2, 'big')
    result = bytes(out)
    if len(result) != manifest['target']['size'] or sha256(result) != manifest['target']['sha256']:
        raise ToolkitError('生成结果与已验证固件不一致，已停止（内置数据可能损坏）。')
    return result


def build_restore(stock_main, manifest, appends):
    """Wrap the stock MAIN into the camera-verified single-module restore file."""
    if sha256(stock_main) != manifest['stock']['main_sha256']:
        raise ToolkitError('原厂 MAIN 哈希不符合预期。')
    out = bytearray(stock_main + appends[2:])
    out += crc16(bytes(out)).to_bytes(2, 'big')
    result = bytes(out)
    restore = manifest['restore']
    if len(result) != restore['size'] or sha256(result) != restore['sha256']:
        raise ToolkitError('回原厂文件与已验证版本不一致，已停止（内置数据可能损坏）。')
    return result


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


def card_selection(include_lut=True, include_np3=True, include_sounds=True):
    manifest = load_manifest()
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


def write_card(dest, include_lut=True, include_np3=True, include_sounds=True, log=None):
    """Copy the verified card payload, add Z5LOG placeholders and checksums."""
    manifest = load_manifest()
    card = Path(dest)
    card.mkdir(parents=True, exist_ok=False)
    files = manifest['card']['files']
    selected = card_selection(include_lut, include_np3, include_sounds)
    for rel in selected:
        info = files[rel]
        source = DATA_DIR / 'card' / rel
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
    for i in range(1, 21):
        (card / 'Z5LOG').mkdir(parents=True, exist_ok=True)
        (card / 'Z5LOG' / ('DIAG%02d.BIN' % i)).write_bytes(bytes(0x40000))
    (card / 'SD_CARD.txt').write_text(
        '把本目录下的全部内容复制到相机存储卡的根目录：\r\n'
        '  Z5APP.BIN\r\n'
        '  SHUTTER\\MENU.DAT  SHUTTER\\1.WAV ... 5.WAV\r\n'
        '  Z5LOG\\DIAG01.BIN ... DIAG20.BIN\r\n'
        '  LUT\\1.WL3L ... 9.WL3L（预设，可选）\r\n'
        '  NIKON\\CUSTOMPC\\FC01.NP3 ... FC04.NP3（胶片预设，可选）\r\n'
        '\r\n'
        '相机自己新建的文件留不住，所以 MENU.DAT 和 Z5LOG 里的 20 个文件必须事先放好。\r\n'
        '没有 Z5APP.BIN 时相机按原厂逻辑运行。\r\n',
        encoding='utf-8-sig', newline='\r\n')
    write_checksums(card)
    return card


def write_docs(dest):
    """Copy the offline guides next to the generated files."""
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    for name in ('RISK.md', 'FLASH-GUIDE.md', 'RESTORE-STOCK.md', 'SAPP-RESCUE.md',
                 'FAQ.md', 'TECHNICAL.md', '使用说明.txt'):
        source = DOCS_DIR / name
        if source.is_file():
            shutil.copyfile(source, dest / name)


def write_checksums(root):
    root = Path(root)
    lines = []
    for path in sorted(root.rglob('*')):
        if path.is_file() and path.name != 'SHA256SUMS.txt':
            lines.append('%s  %s' % (sha256(path.read_bytes()), path.relative_to(root).as_posix()))
    (root / 'SHA256SUMS.txt').write_text('\r\n'.join(lines) + '\r\n', encoding='utf-8-sig')


def _guide_text():
    for name in ('使用说明.txt', 'FLASH-GUIDE.txt'):
        path = DOCS_DIR / name
        if path.exists():
            return path.read_text(encoding='utf-8-sig')
    return ('刷机有风险。请阅读仓库 docs/FLASH-GUIDE.md 与 docs/RISK.md。\r\n')


def build_all(source, output_parent, include_lut=True, include_np3=True, include_sounds=True, log=None):
    """One-shot build: 1.99 firmware + restore module + card folder."""
    log = log or (lambda text: None)
    manifest = load_manifest()
    raw = Path(source).read_bytes()
    log('校验原厂固件包……')
    stock_main, modules, body = extract_stock_main(raw, manifest)
    log('  MAIN SHA-256 %s' % sha256(stock_main))
    appends = load_appends(manifest)
    log('重建 1.99 固件（%d 处补丁）……' % len(manifest['edits']))
    patched = apply_patches(stock_main, manifest, appends)
    log('  %s  %s' % (manifest['target']['filename'], sha256(patched)))
    log('生成回原厂模块……')
    restore = build_restore(stock_main, manifest, appends)
    log('  %s  %s' % (manifest['restore']['filename'], sha256(restore)))

    out = new_output_dir(output_parent, 'NextZ5-build')
    out.mkdir(parents=True)
    (out / 'firmware').mkdir()
    (out / 'firmware' / manifest['target']['filename']).write_bytes(patched)
    (out / 'restore').mkdir()
    (out / 'restore' / manifest['restore']['filename']).write_bytes(restore)
    log('生成卡上文件……')
    write_card(out / 'card', include_lut, include_np3, include_sounds, log)
    write_docs(out / 'docs')
    (out / (manifest['target']['filename'] + '.sha256')).write_text(
        '%s  %s\r\n' % (sha256(patched), manifest['target']['filename']), encoding='ascii')
    (out / (manifest['restore']['filename'] + '.sha256')).write_text(
        '%s  %s\r\n' % (sha256(restore), manifest['restore']['filename']), encoding='ascii')
    (out / '使用说明.txt').write_text(_guide_text(), encoding='utf-8-sig', newline='\r\n')
    info = {
        'tool': APP_NAME,
        'tool_version': VERSION,
        'generated_at': datetime.now().astimezone().isoformat(timespec='seconds'),
        'source_package_sha256': sha256(raw),
        'stock_main_sha256': sha256(stock_main),
        'firmware': {'file': manifest['target']['filename'], 'size': len(patched), 'sha256': sha256(patched)},
        'restore': {'file': manifest['restore']['filename'], 'size': len(restore), 'sha256': sha256(restore)},
        'card_module_sha256': manifest['card']['module_sha256'],
        'options': {'lut': include_lut, 'np3': include_np3, 'sounds': include_sounds},
    }
    (out / 'build-info.json').write_text(json.dumps(info, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    write_checksums(out)
    log('完成：%s' % out)
    return out


def build_card_only(output_parent, include_lut=True, include_np3=True, include_sounds=True, log=None):
    out = new_output_dir(output_parent, 'NextZ5-card')
    write_card(out, include_lut, include_np3, include_sounds, log)
    write_docs(out / 'docs')
    (out / '使用说明.txt').write_text(_guide_text(), encoding='utf-8-sig', newline='\r\n')
    write_checksums(out)
    log('完成：%s' % out)
    return out


def build_restore_only(source, output_parent, log=None):
    log = log or (lambda text: None)
    manifest = load_manifest()
    raw = Path(source).read_bytes()
    log('校验原厂固件包……')
    stock_main, modules, body = extract_stock_main(raw, manifest)
    appends = load_appends(manifest)
    log('生成回原厂模块……')
    restore = build_restore(stock_main, manifest, appends)
    out = new_output_dir(output_parent, 'NextZ5-restore')
    out.mkdir(parents=True)
    (out / manifest['restore']['filename']).write_bytes(restore)
    (out / (manifest['restore']['filename'] + '.sha256')).write_text(
        '%s  %s\r\n' % (sha256(restore), manifest['restore']['filename']), encoding='ascii')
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
        encoding='utf-8-sig', newline='\r\n')
    write_checksums(out)
    log('完成：%s' % out)
    return out
