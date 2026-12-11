# -*- coding: utf-8 -*-
"""Colour, font, DPI and ttk style definitions for the native Tkinter UI.

Only this module contains colour literals.  All widgets use named styles.
"""
from __future__ import annotations

import ctypes
import os
import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk

COLORS = {
    'bg': '#F3F4F6',
    'card': '#FFFFFF',
    'text': '#1F2328',
    'muted': '#5B6570',
    'line': '#E5E7EB',
    'accent': '#2563EB',
    'accent_hover': '#1D4ED8',
    'accent_text': '#FFFFFF',
    'success': '#2E7D5B',
    'warn': '#B7791F',
    'error': '#C0392B',
    'chip': '#EEF2F7',
    'chip_hover': '#E2E8F0',
    'log': '#FBFCFE',
    'notice_bg': '#FEF2F2',
    'risk': '#991B1B',
    'notice_text': '#7F1D1D',
}

BUTTON_H = 36
INPUT_H = 32
ROW_H = 28
RADIUS = 0
CARD_PAD = 16
TOP_H = 76
LOG_H = 150

FAMILY = 'Microsoft YaHei UI'
MONO = 'Consolas'
FONTS = {
    'body': (FAMILY, 10),
    'body_bold': (FAMILY, 10, 'bold'),
    'title': (FAMILY, 12, 'bold'),
    'heading': (FAMILY, 12, 'bold'),
    'small': (FAMILY, 9),
    'mono': (MONO, 9),
}


def enable_dpi_awareness():
    if os.name != 'nt':
        return 96
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass
    dc = ctypes.windll.user32.GetDC(0)
    try:
        dpi = ctypes.windll.gdi32.GetDeviceCaps(dc, 88) or 96
    finally:
        ctypes.windll.user32.ReleaseDC(0, dc)
    return dpi


def init(root, dpi=96):
    try:
        root.tk.call('tk', 'scaling', max(1.0, dpi / 72.0))
    except tk.TclError:
        pass
    for name, family, size in (
            ('TkDefaultFont', FAMILY, 10),
            ('TkTextFont', FAMILY, 10),
            ('TkMenuFont', FAMILY, 10),
            ('TkHeadingFont', FAMILY, 12),
            ('TkFixedFont', MONO, 9)):
        try:
            tkfont.nametofont(name).configure(family=family, size=size)
        except tk.TclError:
            pass
    style = ttk.Style(root)
    try:
        style.theme_use('clam')
    except tk.TclError:
        pass
    _configure(style)
    return style


