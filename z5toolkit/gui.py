# -*- coding: utf-8 -*-
"""Native CustomTkinter UI for NextZ5 Toolkit.

Three zones: status band, one context-sensitive main card, fixed event log.
No web server, no browser, no HTML.  Business logic stays in core.py/loadout.py.
"""
from __future__ import annotations

import os
import queue
import shutil
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog

import customtkinter as ctk

from . import core, loadout as loadout_mod, theme

try:
    import winsound
except ImportError:
    winsound = None

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
    _DND = True
except Exception:  # noqa: BLE001
    DND_FILES = None
    TkinterDnD = None
    _DND = False

APP_TITLE = 'NextZ5 Toolkit'
RISK_LINE = '写入固件有风险。只在自备 Z 5 上操作，并先阅读风险说明。'


class EventLog(ctk.CTkFrame):
    def __init__(self, parent):
        super().__init__(parent, fg_color='transparent', corner_radius=0)
        self.text = tk.Text(self, height=7, wrap='word', relief='flat', borderwidth=0,
                            highlightthickness=0, font=('Consolas', 9), padx=10, pady=6)
        self.scroll = ctk.CTkScrollbar(self, command=self.text.yview)
        self.text.configure(yscrollcommand=self.scroll.set)
        self.text.pack(side='left', fill='both', expand=True)
        self.scroll.pack(side='right', fill='y')
        self._tags()
        self.text.configure(state='disabled')

    def _tags(self):
        bg = theme.color('log')
        fg = theme.color('text')
        self.text.configure(bg=bg, fg=fg, insertbackground=fg)
        self.text.tag_configure('time', foreground=theme.color('muted'))
        self.text.tag_configure('INFO', foreground=theme.color('muted'))
        self.text.tag_configure('OK', foreground=theme.color('success'))
        self.text.tag_configure('WARN', foreground=theme.color('warn'))
        self.text.tag_configure('ERR', foreground=theme.color('error'))

    def add(self, level, message):
        from datetime import datetime
        level = level if level in ('INFO', 'OK', 'WARN', 'ERR') else 'INFO'
        self.text.configure(state='normal')
        self.text.insert('end', '[%s] ' % datetime.now().strftime('%H:%M:%S'), 'time')
        self.text.insert('end', '%-4s ' % level, level)
        self.text.insert('end', str(message) + '\n')
        self.text.see('end')
        self.text.configure(state='disabled')

    def refresh_theme(self):
        self._tags()


class RowList(ctk.CTkFrame):
    """Scrollable, single-selection list built from flat CTkButtons."""

    def __init__(self, parent, height=250):
        super().__init__(parent, fg_color='transparent')
        self.scroll = ctk.CTkScrollableFrame(self, height=height, fg_color=theme.color('surface_alt'),
                                             corner_radius=6)
        self.scroll.pack(fill='both', expand=True)
        self.rows = []
        self._items = []
        self.selected = None
        self.on_select = None
        self.on_activate = None

    def set_items(self, items, formatter, on_select, on_activate=None):
        for child in self.scroll.winfo_children():
            child.destroy()
        self.rows = []
        self._items = list(items)
        self.selected = None
        self.on_select = on_select
        self.on_activate = on_activate
        for index, item in enumerate(self._items):
            row = ctk.CTkButton(
                self.scroll, text=formatter(item), anchor='w', height=28,
                corner_radius=4, fg_color='transparent', hover_color=theme.color('chip_hover'),
                text_color=theme.color('text'), font=theme.font('body'))
            row.pack(fill='x', padx=4, pady=1)
            row.configure(command=lambda i=index: self._select(i))
            if on_activate:
                row.bind('<Double-Button-1>', lambda _e, i=index: self._activate(i))
            self.rows.append(row)

    def _select(self, index):
        self.selected = index
        for i, row in enumerate(self.rows):
            row.configure(fg_color=theme.color('chip') if i == index else 'transparent',
                          text_color=theme.color('accent') if i == index else theme.color('text'))
        if self.on_select:
            self.on_select(index)

    def _activate(self, index):
        self._select(index)
        if self.on_activate:
            self.on_activate(index)

    def selected_item(self):
        return self._items[self.selected] if self.selected is not None else None

    def refresh_theme(self):
        for i, row in enumerate(self.rows):
            row.configure(text_color=theme.color('accent') if i == self.selected else theme.color('text'),
                          hover_color=theme.color('chip_hover'),
                          fg_color=theme.color('chip') if i == self.selected else 'transparent')


