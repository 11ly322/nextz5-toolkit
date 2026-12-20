# -*- coding: utf-8 -*-
"""Custom LUT / shutter-sound resource loadout (pure Python, no UI dependency).

v2 stores an explicit target-relative-path -> local-file map, grouped by
firmware profile:

  slots:
    mainline-b113:
      LUT/2.WL3: {file: "1a2b3c4d.WL3", name: "胶片 A"}
      SHUTTER/3.WAV: {file: "...", name: "..."}
    legacy-1.9.2:
      LUT/2.WL3L: ...

Only relative filenames are stored.  The actual bytes live under
%APPDATA%/NextZ5Toolkit/custom_assets/.
"""
from __future__ import annotations

import json
import os
import shutil
import uuid
import wave
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from . import lut_convert

VERSION = 2
LUT_SLOTS = {
    'mainline-b113': tuple(str(i) for i in range(1, 11)),
    'mainline-c140': tuple(str(i) for i in range(1, 11)),
    'legacy-1.9.2': tuple(str(i) for i in range(1, 10)),
}
SOUND_SLOTS = {
    'mainline-b113': tuple(str(i) for i in range(1, 6)),
    'mainline-c140': tuple(str(i) for i in range(1, 6)),
    'legacy-1.9.2': tuple(str(i) for i in range(1, 6)),
}
LUT_EXT_BY_PROFILE = {
    'mainline-b113': '.WL3',
    'mainline-c140': '.L84',
    'legacy-1.9.2': '.WL3L',
}
LUT_EXTS = {'.wl3', '.wl3l', '.l84', '.cube'}
SOUND_EXTS = {'.wav'}


class LoadoutError(Exception):
    pass


@dataclass(frozen=True)
class InventoryItem:
    id: str
    kind: str
    name: str
    file: str
    added_at: str


@dataclass(frozen=True)
class ResolvedAsset:
    source: Path | None
    target_rel: str
    custom: bool
    name: str
    item: InventoryItem | None = None


def default_root() -> Path:
    base = os.environ.get('APPDATA')
    if base:
        return Path(base) / 'NextZ5Toolkit'
    return Path.home() / '.nextz5-toolkit'


def _iso_now() -> str:
    return datetime.now().astimezone().isoformat(timespec='seconds')


def _validate_name(name: str) -> str:
    name = (name or '').strip()
    if not name:
        raise LoadoutError('名称不能为空')
    if len(name) > 64:
        raise LoadoutError('名称最多 64 个字符')
    return name


def _validate_sound(path: Path):
    if path.stat().st_size < 2000:
        raise LoadoutError('WAV 文件小于 2,000 B，模块不会读取')
    try:
        with wave.open(str(path), 'rb') as wav:
            channels = wav.getnchannels()
            width = wav.getsampwidth()
            rate = wav.getframerate()
            frames = wav.getnframes()
    except (wave.Error, OSError) as e:
        raise LoadoutError('不是可读的 WAV：%s' % e)
    if channels != 2 or width != 2 or rate != 48000:
        raise LoadoutError('WAV 必须是 48 kHz / 16 bit / 双声道；当前 %d Hz / %d bit / %d 声道'
                           % (rate, width * 8, channels))
    if frames / float(rate) > 1.30:
        raise LoadoutError('WAV 超过 1.30 s；模块最多读取约 1.28 s')


def _validate_lut(path: Path):
    ext = path.suffix.lower()
    if ext == '.cube':
        try:
            lut_convert.cube_to_table(path)
        except lut_convert.LutError as e:
            raise LoadoutError(str(e))
    elif ext in ('.wl3', '.wl3l'):
        try:
            lut_convert.validate_core(path.read_bytes(), allow_wrapped=(ext == '.wl3'))
        except lut_convert.LutError as e:
            raise LoadoutError(str(e))
    elif ext == '.l84':
        if path.stat().st_size != 4259840:
            raise LoadoutError('L84 文件大小必须为 4,259,840 B')
    else:
        raise LoadoutError('LUT 只支持 .WL3 / .WL3L / .L84 / .cube')


