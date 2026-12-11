# -*- coding: utf-8 -*-
"""Native Tkinter/ttk UI for NextZ5 Toolkit.

Tabs: 生成卡模块 / 管理自定义资源.
No web server, no browser, no HTML, no third-party UI toolkit.
"""
from __future__ import annotations

import os
import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

from . import core, loadout as loadout_mod, theme

try:
    import winsound
except ImportError:
    winsound = None

APP_TITLE = 'NextZ5 Toolkit'
RISK = '本软件按“原样”（AS IS）提供，不提供任何明示或暗示的担保。固件写入或生成卡模块可能导致设备故障、数据丢失或保修失效。'
COPYRIGHT = ('本项目代码以 MIT 许可协议发布。默认 LUT 来自 nextz5-fw 发布（MIT）。'
             '默认快门音效由上游维护者提供，声明为无版权限制。'
             'Noto Sans CJK 字体按 SIL OFL 1.1 提供。'
             '尼康固件与商标归尼康所有，本工具不包含或再分发固件。'
             '完整声明见 NOTICE.md 与 licenses/。')


class EventLog(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent, style='Log.TFrame', padding=(16, 8))
        self.text = tk.Text(self, height=6, wrap='word', relief='flat', borderwidth=0,
                            highlightthickness=0, font=theme.font('mono'), padx=8, pady=4)
        scroll = ttk.Scrollbar(self, orient='vertical', command=self.text.yview)
        self.text.configure(yscrollcommand=scroll.set)
        self.text.pack(side='left', fill='both', expand=True)
        scroll.pack(side='right', fill='y')
        self.text.tag_configure('time', foreground=theme.color('muted'))
        self.text.tag_configure('INFO', foreground=theme.color('muted'))
        self.text.tag_configure('OK', foreground=theme.color('success'))
        self.text.tag_configure('WARN', foreground=theme.color('warn'))
        self.text.tag_configure('ERR', foreground=theme.color('error'))
        self.text.configure(bg=theme.color('log'), fg=theme.color('text'),
                            insertbackground=theme.color('text'), state='disabled')

    def add(self, level, message):
        from datetime import datetime
        level = level if level in ('INFO', 'OK', 'WARN', 'ERR') else 'INFO'
        self.text.configure(state='normal')
        self.text.insert('end', '[%s] ' % datetime.now().strftime('%H:%M:%S'), 'time')
        self.text.insert('end', '%-4s ' % level, level)
        self.text.insert('end', str(message) + '\n')
        self.text.see('end')
        self.text.configure(state='disabled')


class Palette(tk.Toplevel):
    def __init__(self, app):
        super().__init__(app.root)
        self.app = app
        self.title('命令面板')
        self.configure(bg=theme.color('bg'))
        self.transient(app.root)
        self.resizable(False, False)
        self.geometry('560x400')
        self.grab_set()
        self.search = tk.StringVar()
        ttk.Label(self, text='命令', style='Title.TLabel').pack(anchor='w', padx=16, pady=(14, 6))
        entry = ttk.Entry(self, textvariable=self.search)
        entry.pack(fill='x', padx=16, pady=(0, 8), ipady=4)
        self.list = tk.Listbox(self, font=theme.font('body'), relief='flat', borderwidth=0,
                               highlightthickness=0, activestyle='none',
                               bg=theme.color('card'), fg=theme.color('text'),
                               selectbackground=theme.color('accent'),
                               selectforeground=theme.color('accent_text'))
        self.list.pack(fill='both', expand=True, padx=16, pady=(0, 14))
        self.commands = app.palette_commands()
        self.filtered = []
        self.search.trace_add('write', lambda *_a: self._filter())
        entry.bind('<Return>', lambda _e: self._run())
        entry.bind('<Down>', lambda _e: self._move(1))
        entry.bind('<Up>', lambda _e: self._move(-1))
        self.bind('<Escape>', lambda _e: self.destroy())
        self.list.bind('<Double-Button-1>', lambda _e: self._run())
        self._filter()
        entry.focus_set()

    def _filter(self):
        q = self.search.get().strip().lower()
        self.filtered = [c for c in self.commands if q in (c[0] + ' ' + c[1]).lower()]
        self.list.delete(0, 'end')
        for label, hint, _func in self.filtered:
            self.list.insert('end', ('%-30s %s' % (label, hint)).rstrip())
        if self.filtered:
            self.list.selection_set(0)

    def _move(self, delta):
        if not self.filtered:
            return
        cur = self.list.curselection()
        idx = max(0, min(len(self.filtered) - 1, (cur[0] if cur else 0) + delta))
        self.list.selection_clear(0, 'end')
        self.list.selection_set(idx)
        self.list.see(idx)

    def _run(self):
        cur = self.list.curselection()
        if cur:
            func = self.filtered[cur[0]][2]
            self.destroy()
            self.app.root.after(10, func)


