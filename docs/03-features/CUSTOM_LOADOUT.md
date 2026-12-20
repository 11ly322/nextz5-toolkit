# 自定义资源管理

本文件说明 LUT 和快门声音的导入、映射和生成规则。

## 数据位置

```text
%APPDATA%\NextZ5Toolkit\
├─ config.json
└─ custom_assets\
   ├─ 1a2b3c4d.WL3
   ├─ 5e6f7a8b.WL3L
   ├─ 9c0d1e2f.cube
   └─ 3f4a5b6c.WAV
```

导入使用 `shutil.copy2` 复制到 `custom_assets/`。`config.json` 只记录文件名和目标相对路径，不记录外部绝对路径。

## config.json v2

```json
{
  "version": 2,
  "inventory": [
    {
      "id": "1a2b3c4d",
      "kind": "lut",
      "name": "胶片 A",
      "file": "1a2b3c4d.WL3",
      "added_at": "2026-12-11T09:00:00+08:00"
    }
  ],
  "slots": {
    "mainline-b113": {
      "LUT/2.WL3": {"file": "1a2b3c4d.WL3", "name": "胶片 A"},
      "SHUTTER/3.WAV": {"file": "3f4a5b6c.WAV", "name": "快门 A"}
    },
    "legacy-1.9.2": {
      "LUT/2.WL3L": {"file": "5e6f7a8b.WL3L", "name": "胶片 A"}
    }
  }
}
```

旧 v1 文件首次加载时自动迁移到 v2。旧版本 `loadout.json` 会复制为 `config.json`，旧文件保留。

## 目标文件

| 配置 | LUT 目标文件 | 声音目标文件 |
| --- | --- | --- |
| 主线 C140 | `LUT/1..10.L84` | `SHUTTER/1..5.WAV` |
| 旧主线 B113 | `LUT/1..10.WL3` | `SHUTTER/1..5.WAV` |
| 历史线 1.9.2 | `LUT/1..9.WL3L` | `SHUTTER/1..5.WAV` |

声音编号对应相机“扩展功能”中的“快门声音”类型。

## 支持格式

| 格式 | 处理 |
| --- | --- |
| `.L84` | 主线 C140 LUT，要求 4,259,840 B |
| `.WL3` | 旧主线 B113 LUT，校验 WL3L 头 |
| `.WL3L` | 历史线 LUT，要求 29,500 B |
| `.cube` | 纯 3D 表，转成当前配置目标格式；1D shaper 明确拒绝 |
| `.WAV` | 48 kHz、16 bit、双声道、不超过约 1.28 秒 |

## 生成规则

`core.write_card(..., loadout=...)` 按目标相对路径读取映射：

```python
resolved = loadout.resolve_slot_asset(kind, slot, profile_id, rel)
if resolved.custom:
    target.write_bytes(resolved.source.read_bytes())
else:
    # 使用内置文件并校验哈希
```

目标文件路径不变。没有映射时使用内置文件。不修改 `Z5APP.BIN`、`MENU.DAT` 或固件协议。

## 界面操作

1. 打开“管理自定义资源”Tab。
2. 点击“导入文件”，选择 `.L84`、`.WL3`、`.WL3L`、`.cube` 或 `.WAV`。
3. 左侧选择系统内置资源文件，右侧选择本地文件。
4. 点击“应用替换”。
5. 声音文件可以点击“试听”。
6. 点击“恢复默认”清除选中目标文件的映射，不删除本地文件。

导入、替换、恢复都会写入底部事件流。

## 限制

- `.cube` 只支持纯 3D 表。
- 自定义 LUT 的相机菜单名称和缩略图未实机验证。
- 文件不联网，不连接相机，不写入存储卡。
