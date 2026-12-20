<p align="center">
  <img src="docs/assets/logo.svg" width="88" alt="NextZ5 Toolkit logo">
</p>

<h1 align="center">NextZ5 Toolkit</h1>

<p align="center">
  <strong>Windows 离线固件与卡模块生成工具</strong>
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-2563EB?style=flat-square" alt="License"></a>
  <a href="pyproject.toml"><img src="https://img.shields.io/badge/python-3.10%2B-2563EB?style=flat-square" alt="Python"></a>
  <a href="https://github.com/11ly322/nextz5-toolkit/releases"><img src="https://img.shields.io/github/v/release/11ly322/nextz5-toolkit?style=flat-square&color=2563EB" alt="Release"></a>
  <a href="https://github.com/11ly322/nextz5-toolkit/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/11ly322/nextz5-toolkit/ci.yml?style=flat-square&label=build" alt="Build"></a>
</p>

> [!CAUTION]
> **AS IS 风险声明**
>
> 本软件按“原样”（AS IS）提供，不提供任何担保。固件操作存在导致设备损坏、数据丢失及保修失效的固有风险，使用者需自行承担全部后果。

> [!IMPORTANT]
> **版权声明**
>
> 本项目代码以 MIT 许可协议发布。默认 LUT 来自 nextz5-fw 发布（MIT）。默认快门音效由上游维护者提供，声明为无版权限制。Noto Sans CJK 字体按 SIL OFL 1.1 提供。界面依赖 CustomTkinter（CC0）和 darkdetect（BSD-3-Clause）。尼康固件与商标归尼康所有，本工具不包含或再分发固件。

## 项目简介

NextZ5 Toolkit 在本地生成尼康 Z 5 固件、回原厂文件和相机存储卡文件。程序不连接相机，不访问网络。

当前同步基线：nextz5-fw v4.0.0（C125 固件 + C140 卡模块）。v4.1.0 预发布未纳入本工具。

## 特性

| 模块 | 功能 |
| --- | --- |
| 固件构建 | 从官方 `Z_5_0150.bin` 生成主线 C125 或历史线 1.9.2 固件 |
| 卡模块 | 生成 `Z5APP.BIN`、L84 LUT、声音和日志占位文件 |
| 回原厂 | 生成只含原厂 MAIN 的 `EG165050.BIN` |
| 资源管理 | 导入 `.WL3`、`.WL3L`、`.cube`、`.WAV`，按目标文件映射 |
| 界面 | 浅色和深色模式、圆角卡片、侧边导航、进度动画、事件日志 |
| 离线运行 | 不连接设备，不启动本地服务，不访问网络 |

> [!NOTE]
> 主线 `mainline-c140`（C125 固件 + C140 卡模块）与旧主线 `mainline-b113`、历史线 `legacy-1.9.2` 不能混搭。

## 系统要求

| 项目 | 要求 |
| --- | --- |
| 操作系统 | Windows 10 或 Windows 11 |
| Python | 3.10 或更高版本 |
| 界面依赖 | CustomTkinter 5.2 或更高版本，darkdetect 由 CustomTkinter 安装 |
| 运行时 | Python 标准库和上述界面依赖 |
| 打包 | PyInstaller |
| 原厂固件 | 尼康 Z 5 C 1.50，`Z_5_0150.bin`，36,011,790 B |
| 原厂包 SHA-256 | `efc0ce70dcafdd96c64e95d8d50f6b7f0509fc0c2840b28d12b6f9e4877ee776` |

## 内置资源

| 资源 | 主线 C140 | 历史线 | 许可 |
| --- | --- | --- | --- |
| 卡模块 | C140，276,884 B | r55，127,984 B | C140 来自 WonderLantern，MIT |
| LUT | `LUT/1..10.L84` | `LUT/1..9.WL3L` | WonderLantern，MIT |
| 快门音效 | `SHUTTER/1..5.WAV` | 同左 | 上游维护者提供，无版权限制声明 |
| 汉字字库 | `hans_glyphs.json.gz` | 不适用 | Noto Sans CJK，SIL OFL 1.1 |

