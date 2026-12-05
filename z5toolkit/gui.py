# -*- coding: utf-8 -*-
"""Tkinter GUI for NextZ5 Toolkit (native window, no local web server)."""
from __future__ import annotations

import os
import queue
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from . import core

RISK_TEXT = (
    '这是实验性工具，修改相机固件有使相机无法开机的风险。\n\n'
    '• 只适用于尼康 Z 5，且必须使用官方 C 1.50 固件 Z_5_0150.bin；\n'
    '• 刷写过程不能断电、拔卡、取电池或按键；\n'
    '• 刷回原厂只能用本工具生成的 EG165050.BIN，绝对不要用尼康官网整包；\n'
    '• 作者只在一台 Z 5 上验证过，不提供任何担保；\n'
    '• 继续即表示你理解并自行承担全部后果。\n\n'
    '详细说明见程序目录下的 docs/RISK.md 和 docs/FLASH-GUIDE.md。'
)


def open_path(path):
    path = str(path)
    try:
        if os.name == 'nt':
            os.startfile(path)  # noqa: S606 - opening a local folder/file is intended
        elif sys.platform == 'darwin':
            os.system('open "%s"' % path)
        else:
            os.system('xdg-open "%s"' % path)
    except OSError:
        pass


def read_doc(name, fallback=''):
    path = core.DOCS_DIR / name
    try:
        return path.read_text(encoding='utf-8-sig')
    except OSError:
        return fallback


class TaskRunner:
    """Run a long function on a thread and deliver log lines to the GUI."""

    def __init__(self, root, log_widget):
        self.root = root
        self.log_widget = log_widget
        self.queue = queue.Queue()
        self.thread = None
        self.result = None
        self.error = None
        self.on_done = None
        self.root.after(100, self._poll)

    def start(self, func, on_done):
        if self.thread and self.thread.is_alive():
            return False
        self.result = self.error = None
        self.on_done = on_done
        self.log_widget.configure(state='normal')
        self.log_widget.delete('1.0', 'end')
        self.log_widget.configure(state='disabled')
        self.thread = threading.Thread(target=self._run, args=(func,), daemon=True)
        self.thread.start()
        return True

    def _run(self, func):
        try:
            self.result = func(self._log)
        except core.ToolkitError as e:
            self.error = str(e)
        except Exception as e:  # noqa: BLE001 - report unexpected errors in the window
            self.error = '%s: %s' % (type(e).__name__, e)
        self.queue.put(('done', None))

    def _log(self, text):
        self.queue.put(('log', text))

    def _poll(self):
        try:
            while True:
                kind, text = self.queue.get_nowait()
                if kind == 'log':
                    self.log_widget.configure(state='normal')
                    self.log_widget.insert('end', str(text) + '\n')
                    self.log_widget.see('end')
                    self.log_widget.configure(state='disabled')
                elif kind == 'done':
                    if self.on_done:
                        self.on_done(self.result, self.error)
        except queue.Empty:
            pass
        self.root.after(100, self._poll)


