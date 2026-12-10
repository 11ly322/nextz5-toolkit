# -*- coding: utf-8 -*-
"""Native Tkinter GUI for NextZ5 Toolkit.

Three-zone layout: status band, context-sensitive operation cards + parameter
panel, event timeline.  No local HTTP server, no browser, no HTML.
"""
from __future__ import annotations

import os
import queue
import shutil
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

from . import core, loadout as loadout_mod

try:
    import winsound
except ImportError:  # non-Windows source runs
    winsound = None

try:  # optional native Tk drag-and-drop extension
    from tkinterdnd2 import DND_FILES, TkinterDnD
    _DND = True
except Exception:  # noqa: BLE001
    DND_FILES = None
    TkinterDnD = None
    _DND = False

APP_TITLE = 'NextZ5 Toolkit'
RISK_LINE = '实验性工具 · 刷机有风险 · 只在自备 Z 5 上操作'

THEMES = {
    'light': {
        'bg': '#f3f5f9', 'panel': '#ffffff', 'card': '#ffffff', 'card_hover': '#f8fafc',
        'text': '#172033', 'muted': '#667085', 'line': '#e2e8f0', 'accent': '#2563eb',
        'accent_hover': '#1d4ed8', 'accent_text': '#ffffff', 'ok': '#15803d',
        'warn': '#b45309', 'err': '#b91c1c', 'log_bg': '#fbfcfe', 'chip': '#eef2ff',
        'chip_on': '#dbeafe', 'progress': '#2563eb', 'trough': '#e2e8f0',
    },
    'dark': {
        'bg': '#0e141c', 'panel': '#151d28', 'card': '#1a2432', 'card_hover': '#202c3d',
        'text': '#e6edf7', 'muted': '#93a4ba', 'line': '#2a394c', 'accent': '#5b9dff',
        'accent_hover': '#78b1ff', 'accent_text': '#08111d', 'ok': '#4ade80',
        'warn': '#fbbf24', 'err': '#f87171', 'log_bg': '#0b1119', 'chip': '#1e2b3d',
        'chip_on': '#243b5c', 'progress': '#5b9dff', 'trough': '#223044',
    },
}


def system_theme():
    if os.name != 'nt':
        return 'dark'
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r'Software\Microsoft\Windows\CurrentVersion\Themes\Personalize') as key:
            value, _ = winreg.QueryValueEx(key, 'AppsUseLightTheme')
            return 'light' if value else 'dark'
    except OSError:
        return 'light'


def open_path(path):
    path = str(path)
    try:
        if os.name == 'nt':
            os.startfile(path)  # noqa: S606 - opening a local file/folder is intended
        elif sys.platform == 'darwin':
            os.system('open "%s"' % path)
        else:
            os.system('xdg-open "%s"' % path)
    except OSError:
        pass


def read_doc(name, fallback=''):
    try:
        return (core.DOCS_DIR / name).read_text(encoding='utf-8-sig')
    except OSError:
        return fallback


class Pill(tk.Label):
    def __init__(self, parent, text, tone='muted'):
        super().__init__(parent, text=text, anchor='w', padx=10, pady=4,
                         font=('Microsoft YaHei UI', 9))
        self.tone = tone
        self.refresh()

    def set(self, text, tone=None):
        self.configure(text=text)
        if tone:
            self.tone = tone
        self.refresh()

    def refresh(self):
        c = THEMES[getattr(self.winfo_toplevel(), 'theme_name', 'light')]
        bg = {'ok': c['ok'], 'warn': c['warn'], 'err': c['err'],
              'accent': c['accent'], 'muted': c['chip']}.get(self.tone, c['chip'])
        fg = c['accent_text'] if self.tone in ('ok', 'warn', 'err', 'accent') else c['text']
        self.configure(bg=bg, fg=fg)


class EventLog(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent, style='TFrame')
        head = ttk.Frame(self, style='TFrame')
        head.pack(fill='x')
        ttk.Label(head, text='事件流', style='Section.TLabel').pack(side='left')
        ttk.Button(head, text='清空', style='Ghost.TButton', command=self.clear).pack(side='right')
        self.text = tk.Text(self, height=7, wrap='word', relief='flat', borderwidth=0,
                            font=('Consolas', 9), padx=10, pady=6)
        scroll = ttk.Scrollbar(self, orient='vertical', command=self.text.yview)
        self.text.configure(yscrollcommand=scroll.set, state='disabled')
        self.text.pack(side='left', fill='both', expand=True)
        scroll.pack(side='right', fill='y')
        self._tags()

    def _tags(self):
        c = THEMES[getattr(self.winfo_toplevel(), 'theme_name', 'light')]
        self.text.configure(bg=c['log_bg'], fg=c['text'], insertbackground=c['text'])
        self.text.tag_configure('time', foreground=c['muted'])
        self.text.tag_configure('ok', foreground=c['ok'])
        self.text.tag_configure('warn', foreground=c['warn'])
        self.text.tag_configure('err', foreground=c['err'])
        self.text.tag_configure('info', foreground=c['accent'])

    def add(self, message, level='info'):
        icon = {'ok': '●', 'warn': '▲', 'err': '■', 'info': '·'}.get(level, '·')
        self.text.configure(state='normal')
        self.text.insert('end', '%s  ' % __import__('datetime').datetime.now().strftime('%H:%M:%S'), 'time')
        self.text.insert('end', icon + '  ', level)
        self.text.insert('end', str(message) + '\n')
        self.text.see('end')
        self.text.configure(state='disabled')

    def clear(self):
        self.text.configure(state='normal')
        self.text.delete('1.0', 'end')
        self.text.configure(state='disabled')

    def refresh_theme(self):
        self._tags()


