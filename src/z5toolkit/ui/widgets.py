# -*- coding: utf-8 -*-
"""Reusable CustomTkinter widgets for the NextZ5 interface."""
from __future__ import annotations

import tkinter as tk

import customtkinter as ctk

from . import theme


def _rgb(value: str):
    value = value.lstrip('#')
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


def _hex(rgb) -> str:
    return '#%02X%02X%02X' % tuple(max(0, min(255, int(v))) for v in rgb)


def blend(a: str, b: str, t: float) -> str:
    ar, br = _rgb(a), _rgb(b)
    return _hex(tuple(ar[i] + (br[i] - ar[i]) * t for i in range(3)))


class AnimatedButton(ctk.CTkButton):
    def __init__(self, master, base: str, hover: str, **kwargs):
        kwargs.setdefault('hover', False)
        kwargs.setdefault('corner_radius', 10)
        kwargs.setdefault('height', 40)
        super().__init__(master, fg_color=base, **kwargs)
        self._base = base
        self._hover = hover
        self._timer = None
        self.bind('<Enter>', self._enter, add='+')
        self.bind('<Leave>', self._leave, add='+')

    def _enter(self, _event=None):
        if str(self.cget('state')) == 'disabled':
            return
        self._animate(self._hover)

    def _leave(self, _event=None):
        self._animate(self._base)

    def _animate(self, target: str):
        if self._timer:
            try:
                self.after_cancel(self._timer)
            except Exception:
                pass
        try:
            start = self.cget('fg_color')
            if isinstance(start, (tuple, list)):
                start = start[0]
        except Exception:
            start = self._base
        steps = 6

        def tick(i):
            t = i / steps
            self.configure(fg_color=blend(start, target, t))
            if i < steps:
                self._timer = self.after(18, lambda: tick(i + 1))
            else:
                self._timer = None

        tick(1)


class Card(ctk.CTkFrame):
    def __init__(self, master, p, **kwargs):
        kwargs.setdefault('corner_radius', 16)
        kwargs.setdefault('border_width', 1)
        kwargs.setdefault('border_color', p['border'])
        kwargs.setdefault('fg_color', p['card'])
        super().__init__(master, **kwargs)


class Divider(ctk.CTkFrame):
    def __init__(self, master, p):
        super().__init__(master, height=1, corner_radius=0, fg_color=p['border'])


class Badge(ctk.CTkFrame):
    def __init__(self, master, p, text: str, tone: str = 'accent'):
        color = p.get(tone, p['accent'])
        bg = p['accent_soft'] if tone == 'accent' else p['card_alt']
        super().__init__(master, corner_radius=8, fg_color=bg, border_width=0)
        self.label = ctk.CTkLabel(self, text=text, text_color=color,
                                  font=theme.font(master.winfo_toplevel(), 'small'))
        self.label.pack(padx=10, pady=3)

    def set_text(self, text: str):
        self.label.configure(text=text)


class StatusDot(tk.Canvas):
    def __init__(self, master, p, size: int = 10):
        super().__init__(master, width=size, height=size, highlightthickness=0,
                         bg=p['card'])
        self._p = p
        self._size = size
        self._phase = 0
        self._on = False
        self._id = self.create_oval(1, 1, size - 1, size - 1,
                                    fill=p['muted'], outline='')
        self._tick()

    def set_connected(self, on: bool):
        self._on = on
        self._phase = 0
        self._draw()

    def _tick(self):
        self._phase = (self._phase + 1) % 40
        self._draw()
        self.after(70, self._tick)

    def _draw(self):
        if not self._on:
            self.itemconfigure(self._id, fill=self._p['muted'])
            return
        pulse = 0.45 + 0.55 * (abs(20 - self._phase) / 20.0)
        color = blend(self._p['accent'], self._p['accent_soft'], 1.0 - pulse)
        self.itemconfigure(self._id, fill=color)