class App:
    def __init__(self, root):
        self.root = root
        self.root.title('%s %s' % (core.APP_NAME, core.VERSION))
        self.root.geometry('780x640')
        self.root.minsize(720, 560)
        self.last_output = None
        self.busy = False
        self._setup_style()
        self.notebook = ttk.Notebook(root)
        self.notebook.pack(fill='both', expand=True, padx=10, pady=(10, 4))
        self.tab_build = ttk.Frame(self.notebook, padding=14)
        self.tab_card = ttk.Frame(self.notebook, padding=14)
        self.tab_restore = ttk.Frame(self.notebook, padding=14)
        self.tab_help = ttk.Frame(self.notebook, padding=10)
        self.notebook.add(self.tab_build, text='① 一键生成（固件 + 卡）')
        self.notebook.add(self.tab_card, text='② 只生成卡上模块')
        self.notebook.add(self.tab_restore, text='③ 刷回原厂模块')
        self.notebook.add(self.tab_help, text='刷机教程 / 风险')
        self.log = tk.Text(root, height=10, state='disabled', wrap='word', font=('Consolas', 9))
        self.log.pack(fill='both', expand=False, padx=10, pady=4)
        self.status = tk.StringVar(value='就绪。刷机有风险，请先读教程。')
        ttk.Label(root, textvariable=self.status, anchor='w').pack(fill='x', padx=12, pady=(0, 8))
        self.runner = TaskRunner(root, self.log)
        self._build_page()
        self._card_page()
        self._restore_page()
        self._help_page()
        self.root.protocol('WM_DELETE_WINDOW', self._close)

    def _setup_style(self):
        style = ttk.Style(self.root)
        try:
            style.theme_use('vista')
        except tk.TclError:
            pass
        style.configure('Title.TLabel', font=('Microsoft YaHei', 14, 'bold'))
        style.configure('Warn.TLabel', foreground='#a00000')
        style.configure('Go.TButton', font=('Microsoft YaHei', 10, 'bold'))

    def _close(self):
        if self.busy and not messagebox.askyesno('退出', '任务还在运行，确定退出吗？'):
            return
        self.root.destroy()

    # ---------- shared widgets ----------
    def _file_row(self, parent, row, label, var, title='选择文件'):
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky='w', pady=(8, 2))
        ttk.Entry(parent, textvariable=var, width=70).grid(row=row + 1, column=0, columnspan=2, sticky='ew', pady=2)
        ttk.Button(parent, text='选择…', command=lambda: self._choose_file(var, title)).grid(row=row + 1, column=2, padx=(8, 0))

    def _dir_row(self, parent, row, label, var, title='选择输出位置'):
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky='w', pady=(8, 2))
        ttk.Entry(parent, textvariable=var, width=70).grid(row=row + 1, column=0, columnspan=2, sticky='ew', pady=2)
        ttk.Button(parent, text='选择…', command=lambda: self._choose_dir(var, title)).grid(row=row + 1, column=2, padx=(8, 0))

    def _choose_file(self, var, title):
        path = filedialog.askopenfilename(
            title=title,
            filetypes=[('尼康固件', '*.bin *.BIN'), ('所有文件', '*.*')])
        if path:
            var.set(path)

    def _choose_dir(self, var, title):
        path = filedialog.askdirectory(title=title)
        if path:
            var.set(path)

    def _options(self, parent, row):
        lut = tk.BooleanVar(value=True)
        np3 = tk.BooleanVar(value=True)
        sounds = tk.BooleanVar(value=True)
        box = ttk.LabelFrame(parent, text='卡上内容（可选）', padding=8)
        box.grid(row=row, column=0, columnspan=3, sticky='ew', pady=(10, 0))
        ttk.Checkbutton(box, text='9 个机内 LUT 预设（A:\\LUT）', variable=lut).grid(row=0, column=0, sticky='w')
        ttk.Checkbutton(box, text='4 个胶片预设（NIKON\\CUSTOMPC）', variable=np3).grid(row=0, column=1, sticky='w', padx=(20, 0))
        ttk.Checkbutton(box, text='5 个默认快门音效', variable=sounds).grid(row=0, column=2, sticky='w', padx=(20, 0))
        return lut, np3, sounds

    def _set_busy(self, busy):
        self.busy = busy
        self.root.configure(cursor='watch' if busy else '')
        state = 'disabled' if busy else 'normal'
        for button in (self.build_button, self.card_button, self.restore_button):
            button.configure(state=state)

    # ---------- page 1 ----------
    def _build_page(self):
        page = self.tab_build
        page.columnconfigure(0, weight=1)
        ttk.Label(page, text='一键生成 1.99 固件 + 卡上模块 + 回原厂模块', style='Title.TLabel').grid(
            row=0, column=0, columnspan=3, sticky='w')
        ttk.Label(
            page,
            text='输入尼康官方 Z 5 C 1.50 更新文件 Z_5_0150.bin（程序会核对 SHA-256）。\n'
                 '所有处理都在本机离线完成，不联网、不写存储卡、不接触相机。',
            justify='left').grid(row=1, column=0, columnspan=3, sticky='w', pady=(4, 6))
        self.build_source = tk.StringVar()
        self.build_out = tk.StringVar(value=str(Path.home() / 'Documents'))
        self._file_row(page, 2, '原厂固件 Z_5_0150.bin', self.build_source, '选择尼康官方 Z_5_0150.bin')
        self._dir_row(page, 4, '结果保存位置（会自动新建 NextZ5-build-时间 文件夹）', self.build_out)
        opts = self._options(page, 6)
        self.build_lut, self.build_np3, self.build_sounds = opts
        self.build_button = ttk.Button(page, text='开始生成', style='Go.TButton', command=self._do_build)
        self.build_button.grid(row=7, column=0, sticky='w', pady=(14, 0))
        ttk.Button(page, text='打开上一次结果', command=self._open_last).grid(row=7, column=1, sticky='w', pady=(14, 0))
        ttk.Button(page, text='查看刷机教程', command=lambda: self.notebook.select(self.tab_help)).grid(
            row=7, column=2, sticky='e', pady=(14, 0))
        ttk.Label(page, text='生成结果：firmware\\EG165099.BIN、restore\\EG165050.BIN、card\\ 卡文件。',
                  foreground='#555555').grid(row=8, column=0, columnspan=3, sticky='w', pady=(12, 0))

    def _do_build(self):
        source = self.build_source.get().strip()
        out = self.build_out.get().strip()
        if not source:
            messagebox.showwarning('缺少文件', '请先选择尼康官方 Z_5_0150.bin。')
            return
        if not out:
            messagebox.showwarning('缺少位置', '请选择结果保存位置。')
            return
        self.status.set('正在生成，请稍候……')
        self._set_busy(True)
        ok = self.runner.start(
            lambda log: core.build_all(source, out, self.build_lut.get(), self.build_np3.get(),
                                       self.build_sounds.get(), log),
            self._build_done)
        if not ok:
            self._set_busy(False)

    def _build_done(self, result, error):
        self._set_busy(False)
        if error:
            self.status.set('生成失败。')
            messagebox.showerror('生成失败', error)
            return
        self.last_output = result
        self.status.set('生成完成：%s' % result)
        messagebox.showinfo(
            '生成完成',
            '输出目录：\n%s\n\n'
            '下一步：\n'
            '1. 打开 firmware 文件夹，把 EG165099.BIN 放到存储卡根目录；\n'
            '2. 相机设定 → 固件版本 → 更新（详见“刷机教程”）；\n'
            '3. 刷完后把 card 文件夹里的内容复制到卡根目录。\n\n'
            '回原厂：刷 restore\\EG165050.BIN。' % result)

    def _open_last(self):
        if not self.last_output or not Path(self.last_output).exists():
            messagebox.showinfo('没有结果', '还没有生成过结果，或结果文件夹已被移动。')
            return
        open_path(self.last_output)

    # ---------- page 2 ----------
    def _card_page(self):
        page = self.tab_card
        page.columnconfigure(0, weight=1)
        ttk.Label(page, text='只生成卡上模块（Z5APP.BIN + 卡文件）', style='Title.TLabel').grid(
            row=0, column=0, columnspan=3, sticky='w')
        ttk.Label(
            page,
            text='适用于已经刷好 1.99 固件、只想更新卡上文件的用户。\n'
                 '输出可直接复制到存储卡根目录；不修改固件。',
            justify='left').grid(row=1, column=0, columnspan=3, sticky='w', pady=(4, 6))
        self.card_out = tk.StringVar(value=str(Path.home() / 'Documents'))
        self._dir_row(page, 2, '结果保存位置（会自动新建 NextZ5-card-时间 文件夹）', self.card_out)
        opts = self._options(page, 4)
        self.card_lut, self.card_np3, self.card_sounds = opts
        self.card_button = ttk.Button(page, text='生成卡上模块', style='Go.TButton', command=self._do_card)
        self.card_button.grid(row=5, column=0, sticky='w', pady=(14, 0))
        ttk.Button(page, text='打开上一次结果', command=self._open_last).grid(row=5, column=1, sticky='w', pady=(14, 0))
        ttk.Label(page, text='模块版本 r55，127,984 字节，SHA-256 b7833637…（作者实机使用）。',
                  foreground='#555555').grid(row=6, column=0, columnspan=3, sticky='w', pady=(12, 0))

    def _do_card(self):
        out = self.card_out.get().strip()
        if not out:
            messagebox.showwarning('缺少位置', '请选择结果保存位置。')
            return
        self.status.set('正在生成卡上文件……')
        self._set_busy(True)
        ok = self.runner.start(
            lambda log: core.build_card_only(out, self.card_lut.get(), self.card_np3.get(),
                                             self.card_sounds.get(), log),
            self._card_done)
        if not ok:
            self._set_busy(False)

    def _card_done(self, result, error):
        self._set_busy(False)
        if error:
            self.status.set('生成失败。')
            messagebox.showerror('生成失败', error)
            return
        self.last_output = result
        self.status.set('生成完成：%s' % result)
        messagebox.showinfo('生成完成', '把下面文件夹里的全部内容复制到存储卡根目录：\n%s\n\n'
                                       '然后冷启动相机（关机 → 拔电池片 → 装回）。' % result)

    # ---------- page 3 ----------
    def _restore_page(self):
        page = self.tab_restore
        page.columnconfigure(0, weight=1)
        ttk.Label(page, text='生成刷回原厂模块（只含原厂 MAIN）', style='Title.TLabel').grid(
            row=0, column=0, columnspan=3, sticky='w')
        ttk.Label(
            page,
            text='只重写 MAIN 模块，版本回到 C 1.50；不碰副处理器、防抖、触摸等子模块。\n'
                 '绝对不要用尼康官网整包 Z_5_0150.bin 做恢复：整包会重写子模块，中途取电池可能变砖。',
            justify='left').grid(row=1, column=0, columnspan=3, sticky='w', pady=(4, 6))
        ttk.Label(page, text='⚠ 恢复也要用满电电池，卡上只放一个更新文件。', style='Warn.TLabel').grid(
            row=2, column=0, columnspan=3, sticky='w', pady=(0, 6))
        self.restore_source = tk.StringVar()
        self.restore_out = tk.StringVar(value=str(Path.home() / 'Documents'))
        self._file_row(page, 3, '原厂固件 Z_5_0150.bin', self.restore_source, '选择尼康官方 Z_5_0150.bin')
        self._dir_row(page, 5, '结果保存位置（会自动新建 NextZ5-restore-时间 文件夹）', self.restore_out)
        self.restore_button = ttk.Button(page, text='生成回原厂模块', style='Go.TButton', command=self._do_restore)
        self.restore_button.grid(row=7, column=0, sticky='w', pady=(14, 0))
        ttk.Button(page, text='打开上一次结果', command=self._open_last).grid(row=7, column=1, sticky='w', pady=(14, 0))
        ttk.Label(page, text='输出：EG165050.BIN，SHA-256 70db6524…（实机验证：1.99 → C 1.50）。',
                  foreground='#555555').grid(row=8, column=0, columnspan=3, sticky='w', pady=(12, 0))

    def _do_restore(self):
        source = self.restore_source.get().strip()
        out = self.restore_out.get().strip()
        if not source:
            messagebox.showwarning('缺少文件', '请先选择尼康官方 Z_5_0150.bin。')
            return
        if not out:
            messagebox.showwarning('缺少位置', '请选择结果保存位置。')
            return
        self.status.set('正在生成回原厂模块……')
        self._set_busy(True)
        ok = self.runner.start(lambda log: core.build_restore_only(source, out, log), self._restore_done)
        if not ok:
            self._set_busy(False)

    def _restore_done(self, result, error):
        self._set_busy(False)
        if error:
            self.status.set('生成失败。')
            messagebox.showerror('生成失败', error)
            return
        self.last_output = result
        self.status.set('生成完成：%s' % result)
        messagebox.showinfo('生成完成', '回原厂文件：\n%s\\EG165050.BIN\n\n'
                                       '把它放到存储卡根目录，设定 → 固件版本 → 更新。\n'
                                       '完成后版本页应为 C 1.50，再删除卡根 Z5APP.BIN。' % result)

    # ---------- page 4 ----------
    def _help_page(self):
        page = self.tab_help
        page.columnconfigure(0, weight=1)
        page.rowconfigure(1, weight=1)
        bar = ttk.Frame(page)
        bar.grid(row=0, column=0, sticky='ew')
        ttk.Label(bar, text='刷机教程与风险须知', style='Title.TLabel').pack(side='left')
        ttk.Button(bar, text='打开完整教程', command=lambda: open_path(core.DOCS_DIR / 'FLASH-GUIDE.md')).pack(side='right')
        ttk.Button(bar, text='打开风险须知', command=lambda: open_path(core.DOCS_DIR / 'RISK.md')).pack(side='right', padx=6)
        text = tk.Text(page, wrap='word', font=('Microsoft YaHei', 10), padx=10, pady=10)
        scroll = ttk.Scrollbar(page, orient='vertical', command=text.yview)
        text.configure(yscrollcommand=scroll.set)
        text.grid(row=1, column=0, sticky='nsew', pady=(8, 0))
        scroll.grid(row=1, column=1, sticky='ns', pady=(8, 0))
        text.insert('1.0', read_doc('FLASH-GUIDE.md', RISK_TEXT + '\n\n（教程文件缺失。）'))
        text.configure(state='disabled')


def run_gui():
    root = tk.Tk()
    app = App(root)  # noqa: F841 - keeps references alive
    if not messagebox.askokcancel('风险须知（必须阅读）', RISK_TEXT, icon='warning'):
        root.destroy()
        return 1
    root.mainloop()
    return 0
