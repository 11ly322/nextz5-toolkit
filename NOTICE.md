# NOTICE

## 与尼康无关

本项目是独立的实验性项目，与尼康公司无隶属、授权、背书或支持关系。“Nikon”“Z 5”是各自权利人的商标，此处仅用于说明兼容性。

## 不含固件

本仓库**不包含**尼康原厂固件、修改后的固件、解码后的 MAIN、内存转储或相机密钥。

- 用户必须自行从尼康官网下载 Z 5 C 1.50 更新文件 `Z_5_0150.bin`；
- 生成出来的 `EG165099.BIN`、`EG165050.BIN` 含尼康代码，**不要公开分发**；
- `data/masks.json` 是公开研究得到的全局 XOR 常量，不是一机一密密钥；
- `data/patches.json` 只保存地址、用于核对的原厂短字节片段、替换字节，以及本工程自己的代码；
- `data/appends.bin` 是本工程自己的追加代码（loader、gates、hooks），不是尼康 MAIN 代码；
- `data/card/Z5APP.BIN` 是本工程用 z5mod SDK 构建的卡上模块。

## 第三方工作

| 项目 | 许可 | 用途 |
| --- | --- | --- |
| [WonderLantern/wonder-lantern-z5](https://github.com/WonderLantern/wonder-lantern-z5) | MIT | 固件补丁框架、卡模块架构、菜单与功能实现 |
| [youyli03/z5mod](https://github.com/youyli03/z5mod) | MIT | 卡模块加载器、SDK、固件容器解码思路 |
| [WonderLantern/z5-sapp-rescue](https://github.com/WonderLantern/z5-sapp-rescue) | 见其仓库 | SAPP 救援思路；本仓库不分发其文件 |
| [11ly322/nextz5-fw](https://github.com/11ly322/nextz5-fw) | MIT | 1.99 补丁、LUT、柔光、NP3、回原厂实测与文档 |

卡模块中包含按 SIL OFL 1.1 授权的 Noto Sans / Noto Sans CJK 字形（电量数字与中文字形扩展）。完整许可证文本见 `licenses/OFL-Noto-CJK.txt`；WonderLantern 的 MIT 许可证文本见 `licenses/wonder-lantern-z5-MIT.txt`。

## 默认快门音效

`data/card/SHUTTER/1.WAV` 至 `5.WAV` 是上游维护者提供的默认测试音效，声明为无版权限制的开源音频。`2.WAV` 已裁掉开头静音。

## 免责

本仓库按 MIT 许可证发布，不提供任何担保。刷入修改固件可能损坏相机；一切后果由使用者承担。
