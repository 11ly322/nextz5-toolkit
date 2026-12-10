# -*- coding: utf-8 -*-
"""Small, dependency-free LUT conversion for the Z5 card module.

Formats:
  * bare WL3L v1: 22-byte header + 17^3 RGB u16 (red fastest) = 29,500 B;
  * mainline .WL3: bare table + Z5NM name block + Z5TH 72x36 PNG;
  * .cube: 3D LUT text, resampled to 17^3.

Only the subset needed by the custom-LUT inventory is implemented.  The
resampling and wrapper layout are adapted from WonderLantern's MIT-licensed
tools/lut_converter/lut_convert.js.  No camera code is changed.
"""
from __future__ import annotations

import binascii
import struct
import zlib
from pathlib import Path

N = 17
NODES = N ** 3
CORE_BYTES = 22 + NODES * 6          # 29,500
NAMED_BYTES = CORE_BYTES + 52        # 29,552
THUMB_W, THUMB_H = 72, 36


class LutError(ValueError):
    pass


# ---------------------------------------------------------------------------
# WL3L core
# ---------------------------------------------------------------------------

def pack_wl3l(table: bytes) -> bytes:
    """table: 17^3 * 3 little-endian u16, red fastest."""
    if len(table) != NODES * 6:
        raise LutError('LUT 表长度不对：%d，应为 %d' % (len(table), NODES * 6))
    head = (b'WL3L' + struct.pack('<HH', 1, N)
            + struct.pack('<HHH', 0, 0, 0)
            + struct.pack('<HHH', 65535, 65535, 65535)
            + struct.pack('<H', 0))
    return head + table


def validate_core(data: bytes, allow_wrapped: bool = True) -> None:
    if len(data) < CORE_BYTES:
        raise LutError('LUT 文件太短：%d B，至少需要 %d B' % (len(data), CORE_BYTES))
    if data[:4] != b'WL3L':
        raise LutError('不是 WL3L/WL3 文件（缺少 WL3L 头）')
    version, size = struct.unpack_from('<HH', data, 4)
    if version != 1 or size != N:
        raise LutError('只支持 WL3L v1 / 17³，当前 version=%d size=%d' % (version, size))
    if len(data) > CORE_BYTES and not allow_wrapped:
        raise LutError('WL3L 文件不应带额外包装')
    if len(data) > CORE_BYTES:
        rest = data[CORE_BYTES:]
        if not rest.startswith(b'Z5NM'):
            raise LutError('WL3 包装缺少 Z5NM 名称块')


def read_core(path) -> bytes:
    data = Path(path).read_bytes()
    validate_core(data)
    return data[:CORE_BYTES]


# ---------------------------------------------------------------------------
# .cube parsing / resampling
# ---------------------------------------------------------------------------

def _parse_cube(path):
    size = None
    dmin = (0.0, 0.0, 0.0)
    dmax = (1.0, 1.0, 1.0)
    rows = []
    for lineno, raw in enumerate(Path(path).read_text(encoding='utf-8', errors='replace').splitlines(), 1):
        line = raw.split('#', 1)[0].strip()
        if not line:
            continue
        parts = line.split()
        key = parts[0].upper()
        if key == 'TITLE':
            continue
        if key == 'LUT_3D_SIZE':
            if size is not None or len(parts) != 2:
                raise LutError('第 %d 行 LUT_3D_SIZE 不合法' % lineno)
            size = int(parts[1])
            if not 2 <= size <= 65:
                raise LutError('第 %d 行 LUT_3D_SIZE 超出 2..65' % lineno)
        elif key == 'LUT_1D_SIZE':
            raise LutError('暂不支持 1D shaper；请先在 Resolve 里导出为纯 3D .cube')
        elif key in ('DOMAIN_MIN', 'DOMAIN_MAX'):
            if len(parts) != 4:
                raise LutError('第 %d 行 %s 需要 3 个值' % (lineno, key))
            vals = tuple(float(x) for x in parts[1:])
            if any(not 0.0 <= x <= 1.0 for x in vals):
                raise LutError('第 %d 行 %s 超出 0..1' % (lineno, key))
            if key == 'DOMAIN_MIN':
                dmin = vals
            else:
                dmax = vals
        else:
            if len(parts) != 3:
                raise LutError('第 %d 行数据需要 3 个值' % lineno)
            try:
                vals = tuple(float(x) for x in parts)
            except ValueError:
                raise LutError('第 %d 行不是数字' % lineno)
            if any(not -0.001 <= x <= 1.001 for x in vals):
                raise LutError('第 %d 行数值超出 0..1' % lineno)
            rows.append(vals)
    if size is None:
        raise LutError('缺少 LUT_3D_SIZE，不是 3D .cube')
    if len(rows) != size ** 3:
        raise LutError('.cube 数据行 %d，应为 %d' % (len(rows), size ** 3))
    for lo, hi in zip(dmin, dmax):
        if not lo < hi:
            raise LutError('.cube DOMAIN_MIN 必须小于 DOMAIN_MAX')
    return size, dmin, dmax, rows


