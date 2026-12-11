# -*- coding: utf-8 -*-
"""Theme tokens for the CustomTkinter interface."""
from __future__ import annotations

import tkinter.font as tkfont

PALETTES = {
    'light': {
        'bg': '#F8F9FA',
        'card': '#FFFFFF',
        'card_alt': '#F1F3F5',
        'sidebar': '#F1F3F5',
        'text': '#111827',
        'muted': '#6B7280',
        'border': '#E5E7EB',
        'accent': '#2563EB',
        'accent_hover': '#1D4ED8',
        'accent_text': '#FFFFFF',
        'accent_soft': '#DBEAFE',
        'success': '#15803D',
        'warn': '#B45309',
        'danger': '#B91C1C',
        'danger_bg': '#FEF2F2',
        'danger_text': '#991B1B',
        'on_danger': '#FFFFFF',
        'log': '#FBFCFE',
        'select': '#E8F0FE',
    },
    'dark': {
        'bg': '#1E1E1E',
        'card': '#252526',
        'card_alt': '#2D2D30',
        'sidebar': '#181818',
        'text': '#F3F4F6',
        'muted': '#9CA3AF',
        'border': '#3F3F46',
        'accent': '#3B82F6',
        'accent_hover': '#60A5FA',
        'accent_text': '#FFFFFF',
        'accent_soft': '#1E3A5F',
        'success': '#4ADE80',
        'warn': '#FBBF24',
        'danger': '#F87171',
        'danger_bg': '#3B1212',
        'danger_text': '#FCA5A5',
        'on_danger': '#FFFFFF',
        'log': '#1B1B1C',
        'select': '#1E3A5F',
    },
}

FONT_CANDIDATES = (
    'Microsoft YaHei UI',
    'Segoe UI Variable',
    'Segoe UI',
    'Inter',
    'HarmonyOS Sans SC',
    'Microsoft YaHei UI',
)


def palette(mode: str) -> dict:
    return PALETTES['dark' if mode == 'dark' else 'light']


def font_family(root) -> str:
    try:
        available = set(tkfont.families(root))
    except Exception:
        available = set()
    for name in FONT_CANDIDATES:
        if name in available:
            return name
    return 'Microsoft YaHei UI'


def font(root, role: str = 'body') -> tuple:
    family = font_family(root)
    sizes = {
        'body': (10, 'normal'),
        'body_bold': (10, 'bold'),
        'small': (9, 'normal'),
        'heading': (12, 'bold'),
        'title': (22, 'bold'),
        'mono': (9, 'normal'),
    }
    size, weight = sizes.get(role, sizes['body'])
    if role == 'mono':
        return ('Consolas', size, weight)
    return (family, size, weight)
