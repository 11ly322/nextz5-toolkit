# -*- coding: utf-8 -*-
import sys

try:
    from .cli import main
except ImportError:  # PyInstaller executes this file as a script
    from z5toolkit.cli import main

if __name__ == '__main__':
    sys.exit(main())