def _configure(s):
    c = COLORS
    s.configure('.', font=FONTS['body'])
    s.configure('TFrame', background=c['bg'], borderwidth=0, relief='flat')
    s.configure('Page.TFrame', background=c['bg'], borderwidth=0)
    s.configure('Card.TFrame', background=c['card'], borderwidth=0, relief='flat')
    s.configure('CardInner.TFrame', background=c['card'], borderwidth=0)
    s.configure('Top.TFrame', background=c['card'], borderwidth=0)
    s.configure('Log.TFrame', background=c['card'], borderwidth=0)
    s.configure('Notice.TFrame', background=c['notice_bg'], borderwidth=0, relief='flat')
    s.configure('Risk.TLabel', background=c['notice_bg'], foreground=c['risk'],
                font=FONTS['body_bold'], borderwidth=0)
    s.configure('Notice.TLabel', background=c['notice_bg'], foreground=c['notice_text'],
                font=FONTS['small'], borderwidth=0)
    s.configure('Divider.TFrame', background=c['line'], borderwidth=0, height=1)

    s.configure('TLabel', background=c['bg'], foreground=c['text'],
                font=FONTS['body'], borderwidth=0, padding=0)
    s.configure('Card.TLabel', background=c['card'], foreground=c['text'], font=FONTS['body'])
    s.configure('CardMuted.TLabel', background=c['card'], foreground=c['muted'], font=FONTS['small'])
    s.configure('Muted.TLabel', background=c['bg'], foreground=c['muted'], font=FONTS['small'])
    s.configure('Title.TLabel', background=c['card'], foreground=c['text'], font=FONTS['title'])
    s.configure('Heading.TLabel', background=c['card'], foreground=c['text'], font=FONTS['heading'])
    s.configure('TopTitle.TLabel', background=c['card'], foreground=c['text'], font=FONTS['body_bold'])
    s.configure('Step.TLabel', background=c['card'], foreground=c['muted'], font=FONTS['small'])
    s.configure('StepActive.TLabel', background=c['card'], foreground=c['accent'], font=FONTS['small'])
    s.configure('StepDone.TLabel', background=c['card'], foreground=c['success'], font=FONTS['small'])

    s.configure('TButton', borderwidth=0, relief='flat', padding=(12, 7),
                font=FONTS['body'], background=c['chip'], foreground=c['text'])
    s.map('TButton', background=[('active', c['chip_hover'])])
    s.configure('Primary.TButton', background=c['accent'], foreground=c['accent_text'],
                borderwidth=0, relief='flat', padding=(16, 9), font=FONTS['body_bold'])
    s.map('Primary.TButton', background=[('active', c['accent_hover']),
                                         ('disabled', c['chip'])],
          foreground=[('disabled', c['muted'])])
    s.configure('Secondary.TButton', background=c['chip'], foreground=c['text'],
                borderwidth=0, relief='flat', padding=(12, 7), font=FONTS['body'])
    s.map('Secondary.TButton', background=[('active', c['chip_hover'])])
    s.configure('Ghost.TButton', background=c['card'], foreground=c['muted'],
                borderwidth=0, relief='flat', padding=(6, 4), font=FONTS['small'])
    s.map('Ghost.TButton', background=[('active', c['chip'])])
    s.configure('Danger.TButton', background=c['card'], foreground=c['error'],
                borderwidth=0, relief='flat', padding=(6, 4), font=FONTS['small'])
    s.map('Danger.TButton', background=[('active', c['chip'])])

    s.configure('TEntry', fieldbackground=c['card'], foreground=c['text'],
                borderwidth=0, relief='flat', padding=(8, 6),
                insertcolor=c['text'], selectbackground=c['accent'],
                selectforeground=c['accent_text'])
    s.configure('TCombobox', fieldbackground=c['card'], background=c['card'],
                foreground=c['text'], borderwidth=0, relief='flat', padding=(8, 5),
                arrowcolor=c['muted'])
    s.map('TCombobox', fieldbackground=[('readonly', c['card'])],
          selectbackground=[('readonly', c['card'])],
          selectforeground=[('readonly', c['text'])])

    s.configure('TNotebook', background=c['bg'], borderwidth=0, tabmargins=(0, 0, 0, 0))
    s.configure('TNotebook.Tab', background=c['bg'], foreground=c['muted'],
                borderwidth=0, padding=(16, 8), font=FONTS['body'])
    s.map('TNotebook.Tab', background=[('selected', c['card'])],
          foreground=[('selected', c['text'])], expand=[('selected', (0, 0, 0, 0))])

    s.configure('Treeview', background=c['card'], fieldbackground=c['card'],
                foreground=c['text'], borderwidth=0, relief='flat',
                rowheight=ROW_H, font=FONTS['body'])
    s.configure('Treeview.Heading', background=c['chip'], foreground=c['muted'],
                borderwidth=0, relief='flat', font=FONTS['body_bold'], padding=(8, 6))
    s.map('Treeview', background=[('selected', c['accent'])],
          foreground=[('selected', c['accent_text'])])
    s.map('Treeview.Heading', background=[('active', c['chip_hover'])])
    s.configure('TCheckbutton', background=c['card'], foreground=c['text'],
                borderwidth=0, font=FONTS['small'], padding=(4, 2))
    s.map('TCheckbutton', background=[('active', c['card'])])
    s.configure('Horizontal.TProgressbar', background=c['accent'],
                troughcolor=c['chip'], borderwidth=0, thickness=4)


def color(role):
    return COLORS[role]


def font(role='body'):
    return FONTS.get(role, FONTS['body'])
