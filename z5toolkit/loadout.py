# -*- coding: utf-8 -*-
"""Custom LUT / shutter-sound loadout (pure Python, no UI dependency).

Model:
  inventory   one entry per imported file; file lives under custom_assets/
  lut_slots   "1".."10" (mainline) or "1".."9" (legacy) -> custom item id
  sound_slots "1".."5" -> custom item id

A missing slot means "use the built-in card resource".  Only relative asset
filenames are stored; absolute source paths never enter loadout.json.
"""
from __future__ import annotations

import json
import os
import shutil
import struct
import uuid
import wave
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from . import lut_convert

VERSION = 1
LUT_SLOTS = {
    'mainline-b113': tuple(str(i) for i in range(1, 11)),
    'legacy-1.9.2': tuple(str(i) for i in range(1, 10)),
}
SOUND_SLOTS = {
    'mainline-b113': tuple(str(i) for i in range(1, 6)),
    'legacy-1.9.2': tuple(str(i) for i in range(1, 6)),
}
LUT_EXTS = {'.wl3', '.wl3l', '.cube'}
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
    size = path.stat().st_size
    if size < 2000:
        raise LoadoutError('WAV 太小（%d B）；至少 2,000 B' % size)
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
    seconds = frames / float(rate)
    if seconds > 1.30:
        raise LoadoutError('WAV 太长（%.2f s）；模块最多读取约 1.28 s' % seconds)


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
    else:
        raise LoadoutError('LUT 只支持 .WL3 / .WL3L / .cube')


