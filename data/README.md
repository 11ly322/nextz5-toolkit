# data

内置固件和卡文件数据目录。

| 路径 | 内容 |
| --- | --- |
| `masks.json` | 官方固件容器 XOR 表 |
| `mainline/` | B113 补丁、追加代码、汉字字形、p3k 卡文件 |
| `legacy/` | 1.9.2 补丁、追加代码、r55 卡文件 |

`mainline/patches.json` 和 `legacy/patches.json` 记录目标文件大小、哈希、补丁和卡文件哈希。不要在未更新清单的情况下替换文件。
