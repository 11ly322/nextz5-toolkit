# -*- coding: utf-8 -*-
"""Command line interface for NextZ5 Toolkit."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import core


def _print(text=''):
    if sys.stdout is None:
        return
    try:
        print(text)
    except UnicodeEncodeError:
        print(text.encode('utf-8', 'replace').decode('utf-8', 'replace'))


def _fail(message):
    _print('错误：' + str(message))
    return 1


def cmd_verify(args):
    _print('检查原厂固件：%s' % args.source)
    info = core.verify_source(args.source)
    _print('  文件大小  %d' % info['package_size'])
    _print('  SHA-256   %s' % info['package_sha256'])
    _print('  MAIN      %d 字节  %s' % (info['main_size'], info['main_sha256']))
    manifest = core.load_manifest()
    appends = core.load_appends(manifest)
    _print('重建 1.99 固件……')
    patched = core.apply_patches(core.extract_stock_main(Path(args.source).read_bytes(), manifest)[0], manifest, appends)
    _print('  固件 SHA-256  %s  %s' % (core.sha256(patched), '通过' if core.sha256(patched) == info['expected_target'] else '失败'))
    _print('生成回原厂模块……')
    stock = core.extract_stock_main(Path(args.source).read_bytes(), manifest)[0]
    restore = core.build_restore(stock, manifest, appends)
    _print('  回原厂 SHA-256  %s  %s' % (core.sha256(restore), '通过' if core.sha256(restore) == manifest['restore']['sha256'] else '失败'))
    _print('校验通过。可以生成刷机文件。')
    return 0


def cmd_selftest(args):
    """Validate embedded data without needing the official firmware."""
    problems = []
    try:
        manifest = core.load_manifest()
    except Exception as e:  # noqa: BLE001
        return _fail(e)
    try:
        appends = core.load_appends(manifest)
        _print('appends  %d 字节  %s' % (len(appends), core.sha256(appends)))
    except Exception as e:  # noqa: BLE001
        problems.append(str(e))
    files = manifest.get('card', {}).get('files', {})
    missing = 0
    for rel, info in files.items():
        path = core.DATA_DIR / 'card' / rel
        if not path.exists():
            problems.append('缺少卡文件 ' + rel)
            missing += 1
            continue
        data = path.read_bytes()
        if len(data) != info['size'] or core.sha256(data) != info['sha256']:
            problems.append('卡文件校验失败 ' + rel)
    _print('卡文件  %d 个，缺失/损坏 %d 个' % (len(files), missing))
    if problems:
        for item in problems:
            _print('  - ' + item)
        return 1
    _print('selftest ok')
    return 0


def _log(text):
    _print(text)


def cmd_build(args):
    try:
        out = core.build_all(args.source, args.out, not args.no_lut, not args.no_np3, not args.no_sounds, _log)
    except core.ToolkitError as e:
        return _fail(e)
    _print('输出：%s' % out)
    return 0


def cmd_card(args):
    try:
        out = core.build_card_only(args.out, not args.no_lut, not args.no_np3, not args.no_sounds, _log)
    except core.ToolkitError as e:
        return _fail(e)
    _print('输出：%s' % out)
    return 0


def cmd_restore(args):
    try:
        out = core.build_restore_only(args.source, args.out, _log)
    except core.ToolkitError as e:
        return _fail(e)
    _print('输出：%s' % out)
    return 0


def build_parser():
    parser = argparse.ArgumentParser(
        prog='nextz5-toolkit',
        description='NextZ5 Toolkit：本地破解 Z 5 C 1.50 固件、生成卡上模块、生成刷回原厂模块。',
    )
    parser.add_argument('--version', action='version', version='%(prog)s ' + core.VERSION)
    parser.add_argument('--selftest', action='store_true', help='只检查程序内置数据（不需要固件）')
    sub = parser.add_subparsers(dest='command')

    p = sub.add_parser('build', help='生成 1.99 固件、回原厂模块和卡上文件')
    p.add_argument('--source', required=True, help='尼康官方 Z_5_0150.bin')
    p.add_argument('--out', required=True, help='输出位置（会自动新建子文件夹）')
    p.add_argument('--no-lut', action='store_true', help='不复制 9 个 LUT 预设')
    p.add_argument('--no-np3', action='store_true', help='不复制 4 个 FILM NP3 预设')
    p.add_argument('--no-sounds', action='store_true', help='不复制默认快门音效')
    p.set_defaults(func=cmd_build)

    p = sub.add_parser('card', help='只生成卡上模块和卡文件')
    p.add_argument('--out', required=True, help='输出位置（会自动新建子文件夹）')
    p.add_argument('--no-lut', action='store_true')
    p.add_argument('--no-np3', action='store_true')
    p.add_argument('--no-sounds', action='store_true')
    p.set_defaults(func=cmd_card)

    p = sub.add_parser('restore', help='只生成刷回原厂模块（只含原厂 MAIN）')
    p.add_argument('--source', required=True, help='尼康官方 Z_5_0150.bin')
    p.add_argument('--out', required=True, help='输出位置（会自动新建子文件夹）')
    p.set_defaults(func=cmd_restore)

    p = sub.add_parser('verify', help='校验原厂文件并试建固件（不写文件）')
    p.add_argument('--source', required=True, help='尼康官方 Z_5_0150.bin')
    p.set_defaults(func=cmd_verify)

    p = sub.add_parser('selftest', help='只检查程序内置数据（不需要固件）')
    p.set_defaults(func=cmd_selftest)

    p = sub.add_parser('gui', help='打开图形界面（默认）')
    p.set_defaults(func=None)
    return parser


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if stream is not None and hasattr(stream, 'reconfigure'):
            try:
                stream.reconfigure(encoding='utf-8', errors='replace')
            except Exception:  # noqa: BLE001 - older/odd consoles keep their encoding
                pass
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv:
        argv = ['gui']
    parser = build_parser()
    args = parser.parse_args(argv)
    if getattr(args, 'selftest', False):
        return cmd_selftest(args)
    if args.command == 'gui' or args.func is None:
        from .gui import run_gui
        return run_gui()
    return args.func(args)


if __name__ == '__main__':
    sys.exit(main())