class LoadoutPanel(ctk.CTkFrame):
    def __init__(self, parent, app):
        super().__init__(parent, fg_color='transparent', corner_radius=0)
        self.app = app
        self.loadout = app.loadout
        self.profile_id = app.profile_id
        self.slots = []
        self.columnconfigure(0, weight=1)
        self.columnconfigure(1, weight=1)
        ctk.CTkLabel(self, text='不选则使用内置资源，选了则替换对应槽位。',
                     text_color=theme.color('muted'), font=theme.font('small'),
                     anchor='w').grid(row=0, column=0, sticky='w')
        ctk.CTkLabel(self, text='声音槽位 1..5 对应相机“快门声音”类型 1..5。',
                     text_color=theme.color('muted'), font=theme.font('small'),
                     anchor='w').grid(row=1, column=0, sticky='w', pady=(0, 8))
        self.summary = ctk.CTkLabel(self, text='', text_color=theme.color('muted'),
                                    font=theme.font('small'), anchor='e')
        self.summary.grid(row=0, column=1, rowspan=2, sticky='e', pady=(0, 8))

        left = ctk.CTkFrame(self, fg_color='transparent')
        right = ctk.CTkFrame(self, fg_color='transparent')
        left.grid(row=2, column=0, sticky='nsew', padx=(0, 10))
        right.grid(row=2, column=1, sticky='nsew')
        ctk.CTkLabel(left, text='槽位', font=theme.font('body_bold'),
                     text_color=theme.color('text'), anchor='w').pack(fill='x')
        ctk.CTkLabel(right, text='背包', font=theme.font('body_bold'),
                     text_color=theme.color('text'), anchor='w').pack(fill='x')
        self.slot_list = RowList(left, height=240)
        self.slot_list.pack(fill='both', expand=True, pady=(4, 6))
        self.inv_list = RowList(right, height=240)
        self.inv_list.pack(fill='both', expand=True, pady=(4, 6))
        self.inv_list.on_activate = lambda _i: self._equip()

        slot_btns = ctk.CTkFrame(left, fg_color='transparent')
        slot_btns.pack(fill='x')
        self._secondary(slot_btns, '卸下装备', self._unequip).pack(side='left')
        self._ghost(slot_btns, '恢复默认配装', self._reset).pack(side='right')
        inv_btns = ctk.CTkFrame(right, fg_color='transparent')
        inv_btns.pack(fill='x')
        self._ghost(inv_btns, '导入 LUT', self._import_lut).pack(side='left')
        self._ghost(inv_btns, '导入声音', self._import_sound).pack(side='left', padx=4)
        self._secondary(inv_btns, '装备到槽位', self._equip).pack(side='left', padx=4)
        self._ghost(inv_btns, '试听声音', self._preview).pack(side='left')
        self.refresh()

    def _secondary(self, parent, text, command):
        return ctk.CTkButton(parent, text=text, height=28, corner_radius=6,
                             fg_color='transparent', border_width=1,
                             border_color=theme.color('line'), text_color=theme.color('text'),
                             hover_color=theme.color('chip_hover'), font=theme.font('small'),
                             command=command)

    def _ghost(self, parent, text, command):
        return ctk.CTkButton(parent, text=text, height=28, corner_radius=6,
                             fg_color='transparent', text_color=theme.color('muted'),
                             hover_color=theme.color('chip_hover'), font=theme.font('small'),
                             command=command)

    def refresh(self):
        self._refresh_slots()
        self._refresh_inventory()
        self.summary.configure(text=self.loadout.summary(self.profile_id)['text'])

    def _refresh_slots(self):
        self.slots = []
        for key in loadout_mod.Loadout.lut_slot_keys(self.profile_id):
            self.slots.append(('lut', key))
        for key in loadout_mod.Loadout.sound_slot_keys(self.profile_id):
            self.slots.append(('sound', key))
        texts = []
        for kind, key in self.slots:
            item = self.loadout.equipped(kind, key)
            texts.append('%s %s  ·  %s' % ('LUT' if kind == 'lut' else '声音', key,
                                            item.name if item else '默认'))
        self.slot_list.set_items(self.slots, lambda s: texts[self.slots.index(s)],
                                 on_select=lambda _i: None)

    def _refresh_inventory(self):
        self.inv_list.set_items(
            self.loadout.inventory,
            lambda item: ('LUT' if item.kind == 'lut' else '声音') + ' | ' + item.name,
            on_select=lambda _i: None,
            on_activate=lambda _i: self._equip())

    def _selected_slot(self):
        item = self.slot_list.selected_item()
        if not item:
            messagebox.showinfo('自定义装备', '先在左侧选择一个槽位。', parent=self)
        return item

    def _selected_item(self):
        item = self.inv_list.selected_item()
        if not item:
            messagebox.showinfo('自定义装备', '先在右侧选择一个背包项。', parent=self)
        return item

    def _import(self, kind):
        if kind == 'lut':
            path = filedialog.askopenfilename(
                title='导入 LUT',
                filetypes=[('LUT', '*.WL3 *.WL3L *.cube'), ('所有文件', '*.*')])
        else:
            path = filedialog.askopenfilename(title='导入声音',
                                              filetypes=[('WAV', '*.WAV'), ('所有文件', '*.*')])
        if not path:
            return
        name = simpledialog.askstring('命名', '背包里显示的名称：',
                                      initialvalue=Path(path).stem, parent=self)
        if name is None:
            return
        try:
            item = self.loadout.import_asset(path, kind=kind, name=name)
        except (loadout_mod.LoadoutError, OSError) as e:
            messagebox.showerror('导入未完成', '%s\n请检查文件格式后重试。' % e, parent=self)
            self.app.log('ERR', '导入未完成：%s' % e)
            return
        self.refresh()
        self.app.log('OK', '已导入 %s：%s' % ('LUT' if kind == 'lut' else '声音', item.name))

    def _import_lut(self):
        self._import('lut')

    def _import_sound(self):
        self._import('sound')

    def _equip(self):
        slot = self._selected_slot()
        item = self._selected_item()
        if not slot or not item:
            return
        kind, key = slot
        if item.kind != kind:
            messagebox.showerror('装备未完成', '背包项类型和槽位不匹配。请选择同类型槽位。',
                                 parent=self)
            return
        try:
            self.loadout.equip(kind, key, item.id, self.profile_id)
        except loadout_mod.LoadoutError as e:
            messagebox.showerror('装备未完成', '%s\n请检查配置或文件格式。' % e, parent=self)
            self.app.log('ERR', '装备未完成：%s' % e)
            return
        self.refresh()
        label = 'LUT' if kind == 'lut' else '声音'
        self.app.log('OK', '槽位 %s %s 已装备 %s' % (label, key, item.name))
        if kind == 'sound':
            self.app.log('INFO', '相机 扩展功能 → 快门声音 → 类型选 %s' % key)

    def _unequip(self):
        slot = self._selected_slot()
        if not slot:
            return
        kind, key = slot
        try:
            self.loadout.unequip(kind, key)
        except loadout_mod.LoadoutError as e:
            messagebox.showinfo('卸下装备', str(e), parent=self)
            return
        self.refresh()
        self.app.log('INFO', '槽位 %s %s 已恢复默认' % ('LUT' if kind == 'lut' else '声音', key))

    def _preview(self):
        item = self._selected_item()
        if not item:
            return
        if item.kind != 'sound':
            messagebox.showinfo('试听声音', '只有声音背包项可以试听。', parent=self)
            return
        if winsound is None:
            messagebox.showerror('试听未完成', '当前系统不支持 winsound。', parent=self)
            return
        try:
            winsound.PlaySound(str(self.loadout.preview_path(item.id)), winsound.SND_FILENAME)
        except (OSError, RuntimeError) as e:
            messagebox.showerror('试听未完成', '%s\n请检查 WAV 文件是否完整。' % e, parent=self)

    def _reset(self):
        if not messagebox.askyesno(
                '恢复默认配装',
                '将清空所有 LUT 和声音槽位。背包中的文件保留。\n继续？',
                parent=self):
            return
        self.loadout.reset_slots()
        self.refresh()
        self.app.log('INFO', '所有自定义槽位已恢复默认')

    def set_profile(self, profile_id):
        self.profile_id = profile_id
        self.refresh()

    def refresh_theme(self):
        self.slot_list.refresh_theme()
        self.inv_list.refresh_theme()