class OperationCard(ttk.Frame):
    def __init__(self, parent, title, description, button, command):
        super().__init__(parent, style='Card.TFrame', padding=(14, 12))
        self.columnconfigure(0, weight=1)
        self.title = ttk.Label(self, text=title, style='CardTitle.TLabel')
        self.title.grid(row=0, column=0, sticky='w')
        self.desc = ttk.Label(self, text=description, style='CardMuted.TLabel', wraplength=560,
                              justify='left')
        self.desc.grid(row=1, column=0, sticky='w', pady=(4, 8))
        self.note = ttk.Label(self, text='', style='Muted.TLabel')
        self.note.grid(row=2, column=0, sticky='w')
        self.button = ttk.Button(self, text=button, style='Accent.TButton', command=command)
        self.button.grid(row=2, column=1, sticky='e')

    def set_state(self, enabled, note=''):
        self.note.configure(text=note)
        self.button.configure(state='normal' if enabled else 'disabled')


class Palette(tk.Toplevel):
    def __init__(self, app):
        super().__init__(app.root)
        self.app = app
        self.title('命令面板')
        self.transient(app.root)
        self.resizable(False, False)
        self.geometry('560x380+%d+%d' % (app.root.winfo_rootx() + 180, app.root.winfo_rooty() + 140))
        c = app.colors
        self.configure(bg=c['panel'])
        self.entry_var = tk.StringVar()
        self.entry = tk.Entry(self, textvariable=self.entry_var, font=('Microsoft YaHei UI', 12),
                              relief='flat', bg=c['card'], fg=c['text'], insertbackground=c['text'])
        self.entry.pack(fill='x', padx=14, pady=(14, 8), ipady=6)
        self.listbox = tk.Listbox(self, font=('Microsoft YaHei UI', 10), relief='flat',
                                  bg=c['card'], fg=c['text'], selectbackground=c['accent'],
                                  selectforeground=c['accent_text'], activestyle='none')
        self.listbox.pack(fill='both', expand=True, padx=14, pady=(0, 14))
        self.commands = []
        self.filtered = []
        self.entry_var.trace_add('write', lambda *_args: self._filter())
        self.entry.bind('<Return>', lambda _e: self._run())
        self.entry.bind('<Down>', lambda _e: self._move(1))
        self.entry.bind('<Up>', lambda _e: self._move(-1))
        self.bind('<Escape>', lambda _e: self.destroy())
        self.listbox.bind('<Double-Button-1>', lambda _e: self._run())
        self._load()
        self.grab_set()
        self.entry.focus_set()

    def _load(self):
        self.commands = self.app.palette_commands()
        self._filter()

    def _filter(self):
        q = self.entry_var.get().strip().lower()
        self.filtered = [c for c in self.commands if q in (c[0] + ' ' + c[1]).lower()] if q else list(self.commands)
        self.listbox.delete(0, 'end')
        for label, hint, _func in self.filtered:
            self.listbox.insert('end', ('  %-28s  %s' % (label, hint)).rstrip())
        if self.filtered:
            self.listbox.selection_set(0)
            self.listbox.activate(0)

    def _move(self, delta):
        if not self.filtered:
            return
        cur = self.listbox.curselection()
        idx = (cur[0] if cur else 0) + delta
        idx = max(0, min(len(self.filtered) - 1, idx))
        self.listbox.selection_clear(0, 'end')
        self.listbox.selection_set(idx)
        self.listbox.activate(idx)
        self.listbox.see(idx)

    def _run(self):
        cur = self.listbox.curselection()
        if not cur:
            return
        func = self.filtered[cur[0]][2]
        self.destroy()
        self.app.root.after(10, func)