def _sample(rows, n, dmin, dmax, r, g, b):
    def pos(v, lo, hi):
        p = (v - lo) / (hi - lo) * (n - 1)
        return min(max(p, 0.0), n - 1.0)

    pr, pg, pb = pos(r, dmin[0], dmax[0]), pos(g, dmin[1], dmax[1]), pos(b, dmin[2], dmax[2])
    ir, ig, ib = int(pr), int(pg), int(pb)
    ir, ig, ib = min(ir, n - 2), min(ig, n - 2), min(ib, n - 2)
    fr, fg, fb = pr - ir, pg - ig, pb - ib
    out = []
    for ch in range(3):
        acc = 0.0
        for db in (0, 1):
            for dg in (0, 1):
                for dr in (0, 1):
                    w = ((db and fb or (1 - fb)) * (dg and fg or (1 - fg))) * (dr and fr or (1 - fr))
                    acc += w * rows[(min(ib + db, n - 1) * n + min(ig + dg, n - 1)) * n + min(ir + dr, n - 1)][ch]
        out.append(acc)
    return out


def cube_to_table(path) -> bytes:
    n, dmin, dmax, rows = _parse_cube(path)
    out = bytearray()
    for b in range(N):
        for g in range(N):
            for r in range(N):
                vals = _sample(rows, n, dmin, dmax, r / (N - 1), g / (N - 1), b / (N - 1))
                out += struct.pack('<HHH', *(max(0, min(65535, round(v * 65535))) for v in vals))
    return bytes(out)


# ---------------------------------------------------------------------------
# Z5NM / Z5TH wrapper
# ---------------------------------------------------------------------------

def _name_block(zh: str, en: str) -> bytes:
    zh = (zh or '自定义')[:16]
    en = (en or 'CUSTOM')[:16]
    try:
        zh_bytes = zh.encode('utf-16le')
    except UnicodeEncodeError:
        raise LutError('中文名包含无法编码的字符')
    if len(zh_bytes) > 32:
        raise LutError('中文名最多 16 个字')
    en_bytes = en.encode('ascii', 'replace')
    if len(en_bytes) > 16 or en_bytes.count(b'?') > 0:
        raise LutError('英文名最多 16 个 ASCII 字符')
    return b'Z5NM' + zh_bytes.ljust(32, b'\0') + en_bytes.ljust(16, b'\0')


def _png_chunk(tag: bytes, data: bytes) -> bytes:
    return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', binascii.crc32(tag + data) & 0xFFFFFFFF)


def _thumbnail_png(table: bytes) -> bytes:
    """A 72x36 palette PNG preview generated from the LUT (not pixel-accurate)."""
    # 16-color fixed palette; enough for a menu thumbnail and stays well under 4 KB.
    palette = [
        (0, 0, 0), (255, 255, 255), (255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0),
        (255, 0, 255), (0, 255, 255), (64, 64, 64), (128, 128, 128), (192, 192, 192),
        (128, 0, 0), (0, 128, 0), (0, 0, 128), (128, 128, 0), (0, 128, 128),
    ]
    # unpack table for nearest evaluation (trilinear on the 17^3 grid)
    vals = struct.unpack('<%dH' % (NODES * 3), table)

    def lut(rgb):
        p = [min(max(c / 255.0 * (N - 1), 0.0), N - 1.0) for c in rgb]
        i = [min(int(x), N - 2) for x in p]
        f = [p[k] - i[k] for k in range(3)]
        out = [0, 0, 0]
        for ch in range(3):
            acc = 0.0
            for db in (0, 1):
                for dg in (0, 1):
                    for dr in (0, 1):
                        w = ((db and f[2] or (1 - f[2])) * (dg and f[1] or (1 - f[1]))) * \
                            (dr and f[0] or (1 - f[0]))
                        idx = ((min(i[2] + db, N - 1) * N + min(i[1] + dg, N - 1)) * N + min(i[0] + dr, N - 1)) * 3
                        acc += w * vals[idx + ch]
            out[ch] = acc / 65535.0 * 255.0
        return out

    raw = bytearray()
    for y in range(THUMB_H):
        raw.append(0)  # filter: none
        for x in range(THUMB_W):
            rgb = lut((x * 255 // (THUMB_W - 1), y * 255 // (THUMB_H - 1), 128))
            idx = min(range(len(palette)),
                      key=lambda k: sum((rgb[c] - palette[k][c]) ** 2 for c in range(3)))
            raw.append(idx)
    ihdr = struct.pack('>IIBBBBB', THUMB_W, THUMB_H, 8, 3, 0, 0, 0)
    plte = b''.join(bytes(c) for c in palette)
    return (b'\x89PNG\r\n\x1a\n' + _png_chunk(b'IHDR', ihdr)
            + _png_chunk(b'PLTE', plte) + _png_chunk(b'IDAT', zlib.compress(bytes(raw), 9))
            + _png_chunk(b'IEND', b''))


def make_wl3(cube_path, zh_name: str, en_name: str) -> bytes:
    table = cube_to_table(cube_path)
    return pack_wl3l(table)


def make_wl3_named(cube_path, zh_name: str, en_name: str) -> bytes:
    core = make_wl3(cube_path, zh_name, en_name)
    table = core[22:]
    return core + _name_block(zh_name, en_name) + b'Z5TH' + struct.pack('<I', 0) + _thumbnail_png(table)


def make_thumb(cube_path) -> bytes:
    return _thumbnail_png(cube_to_table(cube_path))