class Palette(ctk.CTkToplevel):
    def __init__(self, app):
        super().__init__(app.root)
        self.app = app
        self.title('命令面板')
        self.transient(app.root)
        self.resizable(False, False)
        self.geometry('560x400')
        self.grab_set()
        ctk.CTkLabel(self, text='命令', font=theme.font('heading'),
                     text_color=theme.color('text')).pack(anchor='w', padx=16, pady=(14, 6))
        self.var = tk.StringVar()
        self.entry = ctk.CTkEntry(self, textvariable=self.var, height=36,
                                  placeholder_text='输入操作名称')
        self.entry.pack(fill='x', padx=16, pady=(0, 8))
        self.list = ctk.CTkScrollableFrame(self, fg_color=theme.color('surface_alt'))
        self.list.pack(fill='both', expand=True, padx=16, pady=(0, 14))
        self.commands = app.palette_commands()
        self.rows = []
        self.var.trace_add('write', lambda *_a: self._filter())
        self.entry.bind('<Return>', lambda _e: self._run())
        self.entry.bind('<Down>', lambda _e: self._move(1))
        self.entry.bind('<Up>', lambda _e: self._move(-1))
        self.bind('<Escape>', lambda _e: self.destroy())
        self._filter()
        self.entry.focus_set()

    def _filter(self):
        q = self.var.get().strip().lower()
        self.filtered = [c for c in self.commands if q in (c[0] + ' ' + c[1]).lower()]
        for row in self.rows:
            row.destroy()
        self.rows = []
        self.active = 0
        for label, hint, func in self.filtered:
            row = ctk.CTkButton(self.list, text=label + ('   ' + hint if hint else ''),
                                anchor='w', height=30, fg_color='transparent',
                                hover_color=theme.color('chip_hover'),
                                text_color=theme.color('text'), font=theme.font('body'),
                                command=lambda f=func: self._run_func(f))
            row.pack(fill='x', pady=1)
            self.rows.append(row)
        self._mark()

    def _mark(self):
        for i, row in enumerate(self.rows):
            row.configure(fg_color=theme.color('chip') if i == self.active else 'transparent')

    def _move(self, delta):
        if not self.rows:
            return
        self.active = max(0, min(len(self.rows) - 1, self.active + delta))
        self._mark()

    def _run(self):
        if self.filtered:
            self._run_func(self.filtered[self.active][2])

    def _run_func(self, func):
        self.destroy()
        self.app.root.after(10, func)