class LoadoutPanel(ttk.Frame):
    """Inventory + equipment slots inside the card-generation card."""

    def __init__(self, parent, app):
        super().__init__(parent, style='Card.TFrame', padding=(12, 10))
        self.app = app
        self.loadout = app.loadout
        self.profile_id = app.profile_id
        self.slots = []
        self.inventory_rows = []
        c = app.colors
        self.columnconfigure(0, weight=1)
        self.columnconfigure(1, weight=1)
        ttk.Label(self, text='不选则使用内置资源，选了则替换对应槽位。\n'
                            '声音槽位 1..5 对应相机“快门声音”类型 1..5；LUT 槽位随当前配置。',
                  style='CardMuted.TLabel').grid(row=0, column=0, columnspan=2, sticky='w', pady=(0, 8))
        self.summary_label = ttk.Label(self, text='', style='CardMuted.TLabel')
        self.summary_label.grid(row=0, column=1, sticky='e', pady=(0, 8))

        left = ttk.Frame(self, style='Card.TFrame')
        right = ttk.Frame(self, style='Card.TFrame')
        left.grid(row=1, column=0, sticky='nsew', padx=(0, 10))
        right.grid(row=1, column=1, sticky='nsew')
        ttk.Label(left, text='槽位', style='CardTitle.TLabel').pack(anchor='w')
        ttk.Label(right, text='背包', style='CardTitle.TLabel').pack(anchor='w')

        slot_frame = ttk.Frame(left, style='Card.TFrame')
        slot_frame.pack(fill='both', expand=True, pady=(4, 6))
        self.slot_list = tk.Listbox(slot_frame, height=15, exportselection=False, relief='flat',
                                    borderwidth=0, font=('Microsoft YaHei UI', 9),
                                    bg=c['log_bg'], fg=c['text'],
                                    selectbackground=c['accent'], selectforeground=c['accent_text'])
        slot_scroll = ttk.Scrollbar(slot_frame, orient='vertical', command=self.slot_list.yview)
        self.slot_list.configure(yscrollcommand=slot_scroll.set)
        self.slot_list.pack(side='left', fill='both', expand=True)
        slot_scroll.pack(side='right', fill='y')

        inv_frame = ttk.Frame(right, style='Card.TFrame')
        inv_frame.pack(fill='both', expand=True, pady=(4, 6))
        self.inv_list = tk.Listbox(inv_frame, height=15, exportselection=False, relief='flat',
                                   borderwidth=0, font=('Microsoft YaHei UI', 9),
                                   bg=c['log_bg'], fg=c['text'],
                                   selectbackground=c['accent'], selectforeground=c['accent_text'])
        inv_scroll = ttk.Scrollbar(inv_frame, orient='vertical', command=self.inv_list.yview)
        self.inv_list.configure(yscrollcommand=inv_scroll.set)
        self.inv_list.pack(side='left', fill='both', expand=True)
        inv_scroll.pack(side='right', fill='y')
        self.inv_list.bind('<Double-Button-1>', lambda _e: self._equip())

        slot_btns = ttk.Frame(left, style='Card.TFrame')
        slot_btns.pack(fill='x')
        ttk.Button(slot_btns, text='卸下（恢复默认）', style='Ghost.TButton',
                   command=self._unequip).pack(side='left')
        ttk.Button(slot_btns, text='全部恢复默认', style='Ghost.TButton',
                   command=self._reset).pack(side='right')
        inv_btns = ttk.Frame(right, style='Card.TFrame')
        inv_btns.pack(fill='x')
        ttk.Button(inv_btns, text='导入到背包…', style='Ghost.TButton',
                   command=self._import).pack(side='left')
        ttk.Button(inv_btns, text='装备到选中槽位', style='Accent.TButton',
                   command=self._equip).pack(side='left', padx=6)
        ttk.Button(inv_btns, text='试听', style='Ghost.TButton',
                   command=self._preview).pack(side='left')
        self.refresh()

    def refresh(self):
        self._refresh_slots()
        self._refresh_inventory()
        if self.loadout:
            self.summary_label.configure(text=self.loadout.summary(self.profile_id)['text'])

    def _refresh_slots(self):
        selected = self.slot_list.curselection()
        self.slot_list.delete(0, 'end')
        self.slots = []
        for key in loadout_mod.Loadout.lut_slot_keys(self.profile_id):
            self.slots.append(('lut', key))
            item = self.loadout.equipped('lut', key)
            self.slot_list.insert('end', 'LUT %-2s  ·  %s' % (key, item.name if item else '默认'))
        for key in loadout_mod.Loadout.sound_slot_keys(self.profile_id):
            self.slots.append(('sound', key))
            item = self.loadout.equipped('sound', key)
            self.slot_list.insert('end', '声音 %-2s  ·  %s' % (key, item.name if item else '默认'))
        if selected and selected[0] < self.slot_list.size():
            self.slot_list.selection_set(selected[0])

    def _refresh_inventory(self):
        selected = self.inv_list.curselection()
        old_id = self.inventory_rows[selected[0]].id if selected and selected[0] < len(self.inventory_rows) else None
        self.inv_list.delete(0, 'end')
        self.inventory_rows = []
        for item in self.loadout.inventory:
            self.inventory_rows.append(item)
            kind = 'LUT' if item.kind == 'lut' else '声音'
            self.inv_list.insert('end', '%s | %s' % (kind, item.name))
        if old_id:
            for i, item in enumerate(self.inventory_rows):
                if item.id == old_id:
                    self.inv_list.selection_set(i)
                    break

    def _selected_slot(self):
        cur = self.slot_list.curselection()
        if not cur:
            messagebox.showinfo('自定义装备', '先在左侧选择一个槽位。', parent=self)
            return None
        return self.slots[cur[0]]

    def _selected_item(self):
        cur = self.inv_list.curselection()
        if not cur:
            messagebox.showinfo('自定义装备', '先在右侧选择一个背包项。', parent=self)
            return None
        return self.inventory_rows[cur[0]]

    def _import(self):
        path = filedialog.askopenfilename(
            title='导入自定义 LUT 或快门声音',
            filetypes=[('LUT / 声音', '*.WL3 *.WL3L *.cube *.WAV'),
                       ('LUT', '*.WL3 *.WL3L *.cube'), ('WAV', '*.WAV'), ('所有文件', '*.*')])
        if not path:
            return
        stem = Path(path).stem
        name = simpledialog.askstring('命名', '背包里显示的名称：', initialvalue=stem, parent=self)
        if name is None:
            return
        try:
            item = self.loadout.import_asset(path, name=name)
        except (loadout_mod.LoadoutError, OSError) as e:
            messagebox.showerror('导入失败', str(e), parent=self)
            self.app._log.add('导入失败：%s' % e, 'err')
            return
        self.refresh()
        self.app._log.add('背包已导入 %s：%s' % ('LUT' if item.kind == 'lut' else '声音', item.name), 'ok')

    def _equip(self):
        slot = self._selected_slot()
        item = self._selected_item()
        if not slot or not item:
            return
        kind, key = slot
        if item.kind != kind:
            messagebox.showerror('装备失败', '背包项类型和槽位不匹配。', parent=self)
            return
        try:
            self.loadout.equip(kind, key, item.id, self.profile_id)
        except loadout_mod.LoadoutError as e:
            messagebox.showerror('装备失败', str(e), parent=self)
            self.app._log.add('装备失败：%s' % e, 'err')
            return
        self.refresh()
        label = 'LUT' if kind == 'lut' else '声音'
        self.app._log.add('槽位 %s %s 已装备 %s' % (label, key, item.name), 'ok')
        if kind == 'sound':
            self.app._log.add('提示：相机 扩展功能 → 快门声音 → 类型选 %s' % key, 'info')

    def _unequip(self):
        slot = self._selected_slot()
        if not slot:
            return
        kind, key = slot
        try:
            self.loadout.unequip(kind, key)
        except loadout_mod.LoadoutError as e:
            messagebox.showinfo('卸下', str(e), parent=self)
            return
        self.refresh()
        label = 'LUT' if kind == 'lut' else '声音'
        self.app._log.add('槽位 %s %s 已恢复默认' % (label, key), 'info')

    def _preview(self):
        item = self._selected_item()
        if not item:
            return
        if item.kind != 'sound':
            messagebox.showinfo('试听', '只有声音背包项可以试听。', parent=self)
            return
        if winsound is None:
            messagebox.showerror('试听', '当前系统不支持 winsound。', parent=self)
            return
        try:
            winsound.PlaySound(str(self.loadout.preview_path(item.id)), winsound.SND_FILENAME)
        except (OSError, RuntimeError) as e:
            messagebox.showerror('试听失败', str(e), parent=self)

    def _reset(self):
        if not messagebox.askyesno('恢复默认', '清空所有 LUT/声音槽位？背包不会删除。', parent=self):
            return
        self.loadout.reset_slots()
        self.refresh()
        self.app._log.add('所有自定义槽位已恢复默认', 'info')

    def set_profile(self, profile_id):
        self.profile_id = profile_id
        self.refresh()

    def apply_theme(self):
        c = self.app.colors
        for box in (self.slot_list, self.inv_list):
            box.configure(bg=c['log_bg'], fg=c['text'],
                          selectbackground=c['accent'], selectforeground=c['accent_text'])


