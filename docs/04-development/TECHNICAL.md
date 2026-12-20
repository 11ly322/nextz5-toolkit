# 技术说明

本文件说明固件格式、profile、补丁、卡文件和界面结构。

## 输入

官方 `Z_5_0150.bin`，Z 5 C 1.50，36,011,790 B。

| 偏移 | 内容 |
| --- | --- |
| `0x00` | 头部摘要和未知字段 |
| `0x20` | XOR 加密 body |

body 明文包含模块目录、MAIN、包 CRC 和尾部零。XOR 表在 `data/masks.json`。

## Profile

`firmware-manifest.json` 声明 profile：

| Profile | 固件 | 卡模块 |
| --- | --- | --- |
| `mainline-c140` | C125 / C140，34,619,702 B，`a425a4f3…` | C140，276,884 B，`5b48b7f9…` |
| `mainline-b113` | B113 / B108，34,614,926 B，`2427efaa…` | p3k，156,296 B，`8ce36dc9…` |
| `legacy-1.9.2` | 1.99，34,610,650 B，`76162001…` | r55，127,984 B，`b7833637…` |

`data/<profile>/patches.json` 记录目标哈希、补丁、追加代码和卡文件哈希。

## 主线 C140 与旧主线 B113 构建

C140：从原厂 MAIN 去掉 2 B CRC，应用 132 处编辑，追加 16,124 B，计算 CRC。

B113：从原厂 MAIN 去掉 2 B CRC。
2. 使用 `hans_glyphs.json.gz` 重排字体区。
3. 应用 105 处等长编辑。
4. 追加 11,348 B 代码，4 B 对齐。
5. 计算 CRC16，输出 34,614,926 B 文件。

历史线 1.9.2 使用 87 处编辑和 7,072 B 追加代码。

## 回原厂

原厂 MAIN 加追加代码第 3 字节至末尾，再计算 CRC16。主线输出 `c94b7b75…`，历史线输出 `70db6524…`。

## 卡文件

| 配置 | LUT | 声音 | NP3 |
| --- | --- | --- | --- |
| 主线 C140 | `LUT/1..10.L84` | `SHUTTER/1..5.WAV` | 无 |
| 旧主线 B113 | `LUT/1..10.WL3` | `SHUTTER/1..5.WAV` | `NIKON/CUSTOMPC/FC01..04.NP3` |
| 历史线 | `LUT/1..9.WL3L` | `SHUTTER/1..5.WAV` | 同上 |

`Z5LOG/DIAG01..20.BIN` 为 0x40000 B 占位文件。

## 校验链

1. 原厂包大小和 SHA-256。
2. MAIN 大小、SHA-256 和 CRC。
3. 字体区哈希。
4. 每处补丁的原字节。
5. 追加代码哈希和对齐。
6. 最终固件大小和 SHA-256。
7. 回原厂文件大小和哈希。
8. 每个卡文件大小和 SHA-256。

任何一步不符都会停止，不写出半成品。

## 界面

- CustomTkinter 界面，支持浅色和深色主题。
- `ui/theme.py` 管理颜色、字体、DPI、间距和控件样式。
- 两个 Tab：`生成卡模块`、`管理自定义资源`。
- 顶部固定风险与版权横幅。
- 事件流格式为 `[HH:MM:SS] INFO/OK/WARN/ERR  内容`。

## 自定义资源

`config.json` v2 使用目标相对路径映射到 `custom_assets/` 中的本地文件。生成时按目标路径替换，未映射的目标使用内置文件。详见 [CUSTOM_LOADOUT.md](../03-features/CUSTOM_LOADOUT.md)。

## 参考

- `11ly322/nextz5-fw`：B113、p3k、LUT、NP3、回原厂实测。
- `WonderLantern/wonder-lantern-z5`：B113 源码、字体重排、WL3 转换。
- `youyli03/z5mod`：卡模块加载器和 SDK。