class App:
    def __init__(self, root):
        self.root = root
        self.root.title('%s %s' % (APP_TITLE, core.VERSION))
        self.root.geometry('1160x780')
        self.root.minsize(960, 680)
        self.busy = False
        self.checking = False
        self.source_info = None
        self.last_output = None
        self.completed = False
        self._check_token = 0
        self._check_after = None
        self.check_queue = queue.Queue()
        self.profiles = core.list_profiles()
        self.profile_id = self.profiles[0]['id']
        self.loadout = None
        self.loadout_error = None
        try:
            self.loadout = loadout_mod.Loadout()
        except loadout_mod.LoadoutError as e:
            self.loadout_error = str(e)
        self._build()
        self._bind_keys()
        self.root.protocol('WM_DELETE_WINDOW', self._close)
        self.root.after(100, self._poll_check)
        self.root.after(300, self._update_disk)
        self.log('INFO', '程序已启动。' + RISK_LINE)
        if self.loadout_error:
            self.log('ERR', '自定义配装未加载：%s' % self.loadout_error)
        else:
            self.log('INFO', '自定义配装：%s' % self.loadout.path)
        self._refresh_main()

    # ---------------- top ----------------
    def _build(self):
        self.root.grid_rowconfigure(1, weight=1)
        self.root.grid_columnconfigure(0, weight=1)
        self.top = ctk.CTkFrame(self.root, fg_color=theme.color('panel'), corner_radius=0,
                                height=theme.TOP_H)
        self.top.grid(row=0, column=0, sticky='ew')
        self.top.grid_propagate(False)
        self._build_top()
        self.main_area = ctk.CTkScrollableFrame(self.root, fg_color='transparent',
                                                corner_radius=0)
        self.main_area.grid(row=1, column=0, sticky='nsew')
        self.card = ctk.CTkFrame(self.main_area, fg_color=theme.color('panel'),
                                 corner_radius=theme.RADIUS)
        self.card.pack(fill='x', padx=theme.SPACE_24, pady=theme.SPACE_12)
        self._build_card()
        self.bottom = ctk.CTkFrame(self.root, fg_color=theme.color('panel'), corner_radius=0,
                                   height=theme.LOG_H)
        self.bottom.grid(row=2, column=0, sticky='ew')
        self.bottom.grid_propagate(False)
        self.logview = EventLog(self.bottom)
        self.logview.pack(fill='both', expand=True, padx=theme.SPACE_16, pady=theme.SPACE_8)
        self._refresh_main()

    def _build_top(self):
        row = ctk.CTkFrame(self.top, fg_color='transparent')
        row.pack(fill='x', padx=theme.SPACE_24, pady=(theme.SPACE_8, 0))
        self.dot = tk.Canvas(row, width=12, height=12, highlightthickness=0,
                             bg=theme.color('panel'))
        self.dot.pack(side='left', padx=(0, 6))
        self.dot_id = self.dot.create_oval(2, 2, 10, 10, fill=theme.color('muted'), outline='')
        self.device = ctk.CTkLabel(row, text='设备未连接（离线工具）', font=theme.font('body'),
                                   text_color=theme.color('text'))
        self.device.pack(side='left')
        self.fw_label = ctk.CTkLabel(row, text='固件：—', font=theme.font('small'),
                                     text_color=theme.color('muted'))
        self.fw_label.pack(side='left', padx=(24, 0))
        self.card_label = ctk.CTkLabel(row, text='卡模块：—', font=theme.font('small'),
                                       text_color=theme.color('muted'))
        self.card_label.pack(side='left', padx=(16, 0))
        self.main_command = self._choose_source
        self.theme_btn = ctk.CTkButton(row, text='浅色' if theme.is_dark() else '深色',
                                       width=64, height=28, corner_radius=6,
                                       fg_color='transparent', border_width=1,
                                       border_color=theme.color('line'),
                                       text_color=theme.color('text'),
                                       hover_color=theme.color('chip_hover'),
                                       command=self._toggle_theme)
        self.theme_btn.pack(side='right')
        ctk.CTkButton(row, text='设置', width=64, height=28, corner_radius=6,
                      fg_color='transparent', border_width=1,
                      border_color=theme.color('line'), text_color=theme.color('text'),
                      hover_color=theme.color('chip_hover'),
                      command=self._open_settings).pack(side='right', padx=(0, 6))

        steps = ctk.CTkFrame(self.top, fg_color='transparent')
        steps.pack(fill='x', padx=theme.SPACE_24, pady=(theme.SPACE_4, theme.SPACE_8))
        self.step_labels = []
        labels = ('1 导入固件', '2 配置', '3 生成', '4 完成')
        self.step_texts = labels
        for i, text in enumerate(labels):
            lab = ctk.CTkLabel(steps, text=text, font=theme.font('small'),
                               text_color=theme.color('muted'))
            lab.pack(side='left', padx=(0, 8))
            if i < len(labels) - 1:
                ctk.CTkLabel(steps, text='→', font=theme.font('small'),
                             text_color=theme.color('line')).pack(side='left', padx=(0, 8))
            self.step_labels.append(lab)
        self.step = 1
        self._set_step(1)

    def _set_step(self, step):
        self.step = step
        for i, lab in enumerate(self.step_labels):
            n = i + 1
            base = self.step_texts[i]
            if n < step:
                lab.configure(text='✓ ' + base, text_color=theme.color('success'))
            elif n == step:
                lab.configure(text=base, text_color=theme.color('accent'))
            else:
                lab.configure(text=base, text_color=theme.color('muted'))

    # ---------------- main card ----------------
    def _build_card(self):
        self.title = ctk.CTkLabel(self.card, text='', font=theme.font('title'),
                                  text_color=theme.color('text'), anchor='w')
        self.title.pack(fill='x', padx=theme.CARD_PAD, pady=(theme.CARD_PAD, 4))
        self.desc = ctk.CTkLabel(self.card, text='', font=theme.font('body'),
                                 text_color=theme.color('muted'), anchor='w',
                                 wraplength=760, justify='left')
        self.desc.pack(fill='x', padx=theme.CARD_PAD)

        self.form = ctk.CTkFrame(self.card, fg_color='transparent')
        self.form.pack(fill='x', padx=theme.CARD_PAD, pady=(theme.SPACE_16, 0))
        self.form.columnconfigure(1, weight=1)
        self.source_var = tk.StringVar()
        self.source_entry = self._form_row('原厂固件', 0, self.source_var, '导入', self._choose_source)
        self.out_var = tk.StringVar(value=str(Path.home() / 'Documents'))
        self._form_row('输出位置', 1, self.out_var, '选择文件夹', self._choose_out)
        ctk.CTkLabel(self.form, text='固件配置', font=theme.font('body'),
                     text_color=theme.color('text'), anchor='w').grid(row=2, column=0, sticky='w',
                                                                      pady=theme.SPACE_4)
        labels = [p['label'] for p in self.profiles]
        self.profile_seg = ctk.CTkSegmentedButton(
            self.form, values=labels, height=36, corner_radius=6,
            selected_color=theme.color('accent'), selected_hover_color=theme.color('accent_hover'),
            unselected_color=theme.color('chip'), unselected_hover_color=theme.color('chip_hover'),
            text_color=theme.color('text'), font=theme.font('body'),
            command=self._seg_changed)
        self.profile_seg.set(self.profiles[0]['label'])
        self.profile_seg.grid(row=2, column=1, columnspan=2, sticky='w', pady=theme.SPACE_4)

        self.main_btn = ctk.CTkButton(self.card, text='', height=theme.BTN_H,
                                      corner_radius=theme.RADIUS, font=theme.font('body_bold'),
                                      command=self._main_action)
        self.main_btn.pack(fill='x', padx=theme.CARD_PAD, pady=(theme.SPACE_16, theme.SPACE_8))
        self.progress = ctk.CTkProgressBar(self.card, height=4, corner_radius=2,
                                           progress_color=theme.color('accent'))
        self.progress.pack(fill='x', padx=theme.CARD_PAD, pady=(0, theme.SPACE_8))
        self.progress.pack_forget()

        secondary = ctk.CTkFrame(self.card, fg_color='transparent')
        secondary.pack(fill='x', padx=theme.CARD_PAD, pady=(0, theme.SPACE_8))
        self.custom_btn = ctk.CTkButton(
            secondary, text='自定义装备', height=28, corner_radius=6, fg_color='transparent',
            text_color=theme.color('muted'), hover_color=theme.color('chip_hover'),
            font=theme.font('small'), command=self._toggle_custom)
        self.custom_btn.pack(side='left')
        self.advanced_btn = ctk.CTkButton(
            secondary, text='高级操作', height=28, corner_radius=6, fg_color='transparent',
            text_color=theme.color('muted'), hover_color=theme.color('chip_hover'),
            font=theme.font('small'), command=self._toggle_advanced)
        self.advanced_btn.pack(side='left', padx=theme.SPACE_8)

        self.custom_panel = LoadoutPanel(self.card, self) if self.loadout else None
        if self.custom_panel:
            self.custom_panel.pack(fill='x', padx=theme.CARD_PAD, pady=(0, 12))
            self.custom_panel.pack_forget()
        self.advanced_panel = ctk.CTkFrame(self.card, fg_color='transparent')
        self.advanced_panel.pack(fill='x', padx=theme.CARD_PAD, pady=(0, theme.SPACE_12))
        self.advanced_panel.pack_forget()
        self.opt_lut_var = tk.BooleanVar(value=True)
        self.opt_np3_var = tk.BooleanVar(value=True)
        self.opt_sounds_var = tk.BooleanVar(value=True)
        opts = ctk.CTkFrame(self.advanced_panel, fg_color='transparent')
        opts.pack(fill='x', pady=(0, theme.SPACE_8))
        ctk.CTkLabel(opts, text='卡上内容', font=theme.font('small'),
                     text_color=theme.color('muted')).pack(side='left', padx=(0, 8))
        for text, var in (('LUT 预设', self.opt_lut_var), ('NP3 配方', self.opt_np3_var),
                          ('快门音效', self.opt_sounds_var)):
            ctk.CTkCheckBox(opts, text=text, variable=var, height=28, checkbox_width=18,
                            checkbox_height=18, corner_radius=4,
                            fg_color=theme.color('accent'), hover_color=theme.color('accent_hover'),
                            text_color=theme.color('text'), font=theme.font('small')
                            ).pack(side='left', padx=(0, 12))
        self._advanced(self.advanced_panel, '生成固件和卡模块', self._do_build)
        self._advanced(self.advanced_panel, '生成回原厂固件', self._do_restore, danger=True)
        self._ghost(self.advanced_panel, '打开写入教程', lambda: self._open_doc('FLASH-GUIDE.md'))
        self._ghost(self.advanced_panel, '查看同步状态', lambda: self._open_doc('SYNC_STATUS.md'))

    def _form_row(self, label, row, var, button, command):
        ctk.CTkLabel(self.form, text=label, font=theme.font('body'),
                     text_color=theme.color('text'), anchor='w').grid(row=row, column=0, sticky='w',
                                                                      pady=theme.SPACE_4)
        entry = ctk.CTkEntry(self.form, textvariable=var, height=theme.INPUT_H, corner_radius=6,
                             fg_color=theme.color('chip'), border_color=theme.color('line'),
                             text_color=theme.color('text'), font=theme.font('body'))
        entry.grid(row=row, column=1, sticky='ew', padx=theme.SPACE_8, pady=theme.SPACE_4)
        ctk.CTkButton(self.form, text=button, width=96, height=36, corner_radius=6,
                      fg_color='transparent', border_width=1, border_color=theme.color('line'),
                      text_color=theme.color('text'), hover_color=theme.color('chip_hover'),
                      font=theme.font('body'), command=command).grid(row=row, column=2,
                                                                     pady=theme.SPACE_4)
        var.trace_add('write', lambda *_a: self._schedule_check())
        return entry

    def _advanced(self, parent, text, command, danger=False):
        btn = ctk.CTkButton(parent, text=text, height=34, corner_radius=6, anchor='w',
                            fg_color='transparent', border_width=1,
                            border_color=theme.color('line'),
                            text_color=theme.color('error') if danger else theme.color('text'),
                            hover_color=theme.color('chip_hover'), font=theme.font('body'),
                            command=command)
        btn.pack(fill='x', pady=(0, 4))
        return btn

    def _ghost(self, parent, text, command):
        btn = ctk.CTkButton(parent, text=text, height=28, corner_radius=6, anchor='w',
                            fg_color='transparent', text_color=theme.color('muted'),
                            hover_color=theme.color('chip_hover'), font=theme.font('small'),
                            command=command)
        btn.pack(fill='x', pady=1)
        return btn

    # ---------------- state ----------------
    def _refresh_main(self):
        if self.busy:
            self.title.configure(text='正在生成')
            self.desc.configure(text='生成期间不要关闭窗口。完成后可在输出位置查看结果。')
            self.main_btn.configure(text='生成中', state='disabled')
            self.main_command = lambda: None
            self._show_progress()
            self._set_step(3)
            return
        if not self.source_var.get().strip():
            self.title.configure(text='导入原厂固件')
            self.desc.configure(text='导入尼康官方 Z_5_0150.bin 后开始。工具只处理本地文件。')
            self.main_btn.configure(text='导入原厂固件', state='normal')
            self.main_command = self._choose_source
            self._hide_progress()
            self._set_step(1)
            return
        if self.checking:
            self.title.configure(text='检查原厂固件')
            self.desc.configure(text='正在核对文件大小和 SHA-256。')
            self.main_btn.configure(text='检查中', state='disabled')
            self.main_command = lambda: None
            self._show_progress()
            self._set_step(2)
            return
        if not self.source_info:
            self.title.configure(text='检查原厂固件')
            self.desc.configure(text='原厂固件未通过校验。重新选择官方 C 1.50 文件。')
            self.main_btn.configure(text='重新检查', state='normal')
            self.main_command = lambda: self._check_source(True)
            self._hide_progress()
            self._set_step(2)
            return
        if self.completed and self.last_output:
            self.title.configure(text='卡模块已生成')
            self.desc.configure(text='输出位置：%s' % self.last_output)
            self.main_btn.configure(text='打开输出文件夹', state='normal')
            self.main_command = self._open_last
            self._hide_progress()
            self._set_step(4)
            return
        self.title.configure(text='生成卡模块')
        self.desc.configure(text='从原厂固件生成卡上文件。写入相机由你手动完成。')
        self.main_btn.configure(text='生成卡模块', state='normal')
        self.main_command = self._do_card
        self._hide_progress()
        self._set_step(2)

    def _show_progress(self):
        if not self.progress.winfo_manager():
            self.progress.pack(fill='x', padx=theme.CARD_PAD, pady=(0, theme.SPACE_8))
        self.progress.start()

    def _hide_progress(self):
        self.progress.stop()
        self.progress.pack_forget()

    def _main_action(self):
        if self.main_command:
            self.main_command()

    # ---------------- source ----------------
    def _choose_source(self):
        path = filedialog.askopenfilename(title='导入原厂固件',
                                          filetypes=[('尼康固件', '*.bin *.BIN'), ('所有文件', '*.*')])
        if path:
            self.source_var.set(path)
            self.log('INFO', '已导入原厂固件：%s' % path)

    def _choose_out(self):
        path = filedialog.askdirectory(title='选择输出位置')
        if path:
            self.out_var.set(path)
            self._update_disk()

    def _schedule_check(self):
        if self._check_after:
            self.root.after_cancel(self._check_after)
        self._check_after = self.root.after(450, self._check_source)

    def _check_source(self, force=False):
        self._check_token += 1
        token = self._check_token
        source = self.source_var.get().strip()
        if not source:
            self.checking = False
            self.source_info = None
            self._refresh_main()
            return
        if not Path(source).is_file():
            self.checking = False
            self.source_info = None
            self.log('WARN', '原厂固件不存在：%s' % source)
            self._refresh_main()
            return
        self.checking = True
        self.source_info = None
        self._refresh_main()
        self.log('INFO', '开始校验原厂固件')

        def work():
            result = core.check_compatibility(source, self.profile_id)
            self.check_queue.put((token, result))

        threading.Thread(target=work, daemon=True).start()

    def _poll_check(self):
        try:
            while True:
                token, result = self.check_queue.get_nowait()
                if token == self._check_token:
                    self._check_done(result)
        except queue.Empty:
            pass
        self.root.after(100, self._poll_check)

    def _check_done(self, result):
        self.checking = False
        if result['status'] == 'ok':
            info = result['info']
            self.source_info = info
            self.log('OK', '校验通过：%s / %s' % (info['profile_label'], info['target_version']))
            self.fw_label.configure(text='固件：%s' % info['target_version'])
            profile = core.get_profile(self.profile_id)
            self.card_label.configure(text='卡模块：%.1f KB' % (profile['card']['size'] / 1024))
            for warning in info['warnings']:
                self.log('WARN', warning)
        else:
            self.source_info = None
            self.log('ERR', result['message'].splitlines()[0])
            self.fw_label.configure(text='固件：—')
            self.card_label.configure(text='卡模块：—')
        self._refresh_main()

    # ---------------- profiles ----------------
    def _seg_changed(self, label):
        for p in self.profiles:
            if p['label'] == label:
                self._set_profile(p['id'])
                return

    def _set_profile(self, pid):
        self.profile_id = pid
        profile = core.get_profile(pid)
        self.profile_seg.set(profile['label'])
        if self.custom_panel:
            self.custom_panel.set_profile(pid)
        self.source_info = None
        self.completed = False
        self.log('INFO', '切换配置：%s' % profile['label'])
        self._check_source(True)

    # ---------------- build ----------------
    def _do_card(self):
        if not self.source_info:
            self.log('WARN', '未通过原厂固件校验。请先导入 Z_5_0150.bin。')
            return
        out = self.out_var.get().strip()
        if not out:
            self.log('WARN', '未选择输出位置。请选择文件夹后重试。')
            return
        pid = self.profile_id
        if self.loadout:
            self.log('INFO', self.loadout.summary(pid)['text'])
        include_lut = self.opt_lut_var.get()
        include_np3 = self.opt_np3_var.get()
        include_sounds = self.opt_sounds_var.get()
        self.busy = True
        self.completed = False
        self._refresh_main()
        self.runner = TaskRunner(
            self.root, lambda log: core.build_card_only(
                out, include_lut, include_np3, include_sounds, log, pid,
                loadout=self.loadout),
            self._build_done, self)
        self.runner.start()

    def _do_build(self):
        if not self.source_info:
            self.log('WARN', '未通过原厂固件校验。请先导入 Z_5_0150.bin。')
            return
        out = self.out_var.get().strip()
        if not out:
            self.log('WARN', '未选择输出位置。请选择文件夹后重试。')
            return
        if not messagebox.askyesno(
                '生成固件和卡模块',
                '将生成 B113 固件、回原厂固件和卡模块到新的输出文件夹。\n'
                '已有文件不会被覆盖。继续？', parent=self.root):
            return
        pid = self.profile_id
        source = self.source_var.get().strip()
        include_lut = self.opt_lut_var.get()
        include_np3 = self.opt_np3_var.get()
        include_sounds = self.opt_sounds_var.get()
        self.busy = True
        self.completed = False
        self._refresh_main()
        self.runner = TaskRunner(
            self.root, lambda log: core.build_all(
                source, out, include_lut, include_np3,
                include_sounds, log, pid, loadout=self.loadout),
            self._build_done, self)
        self.runner.start()

    def _do_restore(self):
        if not self.source_info:
            self.log('WARN', '未通过原厂固件校验。请先导入 Z_5_0150.bin。')
            return
        out = self.out_var.get().strip()
        if not out:
            self.log('WARN', '未选择输出位置。请选择文件夹后重试。')
            return
        if not messagebox.askyesno(
                '生成回原厂固件',
                '将生成只含原厂 MAIN 的 EG165050.BIN。\n'
                '写入会覆盖相机 MAIN。请先备份卡上 Z5APP.BIN。\n继续？', parent=self.root):
            return
        pid = self.profile_id
        self.busy = True
        self.completed = False
        self._refresh_main()
        self.runner = TaskRunner(
            self.root, lambda log: core.build_restore_only(
                self.source_var.get().strip(), out, log, pid),
            self._build_done, self)
        self.runner.start()

    def opt_lut(self):
        return self.opt_lut_var.get()

    def opt_np3(self):
        return self.opt_np3_var.get()

    def opt_sounds(self):
        return self.opt_sounds_var.get()

    def _build_done(self, result, error):
        self.busy = False
        if error:
            self.log('ERR', '生成未完成：%s。请检查输出目录后重试。' % error)
            self._refresh_main()
            return
        self.last_output = result
        self.completed = True
        self.log('OK', '生成完成：%s' % result)
        self._refresh_main()

    def _open_last(self):
        if self.last_output and Path(self.last_output).exists():
            os.startfile(self.last_output) if os.name == 'nt' else None
        else:
            self.log('WARN', '没有可打开的输出文件夹。请先生成卡模块。')

    # ---------------- misc ----------------
    def log(self, level, message):
        if hasattr(self, 'logview'):
            self.logview.add(level, message)

    def _toggle_custom(self):
        if not self.custom_panel:
            self.log('ERR', '自定义配装不可用：%s' % (self.loadout_error or '未知错误'))
            return
        if self.custom_panel.winfo_manager():
            self.custom_panel.pack_forget()
        else:
            self.custom_panel.pack(fill='x', padx=theme.CARD_PAD, pady=(0, 12))

    def _toggle_advanced(self):
        if self.advanced_panel.winfo_manager():
            self.advanced_panel.pack_forget()
        else:
            self.advanced_panel.pack(fill='x', padx=theme.CARD_PAD, pady=(0, 12))

    def _open_doc(self, name):
        path = core.DOCS_DIR / name
        if path.exists():
            os.startfile(path) if os.name == 'nt' else None
        else:
            self.log('ERR', '文档缺失：%s' % name)

    def _open_settings(self):
        win = ctk.CTkToplevel(self.root)
        win.title('设置')
        win.geometry('520x360')
        win.transient(self.root)
        ctk.CTkLabel(win, text='设置', font=theme.font('title'),
                     text_color=theme.color('text')).pack(anchor='w', padx=20, pady=(16, 8))
        ctk.CTkLabel(win, text='外观', font=theme.font('body'),
                     text_color=theme.color('text')).pack(anchor='w', padx=20)
        seg = ctk.CTkSegmentedButton(
            win, values=['跟随系统', '浅色', '深色'], height=34,
            selected_color=theme.color('accent'), unselected_color=theme.color('chip'),
            text_color=theme.color('text'), command=self._set_appearance)
        seg.set('跟随系统')
        seg.pack(anchor='w', padx=20, pady=(4, 12))
        ctk.CTkLabel(win, text='应用数据', font=theme.font('body'),
                     text_color=theme.color('text')).pack(anchor='w', padx=20)
        ctk.CTkLabel(win, text=str(self.loadout.root) if self.loadout else '未加载',
                     font=theme.font('small'), text_color=theme.color('muted'),
                     wraplength=460, anchor='w').pack(fill='x', padx=20, pady=(4, 12))
        ctk.CTkButton(win, text='打开数据文件夹', height=32, corner_radius=6,
                      fg_color='transparent', border_width=1, border_color=theme.color('line'),
                      text_color=theme.color('text'),
                      command=lambda: os.startfile(self.loadout.root) if self.loadout else None
                      ).pack(anchor='w', padx=20)
        ctk.CTkButton(win, text='关闭', height=32, corner_radius=6,
                      command=win.destroy).pack(anchor='e', padx=20, pady=16)

    def _set_appearance(self, label):
        mapping = {'跟随系统': 'System', '浅色': 'Light', '深色': 'Dark'}
        theme.set_mode(mapping.get(label, 'System'))
        self._theme_changed()

    def _toggle_theme(self):
        theme.set_mode('Light' if theme.is_dark() else 'Dark')
        self._theme_changed()

    def _theme_changed(self):
        theme.refresh_widgets(self.root)
        self.theme_btn.configure(text='浅色' if theme.is_dark() else '深色')
        self.dot.configure(bg=theme.color('panel'))
        self.dot.itemconfigure(self.dot_id, fill=theme.color('muted'))
        self.logview.refresh_theme()
        if self.custom_panel:
            self.custom_panel.refresh_theme()
        self._refresh_main()

    def _update_disk(self):
        # Reserved for a future status item; keeps the header read-only.
        self.root.after(4000, self._update_disk)

    def _close(self):
        if self.busy:
            if not messagebox.askyesno('退出', '生成任务仍在运行。确定退出？', parent=self.root):
                return
        self.root.destroy()

    # ---------------- keyboard/palette ----------------
    def _bind_keys(self):
        self.root.bind('<Control-k>', lambda _e: self._open_palette())
        self.root.bind('<Control-o>', lambda _e: self._choose_source())
        self.root.bind('<F5>', lambda _e: self._check_source(True))
        self.root.bind('<Return>', lambda _e: self._main_action())
        self.root.bind('<Escape>', lambda _e: None)
        self.source_var.trace_add('write', lambda *_a: self._schedule_check())

    def _open_palette(self):
        Palette(self)

    def palette_commands(self):
        cmds = [
            ('导入原厂固件', 'Ctrl+O', self._choose_source),
            ('重新检查原厂固件', 'F5', lambda: self._check_source(True)),
            ('生成卡模块', 'Enter', self._do_card),
            ('生成固件和卡模块', '', self._do_build),
            ('生成回原厂固件', '', self._do_restore),
            ('自定义装备', '', self._toggle_custom),
            ('高级操作', '', self._toggle_advanced),
            ('打开设置', '', self._open_settings),
            ('切换浅色/深色', '', self._toggle_theme),
            ('打开写入教程', '', lambda: self._open_doc('FLASH-GUIDE.md')),
            ('打开风险说明', '', lambda: self._open_doc('RISK.md')),
            ('查看同步状态', '', lambda: self._open_doc('SYNC_STATUS.md')),
            ('打开输出文件夹', '', self._open_last),
        ]
        return cmds