class SidebarButton(ctk.CTkButton):
    def __init__(self, master, p, text: str, command, selected: bool = False):
        super().__init__(
            master, text=text, command=command, anchor='w', height=42,
            corner_radius=9, border_width=0,
            fg_color=p['accent_soft'] if selected else 'transparent',
            hover_color=p['card_alt'],
            text_color=p['accent'] if selected else p['muted'],
            font=theme.font(master.winfo_toplevel(), 'body_bold' if selected else 'body'),
        )


class RiskBanner(ctk.CTkFrame):
    def __init__(self, master, p):
        super().__init__(master, corner_radius=12, fg_color=p['danger_bg'], border_width=0)
        self._p = p
        icon = ctk.CTkLabel(self, text='!', width=28, height=28, corner_radius=14,
                            fg_color=p['danger'], text_color=p['on_danger'],
                            font=theme.font(master.winfo_toplevel(), 'heading'))
        icon.pack(side='left', padx=(14, 10), pady=12, anchor='n')
        body = ctk.CTkFrame(self, fg_color='transparent')
        body.pack(side='left', fill='x', expand=True, padx=(0, 14), pady=10)
        text = ('本软件按“原样”（AS IS）提供，不提供任何担保。\n'
                '固件操作存在导致设备损坏、数据丢失及保修失效的固有风险，'
                '使用者需自行承担全部后果。')
        ctk.CTkLabel(body, text=text, text_color=p['danger_text'],
                     font=theme.font(master.winfo_toplevel(), 'body_bold'),
                     justify='left', anchor='w', wraplength=440).pack(fill='x')
        notice = ('版权声明：本项目代码以 MIT 许可协议发布。默认 LUT 来自 nextz5-fw（MIT）。'
                  '默认快门音效由上游维护者提供，声明为无版权限制。'
                  'CustomTkinter 为 CC0，darkdetect 为 BSD-3-Clause。'
                  '尼康固件与商标归尼康所有。')
        ctk.CTkLabel(body, text=notice, text_color=p['danger_text'],
                     font=theme.font(master.winfo_toplevel(), 'small'),
                     justify='left', anchor='w', wraplength=440).pack(fill='x', pady=(5, 0))


class ResourceRow(ctk.CTkFrame):
    def __init__(self, master, p, title: str, subtitle: str, command):
        super().__init__(master, corner_radius=8, fg_color='transparent',
                         border_width=1, border_color=p['border'])
        self._p = p
        self._command = command
        self._selected = False
        self.title = ctk.CTkLabel(self, text=title, anchor='w',
                                  font=theme.font(master.winfo_toplevel(), 'body_bold'),
                                  text_color=p['text'])
        self.title.pack(fill='x', padx=10, pady=(7, 0))
        self.subtitle = ctk.CTkLabel(self, text=subtitle, anchor='w',
                                     font=theme.font(master.winfo_toplevel(), 'small'),
                                     text_color=p['muted'])
        self.subtitle.pack(fill='x', padx=10, pady=(0, 7))
        for widget in (self, self.title, self.subtitle):
            widget.bind('<Button-1>', self._click)

    def _click(self, _event=None):
        self._command(self)

    def set_selected(self, value: bool):
        self._selected = value
        self.configure(fg_color=self._p['select'] if value else 'transparent',
                       border_color=self._p['accent'] if value else self._p['border'])


class LogView(ctk.CTkTextbox):
    def __init__(self, master, p):
        super().__init__(master, corner_radius=10, border_width=1,
                         border_color=p['border'], fg_color=p['log'],
                         text_color=p['text'], font=theme.font(master, 'mono'),
                         wrap='none')
        self._p = p
        self._smooth_job = None
        try:
            self._textbox.tag_configure('time', foreground=p['muted'])
            self._textbox.tag_configure('INFO', foreground=p['muted'])
            self._textbox.tag_configure('OK', foreground=p['success'])
            self._textbox.tag_configure('WARN', foreground=p['warn'])
            self._textbox.tag_configure('ERR', foreground=p['danger'])
        except Exception:
            pass
        self.configure(state='disabled')

    def append(self, line: str, level: str = 'INFO'):
        try:
            self.configure(state='normal')
            self.insert('end', line + '\n')
            self.configure(state='disabled')
            self.see('end')
        except Exception:
            pass
