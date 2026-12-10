# NextZ5 Toolkit

## 风险提示

固件写入或生成卡模块操作可能导致相机设备故障、数据丢失或保修失效。操作前请确认相机电量充足，备份照片、存储卡和现有 `Z5APP.BIN`。使用本工具的全部后果由使用者承担，开发者不承担任何责任。

## 版权声明

本项目代码以 MIT 许可协议发布，见 [LICENSE](LICENSE)。默认 LUT 来自 nextz5-fw 发布（MIT）。默认快门音效由上游维护者提供，声明为无版权限制。Noto Sans CJK 字体按 SIL OFL 1.1 提供。尼康固件与商标归尼康所有，本工具不包含或再分发固件。完整第三方声明见 [NOTICE.md](NOTICE.md) 与 `licenses/`。

## 项目简介

本工具在本地读取尼康官方 Z 5 C 1.50 固件包，生成固件、回原厂文件和相机存储卡文件，不连接相机，不访问网络。

## 功能

| 功能 | 输入 | 输出 |
| --- | --- | --- |
| 生成固件和卡模块 | 官方 `Z_5_0150.bin` | B113 或 1.9.2 固件、回原厂文件、卡文件 |
| 生成卡模块 | 程序内置的 p3k 或 r55 卡文件 | `Z5APP.BIN`、LUT、声音、NP3、日志占位文件 |
| 生成回原厂固件 | 同一份官方固件包 | 只含原厂 MAIN 的 `EG165050.BIN` |
| 管理自定义资源 | `.WL3`、`.WL3L`、`.cube`、`.WAV` | `custom_assets/` 与 `loadout.json` 映射 |

固件和卡模块必须成对使用。主线 `mainline-b113` 与历史线 `legacy-1.9.2` 不能混搭。

## 使用

### 图形界面

要求 Windows 和 Python 3.10 或更高版本。程序使用标准库 tkinter/ttk，不需要安装其他运行时依赖。

```powershell
git clone https://github.com/11ly322/nextz5-toolkit.git
cd nextz5-toolkit
python nextz5-toolkit.py
```

窗口包含两个 Tab：

- `生成卡模块`：导入官方固件，选择输出位置，点击“生成卡模块”。
- `管理自定义资源`：导入 LUT 或 WAV，选择系统内置资源文件和本地文件，点击“应用替换”。声音文件可以试听。

`loadout.json` 位于 `%APPDATA%\NextZ5Toolkit\loadout.json`，导入文件位于 `%APPDATA%\NextZ5Toolkit\custom_assets\`。没有映射时使用内置资源。

### 命令行

```powershell
python -m z5toolkit profiles
python -m z5toolkit verify --source Z_5_0150.bin
python -m z5toolkit card   --out D:\out
python -m z5toolkit build  --source Z_5_0150.bin --out D:\out
python -m z5toolkit restore --source Z_5_0150.bin --out D:\out
python -m z5toolkit build --source Z_5_0150.bin --out D:\out --profile legacy-1.9.2
```

`build` 默认生成主线 B113。使用 `--profile legacy-1.9.2` 生成历史线。

## 系统要求

- Windows 10 或 Windows 11。
- Python 3.10 或更高版本，仅使用标准库。
- 从源码打包 exe 时需要 PyInstaller，打包不是运行必需项。
- 原厂固件必须是尼康 Z 5 C 1.50 的 `Z_5_0150.bin`，大小 36,011,790 B，SHA-256 `efc0ce70dcafdd96c64e95d8d50f6b7f0509fc0c2840b28d12b6f9e4877ee776`。

## 输出校验

主线固件：

```text
EG165099.BIN  34,614,926 B
SHA-256 2427efaaca7ed4f6d98d08f5757d2b9b52ba6de731bd8383498aae4f3073814f
```

主线卡模块：

```text
Z5APP.BIN  156,296 B
SHA-256 8ce36dc9308aa23e420b20a0d2cf01ed4144fefa333f33243626cef7e4e65c4e
```

历史线固件：

```text
EG165099.BIN  34,610,650 B
SHA-256 761620014ac661c477abdc83f5324446af576ba1cd366b8c285942085bc1c505
```

历史线回原厂文件：

```text
EG165050.BIN  34,610,650 B
SHA-256 70db6524052df0c86eeb421ee87f6220ca1ec0cc6743219a5f0459937b4fbaee
```

主线回原厂文件为 `c94b7b754e8da83271f81d6b019ed3a014a3375fd13f3bc61b8a07e76db83b11`，当前为本地生成候选，未实机验证。

## 文档

| 文档 | 用途 |
| --- | --- |
| [docs/README.md](docs/README.md) | 文档索引 |
| [docs/01-usage/FLASH-GUIDE.md](docs/01-usage/FLASH-GUIDE.md) | 固件写入步骤 |
| [docs/01-usage/使用说明.txt](docs/01-usage/使用说明.txt) | 输出目录内的离线说明 |
| [docs/01-usage/FAQ.md](docs/01-usage/FAQ.md) | 常见问题 |
| [docs/02-safety/RISK.md](docs/02-safety/RISK.md) | 风险与适用范围 |
| [docs/02-safety/RESTORE-STOCK.md](docs/02-safety/RESTORE-STOCK.md) | 生成回原厂文件 |
| [docs/02-safety/SAPP-RESCUE.md](docs/02-safety/SAPP-RESCUE.md) | 黑屏救援边界 |
| [docs/03-features/CUSTOM_LOADOUT.md](docs/03-features/CUSTOM_LOADOUT.md) | 自定义资源映射 |
| [docs/04-development/TECHNICAL.md](docs/04-development/TECHNICAL.md) | 格式、构建与校验 |
| [SYNC_STATUS.md](SYNC_STATUS.md) | 固件能力与工具覆盖状态 |
| [CHANGELOG.md](CHANGELOG.md) | 版本变更 |
| [CONTRIBUTING.md](CONTRIBUTING.md) | 贡献与维护规则 |

## 许可协议

本项目代码以 MIT 许可协议发布。见 [LICENSE](LICENSE)。

## 第三方资源版权

- 卡模块 p3k 来自 nextz5-fw 发布，MIT。
- 默认 LUT 来自 nextz5-fw / WonderLantern 发布，MIT。
- 默认快门音效由上游维护者提供，声明为无版权限制。
- Noto Sans / Noto Sans CJK 字体按 SIL OFL 1.1 提供，见 `licenses/OFL-Noto-CJK.txt`。
- 尼康固件、商标和相关材料归尼康所有。本工具不包含固件本体、解密镜像、密钥或相机 dump。

完整声明见 [NOTICE.md](NOTICE.md)。
