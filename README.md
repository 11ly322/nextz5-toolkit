# NextZ5 Toolkit

> **尼康 Z 5 固件工具：本地重建主线 B113 固件、生成 p3k 卡上模块、生成回原厂模块。**
> 原生 Windows 窗口（CustomTkinter/Tkinter）+ 命令行，**不启动本地网页服务、不监听端口、不联网**。

**⚠ 写入修改过的固件可能让相机无法开机。只适用于尼康 Z 5 + 原厂 C 1.50。继续即自行承担全部后果。**
先读 [风险须知](docs/RISK.md) 和 [写入教程](docs/FLASH-GUIDE.md)。

---

## 0. 与 nextz5-fw 同步

当前工具版本 **v1.3.0**，默认跟随 [nextz5-fw](https://github.com/11ly322/nextz5-fw) 的 **v3.0.0 主线**：

| 配置 | 固件 | 卡模块 | 说明 |
| --- | --- | --- | --- |
| `mainline-b113`（默认） | B113 / B108，`EG165099.BIN`，34,614,926 B，`2427efaa…` | p3k，156,296 B，`8ce36dc9…` | 3D LUT、柔焦、磨皮、宽区域 AF、i 菜单第 2 页、构图辅助 |
| `legacy-1.9.2` | 1.99，`EG165099.BIN`，34,610,650 B，`76162001…` | r55，127,984 B，`b7833637…` | 历史线：FILM、NP3 自动导入、日期水印 |

- 清单：`firmware-manifest.json`（版本范围、能力开关、协议版本）
- 差异追踪：[SYNC_STATUS.md](SYNC_STATUS.md)
- 固件与卡模块必须成对使用；主线/历史线不能混搭。

## 1. 这是什么

| 功能 | 输入 | 输出 |
| --- | --- | --- |
| **① 生成固件和卡模块** | 官方 `Z_5_0150.bin` | 固件 + 回原厂模块 + 卡文件 |
| **② 只生成卡模块** | 程序内置的 p3k / r55 | `Z5APP.BIN` + 声音 + LUT + NP3 |
| **③ 刷回原厂** | 同一份官方包 | 只含原厂 MAIN 的 `EG165050.BIN` |

所有路径共用严格校验：原厂包 SHA-256、MAIN、每处补丁原字节、追加代码、字体重排区域、卡文件、最终输出哈希。

- **没有 HTML 本地服务**：原生 CustomTkinter，不打开浏览器。
- **没有网络请求**：解码表、补丁、字库、模块、预设全部在程序内。
- **不写存储卡、不连接相机**：只读官方 `.bin`，结果写到电脑上的输出文件夹。

## 2. 快速开始

### 方式 A：下载 exe

从 [Releases](https://github.com/11ly322/nextz5-toolkit/releases) 下载 `NextZ5-Toolkit.exe`，双击打开。

1. 从尼康官网下载 Z 5 C 1.50 固件 `Z_5_0150.bin`；
2. 顶部选择固件配置（默认主线 B113）；
3. 导入原厂固件，选择输出位置，点“生成卡模块”；
4. 按 [写入教程](docs/FLASH-GUIDE.md) 手动写入。

### 方式 B：从源码运行

要求 Python 3.10+：

```powershell
git clone https://github.com/11ly322/nextz5-toolkit.git
cd nextz5-toolkit
python -m pip install -r requirements.txt            # CustomTkinter
python -m pip install -r requirements-optional.txt   # 可选：原生拖放
python nextz5-toolkit.py                             # 图形界面
```

命令行：

```powershell
python -m z5toolkit profiles
python -m z5toolkit verify --source Z_5_0150.bin
python -m z5toolkit build  --source Z_5_0150.bin --out D:\out
python -m z5toolkit card   --out D:\out
python -m z5toolkit restore --source Z_5_0150.bin --out D:\out
python -m z5toolkit build  --source Z_5_0150.bin --out D:\out --profile legacy-1.9.2
```

## 3. 界面

- **顶部状态带**：设备（离线）、目标固件、卡模块、步骤指示（导入固件 → 配置 → 生成 → 完成）、设置与主题；只读，不放操作按钮；
- **主操作区**：同屏只有一张主卡片。未导入固件时显示“导入原厂固件”；校验通过后显示“生成卡模块”；生成完成显示“打开输出文件夹”；
- **次级操作**：默认收起。“自定义装备”展开 LUT/声音背包；“高级操作”放生成固件和卡模块、生成回原厂固件、教程；
- **底部事件流**：固定高度，等宽字体，格式 `[HH:MM:SS] INFO/OK/WARN/ERR  内容`；
- **命令面板**：`Ctrl+K` 模糊搜索；`Ctrl+O` 导入固件；`F5` 重新检查；`Enter` 触发主按钮；`Esc` 关闭；
- **拖放**：安装 `tkinterdnd2` 后，把 `.bin` 拖进窗口；未安装时回退文件选择；
- **深浅色**：跟随 Windows 应用主题，右上角可切换；只换色值，不改布局。

没有启动本地网页服务；界面为原生 CustomTkinter。

## 3.1 自定义 LUT / 快门声音

主卡片下方的 **自定义装备** 展开区，按“槽位 + 背包 + 配装”工作：

- LUT 槽位：主线 `1..10`，历史线 `1..9`，对应 `LUT/<n>.WL3` / `.WL3L`；
- 声音槽位：`1..5`，对应 `SHUTTER/1..5.WAV`；相机「扩展功能 → 快门声音 → 类型」选同一个编号；
- 支持导入 `.WL3`、`.WL3L`、`.WAV`；`.cube` 支持纯 3D 表（`LUT_3D_SIZE`，可带 `DOMAIN_MIN/MAX`），带 1D shaper 的 cube 会明确拒绝；
- 导入时拷贝到 `%APPDATA%\NextZ5Toolkit\custom_assets\`，配装只记录短 id，不存外部绝对路径；
- 一个背包项可装备到多个 LUT 槽位；「卸下」恢复单个默认，「全部恢复默认」清空槽位但保留背包；
- 生成前事件流打印 `LUT 自定义 n/10，声音 自定义 n/5`；不选自定义时行为与 v1.1.1 相同。

没有启动本地网页服务；仍为原生 CustomTkinter。细节见 [docs/CUSTOM_LOADOUT.md](docs/CUSTOM_LOADOUT.md)。

## 4. 输出结构

```text
NextZ5-mainline-b113-YYYYMMDD-HHMMSS/
├─ firmware/EG165099.BIN           B113 固件（34,614,926 B）
├─ restore/EG165050.BIN            只含原厂 MAIN 的回原厂文件
├─ card/
│  ├─ Z5APP.BIN                    p3k（156,296 B）
│  ├─ SHUTTER/MENU.DAT
│  ├─ SHUTTER/1.WAV … 5.WAV
│  ├─ LUT/1.WL3 … 10.WL3
│  ├─ NIKON/CUSTOMPC/FC01..04.NP3
│  └─ Z5LOG/DIAG01..20.BIN
├─ docs/                           离线教程（含 SYNC_STATUS.md）
├─ build-info.json
├─ SHA256SUMS.txt
└─ 使用说明.txt
```

## 5. 写入固件（极简版）

详细步骤、失败处理见 **[docs/FLASH-GUIDE.md](docs/FLASH-GUIDE.md)**。

1. 电池充满；卡用相机格式化为 FAT32；备份照片；
2. 卡根**只放一个** `EG165099.BIN`；
3. 设定菜单 → 固件版本 → 更新，等待 3–5 分钟；
4. 全程不要关机、拔电池、拔卡、按键；
5. 重启后看版本页；**主线内部版本是 01.50.01，版本页显示 C 1.50 属正常**；历史线显示 C 1.99；
6. 把 `card/` 全部内容复制到卡根，冷启动；
7. 设定菜单出现扩展功能 / 连拍提速 / 保存测试记录；主线图像效果页有 LUT / 柔光 / 磨皮。

## 6. 回原厂

**只刷本工具生成的 `restore/EG165050.BIN`。绝对不要用尼康官网整包 `Z_5_0150.bin` 做恢复。**

整包会重写副处理器（EX）、防抖（VR）、触摸屏（TPT）等子模块，这些写入排在第 1 格，可能长时间不动；已有用户在第 1 格约 20 分钟后取电池，相机彻底无法开机。详见 **[docs/RESTORE-STOCK.md](docs/RESTORE-STOCK.md)**。

## 7. 文件与校验

### 主线 B113（默认）

| 文件 | 大小 | SHA-256 |
| --- | --- | --- |
| `EG165099.BIN` | 34,614,926 B | `2427efaaca7ed4f6d98d08f5757d2b9b52ba6de731bd8383498aae4f3073814f` |
| `Z5APP.BIN` | 156,296 B | `8ce36dc9308aa23e420b20a0d2cf01ed4144fefa333f33243626cef7e4e65c4e` |
| `EG165050.BIN`（回原厂） | 34,614,926 B | `c94b7b754e8da83271f81d6b019ed3a014a3375fd13f3bc61b8a07e76db83b11`（本地候选，未实机固定） |

### 历史线 1.9.2

| 文件 | 大小 | SHA-256 |
| --- | --- | --- |
| `EG165099.BIN` | 34,610,650 B | `761620014ac661c477abdc83f5324446af576ba1cd366b8c285942085bc1c505` |
| `Z5APP.BIN` | 127,984 B | `b78336370edb642396f332ad4b080af1545c588aeaecd9eb42ad37545a97a013` |
| `EG165050.BIN`（回原厂） | 34,610,650 B | `70db6524052df0c86eeb421ee87f6220ca1ec0cc6743219a5f0459937b4fbaee` |

官方 `Z_5_0150.bin`：36,011,790 B，`efc0ce70…e776`。

## 8. 目录结构

```text
nextz5-toolkit/
├─ nextz5-toolkit.py
├─ firmware-manifest.json       配置/能力/协议清单
├─ SYNC_STATUS.md               同步差异表
├─ z5toolkit/
│  ├─ core.py                   容器解密、配置、补丁、卡文件
│  ├─ fontrepack.py             主线 B113 字体重排
│  ├─ gui.py                    CustomTkinter 三区界面
│  ├─ theme.py                  调色板、字体、DPI
│  ├─ cli.py                    命令行
│  └─ __main__.py
├─ data/
│  ├─ masks.json                XOR 表
│  ├─ mainline/                 B113 补丁 + 字库 + p3k 卡文件
│  └─ legacy/                   1.9.2 补丁 + r55 卡文件
├─ docs/                        教程、风险、回原厂、同步状态
├─ tools/fw_sync_check.py       上游 tag 检查
├─ .github/workflows/           上游发布提醒
└─ tests/
```

## 9. 从源码构建 exe

```powershell
py -3.12 -m pip install pyinstaller
py -3.12 -m pip install -r requirements.txt             # CustomTkinter
py -3.12 -m pip install -r requirements-optional.txt   # 拖放（可选）
py -3.12 tools\build_exe.py
```

输出 `dist\NextZ5-Toolkit.exe`。打包会带 `data/`、`docs/`、`firmware-manifest.json`，并在最后运行内置自检。

## 10. 验证

```powershell
python -m z5toolkit selftest
python -m z5toolkit verify --source Z_5_0150.bin
python -m unittest discover -s tests -v
```

主线 `verify` 预期：

```text
目标    EG165099.BIN  34614926 B  2427efaaca7ed4f6d98d08f5757d2b9b52ba6de731bd8383498aae4f3073814f
重建    2427efaaca7ed4f6d98d08f5757d2b9b52ba6de731bd8383498aae4f3073814f  通过
```

## 11. 已知限制

- 只在作者的一台 Z 5 上验证；主线沿用 nextz5-fw / 上游的实机结论。
- 只支持 Z 5 C 1.50 的 `Z_5_0150.bin`。
- 主线 B113 的 LUT 双排拨轮条上游标记 `camera_verified: false`。
- 主线不自动导入 NP3，用原厂“从卡载入”；历史线才自动导入。
- 连拍保帧实验已放弃：bit1 只是“拍完不回取景”，会黑屏，不是定格。
- 录制 29:59 上限未解除。
- 回原厂只重写 MAIN，不恢复 EX/VR/TPT 子模块。
- 本工具不连接相机、不读电量/存储、不直接刷写；这些能力标为 false。
- exe 无代码签名；单文件 exe 需要可写临时目录。

## 12. 许可与致谢

MIT，见 [LICENSE](LICENSE) 与 [NOTICE.md](NOTICE.md)。

- [WonderLantern/wonder-lantern-z5](https://github.com/WonderLantern/wonder-lantern-z5)：B113 主线源码、字体重排（MIT）
- [youyli03/z5mod](https://github.com/youyli03/z5mod)：卡模块加载器/SDK（MIT）
- [11ly322/nextz5-fw](https://github.com/11ly322/nextz5-fw)：固件补丁、p3k、LUT/NP3、回原厂实测
- Noto Sans / Noto Sans CJK SC：OFL 1.1

与尼康公司无关。“Nikon”“Z 5”是各自权利人的商标。

## 13. 免责声明

本程序按“现状”提供，不提供任何担保。使用本程序、写入修改固件、恢复原厂及由此造成的相机损坏、数据丢失、保修失效或其它损失，由使用者自行承担。
