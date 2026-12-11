# NextZ5 Toolkit

[![License](https://img.shields.io/badge/license-MIT-2563EB?style=flat-square)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.10%2B-2563EB?style=flat-square)](pyproject.toml)
[![Release](https://img.shields.io/github/v/release/11ly322/nextz5-toolkit?style=flat-square&color=2563EB)](https://github.com/11ly322/nextz5-toolkit/releases)

> [!CAUTION]
> **AS IS 免责声明**
>
> 本软件按“原样”（AS IS）提供，不提供任何担保。固件操作存在导致设备损坏、数据丢失及保修失效的固有风险，使用者需自行承担全部后果。

> [!IMPORTANT]
> **版权声明**
>
> 本项目代码以 MIT 许可协议发布。默认 LUT 来自 nextz5-fw 发布（MIT）。默认快门音效由上游维护者提供，声明为无版权限制。Noto Sans CJK 字体按 SIL OFL 1.1 提供。尼康固件与商标归尼康所有，本工具不包含或再分发固件。完整声明见 [NOTICE.md](NOTICE.md) 与 `licenses/`。

## 项目简介

本工具在 Windows 本地读取尼康官方 Z 5 C 1.50 固件包，生成固件、回原厂文件和相机存储卡文件。程序不连接相机，不访问网络。

## 功能特性

| 功能 | 输入 | 输出 |
| --- | --- | --- |
| 生成固件和卡模块 | 官方 `Z_5_0150.bin` | B113 或 1.9.2 固件、回原厂文件、卡文件 |
| 生成卡模块 | 内置 p3k 或 r55 卡文件 | `Z5APP.BIN`、LUT、声音、NP3、日志占位文件 |
| 生成回原厂固件 | 官方固件包 | 只含原厂 MAIN 的 `EG165050.BIN` |
| 自定义资源映射 | `.WL3`、`.WL3L`、`.cube`、`.WAV` | `custom_assets/` 与 `loadout.json` |

主线 `mainline-b113` 与历史线 `legacy-1.9.2` 不能混搭。

## 系统要求

| 项目 | 要求 |
| --- | --- |
| 操作系统 | Windows 10 或 Windows 11 |
| Python | 3.10 或更高版本 |
| 运行时依赖 | Python 标准库 |
| 打包依赖 | PyInstaller，仅构建 exe 时使用 |
| 原厂固件 | 尼康 Z 5 C 1.50，`Z_5_0150.bin`，36,011,790 B |
| 原厂包 SHA-256 | `efc0ce70dcafdd96c64e95d8d50f6b7f0509fc0c2840b28d12b6f9e4877ee776` |

## 内置资源

| 资源 | 主线 | 历史线 | 许可 |
| --- | --- | --- | --- |
| 卡模块 | p3k，156,296 B | r55，127,984 B | p3k 来自 nextz5-fw，MIT |
| LUT | `LUT/1..10.WL3` | `LUT/1..9.WL3L` | nextz5-fw / WonderLantern，MIT |
| 快门音效 | `SHUTTER/1..5.WAV` | 同左 | 上游维护者提供，无版权限制声明 |
| NP3 配方 | `FC01..04.NP3` | 同左 | nextz5-fw，MIT |
| 汉字字库 | `hans_glyphs.json.gz` | 不适用 | Noto Sans CJK，SIL OFL 1.1 |

## 快速开始

```powershell
git clone https://github.com/11ly322/nextz5-toolkit.git
cd nextz5-toolkit
python -m pip install -e .
nextz5-toolkit
```

也可以直接运行模块：

```powershell
python -m z5toolkit
```

命令行：

```powershell
python -m z5toolkit profiles
python -m z5toolkit verify --source Z_5_0150.bin
python -m z5toolkit card   --out D:\out
python -m z5toolkit build  --source Z_5_0150.bin --out D:\out
python -m z5toolkit restore --source Z_5_0150.bin --out D:\out
python -m z5toolkit build --source Z_5_0150.bin --out D:\out --profile legacy-1.9.2
```

界面包含两个 Tab：

- `生成卡模块`：导入官方固件，选择输出位置和配置，点击“生成卡模块”。
- `管理自定义资源`：导入 LUT 或 WAV，选择系统内置资源文件和本地文件，点击“应用替换”。声音文件可以试听。

自定义资源保存在 `%APPDATA%\NextZ5Toolkit\custom_assets\`，映射保存在 `%APPDATA%\NextZ5Toolkit\loadout.json`。没有映射时使用内置资源。详见 [自定义资源管理](docs/03-features/CUSTOM_LOADOUT.md)。

## 构建

源码目录为 `src/z5toolkit/`。测试和本地运行需要先安装为可编辑包：

```powershell
python -m pip install -e .
python -m unittest discover -s tests -v
python -m z5toolkit selftest
```

生成单文件 exe：

```powershell
python -m pip install pyinstaller
python tools\build_exe.py
```

输出为 `dist\NextZ5-Toolkit.exe`。

## 文档

| 文档 | 用途 |
| --- | --- |
| [SECURITY.md](SECURITY.md) | 支持的版本、漏洞报告、安全边界 |
| [CONTRIBUTING.md](CONTRIBUTING.md) | 代码风格、提交规范、PR 流程 |
| [CHANGELOG.md](CHANGELOG.md) | 版本变更 |
| [SYNC_STATUS.md](SYNC_STATUS.md) | 固件能力与工具覆盖状态 |
| [docs/README.md](docs/README.md) | 文档索引 |
| [docs/01-usage/FLASH-GUIDE.md](docs/01-usage/FLASH-GUIDE.md) | 写入步骤 |
| [docs/02-safety/RISK.md](docs/02-safety/RISK.md) | 风险与适用范围 |
| [docs/03-features/CUSTOM_LOADOUT.md](docs/03-features/CUSTOM_LOADOUT.md) | 自定义资源映射 |
| [docs/04-development/TECHNICAL.md](docs/04-development/TECHNICAL.md) | 格式、补丁、构建与校验 |

## 许可协议

本项目代码以 MIT 许可协议发布，见 [LICENSE](LICENSE)。

## 第三方资源版权

- 卡模块 p3k 来自 nextz5-fw 发布，MIT。
- 默认 LUT 来自 nextz5-fw 和 WonderLantern 发布，MIT。
- 默认快门音效由上游维护者提供，声明为无版权限制。
- Noto Sans 和 Noto Sans CJK 字体按 SIL OFL 1.1 提供。
- 尼康固件、商标和相关材料归尼康所有。本工具不包含固件本体、解密镜像、密钥或相机 dump。

完整第三方声明见 [NOTICE.md](NOTICE.md)。
