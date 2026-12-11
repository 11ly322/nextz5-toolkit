# z5toolkit

Python 源码目录。

| 文件 | 用途 |
| --- | --- |
| `core.py` | 固件包解析、profile 校验、补丁、卡文件生成 |
| `fontrepack.py` | 主线 B113 字体重排 |
| `loadout.py` | 自定义资源映射和 loadout.json |
| `lut_convert.py` | WL3L、WL3 和 3D cube 转换 |
| `theme.py` | ttk 颜色、字体、DPI 和样式 |
| `gui.py` | Tkinter 图形界面 |
| `cli.py` | 命令行接口 |
| `__main__.py` | `python -m z5toolkit` 入口 |

图形界面只使用标准库 tkinter/ttk。生成逻辑不依赖 UI。