## 界面

| 浅色 | 深色 |
| --- | --- |
| ![浅色界面](docs/assets/ui-light.png) | ![深色界面](docs/assets/ui-dark.png) |

界面分为顶部状态栏、固定风险警示条、侧边导航和内容区。资源页采用左右分栏，日志页保存本次会话的事件记录。

> [!TIP]
> 顶部主题按钮切换浅色和深色模式。主题切换不会修改任何生成文件。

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

## 自定义资源

配置文件位于 `%APPDATA%\NextZ5Toolkit\config.json`，本地文件位于 `%APPDATA%\NextZ5Toolkit\custom_assets\`。没有映射时使用内置资源。

```json
{
  "version": 2,
  "inventory": [],
  "slots": {
    "mainline-c140": {
      "LUT/2.L84": {"file": "example.L84", "name": "示例 LUT"}
    }
  }
}
```

旧版本 `loadout.json` 在首次启动时复制为 `config.json`，旧文件保留。

## 构建

```powershell
python -m pip install -e .
python -m unittest discover -s tests -v
python -m z5toolkit selftest
python -m pip install pyinstaller
python tools\build_exe.py
```

输出为 `dist\NextZ5-Toolkit.exe`。

<details>
<summary>命令行输出校验</summary>

主线固件：

```text
EG165099.BIN  34,619,702 B
SHA-256 a425a4f3e9ae38252a1f13819cbe982898a6b9c3e5f05572210740c18606743e
```

主线卡模块：

```text
Z5APP.BIN  276,884 B
SHA-256 5b48b7f92a3356fc04314667c9e639d676fde744227701d024817954a80aab10
```

历史线固件：

```text
EG165099.BIN  34,610,650 B
SHA-256 761620014ac661c477abdc83f5324446af576ba1cd366b8c285942085bc1c505
```

</details>

## 数据流

```mermaid
flowchart LR
    A[官方 Z_5_0150.bin] --> B[大小和哈希校验]
    B --> C[profile 构建]
    C --> D[EG165099.BIN]
    C --> E[EG165050.BIN]
    C --> F[card/]
    G[config.json] --> H[资源解析]
    I[custom_assets/] --> H
    H --> F
```

## 文档

| 文档 | 内容 |
| --- | --- |
| [SECURITY.md](SECURITY.md) | 支持版本、漏洞报告、安全边界 |
| [CONTRIBUTING.md](CONTRIBUTING.md) | 代码风格、提交规范、PR 流程 |
| [CHANGELOG.md](CHANGELOG.md) | Keep a Changelog |
| [SYNC_STATUS.md](SYNC_STATUS.md) | 固件能力和工具覆盖状态 |
| [docs/README.md](docs/README.md) | 文档索引 |
| [docs/01-usage](docs/01-usage) | 写入、离线说明、FAQ |
| [docs/02-safety](docs/02-safety) | 风险、回原厂、SAPP 救援 |
| [docs/03-features](docs/03-features) | 自定义资源管理 |
| [docs/04-development](docs/04-development) | 格式、补丁、构建与校验 |

## 许可

本项目代码以 MIT 许可协议发布，见 [LICENSE](LICENSE)。第三方声明见 [NOTICE.md](NOTICE.md)。

## 第三方资源

- 卡模块 p3k 来自 nextz5-fw 发布，MIT。
- 默认 LUT 来自 nextz5-fw 和 WonderLantern 发布，MIT。
- 默认快门音效由上游维护者提供，声明为无版权限制。
- 界面使用 CustomTkinter（CC0）和 darkdetect（BSD-3-Clause）。
- Noto Sans 和 Noto Sans CJK 字体按 SIL OFL 1.1 提供。
- 尼康固件、商标和相关材料归尼康所有。本工具不包含固件本体、解密镜像、密钥或相机 dump。

> [!WARNING]
> 回原厂只使用工具生成的 `EG165050.BIN`，它只重写 MAIN。不要使用尼康官网完整包执行恢复。