class Loadout:
    def __init__(self, root=None):
        self.root = Path(root) if root else default_root()
        self.assets = self.root / 'custom_assets'
        self.path = self.root / 'loadout.json'
        self.inventory: list[InventoryItem] = []
        self.lut_slots: dict[str, str] = {}
        self.sound_slots: dict[str, str] = {}
        self.load()

    # ---------------- persistence ----------------
    def load(self):
        self.inventory = []
        self.lut_slots = {}
        self.sound_slots = {}
        if not self.path.exists():
            self._save()
            return
        try:
            data = json.loads(self.path.read_text(encoding='utf-8'))
        except (OSError, ValueError) as e:
            raise LoadoutError('loadout.json 无法读取：%s' % e)
        if data.get('version') != VERSION:
            raise LoadoutError('loadout.json 版本不对：%r' % data.get('version'))
        items = data.get('inventory')
        if not isinstance(items, list):
            raise LoadoutError('loadout.json inventory 不是数组')
        seen = set()
        for raw in items:
            try:
                item = InventoryItem(
                    id=str(raw['id']), kind=str(raw['kind']), name=str(raw['name']),
                    file=str(raw['file']), added_at=str(raw.get('added_at') or ''))
            except (KeyError, TypeError):
                raise LoadoutError('loadout.json 有背包项缺字段')
            if item.id in seen:
                raise LoadoutError('背包 id 重复：%s' % item.id)
            if item.kind not in ('lut', 'sound'):
                raise LoadoutError('背包类型不合法：%s' % item.kind)
            if Path(item.file).name != item.file or not item.file:
                raise LoadoutError('背包文件名不能包含路径：%s' % item.file)
            if not (self.assets / item.file).is_file():
                raise LoadoutError('背包文件丢失：%s' % item.file)
            seen.add(item.id)
            self.inventory.append(item)
        self.lut_slots = self._load_slots(data.get('lut_slots'), 'lut', 10)
        self.sound_slots = self._load_slots(data.get('sound_slots'), 'sound', 5)
        self._check_slot_items()

    def _load_slots(self, raw, kind, max_slot):
        if raw is None:
            return {}
        if not isinstance(raw, dict):
            raise LoadoutError('%s_slots 不是对象' % kind)
        out = {}
        for key, value in raw.items():
            key = str(key)
            if not key.isdigit() or not 1 <= int(key) <= max_slot:
                raise LoadoutError('%s 槽位不合法：%s' % (kind, key))
            if not isinstance(value, dict):
                raise LoadoutError('%s 槽位值不是对象：%s' % (kind, key))
            if value.get('type') == 'builtin':
                continue
            if value.get('type') != 'custom' or not value.get('id'):
                raise LoadoutError('%s 槽位值不合法：%s' % (kind, key))
            out[key] = str(value['id'])
        return out

    def _check_slot_items(self):
        known = {i.id: i for i in self.inventory}
        for kind, slots in (('lut', self.lut_slots), ('sound', self.sound_slots)):
            for key, item_id in slots.items():
                if item_id not in known:
                    raise LoadoutError('%s 槽位 %s 引用了不存在的背包项 %s' % (kind, key, item_id))
                if known[item_id].kind != kind:
                    raise LoadoutError('%s 槽位 %s 引用了错误类型的背包项 %s' % (kind, key, item_id))

    def _save(self):
        self.root.mkdir(parents=True, exist_ok=True)
        self.assets.mkdir(parents=True, exist_ok=True)
        data = {
            'version': VERSION,
            'inventory': [
                {'id': i.id, 'kind': i.kind, 'name': i.name, 'file': i.file, 'added_at': i.added_at}
                for i in self.inventory
            ],
            'lut_slots': {k: {'type': 'custom', 'id': v} for k, v in sorted(self.lut_slots.items())},
            'sound_slots': {k: {'type': 'custom', 'id': v} for k, v in sorted(self.sound_slots.items())},
        }
        tmp = self.path.with_suffix('.json.tmp')
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        os.replace(tmp, self.path)

    # ---------------- slots ----------------
    @staticmethod
    def lut_slot_keys(profile_id):
        return LUT_SLOTS.get(profile_id, LUT_SLOTS['mainline-b113'])

    @staticmethod
    def sound_slot_keys(profile_id):
        return SOUND_SLOTS.get(profile_id, SOUND_SLOTS['mainline-b113'])

    def _slots(self, kind):
        return self.lut_slots if kind == 'lut' else self.sound_slots

    def _item(self, item_id):
        for item in self.inventory:
            if item.id == item_id:
                return item
        raise LoadoutError('背包项不存在：%s' % item_id)

    def equip(self, kind, slot_key, item_id, profile_id='mainline-b113'):
        slot_key = str(slot_key)
        valid = self.lut_slot_keys(profile_id) if kind == 'lut' else self.sound_slot_keys(profile_id)
        if slot_key not in valid:
            raise LoadoutError('当前配置没有 %s 槽位 %s' % (kind, slot_key))
        item = self._item(item_id)
        if item.kind != kind:
            raise LoadoutError('背包项类型不匹配：%s 是 %s' % (item.name, item.kind))
        if kind == 'lut':
            ext = Path(item.file).suffix.lower()
            target_ext = '.wl3' if profile_id == 'mainline-b113' else '.wl3l'
            if ext != '.cube' and ext != target_ext:
                raise LoadoutError('该 LUT 是 %s，不能装进 %s 的 .%s 槽位'
                                   % (ext, profile_id, target_ext[1:]))
        self._slots(kind)[slot_key] = item.id
        self._save()

    def unequip(self, kind, slot_key):
        if self._slots(kind).pop(str(slot_key), None) is None:
            raise LoadoutError('该槽位没有装备自定义资源')
        self._save()

    def reset_slots(self, kind=None):
        if kind in (None, 'lut'):
            self.lut_slots = {}
        if kind in (None, 'sound'):
            self.sound_slots = {}
        self._save()

    def equipped(self, kind, slot_key):
        item_id = self._slots(kind).get(str(slot_key))
        return self._item(item_id) if item_id else None

    def summary(self, profile_id='mainline-b113'):
        lut_total = len(self.lut_slot_keys(profile_id))
        sound_total = len(self.sound_slot_keys(profile_id))
        lut_custom = sum(1 for k in self.lut_slot_keys(profile_id) if k in self.lut_slots)
        sound_custom = sum(1 for k in self.sound_slot_keys(profile_id) if k in self.sound_slots)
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
            raise LoadoutError('只有声音背包项可以试听')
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
            raise LoadoutError('无法根据扩展名判断类型：%s' % source.suffix)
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
                if not en.strip('?') or '?' in en:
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
        ext = '.WL3' if profile_id == 'mainline-b113' else '.WL3L'
        if kind == 'lut':
            target_rel = target_rel or ('LUT/%s%s' % (slot_key, ext))
        elif kind == 'sound':
            target_rel = target_rel or ('SHUTTER/%s.WAV' % slot_key)
        else:
            raise LoadoutError('未知槽位类型：%s' % kind)
        item_id = self._slots(kind).get(slot_key)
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
                raise LoadoutError('槽位 %s 需要 %s，背包项是 %s'
                                   % (slot_key, want_ext, src_ext))
        else:
            source = self.asset_path(item)
        return ResolvedAsset(source, target_rel, True, item.name, item)
