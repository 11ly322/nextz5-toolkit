# -*- coding: utf-8 -*-
"""Repack the stock Z 5 C 1.50 hif font region with open-source Noto Sans SC glyphs.

Ported from WonderLantern/wonder-lantern-z5 patch.py (MIT).  The input is the
34,603,576-byte MAIN payload without its trailing CRC; offsets are relative to
the firmware image base 0x10020000.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import struct

FONT_BASE = 0x10020000
FONT_TABLE_LIT, FONT_SIZES_LIT = 0x10445DB4, 0x10445DB8
FONT_TABLE, FONT_SIZES, FONT_COUNT = 0x10A0643C, 0x10A0649C, 24
FONT_REGION_START = 0x1076D2E9
FONT_REGION_END = FONT_TABLE
FONT_TABLES_END = FONT_SIZES + 4 * FONT_COUNT
HIF_HEADER = 0x40


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def _font_runs(mapping):
    entries = []
    for cp in sorted(mapping):
        if entries and entries[-1][0] + entries[-1][2] == cp and entries[-1][1] + entries[-1][2] == mapping[cp]:
            first, glyph, run = entries[-1]
            entries[-1] = (first, glyph, run + 1)
        else:
            entries.append((cp, mapping[cp], 1))
    return entries


def _extend_hif_ranges(blob, glyphs):
    """Add encoded glyph records to a mapped hif font, splitting index ranges at 64 KiB."""
    blob = bytes(blob)
    if blob[:4] != b'hif\x01' or blob[6] != 6:
        raise ValueError('Font 2 is not a mapped hif font.')
    index, data = struct.unpack_from('<II', blob, 0x2C)
    features, = struct.unpack_from('<I', blob, 0x3C)
    sections, _length = struct.unpack_from('<HI', blob, HIF_HEADER)
    descriptors = [(blob[HIF_HEADER + 6 + 5 * i], struct.unpack_from('<I', blob, HIF_HEADER + 7 + 5 * i)[0])
                   for i in range(sections - 1)]
    primary = HIF_HEADER + 6 + 5 * (sections - 1)
    count, = struct.unpack_from('<H', blob, primary)
    primary_end = primary + 2 + 6 * count
    if not (primary_end <= HIF_HEADER + min(o for _t, o in descriptors) and index < features < data):
        raise ValueError('Unexpected hif font section order.')
    stock = list(struct.iter_unpack('<3H', blob[primary + 2:primary_end]))
    mapping = {cp: glyph + cp - first for first, glyph, run in stock for cp in range(first, first + run)}
    ranges, = struct.unpack_from('<H', blob, index)
    cursor, last = index + 2, 0
    for _ in range(ranges):
        first, _base, span = struct.unpack_from('<HIH', blob, cursor)
        cursor += 8 + 2 * span
        last = max(last, first + span)
    if cursor != features:
        raise ValueError('Unexpected hif glyph index layout.')
    records, new_ranges, glyph_id = bytearray(), [], last
    for cp in sorted(glyphs):
        rec = glyphs[cp]
        if (not new_ranges or len(records) + len(rec) - new_ranges[-1][1] + (len(blob) - data) > 0xFFFF
                or len(new_ranges[-1][2]) >= 0xFFFF):
            new_ranges.append([glyph_id, len(blob) - data + len(records), []])
        new_ranges[-1][2].append(len(blob) - data + len(records) - new_ranges[-1][1])
        records += rec
        mapping[cp] = glyph_id
        glyph_id += 1
    entries = [(0, 0, 0)] * (stock[0] == (0, 0, 0)) + _font_runs({cp: g for cp, g in mapping.items() if cp})
    cmap = struct.pack('<H', len(entries)) + b''.join(struct.pack('<3H', *e) for e in entries)
    grow_map = len(cmap) - (primary_end - primary)
    index_add = b''.join(struct.pack('<HIH', first, base, len(offs)) + struct.pack(f'<{len(offs)}H', *offs)
                         for first, base, offs in new_ranges)
    header = bytearray(blob[:primary])
    struct.pack_into('<II', header, 0x2C, index + grow_map, data + grow_map + len(index_add))
    struct.pack_into('<I', header, 0x3C, features + grow_map + len(index_add))
    for i, (_tag, offset) in enumerate(descriptors):
        struct.pack_into('<I', header, HIF_HEADER + 7 + 5 * i, offset + grow_map)
    index_body = bytearray(blob[index:features])
    if new_ranges:
        struct.pack_into('<H', index_body, 0, ranges + len(new_ranges))
        index_body += index_add
    return bytes(header) + cmap + blob[primary_end:index] + bytes(index_body) + blob[features:] + bytes(records)


def repack_fonts_in_place(body, cfg, glyphs_path):
    """Repack the stock hif font region locally from the user's MAIN and Noto glyphs."""
    def word(addr):
        return struct.unpack_from('<I', body, addr - FONT_BASE)[0]

    if word(FONT_TABLE_LIT) != FONT_TABLE or word(FONT_SIZES_LIT) != FONT_SIZES:
        raise ValueError('Stock font table literals differ.')
    region = bytes(body[FONT_REGION_START - FONT_BASE:FONT_TABLES_END - FONT_BASE])
    if sha256(region) != cfg['stock_region_sha256']:
        raise ValueError('Stock font region differs from Z 5 C 1.50.')
    raw_gz = glyphs_path.read_bytes()
    if sha256(raw_gz) != cfg['glyphs_sha256']:
        raise ValueError('Glyph data hash differs from manifest.')
    glyph_doc = json.loads(gzip.decompress(raw_gz).decode('utf-8'))
    glyphs = {ord(c): bytes.fromhex(h) for c, h in glyph_doc['glyphs'].items()}
    ptr = [word(FONT_TABLE + 4 * i) for i in range(FONT_COUNT)]
    size = [word(FONT_SIZES + 4 * i) for i in range(FONT_COUNT)]
    blobs = {i: bytes(body[ptr[i] - FONT_BASE:ptr[i] - FONT_BASE + size[i]]) for i in range(FONT_COUNT)}
    target = {i: i for i in range(FONT_COUNT)}
    for item in filter(None, cfg.get('alias', '').split(',')):
        a, b = map(int, item.split('='))
        if blobs[a] != blobs[b]:
            raise ValueError('Font alias mismatch.')
        target[a] = b
    drop_to = cfg.get('drop_to', 16)
    for d in cfg.get('drop', []):
        target[d] = drop_to
    for i in range(FONT_COUNT):
        while target[target[i]] != target[i]:
            target[i] = target[target[i]]
    blobs[2] = _extend_hif_ranges(blobs[2], glyphs)
    kept = sorted(set(target.values()))
    address, new_ptr = FONT_REGION_START, {}
    for i in kept:
        new_ptr[i] = address
        address += len(blobs[i])
    if address > FONT_REGION_END:
        raise ValueError('Repacked fonts overflow stock region.')
    out_region = bytearray(FONT_REGION_END - FONT_REGION_START)
    for i in kept:
        o = new_ptr[i] - FONT_REGION_START
        out_region[o:o + len(blobs[i])] = blobs[i]
    body[FONT_REGION_START - FONT_BASE:FONT_REGION_END - FONT_BASE] = out_region
    for i in range(FONT_COUNT):
        struct.pack_into('<I', body, FONT_TABLE + 4 * i - FONT_BASE, new_ptr[target[i]])
        struct.pack_into('<I', body, FONT_SIZES + 4 * i - FONT_BASE, len(blobs[target[i]]))
