# NextZ5 Toolkit

> **尼康 Z 5 固件工具：本地破解原厂固件、生成卡上模块、生成刷回原厂模块。**
> 原生 Windows 窗口（Tkinter），**不启动本地网页服务、不监听端口、不联网**。

**⚠ 刷入修改过的固件可能让相机无法开机。只适用于尼康 Z 5 + 原厂 C 1.50。继续即自行承担全部后果。**
先读 [风险须知](docs/RISK.md) 和 [刷机教程](docs/FLASH-GUIDE.md)。

---

## 1. 这是什么

一个把三件事整合到一起的本地工具：

| 功能 | 输入 | 输出 |
| --- | --- | --- |
| **① 破解固件** | 尼康官方 `Z_5_0150.bin` | `EG165099.BIN`（1.99 扩展固件，34,610,650 B） |
| **② 生成卡上模块** | 程序内置的 r55 模块和资源 | `Z5APP.BIN` + `SHUTTER/` + `Z5LOG/` + LUT / 胶片预设 |
| **③ 刷回原版模块** | 同一份官方 `Z_5_0150.bin` | `EG165050.BIN`（只含原厂 MAIN，34,610,650 B） |

三个功能共用一套严格校验：文件大小、SHA-256、原厂 MAIN、87 处补丁的原字节、追加代码、卡文件、最终输出哈希。任何一项不符都会停止，不会写出半成品。

- **没有 HTML 本地服务**：界面是原生 Tkinter 窗口，双击即用，不打开浏览器。
- **没有网络请求**：解码表、补丁、模块、预设、音效全部在程序内。
- **不写存储卡、不连接相机**：只读你选择的官方 `.bin`，结果写到电脑上的输出文件夹。

## 2. 快速开始

### 方式 A：下载 exe（推荐给普通用户）