class TaskRunner:
    def __init__(self, root, func, done, app):
        self.root = root
        self.func = func
        self.done = done
        self.app = app
        self.q = queue.Queue()

    def start(self):
        threading.Thread(target=self._run, daemon=True).start()
        self.root.after(80, self._poll)

    def _run(self):
        try:
            result = self.func(lambda text: self.q.put(('log', text)))
            self.q.put(('done', (result, None)))
        except core.ToolkitError as e:
            self.q.put(('done', (None, str(e))))
        except Exception as e:  # noqa: BLE001
            self.q.put(('done', (None, '%s: %s' % (type(e).__name__, e))))

    def _poll(self):
        try:
            while True:
                kind, payload = self.q.get_nowait()
                if kind == 'log':
                    self.app.log('INFO', payload)
                else:
                    result, error = payload
                    self.done(result, error)
                    return
        except queue.Empty:
            pass
        self.root.after(80, self._poll)


def _make_root():
    if _DND:
        class Root(ctk.CTk, TkinterDnD.DnDWrapper):
            def __init__(self):
                ctk.CTk.__init__(self)
                self.TkdndVersion = TkinterDnD.require(self)
        return Root()
    return ctk.CTk()


def run_gui():
    dpi = theme.enable_dpi_awareness()
    root = _make_root()
    theme.init(root, dpi)
    app = App(root)
    if _DND:
        for widget in (app.source_entry, getattr(app.source_entry, '_entry', None)):
            if widget is not None:
                try:
                    widget.drop_target_register(DND_FILES)
                    widget.dnd_bind('<<Drop>>', app._on_drop)
                except Exception:
                    pass
    root.mainloop()
    return 0


def _on_drop(self, event):
    try:
        paths = self.root.tk.splitlist(event.data)
    except tk.TclError:
        paths = [event.data]
    for path in paths:
        if str(path).lower().endswith('.bin'):
            self.source_var.set(str(path))
            self.log('INFO', '已导入原厂固件：%s' % path)
            return
    self.log('WARN', '导入的文件不是 .bin 固件。')


App._on_drop = _on_drop
