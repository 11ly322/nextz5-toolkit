# 自定义资源管理

v1.4.0 起，自定义 LUT/声音在独立的 `管理自定义资源` Tab 中管理。界面为原生 Tkinter/ttk。

## 1. 数据位置

```text
%APPDATA%\NextZ5Toolkit\
├─ loadout.json
└─ custom_assets\
   ├─ 1a2b3c4d.WL3
   ├─ 5e6f7a8b.WL3L
   ├─ 9c0d1e2f.cube
   └─ 3f4a5b6c.WAV
```

- 导入时用 `shutil.copy2` 拷贝进 `custom_assets/`；
- `loadout.json` 只存文件名和目标相对路径，不存外部绝对路径；
- 目标文件没有映射 = 使用内置资源。

## 2. `loadout.json` v2

```json
{
  "version": 2,
  "inventory": [
    {"id": "1a2b3c4d", "kind": "lut", "name": "胶片 A",
     "file": "1a2b3c4d.WL3", "added_at": "2026-12-11T09:00:00+08:00"}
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

- 目标路径按当前固件配置分别存，主线 `.WL3` 与历史线 `.WL3L` 不互相覆盖；
- 声音目标文件 `1..5` 对应相机「扩展功能 → 快门声音 → 类型 1..5」；
- 旧 v1 文件启动时自动迁移到 v2。

## 3. 支持格式

| 格式 | 处理 |
| --- | --- |
| `.WL3` | 主线 LUT，校验 WL3L 头 |
| `.WL3L` | 历史线 LUT，要求 29,500 B |
| `.cube` | 纯 3D 表，转成当前配置目标格式；1D shaper 明确拒绝 |
| `.WAV` | 48 kHz / 16 bit / 双声道，≤约 1.28 s |

主线 `.WL3` 在裸 WL3L 后追加 `Z5NM` 名称和 `Z5TH` 72×36 PNG 缩略图；转换器为纯 Python。

## 4. 生成衔接

`core.write_card(..., loadout=...)` 按目标相对路径读取映射：

```python
resolved = loadout.resolve_slot_asset(kind, slot, profile_id, rel)
if resolved.custom:
    target.write_bytes(resolved.source.read_bytes())
else:
    # 原内置资源校验/复制
```

目标路径仍是 `LUT/<n>.WL3(L)` / `SHUTTER/<n>.WAV`，不改卡模块结构、`MENU.DAT` 或固件协议。

## 5. 界面操作

- 左侧选择目标文件，右侧选择本地文件；
- “应用替换”：把文件映射到目标文件；
- “恢复默认”：清除选中目标文件的映射，不删除本地文件；
- “试听”：只对声音文件启用，使用 `winsound.PlaySound(path, winsound.SND_FILENAME)`；
- 导入、替换、恢复都会写入底部事件流。

## 6. 限制

- `.cube` 第一版只支持纯 3D 表；
- 自定义 LUT 的相机菜单名称/缩略图未经实机验证；
- 资源管理不联网、不连接相机、不写存储卡。
