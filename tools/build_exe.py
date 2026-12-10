# -*- coding: utf-8 -*-
"""Build a standalone Windows exe with PyInstaller.

    py -3.12 -m pip install pyinstaller
    py -3.12 tools\\build_exe.py
"""
import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main():
    parser = argparse.ArgumentParser(description='Build NextZ5-Toolkit.exe')
    parser.add_argument('--console', action='store_true', help='keep a console window (for debugging)')
    parser.add_argument('--keep-build', action='store_true', help='keep the build work directory')
    args = parser.parse_args()

    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        raise SystemExit('PyInstaller is not installed. Run: py -3.12 -m pip install pyinstaller')

    dist = ROOT / 'dist'
    work = ROOT / 'build'
    if dist.exists():
        shutil.rmtree(dist)
    if work.exists() and not args.keep_build:
        shutil.rmtree(work)
    (work / 'spec').mkdir(parents=True, exist_ok=True)

    sep = os.pathsep
    command = [
        sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean', '--onefile',
        '--name', 'NextZ5-Toolkit',
        '--distpath', str(dist), '--workpath', str(work / 'work'), '--specpath', str(work / 'spec'),
        '--add-data', str(ROOT / 'data') + sep + 'data',
        '--add-data', str(ROOT / 'docs') + sep + 'docs',
        '--add-data', str(ROOT / 'firmware-manifest.json') + sep + '.',
        '--add-data', str(ROOT / 'README.md') + sep + '.',
        '--add-data', str(ROOT / 'LICENSE') + sep + '.',
        '--add-data', str(ROOT / 'NOTICE.md') + sep + '.',
        '--add-data', str(ROOT / 'SYNC_STATUS.md') + sep + '.',
        '--hidden-import', 'z5toolkit.gui',
        '--collect-submodules', 'z5toolkit',
    ]
    if not args.console:
        command.append('--windowed')
    try:
        import tkinterdnd2  # noqa: F401
        command.extend(['--collect-all', 'tkinterdnd2'])
    except ImportError:
        print('tkinterdnd2 not installed: drag-and-drop will fall back to the file picker')
    try:
        import customtkinter  # noqa: F401
        command.extend(['--collect-all', 'customtkinter', '--collect-all', 'darkdetect'])
    except ImportError:
        raise SystemExit('customtkinter is required for the GUI: pip install -r requirements.txt')
    command.append(str(ROOT / 'nextz5-toolkit.py'))
    print(' '.join(command))
    subprocess.run(command, check=True, cwd=str(ROOT))

    exe = dist / 'NextZ5-Toolkit.exe'
    if not exe.exists():
        raise SystemExit('build finished but %s is missing' % exe)
    print('built', exe, exe.stat().st_size, 'bytes')
    selftest_tmp = work / 'selftest-tmp'
    selftest_tmp.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env['TEMP'] = env['TMP'] = str(selftest_tmp)
    check = subprocess.run([str(exe), '--selftest'], cwd=str(ROOT), env=env, timeout=180)
    if check.returncode != 0:
        raise SystemExit('frozen self-test failed with exit code %d' % check.returncode)
    print('frozen self-test: ok')
    return 0


if __name__ == '__main__':
    sys.exit(main())
