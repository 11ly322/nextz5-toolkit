# NOTICE

## 与尼康无关

本项目是独立的实验性项目，与尼康公司无隶属、授权、背书或支持关系。“Nikon”“Z 5”是各自权利人的商标，此处仅用于说明兼容性。

## 不含固件

本仓库**不包含**尼康原厂固件、修改后的固件、解码后的 MAIN、内存转储或相机密钥。

- 用户必须自行从尼康官网下载 Z 5 C 1.50 更新文件 `Z_5_0150.bin`；
- 生成出来的 `EG165099.BIN`、`EG165050.BIN` 含尼康代码，**不要公开分发**；
- `data/masks.json` 是公开研究得到的全局 XOR 常量，不是一机一密密钥；
- `data/<profile>/patches.json` 只保存地址、用于核对的原厂短字节片段、替换字节，以及本工程/上游的代码；
- `data/<profile>/appends.bin` 是追加代码（loader、gates、hooks），不是尼康 MAIN 代码；
- `data/<profile>/hans_glyphs.json.gz` 是 Noto Sans SC 字形数据（SIL OFL 1.1），不是尼康字体；
- `data/<profile>/card/Z5APP.BIN` 是卡上模块：主线 p3k 来自 nextz5-fw 发布（MIT），历史线 r55 为本工程构建。

## 第三方工作

| 项目 | 许可 | 用途 |
| --- | --- | --- |
| [WonderLantern/wonder-lantern-z5](https://github.com/WonderLantern/wonder-lantern-z5) | MIT | B113 固件补丁框架、字体重排、卡模块架构、菜单与功能；`tools/lut_converter` 的 WL3 包装/`.cube` 重采样思路 |
| [youyli03/z5mod](https://github.com/youyli03/z5mod) | MIT | 卡模块加载器、SDK、固件容器解码思路 |
| [WonderLantern/z5-sapp-rescue](https://github.com/WonderLantern/z5-sapp-rescue) | 见其仓库 | SAPP 救援思路；本仓库不分发其文件 |
| [11ly322/nextz5-fw](https://github.com/11ly322/nextz5-fw) | MIT | B113/p3k、LUT、柔光、NP3、回原厂实测与文档 |
| [CustomTkinter](https://github.com/TomSchimansky/CustomTkinter) | CC0 1.0 | 原生 Tk 界面组件、圆角与主题 |
| [darkdetect](https://github.com/albertosottile/darkdetect) | BSD-3-Clause | 跟随系统深浅色 |
| Noto Sans / Noto Sans CJK SC | SIL OFL 1.1 | 主线字体重排与历史线电量字体 |

完整 OFL 文本见 `licenses/OFL-Noto-CJK.txt`；WonderLantern 的 MIT 文本见 `licenses/wonder-lantern-z5-MIT.txt`。

## 默认快门音效

`data/legacy/card/SHUTTER/1.WAV` 至 `5.WAV` 由上游维护者提供，声明为无版权限制的开源音频。`2.WAV` 已裁掉开头静音。主线复用同一组音效。

## 边界

本工具只处理本地文件：不连接相机、不读取设备内存、不写存储卡、不提供 OTA 或直接刷写。`firmware-manifest.json` 中 `flash_device`、`read_device_info`、`ota`、`debug` 均为 `false`。

## 免责

本仓库按 MIT 许可证发布，不提供任何担保。刷入修改固件可能损坏相机；一切后果由使用者承担。