class App:
    def __init__(self, root):
        self.root = root
        self.root.theme_name = system_theme()
        self.colors = THEMES[self.root.theme_name]
        self.root.title('%s %s' % (APP_TITLE, core.VERSION))
        self.root.geometry('1120x760')
        self.root.minsize(900, 620)
        self.root.configure(bg=self.colors['bg'])
        self.busy = False
        self.source_info = None
        self.last_output = None
        self._check_token = 0
        self._check_after = None
        self.check_queue = queue.Queue()
        self._stacked = None
        self.profiles = core.list_profiles()
        self.profile_id = self.profiles[0]['id']
        self.profile_vars = {}
        self.loadout = None
        self.loadout_error = None
        try:
            self.loadout = loadout_mod.Loadout()
        except loadout_mod.LoadoutError as e:
            self.loadout_error = str(e)
        self._style()
        self._build_ui()
        self._bind_keys()
        self._apply_theme()
        self._log.add('就绪。' + RISK_LINE, 'warn')
        self._log.add('当前配置：%s' % core.get_profile(self.profile_id)['label'], 'info')
        if self.loadout_error:
            self._log.add('自定义配装未加载：%s' % self.loadout_error, 'err')
        else:
            self._log.add('自定义配装：%s' % self.loadout.path, 'info')
        self.root.protocol('WM_DELETE_WINDOW', self._close)
        self.root.after(100, self._poll_check)
        self.root.after(300, self._update_disk)
        self._refresh_cards()

    # ---------------- style ----------------
    def _style(self):
        self.style = ttk.Style(self.root)
        try:
            self.style.theme_use('clam')
        except tk.TclError:
            pass

    def _apply_theme(self):
        c = self.colors
        self.root.configure(bg=c['bg'])
        s = self.style
        s.configure('TFrame', background=c['bg'])
        s.configure('Panel.TFrame', background=c['panel'])
        s.configure('Card.TFrame', background=c['card'], relief='flat')
        s.configure('TLabel', background=c['bg'], foreground=c['text'], font=('Microsoft YaHei UI', 9))
        s.configure('Muted.TLabel', background=c['bg'], foreground=c['muted'])
        s.configure('Panel.TLabel', background=c['panel'], foreground=c['text'])
        s.configure('PanelMuted.TLabel', background=c['panel'], foreground=c['muted'])
        s.configure('CardTitle.TLabel', background=c['card'], foreground=c['text'],
                    font=('Microsoft YaHei UI', 11, 'bold'))
        s.configure('CardMuted.TLabel', background=c['card'], foreground=c['muted'])
        s.configure('Section.TLabel', background=c['bg'], foreground=c['text'],
                    font=('Microsoft YaHei UI', 10, 'bold'))
        s.configure('Title.TLabel', background=c['bg'], foreground=c['text'],
                    font=('Microsoft YaHei UI', 16, 'bold'))
        s.configure('Sub.TLabel', background=c['bg'], foreground=c['muted'])
        s.configure('TEntry', fieldbackground=c['card'], foreground=c['text'],
                    insertcolor=c['text'], bordercolor=c['line'], lightcolor=c['line'], darkcolor=c['line'])
        s.configure('TButton', background=c['chip'], foreground=c['text'], borderwidth=0,
                    padding=(10, 6), focusthickness=0)
        s.map('TButton', background=[('active', c['line'])])
        s.configure('Accent.TButton', background=c['accent'], foreground=c['accent_text'],
                    borderwidth=0, padding=(14, 8), font=('Microsoft YaHei UI', 9, 'bold'))
        s.map('Accent.TButton', background=[('active', c['accent_hover']),
                                            ('disabled', c['line'])],
              foreground=[('disabled', c['muted'])])
        s.configure('Ghost.TButton', background=c['panel'], foreground=c['muted'], borderwidth=0,
                    padding=(8, 4))
        s.map('Ghost.TButton', background=[('active', c['line'])])
        s.configure('Chip.TCheckbutton', background=c['card'], foreground=c['text'],
                    indicatorcolor=c['chip'], padding=(8, 4))
        s.map('Chip.TCheckbutton', background=[('active', c['card_hover'])],
              indicatorcolor=[('selected', c['accent'])])
        s.configure('Horizontal.TProgressbar', troughcolor=c['trough'], background=c['progress'],
                    borderwidth=0, thickness=6)
        self._log.refresh_theme()
        for pill in getattr(self, '_pills', []):
            pill.refresh()
        if hasattr(self, 'top'):
            self.top.configure(bg=c['panel'])
        for widget in getattr(self, '_panel_widgets', []):
            try:
                widget.configure(bg=c['panel'])
            except tk.TclError:
                pass
        for label in getattr(self, '_top_text_labels', []):
            label.configure(bg=c['panel'])
            label.configure(fg=c['muted'] if label.cget('font') and 'bold' not in str(label.cget('font')) else c['text'])
        for button in (getattr(self, 'theme_btn', None), getattr(self, 'cmd_btn', None)):
            if button:
                button.configure(bg=c['chip'], fg=c['text'], activebackground=c['line'],
                                 activeforeground=c['text'])
        if hasattr(self, 'params'):
            self.params.configure(style='Panel.TFrame')
        if hasattr(self, 'bottom'):
            self.bottom.configure(style='Panel.TFrame')
        if getattr(self, 'loadout_panel', None):
            self.loadout_panel.apply_theme()
        self._update_profile_chips()

    # ---------------- layout ----------------
    def _build_ui(self):
        self.top = tk.Frame(self.root, bg=self.colors['panel'])
        self.top.pack(fill='x', padx=14, pady=(12, 0))
        self.middle = ttk.Frame(self.root, style='TFrame')
        self.middle.pack(fill='both', expand=True, padx=14, pady=10)
        self.bottom = ttk.Frame(self.root, style='Panel.TFrame', padding=(12, 8))
        self.bottom.pack(fill='x', padx=14, pady=(0, 12))
        self._build_top()
        self._build_middle()
        self._log = EventLog(self.bottom)
        self._log.pack(fill='x')
        self.middle.bind('<Configure>', self._on_middle_resize)

    def _build_top(self):
        self._panel_widgets = []
        self._top_text_labels = []
        row = tk.Frame(self.top, bg=self.colors['panel'])
        row.pack(fill='x', padx=14, pady=(10, 4))
        left = tk.Frame(row, bg=self.colors['panel'])
        left.pack(side='left', fill='x', expand=True)
        title = tk.Label(left, text=APP_TITLE, bg=self.colors['panel'], fg=self.colors['text'],
                         font=('Microsoft YaHei UI', 17, 'bold'))
        title.pack(anchor='w')
        sub = tk.Label(left, text='原生 Tkinter · 离线文件工具 · 无本地 HTTP 服务', bg=self.colors['panel'],
                       fg=self.colors['muted'], font=('Microsoft YaHei UI', 9))
        sub.pack(anchor='w')
        self._top_text_labels.extend([title, sub])
        right = tk.Frame(row, bg=self.colors['panel'])
        right.pack(side='right')
        self.theme_btn = tk.Button(right, text='浅色' if self.root.theme_name == 'dark' else '深色',
                                   command=self._toggle_theme, relief='flat', borderwidth=0,
                                   bg=self.colors['chip'], fg=self.colors['text'],
                                   font=('Microsoft YaHei UI', 9), padx=10, pady=4)
        self.theme_btn.pack(side='right', padx=(6, 0))
        self.cmd_btn = tk.Button(right, text='命令面板  Ctrl+K', command=self._open_palette, relief='flat',
                                 borderwidth=0, bg=self.colors['chip'], fg=self.colors['text'],
                                 font=('Microsoft YaHei UI', 9), padx=10, pady=4)
        self.cmd_btn.pack(side='right')
        self._panel_widgets.extend([row, left, right])
        pills = tk.Frame(self.top, bg=self.colors['panel'])
        pills.pack(fill='x', padx=14, pady=(2, 10))
        self._panel_widgets.append(pills)
        self.device_pill = Pill(pills, '设备：未连接（离线）', 'muted')
        self.source_pill = Pill(pills, '原厂包：未选择', 'muted')
        self.profile_pill = Pill(pills, '配置：主线 B113', 'accent')
        self.target_pill = Pill(pills, '目标：待校验', 'muted')
        self.disk_pill = Pill(pills, '磁盘：—', 'muted')
        self.task_pill = Pill(pills, '任务：就绪', 'muted')
        self._pills = [self.device_pill, self.source_pill, self.profile_pill,
                       self.target_pill, self.disk_pill, self.task_pill]
        for pill in self._pills:
            pill.pack(side='left', padx=(0, 6))
        self.progress = ttk.Progressbar(pills, mode='indeterminate', length=120)
        self.progress.pack(side='right', padx=(8, 0))

    def _build_middle(self):
        self.ops = ttk.Frame(self.middle, style='TFrame')
        self.params = ttk.Frame(self.middle, style='Panel.TFrame', padding=(14, 12))
        self.ops.grid(row=0, column=0, sticky='nsew', padx=(0, 10))
        self.params.grid(row=0, column=1, sticky='nsew')
        self.middle.columnconfigure(0, weight=3)
        self.middle.columnconfigure(1, weight=2)
        self.middle.rowconfigure(0, weight=1)
        self.ops.columnconfigure(0, weight=1)

        ttk.Label(self.ops, text='操作', style='Section.TLabel').grid(row=0, column=0, sticky='w', pady=(0, 8))
        self.card_build = OperationCard(
            self.ops, '一键生成', '从官方 Z_5_0150.bin 重建固件、回原厂模块和卡上文件。',
            '生成固件 + 卡', self._do_build)
        self.card_build.grid(row=1, column=0, sticky='ew', pady=(0, 10))
        self.card_card = OperationCard(
            self.ops, '只生成卡上模块', '已刷好固件，只更新 Z5APP.BIN、声音、LUT 和 NP3。',
            '生成卡文件', self._do_card)
        self.card_card.grid(row=2, column=0, sticky='ew', pady=(0, 10))
        self.card_restore = OperationCard(
            self.ops, '刷回原厂', '只重写 MAIN，生成 EG165050.BIN；不要用尼康官网整包。',
            '生成回原厂文件', self._do_restore)
        self.card_restore.grid(row=3, column=0, sticky='ew')
        self.loadout_toggle = ttk.Button(
            self.ops, text='自定义 LUT / 快门声音  ▾', style='Ghost.TButton',
            command=self._toggle_loadout)
        self.loadout_toggle.grid(row=4, column=0, sticky='ew', pady=(10, 0))
        self.loadout_panel = LoadoutPanel(self.ops, self) if self.loadout else None
        if self.loadout_panel:
            self.loadout_panel.grid(row=5, column=0, sticky='ew', pady=(8, 0))
            self.loadout_panel.grid_remove()
        else:
            ttk.Label(self.ops, text='自定义配装不可用：' + (self.loadout_error or '未知错误'),
                      style='Muted.TLabel', wraplength=520).grid(row=5, column=0, sticky='w')

        self._build_params()

    def _build_params(self):
        p = self.params
        p.columnconfigure(1, weight=1)
        ttk.Label(p, text='参数', style='Section.TLabel').grid(row=0, column=0, columnspan=3, sticky='w', pady=(0, 8))
        ttk.Label(p, text='原厂固件', style='PanelMuted.TLabel').grid(row=1, column=0, sticky='w')
        self.source_var = tk.StringVar()
        self.source_entry = ttk.Entry(p, textvariable=self.source_var)
        self.source_entry.grid(row=1, column=1, sticky='ew', padx=(8, 6))
        ttk.Button(p, text='选择', command=self._choose_source).grid(row=1, column=2)
        self.drop_hint = ttk.Label(p, text='', style='PanelMuted.TLabel')
        self.drop_hint.grid(row=2, column=0, columnspan=3, sticky='w', pady=(2, 8))
        ttk.Label(p, text='输出位置', style='PanelMuted.TLabel').grid(row=3, column=0, sticky='w')
        self.out_var = tk.StringVar(value=str(Path.home() / 'Documents'))
        ttk.Entry(p, textvariable=self.out_var).grid(row=3, column=1, sticky='ew', padx=(8, 6))
        ttk.Button(p, text='选择', command=self._choose_out).grid(row=3, column=2)
        ttk.Label(p, text='配置', style='PanelMuted.TLabel').grid(row=4, column=0, sticky='w', pady=(10, 2))
        self.profile_frame = ttk.Frame(p, style='Panel.TFrame')
        self.profile_frame.grid(row=4, column=1, columnspan=2, sticky='w', pady=(10, 2))
        for profile in self.profiles:
            var = tk.StringVar(value=profile['id'])
            self.profile_vars[profile['id']] = var
            rb = tk.Radiobutton(self.profile_frame, text=profile['label'], variable=var,
                                value=profile['id'], indicatoron=False, command=self._profile_changed,
                                relief='flat', borderwidth=0, padx=10, pady=4,
                                font=('Microsoft YaHei UI', 9), cursor='hand2')
            rb.pack(side='left', padx=(0, 6))
            setattr(self, 'profile_chip_' + profile['id'].replace('-', '_'), rb)
        ttk.Label(p, text='卡上内容', style='PanelMuted.TLabel').grid(row=5, column=0, sticky='nw', pady=(10, 2))
        chips = ttk.Frame(p, style='Panel.TFrame')
        chips.grid(row=5, column=1, columnspan=2, sticky='w', pady=(10, 2))
        self.opt_lut = tk.BooleanVar(value=True)
        self.opt_np3 = tk.BooleanVar(value=True)
        self.opt_sounds = tk.BooleanVar(value=True)
        ttk.Checkbutton(chips, text='LUT 预设', variable=self.opt_lut, style='Chip.TCheckbutton').pack(side='left', padx=(0, 6))
        ttk.Checkbutton(chips, text='NP3 配方', variable=self.opt_np3, style='Chip.TCheckbutton').pack(side='left', padx=(0, 6))
        ttk.Checkbutton(chips, text='快门音效', variable=self.opt_sounds, style='Chip.TCheckbutton').pack(side='left')
        ttk.Label(p, text='当前目标', style='PanelMuted.TLabel').grid(row=6, column=0, sticky='nw', pady=(12, 2))
        self.info = ttk.Label(p, text='等待选择原厂固件…', style='PanelMuted.TLabel',
                              justify='left', wraplength=420)
        self.info.grid(row=6, column=1, columnspan=2, sticky='w', pady=(12, 2))
        ttk.Separator(p, orient='horizontal').grid(row=7, column=0, columnspan=3, sticky='ew', pady=10)
        ttk.Label(p, text='教程与审计', style='PanelMuted.TLabel').grid(row=8, column=0, sticky='w')
        links = ttk.Frame(p, style='Panel.TFrame')
        links.grid(row=8, column=1, columnspan=2, sticky='w')
        for label, name in (('刷机教程', 'FLASH-GUIDE.md'), ('风险须知', 'RISK.md'),
                            ('回原厂', 'RESTORE-STOCK.md'), ('同步状态', 'SYNC_STATUS.md')):
            ttk.Button(links, text=label, style='Ghost.TButton',
                       command=lambda n=name: self._open_doc(n)).pack(side='left', padx=(0, 4))
        ttk.Button(p, text='打开上一次输出', style='Ghost.TButton',
                   command=self._open_last).grid(row=9, column=0, columnspan=3, sticky='w', pady=(8, 0))

    # ---------------- keys / palette ----------------
    def _bind_keys(self):
        self.root.bind('<Control-k>', lambda _e: self._open_palette())
        self.root.bind('<Control-o>', lambda _e: self._choose_source())
        self.root.bind('<F5>', lambda _e: self._check_source(force=True))
        self.root.bind('<Control-Return>', lambda _e: self._do_build() if self.source_info else None)
        self.source_var.trace_add('write', lambda *_a: self._schedule_check())

    def palette_commands(self):
        cmds = [
            ('选择原厂固件', 'Ctrl+O', self._choose_source),
            ('选择输出位置', '', self._choose_out),
            ('校验原厂固件', 'F5', lambda: self._check_source(force=True)),
            ('一键生成固件和卡', 'Ctrl+Enter', self._do_build),
            ('只生成卡上模块', '', self._do_card),
            ('生成回原厂模块', '', self._do_restore),
            ('打开上一次输出', '', self._open_last),
            ('切换深色/浅色', '', self._toggle_theme),
            ('打开刷机教程', '', lambda: self._open_doc('FLASH-GUIDE.md')),
            ('打开风险须知', '', lambda: self._open_doc('RISK.md')),
            ('打开同步状态', '', lambda: self._open_doc('SYNC_STATUS.md')),
        ]
        for profile in self.profiles:
            cmds.append(('切换配置：' + profile['label'], '', lambda p=profile['id']: self._set_profile(p)))
        return cmds

    def _open_palette(self):
        Palette(self)

    # ---------------- profiles / source ----------------
    def _update_profile_chips(self):
        c = self.colors
        for profile in self.profiles:
            chip = getattr(self, 'profile_chip_' + profile['id'].replace('-', '_'), None)
            if not chip:
                continue
            on = profile['id'] == self.profile_id
            chip.configure(bg=c['accent'] if on else c['chip'],
                           fg=c['accent_text'] if on else c['text'],
                           activebackground=c['accent'], activeforeground=c['accent_text'])

    def _set_profile(self, pid):
        self.profile_id = pid
        for key, var in self.profile_vars.items():
            var.set(key)
        profile = core.get_profile(pid)
        self.profile_pill.set('配置：' + profile['label'], 'accent')
        self.target_pill.set('目标：待校验', 'muted')
        self._update_profile_chips()
        if getattr(self, 'loadout_panel', None):
            self.loadout_panel.set_profile(pid)
        self._log.add('切换配置：%s' % profile['label'], 'info')
        self._check_source(force=True)

    def _toggle_loadout(self):
        if not getattr(self, 'loadout_panel', None):
            self._log.add('自定义配装不可用：%s' % (self.loadout_error or '未知错误'), 'err')
            return
        if self.loadout_panel.winfo_manager():
            self.loadout_panel.grid_remove()
            self.loadout_toggle.configure(text='自定义 LUT / 快门声音  ▾')
        else:
            self.loadout_panel.grid()
            self.loadout_toggle.configure(text='自定义 LUT / 快门声音  ▴')

    def _profile_changed(self):
        for pid, var in self.profile_vars.items():
            if var.get() == pid:
                self._set_profile(pid)
                return

    def _choose_source(self):
        path = filedialog.askopenfilename(title='选择尼康官方 Z_5_0150.bin',
                                          filetypes=[('尼康固件', '*.bin *.BIN'), ('所有文件', '*.*')])
        if path:
            self.source_var.set(path)
            self._log.add('已选择原厂固件：%s' % path, 'info')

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
        source = self.source_var.get().strip()
        self._check_token += 1
        token = self._check_token
        if not source:
            self.source_info = None
            self.source_pill.set('原厂包：未选择', 'muted')
            self.target_pill.set('目标：待校验', 'muted')
            self.info.configure(text='等待选择原厂固件…')
            self._refresh_cards()
            return
        if not Path(source).is_file():
            self.source_info = None
            self.source_pill.set('原厂包：文件不存在', 'err')
            self._refresh_cards()
            return
        self.source_pill.set('原厂包：校验中…', 'warn')
        self.task_pill.set('任务：校验中', 'warn')
        self._log.add('校验原厂包：%s' % Path(source).name, 'info')

        def work():
            result = core.check_compatibility(source, self.profile_id)
            self.check_queue.put((token, result))

        threading.Thread(target=work, daemon=True).start()

    def _poll_check(self):
        try:
            while True:
                token, result = self.check_queue.get_nowait()
                if token == self._check_token:
                    self._check_done(token, result)
        except queue.Empty:
            pass
        self.root.after(100, self._poll_check)

    def _check_done(self, token, result):
        if token != self._check_token:
            return
        if result['status'] == 'ok':
            info = result['info']
            self.source_info = info
            self.source_pill.set('原厂包：匹配', 'ok')
            self.target_pill.set('目标：%s' % info['target_version'], 'ok')
            lines = [
                '原厂包  %s' % info['package_sha256'][:20] + '…',
                '目标    %s  %d B' % (info['target_filename'], info['target_size']),
                '        %s' % info['target_sha256'][:24] + '…',
                '模块    %d B' % core.get_profile(self.profile_id)['card']['size'],
                '回原厂  %s' % ('已实机校验' if core.get_profile(self.profile_id)['restore'].get('camera_verified')
                                else '未实机校验'),
            ]
            self.info.configure(text='\n'.join(lines))
            for warning in info['warnings']:
                self._log.add(warning, 'warn')
            self._log.add('校验通过：%s / %s' % (info['profile_label'], info['target_version']), 'ok')
            self.task_pill.set('任务：就绪', 'muted')
        else:
            self.source_info = None
            self.source_pill.set('原厂包：不匹配', 'err')
            self.target_pill.set('目标：未知', 'err')
            self.info.configure(text=result['message'])
            self._log.add(result['message'].splitlines()[0], 'err')
            self.task_pill.set('任务：校验失败', 'err')
        self._refresh_cards()

    def _refresh_cards(self):
        ok = bool(self.source_info)
        self.card_build.set_state(ok, '就绪' if ok else '先选择并校验原厂固件')
        self.card_restore.set_state(ok, '就绪' if ok else '先选择并校验原厂固件')
        self.card_card.set_state(True, '无需原厂固件')

    def _update_disk(self):
        try:
            out = Path(self.out_var.get().strip() or str(Path.home()))
            while not out.exists() and out.parent != out:
                out = out.parent
            free = shutil.disk_usage(out).free / (1024 ** 3)
            self.disk_pill.set('磁盘：%.0f GB 可用' % free, 'muted')
        except OSError:
            self.disk_pill.set('磁盘：—', 'muted')
        self.root.after(2000, self._update_disk)

    # ---------------- operations ----------------
    def _set_busy(self, busy, task=''):
        self.busy = busy
        self.root.configure(cursor='watch' if busy else '')
        state = 'disabled' if busy else 'normal'
        for card in (self.card_build, self.card_card, self.card_restore):
            card.button.configure(state=state)
        if busy:
            self.progress.start(12)
            self.task_pill.set('任务：' + (task or '处理中'), 'warn')
        else:
            self.progress.stop()
            self.task_pill.set('任务：就绪', 'muted')

    def _start_task(self, task, func, done):
        if self.busy:
            return
        self._set_busy(True, task)
        self._log.add('开始：' + task, 'info')
        self.runner = TaskRunner(self.root, func, done, self._log)
        self.runner.start()

    def _do_build(self):
        if not self.source_info:
            self._log.add('请先选择并校验原厂固件。', 'warn')
            return
        out = self.out_var.get().strip()
        if not out:
            self._log.add('请选择输出位置。', 'warn')
            return
        source = self.source_var.get().strip()
        pid = self.profile_id
        if self.loadout:
            self._log.add('配装：' + self.loadout.summary(pid)['text'], 'info')
        self._start_task('生成固件 + 卡', lambda log: core.build_all(
            source, out, self.opt_lut.get(), self.opt_np3.get(), self.opt_sounds.get(), log, pid,
            loadout=self.loadout),
            self._build_done)

    def _build_done(self, result, error):
        self._set_busy(False)
        if error:
            self._log.add('生成失败：' + error, 'err')
            return
        self.last_output = result
        self._log.add('生成完成：%s' % result, 'ok')
        self.task_pill.set('任务：生成完成', 'ok')

    def _do_card(self):
        out = self.out_var.get().strip()
        if not out:
            self._log.add('请选择输出位置。', 'warn')
            return
        pid = self.profile_id
        if self.loadout:
            self._log.add('配装：' + self.loadout.summary(pid)['text'], 'info')
        self._start_task('生成卡上模块', lambda log: core.build_card_only(
            out, self.opt_lut.get(), self.opt_np3.get(), self.opt_sounds.get(), log, pid,
            loadout=self.loadout),
            self._card_done)

    def _card_done(self, result, error):
        self._set_busy(False)
        if error:
            self._log.add('生成失败：' + error, 'err')
            return
        self.last_output = result
        self._log.add('卡文件完成：%s' % result, 'ok')
        self.task_pill.set('任务：卡文件完成', 'ok')

    def _do_restore(self):
        if not self.source_info:
            self._log.add('请先选择并校验原厂固件。', 'warn')
            return
        out = self.out_var.get().strip()
        if not out:
            self._log.add('请选择输出位置。', 'warn')
            return
        source = self.source_var.get().strip()
        pid = self.profile_id
        self._start_task('生成回原厂模块', lambda log: core.build_restore_only(source, out, log, pid),
                         self._restore_done)

    def _restore_done(self, result, error):
        self._set_busy(False)
        if error:
            self._log.add('生成失败：' + error, 'err')
            return
        self.last_output = result
        self._log.add('回原厂文件完成：%s' % result, 'ok')
        self.task_pill.set('任务：回原厂完成', 'ok')

    def _open_last(self):
        if self.last_output and Path(self.last_output).exists():
            open_path(self.last_output)
        else:
            self._log.add('还没有可打开的生成结果。', 'warn')

    def _open_doc(self, name):
        path = core.DOCS_DIR / name
        if path.exists():
            open_path(path)
        else:
            self._log.add('文档缺失：%s' % name, 'err')

    def _toggle_theme(self):
        self.root.theme_name = 'light' if self.root.theme_name == 'dark' else 'dark'
        self.colors = THEMES[self.root.theme_name]
        self.theme_btn.configure(text='浅色' if self.root.theme_name == 'dark' else '深色')
        self._apply_theme()

    def _on_middle_resize(self, event):
        stacked = event.width < 900
        if stacked == self._stacked:
            return
        self._stacked = stacked
        if stacked:
            self.ops.grid(row=0, column=0, columnspan=2, sticky='ew', padx=0)
            self.params.grid(row=1, column=0, columnspan=2, sticky='ew', pady=(10, 0))
            self.middle.columnconfigure(0, weight=1)
            self.middle.columnconfigure(1, weight=0)
        else:
            self.ops.grid(row=0, column=0, sticky='nsew', padx=(0, 10))
            self.params.grid(row=0, column=1, sticky='nsew', pady=0)
            self.middle.columnconfigure(0, weight=3)
            self.middle.columnconfigure(1, weight=2)
        self._update_profile_chips()

    def _close(self):
        if self.busy:
            from tkinter import messagebox
            if not messagebox.askyesno('退出', '任务还在运行，确定退出？'):
                return
        self.root.destroy()


class TaskRunner:
    def __init__(self, root, func, done, log):
        self.root = root
        self.func = func
        self.done = done
        self.log = log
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
                    self.log.add(payload, 'info')
                else:
                    result, error = payload
                    self.done(result, error)
                    return
        except queue.Empty:
            pass
        self.root.after(80, self._poll)


def run_gui():
    if _DND:
        root = TkinterDnD.Tk()
    else:
        root = tk.Tk()
    app = App(root)
    if _DND:
        for widget in (app.source_entry, app.drop_hint):
            widget.drop_target_register(DND_FILES)
            widget.dnd_bind('<<Drop>>', app._on_drop)
        app.drop_hint.configure(text='可把 Z_5_0150.bin 拖到窗口里')
    else:
        app.drop_hint.configure(text='拖放支持：安装 tkinterdnd2 后可用（可选）')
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
            self._log.add('拖入原厂固件：%s' % path, 'info')
            return
    self._log.add('拖入的文件不是 .bin 固件。', 'warn')


App._on_drop = _on_drop