从 [Releases](https://github.com/11ly322/nextz5-toolkit/releases) 下载 `NextZ5-Toolkit.exe`，双击打开。

1. 从尼康官网下载 Z 5 C 1.50 固件 `Z_5_0150.bin`；
2. 打开程序，在“① 一键生成”里选择它和输出位置；
3. 点“开始生成”；
4. 按 [刷机教程](docs/FLASH-GUIDE.md) 刷入。

程序自带 Python 运行时，电脑不需要安装 Python。

### 方式 B：从源码运行

要求 Python 3.10+（只用标准库）：

```powershell
git clone https://github.com/11ly322/nextz5-toolkit.git
cd nextz5-toolkit
python nextz5-toolkit.py          # 打开图形界面
```

或直接命令行：

```powershell
python -m z5toolkit build   --source Z_5_0150.bin --out D:\out
python -m z5toolkit card    --out D:\out
python -m z5toolkit restore --source Z_5_0150.bin --out D:\out
python -m z5toolkit verify  --source Z_5_0150.bin
```

## 3. 输出结构

“一键生成”会在你选择的位置新建 `NextZ5-build-YYYYMMDD-HHMMSS`：

```text
NextZ5-build-20261205-211846/
├─ firmware/
│  └─ EG165099.BIN                 1.99 固件（刷一次）
├─ restore/
│  └─ EG165050.BIN                 只含原厂 MAIN 的回原厂文件
├─ card/                           整个文件夹复制到存储卡根目录
│  ├─ Z5APP.BIN                    卡上模块 r55
│  ├─ SHUTTER/MENU.DAT
│  ├─ SHUTTER/1.WAV … 5.WAV
│  ├─ Z5LOG/DIAG01.BIN … DIAG20.BIN
│  ├─ LUT/1.WL3L … 9.WL3L          可选预设
│  ├─ NIKON/CUSTOMPC/FC01..04.NP3  可选胶片预设
│  └─ SHA256SUMS.txt
├─ EG165099.BIN.sha256
├─ EG165050.BIN.sha256
├─ build-info.json
├─ SHA256SUMS.txt
├─ docs/                           离线教程（风险、刷机、回原厂、FAQ）
└─ 使用说明.txt
```

## 4. 刷机（极简版）

详细步骤、失败处理见 **[docs/FLASH-GUIDE.md](docs/FLASH-GUIDE.md)**。

1. 电池充满；卡用相机格式化为 FAT32；备份照片；
2. 卡根**只放一个** `EG165099.BIN`；
3. 设定菜单 → 固件版本 → 更新，等待 3–5 分钟；
4. 全程不要关机、拔电池、拔卡、按键；
5. 重启后版本页 `C 1.99`；
6. 把 `card/` 全部内容复制到卡根，冷启动；
7. 设定菜单出现“扩展功能 / LUT设置 / 柔光设置”等入口即成功。

## 5. 回原厂

**只刷本工具生成的 `restore/EG165050.BIN`。绝对不要用尼康官网整包 `Z_5_0150.bin` 做恢复。**

整包会重写副处理器（EX）、防抖（VR）、触摸屏（TPT）等子模块，这些写入排在第 1 格，可能长时间不动；已有用户在第 1 格约 20 分钟后取电池，相机彻底无法开机。详见 **[docs/RESTORE-STOCK.md](docs/RESTORE-STOCK.md)**。

回原厂后版本页应为 `C 1.50`，删除卡根 `Z5APP.BIN` 即回到原厂行为。

## 6. 文件与校验

| 文件 | 大小 | SHA-256 |
| --- | --- | --- |
| `EG165099.BIN`（1.99） | 34,610,650 B | `761620014ac661c477abdc83f5324446af576ba1cd366b8c285942085bc1c505` |
| `EG165050.BIN`（回原厂） | 34,610,650 B | `70db6524052df0c86eeb421ee87f6220ca1ec0cc6743219a5f0459937b4fbaee` |
| `Z5APP.BIN`（r55） | 127,984 B | `b78336370edb642396f332ad4b080af1545c588aeaecd9eb42ad37545a97a013` |
| 官方 `Z_5_0150.bin` | 36,011,790 B | `efc0ce70dcafdd96c64e95d8d50f6b7f0509fc0c2840b28d12b6f9e4877ee776` |

程序在生成前会逐项核对；也可以用 PowerShell 自己核对：

```powershell
Get-FileHash .\firmware\EG165099.BIN -Algorithm SHA256
Get-FileHash .\restore\EG165050.BIN  -Algorithm SHA256
```

## 7. 1.99 + r55 包含哪些功能

固件只增加很小的入口和判断，大部分功能在卡上模块里；卡上没有 `Z5APP.BIN` 时全部走原厂路径。

- 自定义快门声音（5 个 WAV，电子/机械分开）
- 中英文菜单，跟随相机语言
- 直方图 + 水平仪同框；自定义 DISP
- 取景网格 3×3 / 2×2；照片高光显示（斑马纹）
- 竖拍显示与竖拍触控（测试功能）
- 焦距显示、电量百分比
- B 门多张 / 间隔定时
- 照片画幅 4:3 / 5:4 / 2.33:1（原生裁切取景）
- 胶片颗粒 FILM（FUJI400 / HP5、强度、NEF 写入）
- 胶片日期水印
- 机内 3D LUT（9 个预设，快速/标准算法）
- 机内柔光（白柔 / 黑柔，强度）
- 连拍提速（测试，仅 AF-S）、电脑读取照片加速、测试记录
- 扩展功能分组菜单、双卡/慢卡开机加载重试

功能细节与已知限制见 [docs/TECHNICAL.md](docs/TECHNICAL.md) 和上游项目文档。

## 8. 目录结构

```text
nextz5-toolkit/
├─ nextz5-toolkit.py        双击启动（GUI）
├─ z5toolkit/
│  ├─ core.py               容器解密、补丁、构建、卡文件
│  ├─ cli.py                命令行
│  ├─ gui.py                Tkinter 窗口
│  └─ __main__.py           python -m z5toolkit
├─ data/
│  ├─ patches.json          补丁清单 + 全部哈希
│  ├─ appends.bin           7,072 B 工程代码
│  ├─ masks.json            Z 5 XOR 表
│  └─ card/                 卡模块、音效、LUT、NP3 预设
├─ docs/                    教程、风险、回原厂、SAPP、FAQ、技术说明
├─ tools/build_exe.py       PyInstaller 打包脚本
├─ tests/                   内置数据与容器自检
├─ licenses/                上游许可证文本
└─ build_exe.ps1            一键打包
```

## 9. 从源码构建 exe

Windows + Python 3.12：

```powershell
py -3.12 -m pip install pyinstaller
py -3.12 tools\build_exe.py
```

输出 `dist\NextZ5-Toolkit.exe`。打包脚本会带上 `data/` 和 `docs/`，并在最后运行一次内置数据自检。构建不联网、不下载解码器。

也可以直接用 `build_exe.ps1`。

## 10. 验证

```powershell
python -m z5toolkit selftest                                  # 内置数据
python -m z5toolkit verify --source Z_5_0150.bin              # 完整试建，不写文件
python -m unittest discover -s tests -v                       # 单元测试
```

`verify` 的预期结果：

```text
EG165099.BIN  761620014ac661c477abdc83f5324446af576ba1cd366b8c285942085bc1c505  通过
EG165050.BIN  70db6524052df0c86eeb421ee87f6220ca1ec0cc6743219a5f0459937b4fbaee  通过
```

## 11. 已知限制

- 只在作者的一台 Z 5 上实机验证；没有多机统计。
- 只支持 Z 5 C 1.50 的 `Z_5_0150.bin`，其它版本/机型直接拒绝。
- 固件仍是 1.99；录制 29:59 上限没有解除。
- LUT / 柔光只处理 JPEG 单张，处理时间数秒到十余秒。
- 竖拍功能、连拍提速仍是测试功能。
- 回原厂只重写 MAIN，不会把 EX / VR / TPT 等子模块恢复成出厂版本；要完全恢复子模块只能走尼康维修。
- 本工具不提供 SAPP 救援文件；黑屏救援见 [docs/SAPP-RESCUE.md](docs/SAPP-RESCUE.md)。
- exe 没有代码签名，SmartScreen 可能提示“未知发布者”；单文件 exe 需要可写的系统临时目录。遇到启动问题见 [FAQ 第 18 条](docs/FAQ.md#18-双击-exe-没反应或报-could-not-create-temporary-directory)。

## 12. 许可与致谢

本项目代码以 MIT 许可证发布，见 [LICENSE](LICENSE) 和 [NOTICE.md](NOTICE.md)。

建立在以下工作之上：

| 项目 | 用途 |
| --- | --- |
| [WonderLantern/wonder-lantern-z5](https://github.com/WonderLantern/wonder-lantern-z5) | B47/B52 固件框架、卡模块架构、菜单与功能实现（MIT） |
| [youyli03/z5mod](https://github.com/youyli03/z5mod) | 卡模块加载器、SDK（MIT） |
| [WonderLantern/z5-sapp-rescue](https://github.com/WonderLantern/z5-sapp-rescue) | SAPP 救援思路与文件来源 |
| [11ly322/nextz5-fw](https://github.com/11ly322/nextz5-fw) | 本项目自己的 1.99 补丁、LUT、柔光、NP3、回原厂实测与文档 |

与尼康公司无隶属、授权或支持关系。“Nikon”“Z 5”是各自权利人的商标，此处仅用于说明兼容性。

## 13. 免责声明

本程序按“现状”提供，不提供任何明示或暗示担保，包括但不限于适销性和特定用途适用性。使用本程序、刷入修改固件、恢复原厂以及由此造成的相机损坏、数据丢失、保修失效或其它损失，由使用者自行承担。作者不承担任何责任。

**如果你不能接受上面的风险，请不要使用本工具。**
