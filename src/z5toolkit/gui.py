# -*- coding: utf-8 -*-
"""Compatibility entry point. The UI implementation lives in z5toolkit.ui."""


def run_gui():
    from .ui.app import run_gui as _run

    return _run()