class Loadout:
    def __init__(self, root=None):
        self.root = Path(root) if root else default_root()
        self.assets = self.root / 'custom_assets'
        self.path = self.root / 'config.json'
        self.legacy_path = self.root / 'loadout.json'
        self.inventory: list[InventoryItem] = []
        self.slots: dict[str, dict[str, str]] = {}   # profile -> target_rel -> item id
        self.lut_slots: dict[str, str] = {}           # compatibility view (mainline)
        self.sound_slots: dict[str, str] = {}
        self.load()

    # ---------------- persistence ----------------
    def load(self):
        self.inventory = []
        self.slots = {}
        self.lut_slots = {}
        self.sound_slots = {}
        if not self.path.exists() and self.legacy_path.exists():
            shutil.copyfile(self.legacy_path, self.path)
        if not self.path.exists():
            self._save()
            return
        try:
            data = json.loads(self.path.read_text(encoding='utf-8'))
        except (OSError, ValueError) as e:
            raise LoadoutError('config.json 无法读取：%s' % e)
        version = data.get('version')
        if version == VERSION:
            self._load_v2(data)
        elif version == 1:
            self._load_v1(data)
            self._save()
        else:
            raise LoadoutError('config.json 版本不支持：%r' % version)
        self._sync_compat()

    def _load_inventory(self, items):
        if not isinstance(items, list):
            raise LoadoutError('config.json inventory 不是数组')
        seen = set()
        for raw in items:
            try:
                item = InventoryItem(
                    id=str(raw['id']), kind=str(raw['kind']), name=str(raw['name']),
                    file=str(raw['file']), added_at=str(raw.get('added_at') or ''))
            except (KeyError, TypeError):
                raise LoadoutError('config.json 有本地文件项缺字段')
            if item.id in seen:
                raise LoadoutError('本地文件 id 重复：%s' % item.id)
            if item.kind not in ('lut', 'sound'):
                raise LoadoutError('本地文件类型不合法：%s' % item.kind)
            if Path(item.file).name != item.file or not item.file:
                raise LoadoutError('本地文件名不能包含路径：%s' % item.file)
            if not (self.assets / item.file).is_file():
                raise LoadoutError('本地文件丢失：%s' % item.file)
            seen.add(item.id)
            self.inventory.append(item)

    def _target_map(self, profile_id):
        return self.slots.setdefault(profile_id, {})

    def _load_v2(self, data):
        self._load_inventory(data.get('inventory'))
        raw_slots = data.get('slots')
        if not isinstance(raw_slots, dict):
            raise LoadoutError('config.json slots 不是对象')
        known = {i.file: i for i in self.inventory}
        for profile_id, targets in raw_slots.items():
            if profile_id not in LUT_SLOTS:
                raise LoadoutError('config.json 有未知配置：%s' % profile_id)
            if not isinstance(targets, dict):
                raise LoadoutError('%s slots 不是对象' % profile_id)
            allowed = {target for _kind, _slot, target in self.slot_targets(profile_id)}
            for target, value in targets.items():
                if target not in allowed:
                    raise LoadoutError('%s 不是当前配置的目标文件：%s' % (profile_id, target))
                if isinstance(value, str):
                    filename = value
                elif isinstance(value, dict):
                    filename = str(value.get('file') or '')
                else:
                    raise LoadoutError('%s 的映射值不合法' % target)
                item = known.get(filename)
                if not item:
                    raise LoadoutError('目标文件 %s 引用了不存在的本地文件 %s' % (target, filename))
                kind = 'sound' if target.startswith('SHUTTER/') else 'lut'
                if item.kind != kind:
                    raise LoadoutError('目标文件 %s 与本地文件类型不一致' % target)
                self._target_map(profile_id)[target] = item.id

    def _load_v1(self, data):
        self._load_inventory(data.get('inventory'))
        old_lut = data.get('lut_slots') or {}
        old_sound = data.get('sound_slots') or {}
        if not isinstance(old_lut, dict) or not isinstance(old_sound, dict):
            raise LoadoutError('config.json v1 目标文件格式不对')
        for key, value in old_lut.items():
            item_id = str(value.get('id')) if isinstance(value, dict) else None
            item = self._item(item_id) if item_id else None
            if not item:
                continue
            ext = Path(item.file).suffix.lower()
            if ext in ('.wl3', '.cube'):
                self._target_map('mainline-b113')['LUT/%s.WL3' % key] = item.id
            if ext in ('.wl3l', '.cube'):
                self._target_map('legacy-1.9.2')['LUT/%s.WL3L' % key] = item.id
        for key, value in old_sound.items():
            item_id = str(value.get('id')) if isinstance(value, dict) else None
            item = self._item(item_id) if item_id else None
            if item:
                for profile in SOUND_SLOTS:
                    self._target_map(profile)['SHUTTER/%s.WAV' % key] = item.id

    def _save(self):
        self.root.mkdir(parents=True, exist_ok=True)
        self.assets.mkdir(parents=True, exist_ok=True)
        by_id = {i.id: i for i in self.inventory}
        slots = {}
        for profile, targets in self.slots.items():
            if not targets:
                continue
            out = {}
            for target, item_id in sorted(targets.items()):
                item = by_id.get(item_id)
                if item:
                    out[target] = {'file': item.file, 'name': item.name}
            if out:
                slots[profile] = out
        data = {
            'version': VERSION,
            'inventory': [
                {'id': i.id, 'kind': i.kind, 'name': i.name, 'file': i.file, 'added_at': i.added_at}
                for i in self.inventory
            ],
            'slots': slots,
        }
        tmp = self.path.with_suffix('.json.tmp')
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        os.replace(tmp, self.path)

    def _sync_compat(self):
        main = self.slots.get('mainline-b113', {})
        self.lut_slots = {target.split('/')[1].split('.')[0]: iid
                          for target, iid in main.items() if target.startswith('LUT/')}
        self.sound_slots = {target.split('/')[1].split('.')[0]: iid
                            for target, iid in main.items() if target.startswith('SHUTTER/')}

    # ---------------- slots ----------------
    @staticmethod
    def lut_slot_keys(profile_id):
        return LUT_SLOTS.get(profile_id, LUT_SLOTS['mainline-b113'])

    @staticmethod
    def sound_slot_keys(profile_id):
        return SOUND_SLOTS.get(profile_id, SOUND_SLOTS['mainline-b113'])

    @staticmethod
    def slot_target(kind, slot_key, profile_id='mainline-b113'):
        slot_key = str(slot_key)
        if kind == 'lut':
            ext = LUT_EXT_BY_PROFILE.get(profile_id, '.WL3L')
            return 'LUT/%s%s' % (slot_key, ext)
        if kind == 'sound':
            return 'SHUTTER/%s.WAV' % slot_key
        raise LoadoutError('未知资源类型：%s' % kind)

    @classmethod
    def slot_targets(cls, profile_id='mainline-b113'):
        out = []
        for key in cls.lut_slot_keys(profile_id):
            out.append(('lut', key, cls.slot_target('lut', key, profile_id)))
        for key in cls.sound_slot_keys(profile_id):
            out.append(('sound', key, cls.slot_target('sound', key, profile_id)))
        return out

    def slot_map(self, profile_id='mainline-b113'):
        by_id = {i.id: i for i in self.inventory}
        out = {}
        for target, item_id in self.slots.get(profile_id, {}).items():
            item = by_id.get(item_id)
            if item:
                out[target] = {'file': item.file, 'name': item.name}
        return out

    def _item(self, item_id):
        for item in self.inventory:
            if item.id == item_id:
                return item
        raise LoadoutError('本地文件不存在：%s' % item_id)

    def _validate_target(self, kind, slot_key, profile_id):
        if kind == 'lut':
            if str(slot_key) not in self.lut_slot_keys(profile_id):
                raise LoadoutError('当前配置没有 LUT 目标文件 %s' % slot_key)
            return self.slot_target('lut', slot_key, profile_id)
        if kind == 'sound':
            if str(slot_key) not in self.sound_slot_keys(profile_id):
                raise LoadoutError('当前配置没有声音目标文件 %s' % slot_key)
            return self.slot_target('sound', slot_key, profile_id)
        raise LoadoutError('未知资源类型：%s' % kind)

    def equip(self, kind, slot_key, item_id, profile_id='mainline-b113'):
        target = self._validate_target(kind, slot_key, profile_id)
        item = self._item(item_id)
        if item.kind != kind:
            raise LoadoutError('本地文件类型与目标文件不匹配：%s' % item.name)
        if kind == 'lut':
            ext = Path(item.file).suffix.lower()
            want = LUT_EXT_BY_PROFILE.get(profile_id, '.wl3l').lower()
            if ext not in ('.cube', want):
                raise LoadoutError('该 LUT 是 %s，不能替换 %s 目标文件' % (ext, target))
        self._target_map(profile_id)[target] = item.id
        self._save()
        self._sync_compat()

    def unequip(self, kind, slot_key, profile_id='mainline-b113'):
        target = self._validate_target(kind, slot_key, profile_id)
        if self._target_map(profile_id).pop(target, None) is None:
            raise LoadoutError('目标文件 %s 没有自定义文件' % target)
        self._save()
        self._sync_compat()

    def reset_slots(self, kind=None, profile_id=None):
        if profile_id:
            targets = self._target_map(profile_id)
            if kind is None:
                targets.clear()
            else:
                prefix = 'LUT/' if kind == 'lut' else 'SHUTTER/'
                for key in [k for k in targets if k.startswith(prefix)]:
                    targets.pop(key, None)
        else:
            for targets in self.slots.values():
                if kind is None:
                    targets.clear()
                else:
                    prefix = 'LUT/' if kind == 'lut' else 'SHUTTER/'
                    for key in [k for k in targets if k.startswith(prefix)]:
                        targets.pop(key, None)
        self._save()
        self._sync_compat()

    def equipped(self, kind, slot_key, profile_id='mainline-b113'):
        target = self._validate_target(kind, slot_key, profile_id)
        item_id = self._target_map(profile_id).get(target)
        return self._item(item_id) if item_id else None

    def summary(self, profile_id='mainline-b113'):
        targets = self.slots.get(profile_id, {})
        lut_total = len(self.lut_slot_keys(profile_id))
        sound_total = len(self.sound_slot_keys(profile_id))
        lut_custom = sum(1 for target in targets if target.startswith('LUT/'))
        sound_custom = sum(1 for target in targets if target.startswith('SHUTTER/'))
        return {
            'lut_custom': lut_custom, 'lut_total': lut_total,
            'sound_custom': sound_custom, 'sound_total': sound_total,
            'text': 'LUT 自定义 %d/%d，声音 自定义 %d/%d' % (
                lut_custom, lut_total, sound_custom, sound_total),
        }

    # ---------------- assets ----------------
    def asset_path(self, item):
        return self.assets / item.file

    def preview_path(self, item_id):
        item = self._item(item_id)
        if item.kind != 'sound':
            raise LoadoutError('只有声音文件可以试听')
        return self.asset_path(item)

    def import_asset(self, source, kind=None, name=None):
        source = Path(source)
        if not source.is_file():
            raise LoadoutError('文件不存在：%s' % source)
        ext = source.suffix.lower()
        if kind is None:
            kind = 'lut' if ext in LUT_EXTS else 'sound' if ext in SOUND_EXTS else None
        if kind == 'lut':
            if ext not in LUT_EXTS:
                raise LoadoutError('LUT 只支持 .WL3 / .WL3L / .cube')
            _validate_lut(source)
        elif kind == 'sound':
            if ext not in SOUND_EXTS:
                raise LoadoutError('声音只支持 .WAV')
            _validate_sound(source)
        else:
            raise LoadoutError('不能根据扩展名判断文件类型：%s' % source.suffix)
        name = _validate_name(name or source.stem)
        self.assets.mkdir(parents=True, exist_ok=True)
        item_id = uuid.uuid4().hex[:8]
        while any(i.id == item_id for i in self.inventory):
            item_id = uuid.uuid4().hex[:8]
        target = self.assets / (item_id + ext)
        try:
            shutil.copy2(source, target)
        except OSError as e:
            raise LoadoutError('复制到应用数据目录失败：%s' % e)
        item = InventoryItem(item_id, kind, name, target.name, _iso_now())
        self.inventory.append(item)
        try:
            self._save()
        except OSError:
            self.inventory.remove(item)
            target.unlink(missing_ok=True)
            raise
        return item

    def _derived_cube(self, item, profile_id):
        ext = '.wl3' if profile_id == 'mainline-b113' else '.wl3l'
        out = self.assets / ('derived-' + item.id + '-' + profile_id + ext)
        if out.is_file():
            return out
        src = self.asset_path(item)
        try:
            if ext == '.wl3':
                en = ''.join(c if 32 <= ord(c) < 127 else '?' for c in item.name)
                if '?' in en or not en.strip('?'):
                    en = 'CUSTOM'
                blob = lut_convert.make_wl3_named(src, item.name, en[:16])
            else:
                blob = lut_convert.make_wl3(src, item.name, item.name)
        except lut_convert.LutError as e:
            raise LoadoutError('转换 .cube 失败：%s' % e)
        out.write_bytes(blob)
        return out

    def resolve_slot_asset(self, kind, slot_key, profile_id='mainline-b113', target_rel=None):
        slot_key = str(slot_key)
        target_rel = target_rel or self.slot_target(kind, slot_key, profile_id)
        item_id = self.slots.get(profile_id, {}).get(target_rel)
        if not item_id:
            return ResolvedAsset(None, target_rel, False, '默认')
        item = self._item(item_id)
        if kind == 'lut':
            src_ext = Path(item.file).suffix.lower()
            want_ext = '.wl3' if profile_id == 'mainline-b113' else '.wl3l'
            if src_ext == '.cube':
                source = self._derived_cube(item, profile_id)
            elif src_ext == want_ext:
                source = self.asset_path(item)
            else:
                raise LoadoutError('目标文件 %s 需要 %s，本地文件是 %s'
                                   % (target_rel, want_ext, src_ext))
        else:
            source = self.asset_path(item)
        return ResolvedAsset(source, target_rel, True, item.name, item)
