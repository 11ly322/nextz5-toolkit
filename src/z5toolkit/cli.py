# -*- coding: utf-8 -*-
"""Command line interface for NextZ5 Toolkit."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import core, loadout as loadout_mod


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


def _add_profile(p):
    p.add_argument('--profile', default=None,
                   help='固件配置 id（默认 mainline-b113；用 profiles 查看）')


def cmd_profiles(args):
    manifest = core.load_firmware_manifest()
    _print('协议 %s v%d · %s' % (manifest['protocol']['name'], manifest['protocol']['version'],
                                 manifest['protocol']['transport']))
    _print('默认配置：%s' % manifest['default_profile'])
    for profile in manifest['profiles']:
        _print('\n[%s] %s' % (profile['id'], profile['label']))
        _print('  固件 %s  %s  %d B  %s' % (
            profile['firmware']['filename'], profile['firmware'].get('version') or '',
            profile['firmware']['size'], profile['firmware']['sha256']))
        _print('  模块 %d B  %s' % (profile['card']['size'], profile['card']['sha256']))
        _print('  能力 ' + ', '.join(k for k, v in profile['capabilities'].items() if v))
        _print('  功能 ' + ' / '.join(profile['features'][:6]))
    return 0


def cmd_verify(args):
    _print('配置：%s' % core.get_profile(args.profile)['label'])
    info = core.verify_source(args.source, args.profile)
    _print('  原厂包  %d B  %s' % (info['package_size'], info['package_sha256']))
    _print('  MAIN    %d B  %s' % (info['main_size'], info['main_sha256']))
    _print('  目标    %s  %d B  %s' % (info['target_filename'], info['target_size'], info['target_sha256']))
    for warning in info['warnings']:
        _print('  ! ' + warning)
    manifest = core.load_manifest(args.profile)
    appends = core.load_appends(manifest, args.profile)
    patched = core.apply_patches(core.extract_stock_main(Path(args.source).read_bytes(), manifest)[0],
                                 manifest, appends, core.profile_data_dir(args.profile))
    _print('  重建    %s  %s' % (core.sha256(patched),
                                 '通过' if core.sha256(patched) == info['target_sha256'] else '失败'))
    stock = core.extract_stock_main(Path(args.source).read_bytes(), manifest)[0]
    restore = core.build_restore(stock, manifest, appends)
    _print('  回原厂  %s  %s' % (core.sha256(restore), '通过' if (
        not manifest['restore'].get('sha256') or core.sha256(restore) == manifest['restore']['sha256']) else '失败'))
    return 0


def cmd_selftest(args):
    problems = []
    try:
        manifest = core.load_firmware_manifest()
    except Exception as e:  # noqa: BLE001
        return _fail(e)
    _print('工具 %s %s' % (core.APP_NAME, core.VERSION))
    for profile in manifest['profiles']:
        pid = profile['id']
        try:
            pack = core.load_manifest(pid)
            appends = core.load_appends(pack, pid)
            _print('[%s] appends %d B %s' % (pid, len(appends), core.sha256(appends)[:16]))
            data_dir = core.profile_data_dir(pid)
            for rel, info in pack['card']['files'].items():
                path = data_dir / 'card' / rel
                if not path.exists():
                    problems.append('%s 缺少卡文件 %s' % (pid, rel))
                elif path.stat().st_size != info['size'] or core.sha256(path.read_bytes()) != info['sha256']:
                    problems.append('%s 卡文件校验失败 %s' % (pid, rel))
            _print('[%s] 卡文件 %d 个' % (pid, len(pack['card']['files'])))
        except core.ToolkitError as e:
            problems.append('%s: %s' % (pid, e))
    if problems:
        for item in problems:
            _print('  - ' + item)
        return 1
    _print('selftest ok')
    return 0


def _log(text):
    _print(text)


def _get_loadout():
    try:
        return loadout_mod.Loadout()
    except loadout_mod.LoadoutError as e:
        _print('! 自定义配装未加载：%s（本次按内置资源生成）' % e)
        return None


def cmd_build(args):
    try:
        out = core.build_all(args.source, args.out, not args.no_lut, not args.no_np3,
                             not args.no_sounds, _log, args.profile, loadout=_get_loadout())
    except core.ToolkitError as e:
        return _fail(e)
    _print('输出：%s' % out)
    return 0


def cmd_card(args):
    try:
        out = core.build_card_only(args.out, not args.no_lut, not args.no_np3,
                                   not args.no_sounds, _log, args.profile, loadout=_get_loadout())
    except core.ToolkitError as e:
        return _fail(e)
    _print('输出：%s' % out)
    return 0


def cmd_restore(args):
    try:
        out = core.build_restore_only(args.source, args.out, _log, args.profile)
    except core.ToolkitError as e:
        return _fail(e)
    _print('输出：%s' % out)
    return 0


def build_parser():
    parser = argparse.ArgumentParser(
        prog='nextz5-toolkit',
        description='NextZ5 Toolkit：本地重建 Z 5 固件、生成卡上模块、生成回原厂模块。',
    )
    parser.add_argument('--version', action='version', version='%(prog)s ' + core.VERSION)
    parser.add_argument('--selftest', action='store_true', help='只检查内置数据（不需要固件）')
    sub = parser.add_subparsers(dest='command')

    p = sub.add_parser('profiles', help='列出固件配置与能力')
    p.set_defaults(func=cmd_profiles)

    p = sub.add_parser('build', help='生成固件、回原厂模块和卡上文件')
    p.add_argument('--source', required=True, help='尼康官方 Z_5_0150.bin')
    p.add_argument('--out', required=True, help='输出位置（自动新建子文件夹）')
    _add_profile(p)
    p.add_argument('--no-lut', action='store_true')
    p.add_argument('--no-np3', action='store_true')
    p.add_argument('--no-sounds', action='store_true')
    p.set_defaults(func=cmd_build)

    p = sub.add_parser('card', help='只生成卡上模块和卡文件')
    p.add_argument('--out', required=True)
    _add_profile(p)
    p.add_argument('--no-lut', action='store_true')
    p.add_argument('--no-np3', action='store_true')
    p.add_argument('--no-sounds', action='store_true')
    p.set_defaults(func=cmd_card)

    p = sub.add_parser('restore', help='只生成刷回原厂模块')
    p.add_argument('--source', required=True)
    p.add_argument('--out', required=True)
    _add_profile(p)
    p.set_defaults(func=cmd_restore)

    p = sub.add_parser('verify', help='校验原厂文件并试建固件（不写文件）')
    p.add_argument('--source', required=True)
    _add_profile(p)
    p.set_defaults(func=cmd_verify)

    p = sub.add_parser('selftest', help='检查全部内置数据（不需要固件）')
    p.set_defaults(func=cmd_selftest)

    p = sub.add_parser('gui', help='打开图形界面（默认）')
    p.set_defaults(func=None)
    return parser


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if stream is not None and hasattr(stream, 'reconfigure'):
            try:
                stream.reconfigure(encoding='utf-8', errors='replace')
            except Exception:  # noqa: BLE001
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
