# -*- coding: utf-8 -*-
"""Palette, fonts and DPI setup for the CustomTkinter UI.

Only this module contains colour literals.  GUI code uses role names.
"""
from __future__ import annotations

import ctypes
import os
import tkinter as tk
import tkinter.font as tkfont

import customtkinter as ctk

# (light, dark) tuples; CustomTkinter switches them with the appearance mode.
PALETTE = {
    'bg': ('#F7F8FA', '#1B1E22'),
    'panel': ('#FFFFFF', '#23272C'),
    'surface': ('#FFFFFF', '#23272C'),
    'surface_alt': ('#F0F2F5', '#2B3037'),
    'text': ('#1F2328', '#E6E8EB'),
    'muted': ('#5B6570', '#9AA3AD'),
    'line': ('#E3E6EA', '#343A40'),
    'accent': ('#2F6FED', '#2F6FED'),
    'accent_hover': ('#255CC7', '#4B84F2'),
    'accent_text': ('#FFFFFF', '#FFFFFF'),
    'success': ('#2E7D5B', '#4CAF86'),
    'warn': ('#B7791F', '#D9A441'),
    'error': ('#C0392B', '#E06B5E'),
    'chip': ('#EEF2F8', '#2B3138'),
    'chip_hover': ('#E3E9F3', '#343B45'),
    'log': ('#FBFCFE', '#15191E'),
}

SPACE_4, SPACE_8, SPACE_12, SPACE_16, SPACE_24 = 4, 8, 12, 16, 24
TOP_H, LOG_H = 82, 150
BTN_H, INPUT_H, RADIUS = 40, 36, 8
CARD_PAD = 24

FONTS = {}


def enable_dpi_awareness():
    """Call before creating the Tk/CTk root."""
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
    """Configure appearance, Tk scaling and named fonts after root creation."""
    global FONTS
    try:
        ctk.set_appearance_mode('System')
    except Exception:
        ctk.set_appearance_mode('Light')
    ctk.set_default_color_theme('blue')
    ctk.set_widget_scaling(1.0)
    ctk.set_window_scaling(1.0)
    try:
        root.tk.call('tk', 'scaling', max(1.0, dpi / 72.0))
    except tk.TclError:
        pass
    # Tk cannot do per-glyph fallback; use YaHei for CJK body, Segoe for numbers.
    for name, family, size in (
            ('TkDefaultFont', 'Microsoft YaHei UI', 10),
            ('TkTextFont', 'Microsoft YaHei UI', 10),
            ('TkMenuFont', 'Microsoft YaHei UI', 10),
            ('TkHeadingFont', 'Microsoft YaHei UI', 12),
            ('TkFixedFont', 'Consolas', 9)):
        try:
            tkfont.nametofont(name).configure(family=family, size=size)
        except tk.TclError:
            pass
    FONTS = {
        'body': ctk.CTkFont(family='Microsoft YaHei UI', size=10),
        'body_bold': ctk.CTkFont(family='Microsoft YaHei UI', size=10, weight='bold'),
        'title': ctk.CTkFont(family='Microsoft YaHei UI', size=12, weight='bold'),
        'heading': ctk.CTkFont(family='Microsoft YaHei UI', size=12, weight='bold'),
        'small': ctk.CTkFont(family='Microsoft YaHei UI', size=9),
        'mono': ctk.CTkFont(family='Consolas', size=9),
        'number': ctk.CTkFont(family='Segoe UI', size=10),
        'number_bold': ctk.CTkFont(family='Segoe UI', size=11, weight='bold'),
    }
    return FONTS


def font(role='body'):
    return FONTS.get(role, FONTS.get('body'))


def color(role):
    """Return the current light/dark value of a palette role as a string."""
    light, dark = PALETTE[role]
    return dark if ctk.get_appearance_mode().lower() == 'dark' else light


def is_dark():
    return ctk.get_appearance_mode().lower() == 'dark'


def set_mode(mode):
    """mode: 'light' / 'dark' / 'system'."""
    ctk.set_appearance_mode(mode)


def refresh_widgets(widget):
    """Translate palette strings already applied to CTk widgets on mode switch."""
    pairs = {}
    for light, dark in PALETTE.values():
        if light.lower() != dark.lower():
            pairs[light.lower()] = dark
            pairs[dark.lower()] = light
    options = ('fg_color', 'text_color', 'border_color', 'hover_color',
               'selected_color', 'selected_hover_color', 'unselected_color',
               'unselected_hover_color', 'progress_color', 'button_color',
               'button_hover_color', 'scrollbar_button_color',
               'scrollbar_button_hover_color', 'placeholder_text_color')
    def walk(node):
        for opt in options:
            try:
                value = node.cget(opt)
            except Exception:
                continue
            if isinstance(value, str):
                new = pairs.get(value.lower())
                if new:
                    try:
                        node.configure(**{opt: new})
                    except Exception:
                        pass
        for child in node.winfo_children():
            walk(child)
    walk(widget)
