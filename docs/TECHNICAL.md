# 技术说明

本文说明 NextZ5 Toolkit v1.4.0 的两套配置、补丁数据和构建流程。所有数字都在 `firmware-manifest.json` 与 `data/<profile>/patches.json` 中固定。

## 1. 输入：官方整包

官网 `Z_5_0150.bin`（Z 5 C 1.50，36,011,790 B）：

| 偏移 | 内容 |
| --- | --- |
| `0x00` | 头部：SHA-1 摘要 + 12 B 未知字段 |
| `0x20` | XOR 加密 body |

body 明文：32 B 空格 + 模块数/目录 + 4 个模块 + 包 CRC + 14 B 零。MAIN 名为 `eg1650_015001.bi`，34,603,578 B（含自身 CRC）。

XOR 掩码：`plain[i] = cipher[i] ^ T1[i&0xFF] ^ T2[(i>>8)&0xFF] ^ T3[(i>>16)&0xFF]`，周期 16 MiB，见 `data/masks.json`。

## 2. 配置

`firmware-manifest.json` 声明：

- 协议 `z5-offline-file` v1：只处理本地文件，不连接相机；
- 能力：`build_firmware` / `generate_card` / `restore_stock` 为 true，`flash_device` / `read_device_info` / `ota` / `debug` 为 false；
- 两套配置：`mainline-b113`（默认）、`legacy-1.9.2`。

每套配置的数据包有独立的 `patches.json`、`appends.bin`、卡文件和可选 `hans_glyphs.json.gz`。

## 3. 主线 B113（default）

输出：`EG165099.BIN`，34,614,926 B，SHA-256 `2427efaa…`。

构建顺序：

1. 取原厂 MAIN，去掉 2 B CRC 得 34,603,576 B 载荷；
2. **字体重排**：用 `hans_glyphs.json.gz`（Noto Sans SC）重排 stock hif 字体区；这是主线 B113 与旧 1.99 的最大差异；
3. 应用 105 处等长编辑，每处先核对原字节；
4. 追加 11,348 B 的 `b108_trampolines` 代码，4 B 对齐；
5. 计算 CRC16（poly 0x1021，init 0，大端）。

卡模块：p3k，156,296 B，SHA-256 `8ce36dc9…`；卡文件 10 个 `.WL3`、4 个 NP3、MENU.DAT、5 个 WAV。

回原厂：原厂 MAIN + 追加代码第 3..末尾 + CRC，34,614,926 B；哈希 `c94b7b75…` 为本地候选，未实机固定。

## 4. 历史线 1.9.2

输出：`EG165099.BIN`，34,610,650 B，SHA-256 `76162001…`；卡模块 r55 127,984 B `b7833637…`。

构建：原厂 MAIN 载荷 + 87 处编辑 + 7,072 B 追加 + CRC。回原厂文件 `EG165050.BIN` 已实机验证，SHA-256 `70db6524…`。

## 5. 为什么不能重新封装整包

整包头 20 字节是 `SHA1(body[0x20:] || K8)`；`K8` 由相机 ROM 种子和固件表推导，静态拿不到。修改 body 后无法重算合法头部，所以只能走**裸模块** `EG1650??.BIN` 通道；相机对裸模块只校验模块 CRC。

## 6. 卡模块与卡文件

| 配置 | 模块 | 设置 | LUT | NP3 |
| --- | --- | --- | --- | --- |
| 主线 | p3k 156,296 B | `SHUTTER\MENU.DAT` 20 B | `LUT\1..10.WL3` | `NIKON\CUSTOMPC\FC01..04.NP3` |
| 历史线 | r55 127,984 B | `SHUTTER\MENU.DAT` 20 B | `LUT\1..9.WL3L` | 同上 |

`Z5LOG\DIAG01..20.BIN` 由工具生成占位文件。相机自建文件留不住，所以必须事先放好。

## 7. 校验链

1. 原厂包大小 + SHA-256；
2. MAIN 大小 + SHA-256 + CRC；
3. 字体重排前检查 stock 字体区 SHA-256；
4. 每处编辑的 expected 字节；
5. 追加代码大小 + SHA-256 + 对齐；
6. 最终固件大小 + SHA-256；
7. 回原厂文件大小 +（可选）SHA-256；
8. 每个卡文件大小 + SHA-256。

任何一步不符都会停止，不写半成品。

## 8. 工具边界

- 不联网、不连相机、不写存储卡、不监听端口；
- 不包含尼康固件、解码镜像、密钥或相机 dump；
- 不提供 SAPP 二进制；只给流程链接；
- 生成后的固件含尼康代码，不要公开分发。

## 9. 自定义 LUT / 声音

- 纯 Python `z5toolkit/loadout.py` 管理 `%APPDATA%\NextZ5Toolkit\loadout.json` 与 `custom_assets/`；
- v2 结构按配置保存“目标相对路径 -> 本地文件”，主线 `.WL3` 与历史线 `.WL3L` 分开；
- 主线 LUT 槽 1..10、历史线 1..9；声音槽 1..5，对应相机类型 1..5；
- `.WL3` / `.WL3L` 原生导入；`.cube` 纯 3D 表转 17³，再按配置包装；
- `core.write_card(..., loadout=...)` 只替换目标槽位文件，不改 `Z5APP.BIN` / `MENU.DAT` / 固件协议；
- 未替换的槽位继续使用内置资源并做原哈希校验。

## 10. 界面与依赖

- 原生 `tkinter/ttk`，无第三方 UI 库；可选 `tkinterdnd2` 作为拖放例外；
- `theme.py` 集中颜色、字体、间距、DPI 和 `ttk.Style`，只使用 `clam`；
- 主流程只有一个强调色主按钮，次级操作放在折叠区；
- 事件流格式为 `[HH:MM:SS] INFO/OK/WARN/ERR  内容`；
- `管理自定义资源` 是主界面第二个 Tab，生成前自动读取 `loadout.json`。

## 11. 参考

- `11ly322/nextz5-fw`：主线 B113、p3k、LUT/NP3、回原厂实测；
- `WonderLantern/wonder-lantern-z5`：B113 源码、字体重排、WL3 包装/`.cube` 转换（MIT）；
- `youyli03/z5mod`：卡模块加载器/SDK（MIT）。
