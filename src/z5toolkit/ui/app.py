# -*- coding: utf-8 -*-
"""CustomTkinter application shell for NextZ5 Toolkit."""
from __future__ import annotations

import ctypes
import os
import queue
import threading
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox

import customtkinter as ctk

from .. import core, loadout as loadout_mod
from . import theme
from .widgets import (
    AnimatedButton, Badge, Card, Divider, LogView, ResourceRow, RiskBanner,
    SidebarButton, StatusDot,
)

try:
    import winsound
except ImportError:
    winsound = None


def _dpi_awareness():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        pass


class MainWindow:
    def __init__(self, root: ctk.CTk, mode: str = 'light'):
        self.root = root
        self.mode = mode
        self.p = theme.palette(self.mode)
        self.profiles = core.list_profiles()
        self.profile_id = core.default_profile_id()
        self.profile_labels = [p['label'] for p in self.profiles]
        self.profile_var = tk.StringVar(master=root, value=core.get_profile(self.profile_id)['label'])
        self.source_var = tk.StringVar(master=root, value='')
        self.out_var = tk.StringVar(master=root, value=str(Path.cwd() / 'out'))
        self.opt_lut = tk.BooleanVar(master=root, value=True)
        self.opt_np3 = tk.BooleanVar(master=root, value=True)
        self.opt_sound = tk.BooleanVar(master=root, value=True)
        self.source_info = None
        self.busy = False
        self.checking = False
        self.completed = False
        self.last_output = None
        self.page = 'overview'
        self.events = queue.Queue()
        self.logs: list[tuple[str, str, str]] = []
        self.logview = None
        self.loadout = None
        self.loadout_error = None
        try:
            self.loadout = loadout_mod.Loadout()
        except loadout_mod.LoadoutError as e:
            self.loadout_error = str(e)

        self.root.title('NextZ5 Toolkit %s' % core.VERSION)
        try:
            dpi = float(self.root.tk.call('tk', 'scaling')) * 72.0
        except Exception:
            dpi = 96.0
        scale = max(1.0, dpi / 96.0)
        physical_w = self.root.winfo_screenwidth()
        physical_h = self.root.winfo_screenheight()
        if dpi >= 144:
            physical_w //= 2
            physical_h //= 2
        width = int(physical_w * 0.90 / scale)
        height = int(physical_h * 0.94 / scale)
        self.root.geometry('%dx%d' % (max(620, width), max(400, height)))
        self.root.minsize(580, 380)
        self._build()
        self._log('INFO', '自定义资源目录：%s' % (self.loadout.root if self.loadout else '不可用'))
        if self.loadout_error:
            self._log('ERR', '自定义资源未加载：%s' % self.loadout_error)
        self._poll_events()

    # ---------------- shell ----------------
    def _clear(self):
        try:
            self.root.focus_set()
            self.root.update_idletasks()
        except Exception:
            pass
        for child in self.root.winfo_children():
            child.destroy()
        self.logview = None

    def _build(self):
        self._clear()
        self.p = theme.palette(self.mode)
        self.root.configure(fg_color=self.p['bg'])
        self.root.grid_columnconfigure(0, weight=1)
        self.root.grid_rowconfigure(2, weight=1)
        self._build_header()
        self._build_banner()
        self._build_body()
        self._build_footer()

    def _build_header(self):
        p = self.p
        header = ctk.CTkFrame(self.root, fg_color=p['card'], corner_radius=0, height=64)
        header.grid(row=0, column=0, sticky='ew')
        header.grid_propagate(False)

        logo = ctk.CTkLabel(header, text='NZ', width=34, height=34, corner_radius=9,
                            fg_color=p['accent'], text_color=p['accent_text'],
                            font=theme.font(self.root, 'heading'))
        logo.pack(side='left', padx=(20, 10), pady=15)
        ctk.CTkLabel(header, text='NextZ5 Toolkit', text_color=p['text'],
                     font=theme.font(self.root, 'body_bold')).pack(side='left')
        ctk.CTkLabel(header, text='离线固件与卡模块工具', text_color=p['muted'],
                     font=theme.font(self.root, 'small')).pack(side='left', padx=(10, 0))

        right = ctk.CTkFrame(header, fg_color='transparent')
        right.pack(side='right', padx=20, pady=14)
        self.theme_btn = ctk.CTkButton(
            right, text='浅色模式' if self.mode == 'light' else '深色模式',
            width=96, height=32, corner_radius=8,
            fg_color=p['card_alt'], hover_color=p['select'],
            text_color=p['text'], font=theme.font(self.root, 'small'),
            command=self._toggle_theme)
        self.theme_btn.pack(side='right', padx=(10, 0))
        self.fw_badge = Badge(right, p, '固件：未检测', 'accent')
        self.fw_badge.pack(side='right', padx=(10, 0))

        status = ctk.CTkFrame(right, fg_color='transparent')
        status.pack(side='right', padx=(0, 6))
        self.dot = StatusDot(status, p, 9)
        self.dot.pack(side='left', padx=(0, 6))
        ctk.CTkLabel(status, text='设备未连接', text_color=p['muted'],
                     font=theme.font(self.root, 'small')).pack(side='left')

    def _build_banner(self):
        banner = RiskBanner(self.root, self.p)
        banner.grid(row=1, column=0, sticky='ew', padx=20, pady=(12, 0))

    def _build_body(self):
        p = self.p
        body = ctk.CTkFrame(self.root, fg_color='transparent')
        body.grid(row=2, column=0, sticky='nsew', padx=20, pady=(12, 0))
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)

        side = ctk.CTkFrame(body, fg_color=p['sidebar'], corner_radius=12, width=210)
        side.grid(row=0, column=0, sticky='nsw', padx=(0, 14))
        side.grid_propagate(False)
        ctk.CTkLabel(side, text='工作区', text_color=p['muted'],
                     font=theme.font(self.root, 'small')).pack(anchor='w', padx=16, pady=(18, 8))
        self.nav_buttons = {}
        for key, label in (('overview', '设备概览'), ('resources', '资源管理'),
                           ('logs', '运行日志')):
            button = SidebarButton(side, p, label, lambda k=key: self._show_page(k),
                                   selected=self.page == key)
            button.pack(fill='x', padx=10, pady=2)
            self.nav_buttons[key] = button
        ctk.CTkLabel(side, text='v%s' % core.VERSION, text_color=p['muted'],
                     font=theme.font(self.root, 'small')).pack(side='bottom', pady=16)

        self.content = ctk.CTkFrame(body, fg_color='transparent')
        self.content.grid(row=0, column=1, sticky='nsew')
        self.content.grid_columnconfigure(0, weight=1)
        self.content.grid_rowconfigure(0, weight=1)
        if self.page == 'overview':
            self._build_overview()
        elif self.page == 'resources':
            self._build_resources()
        else:
            self._build_logs()

    def _build_footer(self):
        p = self.p
        footer = ctk.CTkFrame(self.root, fg_color='transparent')
        footer.grid(row=3, column=0, sticky='ew', padx=20, pady=(8, 12))
        Divider(footer, p).pack(fill='x', pady=(0, 6))
        self.status_label = ctk.CTkLabel(footer, text='就绪', text_color=p['muted'],
                                         font=theme.font(self.root, 'small'))
        self.status_label.pack(side='left')

    # ---------------- pages ----------------
    def _page_header(self, parent, title: str, subtitle: str):
        p = self.p
        head = ctk.CTkFrame(parent, fg_color='transparent')
        head.pack(fill='x', pady=(2, 12))
        ctk.CTkLabel(head, text=title, text_color=p['text'],
                     font=theme.font(self.root, 'title')).pack(anchor='w')
        ctk.CTkLabel(head, text=subtitle, text_color=p['muted'],
                     font=theme.font(self.root, 'body')).pack(anchor='w', pady=(4, 0))

    def _entry_row(self, parent, label, var, command, button='选择'):
        p = self.p
        row = ctk.CTkFrame(parent, fg_color='transparent')
        row.pack(fill='x', pady=4, padx=18)
        row.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(row, text=label, width=86, anchor='w', text_color=p['muted'],
                     font=theme.font(self.root, 'body')).grid(
            row=0, column=0, sticky='w')
        entry = ctk.CTkEntry(row, textvariable=var, height=36, corner_radius=8,
                             border_width=1, border_color=p['border'],
                             fg_color=p['card_alt'], text_color=p['text'],
                             font=theme.font(self.root, 'body'))
        entry.grid(row=0, column=1, sticky='ew', padx=(0, 8))
        ctk.CTkButton(row, text=button, width=64, height=36, corner_radius=8,
                      fg_color=p['card_alt'], hover_color=p['select'],
                      text_color=p['text'], font=theme.font(self.root, 'small'),
                      command=command).grid(row=0, column=2, sticky='e')
        return entry

    def _build_overview(self):
        p = self.p
        page = ctk.CTkScrollableFrame(self.content, fg_color='transparent', corner_radius=0)
        page.grid(row=0, column=0, sticky='nsew')
        self._page_header(page, '设备概览', '导入原厂固件，生成卡模块，检查输出。')

        grid = ctk.CTkFrame(page, fg_color='transparent')
        grid.pack(fill='both', expand=True)
        grid.grid_columnconfigure(0, weight=3)
        grid.grid_columnconfigure(1, weight=2)
        grid.grid_rowconfigure(0, weight=1)

        left = Card(grid, p)
        left.grid(row=0, column=0, sticky='nsew', padx=(0, 12))
        ctk.CTkLabel(left, text='生成配置', text_color=p['text'],
                     font=theme.font(self.root, 'heading')).pack(anchor='w', padx=18, pady=(12, 6))

        self._entry_row(left, '原厂固件', self.source_var, self._choose_source, '导入')
        row = ctk.CTkFrame(left, fg_color='transparent')
        row.pack(fill='x', pady=4, padx=18)
        ctk.CTkLabel(row, text='固件配置', width=86, anchor='w', text_color=p['muted'],
                     font=theme.font(self.root, 'body')).pack(side='left')
        self.profile_menu = ctk.CTkOptionMenu(
            row, values=self.profile_labels, variable=self.profile_var,
            command=self._profile_changed, height=36, corner_radius=8,
            fg_color=p['card_alt'], button_color=p['card_alt'],
            button_hover_color=p['select'], text_color=p['text'],
            dropdown_fg_color=p['card'], dropdown_hover_color=p['select'],
            dropdown_text_color=p['text'], font=theme.font(self.root, 'body'))
        self.profile_menu.pack(side='left', fill='x', expand=True)
        self._entry_row(left, '输出位置', self.out_var, self._choose_out, '选择')

        opts = ctk.CTkFrame(left, fg_color='transparent')
        opts.pack(fill='x', padx=18, pady=(12, 4))
        for var, label in ((self.opt_lut, 'LUT'), (self.opt_np3, 'NP3'), (self.opt_sound, '快门声音')):
            ctk.CTkCheckBox(opts, text=label, variable=var, width=100, height=24,
                            corner_radius=4, border_width=1, border_color=p['border'],
                            fg_color=p['accent'], hover_color=p['accent_hover'],
                            text_color=p['text'], font=theme.font(self.root, 'small')
                            ).pack(side='left', padx=(0, 12))

        self.check_label = ctk.CTkLabel(left, text='未检测原厂固件', anchor='w',
                                        text_color=p['muted'],
                                        font=theme.font(self.root, 'small'))
        self.check_label.pack(fill='x', padx=18, pady=(4, 0))
        self.progress = ctk.CTkProgressBar(left, height=4, corner_radius=2,
                                           fg_color=p['card_alt'], progress_color=p['accent'])
        self.progress.pack(fill='x', padx=18, pady=(8, 0))
        self.progress.pack_forget()

        actions = ctk.CTkFrame(left, fg_color='transparent')
        actions.pack(fill='x', padx=18, pady=(10, 12))
        self.primary_btn = AnimatedButton(
            actions, base=p['accent'], hover=p['accent_hover'],
            text='导入原厂固件', height=44, corner_radius=10,
            text_color=p['accent_text'], font=theme.font(self.root, 'body_bold'),
            command=self._primary_action)
        self.primary_btn.pack(side='left', fill='x', expand=True)
        self.secondary_btn = ctk.CTkButton(
            actions, text='检测固件', width=100, height=44, corner_radius=10,
            fg_color=p['card_alt'], hover_color=p['select'],
            text_color=p['text'], font=theme.font(self.root, 'body'),
            command=lambda: self._check_source(force=True))
        self.secondary_btn.pack(side='left', padx=(10, 0))

        right = Card(grid, p)
        right.grid(row=0, column=1, sticky='nsew')
        ctk.CTkLabel(right, text='当前配置', text_color=p['text'],
                     font=theme.font(self.root, 'heading')).pack(anchor='w', padx=18, pady=(16, 10))
        self.profile_info = ctk.CTkFrame(right, fg_color='transparent')
        self.profile_info.pack(fill='both', expand=True, padx=18, pady=(0, 16))
        self._refresh_profile_info()

    def _refresh_profile_info(self):
        p = self.p
        for child in self.profile_info.winfo_children():
            child.destroy()
        profile = core.get_profile(self.profile_id)
        rows = [
            ('固件', Path(profile['firmware']['filename']).stem),
            ('版本', profile['firmware'].get('version') or '未标注'),
            ('卡模块', profile['card']['module']),
            ('模块大小', '%.1f KB' % (profile['card']['size'] / 1024)),
            ('LUT 目标', '%d 个' % len(profile['card']['slots']['lut'])),
            ('声音目标', '%d 个' % len(profile['card']['slots']['sound'])),
        ]
        for key, value in rows:
            row = ctk.CTkFrame(self.profile_info, fg_color='transparent')
            row.pack(fill='x', pady=4)
            row.grid_columnconfigure(1, weight=1)
            ctk.CTkLabel(row, text=key, width=64, anchor='w', text_color=p['muted'],
                         font=theme.font(self.root, 'small')).grid(
                row=0, column=0, sticky='w')
            ctk.CTkLabel(row, text=value, anchor='w', justify='left', wraplength=150,
                         text_color=p['text'],
                         font=theme.font(self.root, 'small')).grid(
                row=0, column=1, sticky='w')
        Divider(self.profile_info, p).pack(fill='x', pady=(10, 10))
        ctk.CTkLabel(self.profile_info, text='SHA-256', text_color=p['muted'],
                     font=theme.font(self.root, 'small')).pack(anchor='w')
        ctk.CTkLabel(self.profile_info, text=profile['firmware']['sha256'][:32] + '…',
                     text_color=p['text'], font=theme.font(self.root, 'mono'),
                     wraplength=260, justify='left').pack(anchor='w', pady=(4, 0))

    def _build_resources(self):
        p = self.p
        page = ctk.CTkFrame(self.content, fg_color='transparent')
        page.grid(row=0, column=0, sticky='nsew')
        self._page_header(page, '资源管理', '系统内置资源与已导入文件。映射只影响生成输出。')

        columns = ctk.CTkFrame(page, fg_color='transparent')
        columns.pack(fill='both', expand=True)
        columns.grid_columnconfigure(0, weight=1)
        columns.grid_columnconfigure(1, weight=1)
        columns.grid_rowconfigure(0, weight=1)

        left_card = Card(columns, p)
        left_card.grid(row=0, column=0, sticky='nsew', padx=(0, 10))
        ctk.CTkLabel(left_card, text='系统内置资源文件', text_color=p['text'],
                     font=theme.font(self.root, 'heading')).pack(anchor='w', padx=14, pady=(14, 4))
        ctk.CTkLabel(left_card, text='选择目标文件', text_color=p['muted'],
                     font=theme.font(self.root, 'small')).pack(anchor='w', padx=14, pady=(0, 8))
        self.left_list = ctk.CTkScrollableFrame(left_card, fg_color='transparent',
                                                corner_radius=0, height=160)
        self.left_list.pack(fill='both', expand=True, padx=10, pady=(0, 10))

        right_card = Card(columns, p)
        right_card.grid(row=0, column=1, sticky='nsew', padx=(10, 0))
        ctk.CTkLabel(right_card, text='已导入的自定义文件', text_color=p['text'],
                     font=theme.font(self.root, 'heading')).pack(anchor='w', padx=14, pady=(14, 4))
        ctk.CTkLabel(right_card, text='选择本地文件', text_color=p['muted'],
                     font=theme.font(self.root, 'small')).pack(anchor='w', padx=14, pady=(0, 8))
        self.right_list = ctk.CTkScrollableFrame(right_card, fg_color='transparent',
                                                 corner_radius=0, height=160)
        self.right_list.pack(fill='both', expand=True, padx=10, pady=(0, 10))

        actions = ctk.CTkFrame(page, fg_color='transparent')
        actions.pack(side='bottom', fill='x', pady=(12, 0))
        ctk.CTkButton(actions, text='导入文件', height=40, corner_radius=10,
                      fg_color=p['card_alt'], hover_color=p['select'],
                      text_color=p['text'], font=theme.font(self.root, 'body'),
                      command=self._import_asset).pack(side='left')
        AnimatedButton(actions, base=p['accent'], hover=p['accent_hover'],
                       text='应用替换', height=40, corner_radius=10,
                       text_color=p['accent_text'], font=theme.font(self.root, 'body_bold'),
                       command=self._apply_asset).pack(side='left', padx=8)
        ctk.CTkButton(actions, text='恢复默认', height=40, corner_radius=10,
                      fg_color='transparent', hover_color=p['select'],
                      border_width=1, border_color=p['border'], text_color=p['text'],
                      font=theme.font(self.root, 'body'),
                      command=self._restore_asset).pack(side='left')
        ctk.CTkButton(actions, text='试听', height=40, corner_radius=10,
                      fg_color='transparent', hover_color=p['select'],
                      text_color=p['muted'], font=theme.font(self.root, 'body'),
                      command=self._preview_asset).pack(side='left', padx=(8, 0))
        self.res_status = ctk.CTkLabel(page, text='', text_color=p['muted'],
                                       font=theme.font(self.root, 'small'))
        self.res_status.pack(side='bottom', anchor='w', pady=(8, 0))
        self._selected_target = None
        self._selected_item = None
        self._refresh_resources()

    def _build_logs(self):
        p = self.p
        page = ctk.CTkFrame(self.content, fg_color='transparent')
        page.grid(row=0, column=0, sticky='nsew')
        self._page_header(page, '运行日志', '本次会话的事件记录。日志只保存在内存中。')
        card = Card(page, p)
        card.pack(fill='both', expand=True)
        self.logview = LogView(card, p)
        self.logview.pack(fill='both', expand=True, padx=14, pady=14)
        for when, level, message in self.logs:
            self.logview.append('[%s] %-4s %s' % (when, level, message), level)
        actions = ctk.CTkFrame(page, fg_color='transparent')
        actions.pack(fill='x', pady=(10, 0))
        ctk.CTkButton(actions, text='清空日志', height=36, corner_radius=8,
                      fg_color=p['card_alt'], hover_color=p['select'],
                      text_color=p['text'], font=theme.font(self.root, 'small'),
                      command=self._clear_logs).pack(side='left')
        ctk.CTkButton(actions, text='导出日志', height=36, corner_radius=8,
                      fg_color='transparent', border_width=1, border_color=p['border'],
                      hover_color=p['select'], text_color=p['text'],
                      font=theme.font(self.root, 'small'),
                      command=self._export_logs).pack(side='left', padx=8)

    # ---------------- navigation/theme ----------------
    def _show_page(self, page: str):
        self.page = page
        for key, button in getattr(self, 'nav_buttons', {}).items():
            selected = key == page
            button.configure(
                fg_color=self.p['accent_soft'] if selected else 'transparent',
                text_color=self.p['accent'] if selected else self.p['muted'],
                font=theme.font(self.root, 'body_bold' if selected else 'body'))
        try:
            self.root.focus_set()
            self.root.update_idletasks()
        except Exception:
            pass
        for child in self.content.winfo_children():
            child.destroy()
        if page == 'overview':
            self._build_overview()
        elif page == 'resources':
            self._build_resources()
        else:
            self._build_logs()

    def _toggle_theme(self):
        if self.busy or self.checking:
            return
        self.mode = 'dark' if self.mode == 'light' else 'light'
        ctk.set_appearance_mode(self.mode)
        self._build()
        self._log('INFO', '界面主题：%s' % ('深色' if self.mode == 'dark' else '浅色'))

    # ---------------- state/actions ----------------
    def _log(self, level: str, message: str):
        when = datetime.now().strftime('%H:%M:%S')
        self.logs.append((when, level, message))
        if self.logview is not None:
            self.logview.append('[%s] %-4s %s' % (when, level, message), level)
        if hasattr(self, 'status_label'):
            self.status_label.configure(text='[%s] %s' % (level, message))

    def _show_progress(self):
        self.progress.pack(fill='x', padx=18, pady=(8, 0))
        self.progress.start()

    def _hide_progress(self):
        self.progress.stop()
        self.progress.pack_forget()

    def _refresh_main(self):
        if not hasattr(self, 'primary_btn'):
            return
        if self.busy or self.checking:
            self.primary_btn.configure(state='disabled', text='处理中')
            self._show_progress()
            return
        if self.completed and self.last_output:
            self.primary_btn.configure(state='normal', text='打开输出文件夹')
        elif not self.source_var.get().strip():
            self.primary_btn.configure(state='normal', text='导入原厂固件')
        elif not self.source_info:
            self.primary_btn.configure(state='normal', text='检测固件')
        else:
            self.primary_btn.configure(state='normal', text='生成卡模块')
        self._hide_progress()

    def _primary_action(self):
        if self.busy or self.checking:
            return
        if self.completed and self.last_output:
            self._open_last()
        elif not self.source_var.get().strip():
            self._choose_source()
        elif not self.source_info:
            self._check_source(force=True)
        else:
            self._generate_card()

    def _choose_source(self):
        path = filedialog.askopenfilename(
            title='导入原厂固件',
            filetypes=[('尼康固件', '*.bin *.BIN'), ('所有文件', '*.*')])
        if path:
            self.source_var.set(path)
            self.completed = False
            self.source_info = None
            self._log('INFO', '已导入原厂固件：%s' % Path(path).name)
            self._check_source(force=True)

    def _choose_out(self):
        path = filedialog.askdirectory(title='选择输出位置')
        if path:
            self.out_var.set(path)

    def _profile_changed(self, _value=None):
        label = self.profile_var.get()
        for p in self.profiles:
            if p['label'] == label:
                self.profile_id = p['id']
                self.source_info = None
                self.completed = False
                self._refresh_profile_info()
                if self.page == 'resources':
                    self._refresh_resources()
                self._log('INFO', '切换配置：%s' % label)
                if self.source_var.get().strip():
                    self._check_source(force=True)
                return

    def _check_source(self, force=False):
        source = self.source_var.get().strip()
        if not source:
            return
        if not Path(source).is_file():
            self.source_info = None
            self._log('ERR', '固件不存在。请重新选择原厂固件文件。')
            self._refresh_main()
            return
        self.checking = True
        self.source_info = None
        self._log('INFO', '检测原厂固件：%s' % Path(source).name)
        self._refresh_main()
        profile_id = self.profile_id

        def work():
            try:
                self.events.put(('check', core.check_compatibility(source, profile_id)))
            except Exception as e:
                self.events.put(('error', '检测失败：%s' % e))

        threading.Thread(target=work, daemon=True).start()

    def _poll_events(self):
        try:
            while True:
                kind, payload = self.events.get_nowait()
                if kind == 'check':
                    self._check_done(payload)
                elif kind == 'done':
                    self._done(payload)
                elif kind == 'log':
                    self._log('INFO', payload)
                elif kind == 'error':
                    self._failed(payload)
        except queue.Empty:
            pass
        self.root.after(80, self._poll_events)

    def _check_done(self, result):
        self.checking = False
        if result.get('status') == 'ok':
            self.source_info = result['info']
            self.fw_badge.set_text('固件：%s' % self.source_info['target_version'])
            self.check_label.configure(text='已通过校验：%s' % self.source_info['profile_label'],
                                       text_color=self.p['success'])
            self._log('OK', '检测通过：%s' % self.source_info['target_version'])
            for warning in self.source_info.get('warnings', []):
                self._log('WARN', warning)
        else:
            self.source_info = None
            self.check_label.configure(text='校验失败，查看日志', text_color=self.p['danger'])
            self._log('ERR', result.get('message', '原厂固件校验失败'))
        self._refresh_main()

    def _generate_card(self):
        if not self.source_info:
            return
        out = self.out_var.get().strip()
        if not out:
            self._log('ERR', '未选择输出位置。')
            return
        profile_id = self.profile_id
        include_lut = bool(self.opt_lut.get())
        include_np3 = bool(self.opt_np3.get())
        include_sound = bool(self.opt_sound.get())
        self.busy = True
        self.completed = False
        self._log('INFO', '开始生成卡模块')
        self._refresh_main()

        def work():
            try:
                result = core.build_card_only(
                    Path(out), include_lut=include_lut, include_np3=include_np3,
                    include_sounds=include_sound,
                    log=lambda text: self.events.put(('log', text)),
                    profile_id=profile_id)
                self.events.put(('done', str(result)))
            except Exception as e:
                self.events.put(('error', str(e)))

        threading.Thread(target=work, daemon=True).start()

    def _done(self, output):
        self.busy = False
        self.completed = True
        self.last_output = output
        self._log('OK', '生成完成：%s' % output)
        self._refresh_main()

    def _failed(self, message):
        self.busy = False
        self.checking = False
        self._log('ERR', message)
        self._refresh_main()
        messagebox.showerror('操作未完成', message, parent=self.root)

    def _open_last(self):
        if self.last_output and Path(self.last_output).is_dir():
            os.startfile(self.last_output)

    # ---------------- resources ----------------
    def _refresh_resources(self):
        if not hasattr(self, 'left_list'):
            return
        p = self.p
        for child in self.left_list.winfo_children():
            child.destroy()
        for child in self.right_list.winfo_children():
            child.destroy()
        self._selected_target = None
        self._selected_item = None
        if not self.loadout:
            self.res_status.configure(text='配置不可用：%s' % (self.loadout_error or '未知错误'))
            return
        for kind, key, target in loadout_mod.Loadout.slot_targets(self.profile_id):
            item = self.loadout.equipped(kind, key, self.profile_id)
            label = ('LUT ' if kind == 'lut' else '声音 ') + key
            row = ResourceRow(self.left_list, p, label, target,
                              lambda r, t=target, k=kind, s=key: self._select_target(r, t, k, s))
            row.pack(fill='x', padx=2, pady=4)
            if item:
                row.subtitle.configure(text='%s  ->  %s' % (target, item.name))
        for item in self.loadout.inventory:
            row = ResourceRow(self.right_list, p, item.name, item.file,
                              lambda r, i=item: self._select_item(r, i))
            row.pack(fill='x', padx=2, pady=4)
        self.res_status.configure(text=self.loadout.summary(self.profile_id).get('text', ''))

    def _select_target(self, row, target, kind, slot):
        for child in self.left_list.winfo_children():
            if isinstance(child, ResourceRow):
                child.set_selected(False)
        row.set_selected(True)
        self._selected_target = (kind, slot, target)

    def _select_item(self, row, item):
        for child in self.right_list.winfo_children():
            if isinstance(child, ResourceRow):
                child.set_selected(False)
        row.set_selected(True)
        self._selected_item = item

    def _import_asset(self):
        if not self.loadout:
            return
        path = filedialog.askopenfilename(
            title='导入自定义资源',
            filetypes=[('LUT 或声音', '*.WL3 *.WL3L *.L84 *.cube *.WAV'),
                       ('所有文件', '*.*')])
        if not path:
            return
        try:
            self.loadout.import_asset(Path(path))
        except (loadout_mod.LoadoutError, OSError) as e:
            messagebox.showerror('导入未完成', str(e), parent=self.root)
            return
        self._log('OK', '已导入文件：%s' % Path(path).name)
        self._refresh_resources()

    def _apply_asset(self):
        if not self._selected_target:
            messagebox.showinfo('应用替换', '未选择目标文件。请先在左侧选择目标文件。', parent=self.root)
            return
        if not self._selected_item:
            messagebox.showinfo('应用替换', '未选择自定义文件。请先在右侧选择文件。', parent=self.root)
            return
        kind, slot, _target = self._selected_target
        try:
            self.loadout.equip(kind, slot, self._selected_item.id, self.profile_id)
        except loadout_mod.LoadoutError as e:
            messagebox.showerror('替换未完成', str(e), parent=self.root)
            return
        self._log('OK', '已应用替换：%s' % self._selected_item.name)
        self._refresh_resources()

    def _restore_asset(self):
        if not self._selected_target:
            messagebox.showinfo('恢复默认', '未选择目标文件。请先在左侧选择目标文件。', parent=self.root)
            return
        kind, slot, target = self._selected_target
        try:
            self.loadout.unequip(kind, slot, self.profile_id)
        except loadout_mod.LoadoutError as e:
            messagebox.showerror('恢复未完成', str(e), parent=self.root)
            return
        self._log('INFO', '已恢复默认：%s' % target)
        self._refresh_resources()

    def _preview_asset(self):
        if not self._selected_item:
            messagebox.showinfo('试听', '未选择声音文件。', parent=self.root)
            return
        if self._selected_item.kind != 'sound':
            messagebox.showinfo('试听', '所选文件不是声音文件。请选择 WAV 文件。', parent=self.root)
            return
        if winsound is None:
            messagebox.showerror('试听未完成', '当前系统不支持 winsound。', parent=self.root)
            return
        try:
            winsound.PlaySound(str(self.loadout.preview_path(self._selected_item.id)),
                               winsound.SND_FILENAME)
        except OSError as e:
            messagebox.showerror('试听未完成', '无法播放文件：%s' % e, parent=self.root)

    # ---------------- logs ----------------
    def _clear_logs(self):
        self.logs.clear()
        if self.logview:
            self.logview.configure(state='normal')
            self.logview.delete('1.0', 'end')
            self.logview.configure(state='disabled')

    def _export_logs(self):
        path = filedialog.asksaveasfilename(
            title='导出日志', defaultextension='.log',
            filetypes=[('日志文件', '*.log'), ('文本文件', '*.txt')])
        if not path:
            return
        try:
            Path(path).write_text('\n'.join(
                '[%s] %-4s %s' % row for row in self.logs), encoding='utf-8')
            self._log('OK', '日志已导出')
        except OSError as e:
            messagebox.showerror('导出未完成', '无法写入文件：%s' % e, parent=self.root)


def run_gui(mode: str = 'light'):
    _dpi_awareness()
    ctk.set_appearance_mode(mode)
    ctk.set_widget_scaling(1.0)
    ctk.set_window_scaling(1.0)
    root = ctk.CTk()
    MainWindow(root, mode)
    root.mainloop()
    return 0