class App:
    def __init__(self, root):
        self.root = root
        self.root.title('%s %s' % (APP_TITLE, core.VERSION))
        self.root.geometry('1080x760')
        self.root.minsize(920, 640)
        self.root.configure(bg=theme.color('bg'))
        self.profiles = core.list_profiles()
        self.profile_id = self.profiles[0]['id']
        self.busy = False
        self.checking = False
        self.source_info = None
        self.last_output = None
        self.completed = False
        self._check_token = 0
        self._check_after = None
        self.check_queue = queue.Queue()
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
        self.log('INFO', '程序已启动。' + RISK)
        if self.loadout_error:
            self.log('ERR', '自定义资源未加载：%s' % self.loadout_error)
        else:
            self.log('INFO', '自定义资源目录：%s' % self.loadout.root)
        self._refresh_main()

    # ---------------- layout ----------------
    def _build(self):
        self.root.grid_rowconfigure(3, weight=1)
        self.root.grid_columnconfigure(0, weight=1)
        self.banner = ttk.Frame(self.root, style='Notice.TFrame', padding=(16, 8))
        self.banner.grid(row=0, column=0, sticky='ew')
        ttk.Label(self.banner, text='风险提示：' + RISK +
                  '操作前请确认相机电量充足，并备份照片、存储卡和现有 Z5APP.BIN。'
                  '使用本工具的全部后果由使用者承担，开发者不承担任何责任。',
                  style='Risk.TLabel', wraplength=900, justify='left').pack(fill='x')
        ttk.Label(self.banner, text='版权声明：' + COPYRIGHT,
                  style='Notice.TLabel', wraplength=900, justify='left').pack(fill='x', pady=(4, 0))
        self.top = ttk.Frame(self.root, style='Top.TFrame', height=theme.TOP_H)
        self.top.grid(row=1, column=0, sticky='ew')
        self.top.grid_propagate(False)
        self._build_top()
        self.divider_top = ttk.Frame(self.root, style='Divider.TFrame', height=1)
        self.divider_top.grid(row=2, column=0, sticky='ew')
        self.nb = ttk.Notebook(self.root)
        self.nb.grid(row=3, column=0, sticky='nsew', padx=16, pady=(8, 0))
        self.tab_generate = ttk.Frame(self.nb, style='Page.TFrame', padding=8)
        self.tab_resources = ttk.Frame(self.nb, style='Page.TFrame', padding=16)
        self.nb.add(self.tab_generate, text='生成卡模块')
        self.nb.add(self.tab_resources, text='管理自定义资源')
        self._build_generate()
        self._build_resources()
        self.divider_bottom = ttk.Frame(self.root, style='Divider.TFrame', height=1)
        self.divider_bottom.grid(row=4, column=0, sticky='ew', padx=16, pady=(8, 0))
        self.bottom = ttk.Frame(self.root, style='Log.TFrame', height=theme.LOG_H)
        self.bottom.grid(row=5, column=0, sticky='ew', padx=16, pady=(8, 12))
        self.bottom.grid_propagate(False)
        self.logview = EventLog(self.bottom)
        self.logview.pack(fill='both', expand=True)

    def _build_top(self):
        row = ttk.Frame(self.top, style='Top.TFrame', padding=(16, 10, 16, 4))
        row.pack(fill='x')
        self.dot = tk.Canvas(row, width=10, height=10, highlightthickness=0,
                             bg=theme.color('card'))
        self.dot.pack(side='left', padx=(0, 6))
        self.dot_id = self.dot.create_oval(1, 1, 9, 9, fill=theme.color('muted'), outline='')
        ttk.Label(row, text='设备未连接（离线工具）', style='TopTitle.TLabel').pack(side='left')
        self.fw_label = ttk.Label(row, text='固件：未检测', style='Step.TLabel')
        self.fw_label.pack(side='left', padx=(24, 0))
        self.card_label = ttk.Label(row, text='卡模块：未检测', style='Step.TLabel')
        self.card_label.pack(side='left', padx=(16, 0))
        ttk.Button(row, text='设置', style='Ghost.TButton',
                   command=self._open_settings).pack(side='right')
        steps = ttk.Frame(self.top, style='Top.TFrame', padding=(16, 4, 16, 8))
        steps.pack(fill='x')
        self.step_texts = ('1 导入固件', '2 配置', '3 生成', '4 完成')
        self.step_labels = []
        for i, text in enumerate(self.step_texts):
            lab = ttk.Label(steps, text=text, style='Step.TLabel')
            lab.pack(side='left', padx=(0, 8))
            if i < len(self.step_texts) - 1:
                ttk.Label(steps, text='→', style='Step.TLabel').pack(side='left', padx=(0, 8))
            self.step_labels.append(lab)
        self._set_step(1)

    def _build_generate(self):
        self.card = ttk.Frame(self.tab_generate, style='Card.TFrame', padding=theme.CARD_PAD)
        self.card.pack(fill='x', padx=8, pady=8)
        self.title = ttk.Label(self.card, text='', style='Title.TLabel', anchor='w')
        self.title.pack(fill='x')
        self.desc = ttk.Label(self.card, text='', style='CardMuted.TLabel', anchor='w',
                              wraplength=760, justify='left')
        self.desc.pack(fill='x', pady=(4, 12))
        self.form = ttk.Frame(self.card, style='CardInner.TFrame')
        self.form.pack(fill='x')
        self.form.columnconfigure(1, weight=1)
        self.source_var = tk.StringVar()
        self.source_entry = self._form_row('原厂固件', 0, self.source_var, '导入', self._choose_source)
        self.out_var = tk.StringVar(value=str(Path.home() / 'Documents'))
        self._form_row('输出位置', 1, self.out_var, '选择文件夹', self._choose_out)
        ttk.Label(self.form, text='固件配置', style='Card.TLabel').grid(
            row=2, column=0, sticky='w', pady=(8, 4))
        self.profile_var = tk.StringVar()
        self.profile_box = ttk.Combobox(self.form, textvariable=self.profile_var,
                                        state='readonly',
                                        values=[p['label'] for p in self.profiles])
        self.profile_box.set(core.get_profile(self.profile_id)['label'])
        self.profile_box.grid(row=2, column=1, columnspan=2, sticky='w', pady=(8, 4))
        self.profile_box.bind('<<ComboboxSelected>>', self._profile_changed)

        self.main_btn = ttk.Button(self.card, text='', style='Primary.TButton',
                                   command=self._main_action)
        self.main_btn.pack(fill='x', pady=(16, 8))
        self.progress = ttk.Progressbar(self.card, mode='indeterminate',
                                        style='Horizontal.TProgressbar')
        self.progress.pack(fill='x', pady=(0, 8))
        self.progress.pack_forget()
        row = ttk.Frame(self.card, style='CardInner.TFrame')
        row.pack(fill='x')
        ttk.Button(row, text='管理自定义资源', style='Ghost.TButton',
                   command=self._show_resources).pack(side='left')
        ttk.Button(row, text='高级操作', style='Ghost.TButton',
                   command=self._toggle_advanced).pack(side='left', padx=8)
        self.advanced = ttk.Frame(self.card, style='CardInner.TFrame')
        self.advanced.pack(fill='x', pady=(8, 0))
        self.advanced.pack_forget()
        opts = ttk.Frame(self.advanced, style='CardInner.TFrame')
        opts.pack(fill='x', pady=(0, 8))
        ttk.Label(opts, text='卡上内容', style='CardMuted.TLabel').pack(side='left', padx=(0, 8))
        self.opt_lut_var = tk.BooleanVar(value=True)
        self.opt_np3_var = tk.BooleanVar(value=True)
        self.opt_sounds_var = tk.BooleanVar(value=True)
        for text, var in (('LUT 预设', self.opt_lut_var), ('NP3 配方', self.opt_np3_var),
                          ('快门音效', self.opt_sounds_var)):
            ttk.Checkbutton(opts, text=text, variable=var).pack(side='left', padx=(0, 12))
        ttk.Button(self.advanced, text='生成固件和卡模块', style='Secondary.TButton',
                   command=self._do_build).pack(fill='x', pady=(0, 4))
        ttk.Button(self.advanced, text='生成回原厂固件', style='Danger.TButton',
                   command=self._do_restore).pack(fill='x', pady=(0, 4))
        ttk.Button(self.advanced, text='打开写入教程', style='Ghost.TButton',
                   command=lambda: self._open_doc('FLASH-GUIDE.md')).pack(fill='x')
        ttk.Button(self.advanced, text='查看同步状态', style='Ghost.TButton',
                   command=lambda: self._open_doc('SYNC_STATUS.md')).pack(fill='x')

    def _form_row(self, label, row, var, button, command):
        ttk.Label(self.form, text=label, style='Card.TLabel').grid(
            row=row, column=0, sticky='w', pady=4)
        entry = ttk.Entry(self.form, textvariable=var)
        entry.grid(row=row, column=1, sticky='ew', padx=8, pady=4)
        ttk.Button(self.form, text=button, style='Secondary.TButton',
                   command=command).grid(row=row, column=2, pady=4)
        var.trace_add('write', lambda *_a: self._schedule_check())
        return entry

    # ---------------- resources tab ----------------
    def _build_resources(self):
        ttk.Label(self.tab_resources,
                  text='左侧为系统内置资源文件，右侧为已导入的自定义文件。未应用替换时使用内置文件。',
                  style='CardMuted.TLabel').pack(fill='x', pady=(0, 12))
        body = ttk.Frame(self.tab_resources, style='Page.TFrame')
        body.pack(fill='both', expand=True)
        body.columnconfigure(0, weight=1)
        body.columnconfigure(1, weight=1)
        body.rowconfigure(1, weight=1)
        ttk.Label(body, text='系统内置资源文件', style='Heading.TLabel').grid(
            row=0, column=0, sticky='w', pady=(0, 4))
        ttk.Label(body, text='已导入的自定义文件', style='Heading.TLabel').grid(
            row=0, column=1, sticky='w', padx=(12, 0), pady=(0, 4))
        self.slot_tree = ttk.Treeview(body, columns=('kind', 'target', 'current'),
                                      show='headings', selectmode='browse', height=10)
        self.slot_tree.heading('kind', text='资源类型')
        self.slot_tree.heading('target', text='目标文件')
        self.slot_tree.heading('current', text='当前映射')
        self.slot_tree.column('kind', width=100, anchor='w')
        self.slot_tree.column('target', width=170, anchor='w')
        self.slot_tree.column('current', width=180, anchor='w')
        self.slot_tree.grid(row=1, column=0, sticky='nsew')
        self.file_tree = ttk.Treeview(body, columns=('kind', 'name', 'file'), show='headings',
                                      selectmode='browse', height=10)
        self.file_tree.heading('kind', text='类型')
        self.file_tree.heading('name', text='名称')
        self.file_tree.heading('file', text='文件名')
        self.file_tree.column('kind', width=60, anchor='w')
        self.file_tree.column('name', width=220, anchor='w')
        self.file_tree.column('file', width=200, anchor='w')
        self.file_tree.grid(row=1, column=1, sticky='nsew', padx=(12, 0))
        self.slot_rows = {}

        actions = ttk.Frame(self.tab_resources, style='Page.TFrame')
        actions.pack(fill='x', pady=(12, 0))
        ttk.Button(actions, text='导入文件', style='Secondary.TButton',
                   command=self._import_asset).pack(side='left')
        ttk.Button(actions, text='应用替换', style='Primary.TButton',
                   command=self._apply_asset).pack(side='left', padx=8)
        ttk.Button(actions, text='恢复默认', style='Secondary.TButton',
                   command=self._restore_slot).pack(side='left', padx=(0, 8))
        ttk.Button(actions, text='试听', style='Ghost.TButton',
                   command=self._preview_asset).pack(side='left')
        self.res_status = ttk.Label(self.tab_resources, text='', style='CardMuted.TLabel')
        self.res_status.pack(fill='x', pady=(8, 0))
        self.refresh_resources()

    def refresh_resources(self):
        if not hasattr(self, 'slot_tree'):
            return
        self.slot_tree.delete(*self.slot_tree.get_children())
        self.file_tree.delete(*self.file_tree.get_children())
        self.slot_rows = {}
        if not self.loadout:
            self.res_status.configure(text='自定义资源不可用：%s' % (self.loadout_error or '未知错误'))
            return
        for kind, key, target in loadout_mod.Loadout.slot_targets(self.profile_id):
            item = self.loadout.equipped(kind, key, self.profile_id)
            label = ('LUT ' if kind == 'lut' else '声音 ') + key
            self.slot_tree.insert('', 'end', iid=target,
                                  values=(label, target, item.name if item else '默认'))
            self.slot_rows[target] = (kind, key)
        for item in self.loadout.inventory:
            self.file_tree.insert('', 'end', iid=item.id,
                                  values=('LUT' if item.kind == 'lut' else '声音',
                                          item.name, item.file))
        self.res_status.configure(text=self.loadout.summary(self.profile_id)['text'])

    def _selected_slot(self):
        sel = self.slot_tree.selection()
        if not sel:
            messagebox.showinfo('应用替换',
                                '替换未执行。未选择目标文件。请先在左侧选择目标文件。',
                                parent=self.root)
            return None
        return self.slot_rows.get(sel[0])

    def _selected_file(self):
        sel = self.file_tree.selection()
        if not sel:
            messagebox.showinfo('应用替换',
                                '替换未执行。未选择自定义文件。请先在右侧选择文件。',
                                parent=self.root)
            return None
        return next((i for i in self.loadout.inventory if i.id == sel[0]), None)

    def _import_asset(self):
        if not self.loadout:
            return
        path = filedialog.askopenfilename(
            title='导入文件',
            filetypes=[('LUT / 声音', '*.WL3 *.WL3L *.cube *.WAV'), ('所有文件', '*.*')])
        if not path:
            return
        name = simpledialog.askstring('命名', '文件显示名称：',
                                      initialvalue=Path(path).stem, parent=self.root)
        if name is None:
            return
        try:
            item = self.loadout.import_asset(path, name=name)
        except (loadout_mod.LoadoutError, OSError) as e:
            messagebox.showerror('导入未完成', '%s\n请检查文件格式后重试。' % e, parent=self.root)
            self.log('ERR', '导入未完成：%s' % e)
            return
        self.refresh_resources()
        self.log('OK', '已导入%s：%s' % ('LUT' if item.kind == 'lut' else '声音', item.name))

    def _apply_asset(self):
        if not self.loadout:
            return
        slot = self._selected_slot()
        item = self._selected_file()
        if not slot or not item:
            return
        kind, key = slot
        if item.kind != kind:
            messagebox.showerror('替换未完成', '替换未执行。所选文件类型与目标文件类型不一致。请选择同类型文件。',
                                 parent=self.root)
            return
        try:
            self.loadout.equip(kind, key, item.id, self.profile_id)
        except loadout_mod.LoadoutError as e:
            messagebox.showerror('替换未完成', '%s\n请检查文件格式或当前配置。' % e,
                                 parent=self.root)
            self.log('ERR', '替换未完成：%s' % e)
            return
        self.refresh_resources()
        self.log('OK', '目标文件 %s %s 已替换为 %s' % (
            'LUT' if kind == 'lut' else '声音', key, item.name))
        if kind == 'sound':
            self.log('INFO', '相机 扩展功能 → 快门声音 → 类型选 %s' % key)

    def _restore_slot(self):
        if not self.loadout:
            return
        slot = self._selected_slot()
        if not slot:
            return
        kind, key = slot
        try:
            self.loadout.unequip(kind, key, self.profile_id)
        except loadout_mod.LoadoutError as e:
            messagebox.showinfo('恢复默认', str(e), parent=self.root)
            return
        self.refresh_resources()
        self.log('INFO', '目标文件 %s %s 已恢复默认' % (
            'LUT' if kind == 'lut' else '声音', key))

    def _preview_asset(self):
        if not self.loadout:
            return
        item = self._selected_file()
        if not item:
            return
        if item.kind != 'sound':
            messagebox.showinfo('试听', '试听未执行。所选文件不是声音文件。请选择 WAV 文件。', parent=self.root)
            return
        if winsound is None:
            messagebox.showerror('试听未完成', '当前系统不支持 winsound。', parent=self.root)
            return
        try:
            winsound.PlaySound(str(self.loadout.preview_path(item.id)), winsound.SND_FILENAME)
        except (OSError, RuntimeError) as e:
            messagebox.showerror('试听未完成', '%s\n请检查 WAV 文件是否完整。' % e, parent=self.root)

    def _show_resources(self):
        self.nb.select(self.tab_resources)
        self.refresh_resources()

    # ---------------- state ----------------
    def _set_step(self, step):
        self.step = step
        for i, lab in enumerate(self.step_labels):
            n = i + 1
            if n < step:
                lab.configure(text='✓ ' + self.step_texts[i], style='StepDone.TLabel')
            elif n == step:
                lab.configure(text=self.step_texts[i], style='StepActive.TLabel')
            else:
                lab.configure(text=self.step_texts[i], style='Step.TLabel')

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
            self.title.configure(text='检测原厂固件')
            self.desc.configure(text='正在核对文件大小和 SHA-256。')
            self.main_btn.configure(text='检测中', state='disabled')
            self.main_command = lambda: None
            self._show_progress()
            self._set_step(2)
            return
        if not self.source_info:
            self.title.configure(text='检测原厂固件')
            self.desc.configure(text='原厂固件未通过校验。请重新导入官方 C 1.50 文件后检测。')
            self.main_btn.configure(text='重新检测', state='normal')
            self.main_command = lambda: self._check_source(True)
            self._hide_progress()
            self._set_step(2)
            return
        if self.completed and self.last_output:
            self.title.configure(text='文件已生成')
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
            self.progress.pack(fill='x', pady=(0, 8))
        self.progress.start()

    def _hide_progress(self):
        self.progress.stop()
        self.progress.pack_forget()

    def _main_action(self):
        if self.main_command:
            self.main_command()

    # ---------------- source ----------------
    def _choose_source(self):
        path = filedialog.askopenfilename(
            title='导入原厂固件',
            filetypes=[('尼康固件', '*.bin *.BIN'), ('所有文件', '*.*')])
        if path:
            self.source_var.set(path)
            self.log('INFO', '已导入原厂固件：%s' % path)

    def _choose_out(self):
        path = filedialog.askdirectory(title='选择输出位置')
        if path:
            self.out_var.set(path)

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
        self.log('INFO', '开始检测原厂固件')

        def work():
            self.check_queue.put((token, core.check_compatibility(source, self.profile_id)))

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
            self.fw_label.configure(text='固件：%s' % info['target_version'])
            profile = core.get_profile(self.profile_id)
            self.card_label.configure(text='卡模块：%.1f KB' % (profile['card']['size'] / 1024))
            self.log('OK', '检测通过：%s / %s' % (info['profile_label'], info['target_version']))
            for warning in info['warnings']:
                self.log('WARN', warning)
        else:
            self.source_info = None
            self.fw_label.configure(text='固件：未检测')
            self.card_label.configure(text='卡模块：未检测')
            self.log('ERR', result['message'].splitlines()[0])
        self._refresh_main()

    def _profile_changed(self, _event=None):
        label = self.profile_var.get()
        for p in self.profiles:
            if p['label'] == label:
                self.profile_id = p['id']
                self.source_info = None
                self.completed = False
                self.refresh_resources()
                self.log('INFO', '切换配置：%s' % label)
                self._check_source(True)
                return

    # ---------------- operations ----------------
    def _do_card(self):
        if not self.source_info:
            self.log('WARN', '原厂固件未通过检测。请先导入 Z_5_0150.bin 后检测。')
            return
        out = self.out_var.get().strip()
        if not out:
            self.log('WARN', '未选择输出位置。请选择输出文件夹后重试。')
            return
        include_lut = self.opt_lut_var.get()
        include_np3 = self.opt_np3_var.get()
        include_sounds = self.opt_sounds_var.get()
        pid = self.profile_id
        if self.loadout:
            self.log('INFO', self.loadout.summary(pid)['text'])
        self.busy = True
        self.completed = False
        self._refresh_main()
        self.runner = TaskRunner(self.root, lambda log: core.build_card_only(
            out, include_lut, include_np3, include_sounds, log, pid,
            loadout=self.loadout), self._build_done, self)
        self.runner.start()

    def _do_build(self):
        if not self.source_info:
            self.log('WARN', '原厂固件未通过检测。请先导入 Z_5_0150.bin 后检测。')
            return
        out = self.out_var.get().strip()
        if not out:
            self.log('WARN', '未选择输出位置。请选择输出文件夹后重试。')
            return
        if not messagebox.askyesno(
                '生成固件和卡模块',
                '将生成固件、回原厂固件和卡模块到新的输出文件夹。\n'
                '已有文件不会被覆盖。继续？', parent=self.root):
            return
        include_lut = self.opt_lut_var.get()
        include_np3 = self.opt_np3_var.get()
        include_sounds = self.opt_sounds_var.get()
        source = self.source_var.get().strip()
        pid = self.profile_id
        self.busy = True
        self.completed = False
        self._refresh_main()
        self.runner = TaskRunner(self.root, lambda log: core.build_all(
            source, out, include_lut, include_np3, include_sounds, log, pid,
            loadout=self.loadout), self._build_done, self)
        self.runner.start()

    def _do_restore(self):
        if not self.source_info:
            self.log('WARN', '原厂固件未通过检测。请先导入 Z_5_0150.bin 后检测。')
            return
        out = self.out_var.get().strip()
        if not out:
            self.log('WARN', '未选择输出位置。请选择输出文件夹后重试。')
            return
        if not messagebox.askyesno(
                '生成回原厂固件',
                '将生成只含原厂 MAIN 的 EG165050.BIN。\n'
                '写入会覆盖相机 MAIN。请先备份卡上 Z5APP.BIN。\n继续？', parent=self.root):
            return
        source = self.source_var.get().strip()
        pid = self.profile_id
        self.busy = True
        self.completed = False
        self._refresh_main()
        self.runner = TaskRunner(self.root, lambda log: core.build_restore_only(
            source, out, log, pid), self._build_done, self)
        self.runner.start()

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

    def _toggle_advanced(self):
        if self.advanced.winfo_manager():
            self.advanced.pack_forget()
        else:
            self.advanced.pack(fill='x', pady=(8, 0))

    def _open_last(self):
        if self.last_output and Path(self.last_output).exists():
            if os.name == 'nt':
                os.startfile(self.last_output)
        else:
            self.log('WARN', '没有可打开的输出文件夹。请先生成卡模块。')

    # ---------------- misc ----------------
    def log(self, level, message):
        if hasattr(self, 'logview'):
            self.logview.add(level, message)

    def _open_doc(self, name):
        rel = core.DOC_PATHS.get(name)
        path = (core.ROOT_DIR / name) if rel is None else (core.DOCS_DIR / rel)
        if path.exists() and os.name == 'nt':
            os.startfile(path)
        else:
            self.log('ERR', '文档不存在：%s' % name)

    def _open_settings(self):
        win = tk.Toplevel(self.root)
        win.title('设置')
        win.configure(bg=theme.color('bg'))
        win.geometry('520x340')
        win.transient(self.root)
        ttk.Label(win, text='设置', style='Title.TLabel').pack(anchor='w', padx=20, pady=(16, 8))
        ttk.Label(win, text='应用数据目录', style='Card.TLabel').pack(anchor='w', padx=20)
        ttk.Label(win, text=str(self.loadout.root) if self.loadout else '未加载',
                  style='CardMuted.TLabel', wraplength=460).pack(fill='x', padx=20, pady=(4, 12))
        ttk.Button(win, text='打开数据目录', style='Secondary.TButton',
                   command=lambda: os.startfile(self.loadout.root) if self.loadout else None
                   ).pack(anchor='w', padx=20)
        ttk.Label(win, text='冷色主题，无第三方 UI 库。', style='CardMuted.TLabel').pack(
            anchor='w', padx=20, pady=(12, 0))
        ttk.Button(win, text='关闭', style='Secondary.TButton',
                   command=win.destroy).pack(anchor='e', padx=20, pady=16)

    def _close(self):
        if self.busy:
            if not messagebox.askyesno('退出', '生成任务仍在运行。确定退出？', parent=self.root):
                return
        self.root.destroy()

    # ---------------- keyboard/palette ----------------
    def _bind_keys(self):
        self.root.bind('<Control-k>', lambda _e: Palette(self))
        self.root.bind('<Control-o>', lambda _e: self._choose_source())
        self.root.bind('<F5>', lambda _e: self._check_source(True))
        self.root.bind('<Return>', lambda _e: self._main_action())
        self.source_var.trace_add('write', lambda *_a: self._schedule_check())

    def palette_commands(self):
        return [
            ('导入原厂固件', 'Ctrl+O', self._choose_source),
            ('重新检测原厂固件', 'F5', lambda: self._check_source(True)),
            ('生成卡模块', 'Enter', self._do_card),
            ('生成固件和卡模块', '', self._do_build),
            ('生成回原厂固件', '', self._do_restore),
            ('管理自定义资源', '', self._show_resources),
            ('高级操作', '', self._toggle_advanced),
            ('打开设置', '', self._open_settings),
            ('打开写入教程', '', lambda: self._open_doc('FLASH-GUIDE.md')),
            ('打开风险说明', '', lambda: self._open_doc('RISK.md')),
            ('查看同步状态', '', lambda: self._open_doc('SYNC_STATUS.md')),
            ('打开输出文件夹', '', self._open_last),
        ]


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


def run_gui():
    dpi = theme.enable_dpi_awareness()
    root = tk.Tk()
    theme.init(root, dpi)
    App(root)
    root.mainloop()
    return 0
