# 自定义 LUT / 快门声音配装

v1.2.0 新增。模型参照游戏“自定义装备”：背包、槽位、配装、恢复默认。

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
- `loadout.json` 只记录文件名，**不存绝对路径**；
- 槽位未出现在映射中 = 使用内置资源。

示例：

```json
{
  "version": 1,
  "inventory": [
    {"id": "1a2b3c4d", "kind": "lut", "name": "胶片 A",
     "file": "1a2b3c4d.WL3", "added_at": "2026-12-10T21:00:00+08:00"}
  ],
  "lut_slots": {"2": {"type": "custom", "id": "1a2b3c4d"}},
  "sound_slots": {"3": {"type": "custom", "id": "..."}}
}
```

## 2. 槽位

| 类型 | 槽位 | 目标文件 |
| --- | --- | --- |
| LUT（主线） | `1`..`10` | `LUT/1.WL3` … `10.WL3` |
| LUT（历史线） | `1`..`9` | `LUT/1.WL3L` … `9.WL3L` |
| 声音 | `1`..`5` | `SHUTTER/1.WAV` … `5.WAV` |

- 声音 5 个槽位对应相机「扩展功能 → 快门声音 → 类型 1..5」；装备到槽位 3 后，相机里要选类型 3 才会播放。
- 一个背包项可以同时装备到多个 LUT 槽位。
- LUT 槽位随当前配置动态显示：主线 10、历史线 9。

## 3. 支持的导入格式

| 格式 | 处理 |
| --- | --- |
| `.WL3` | 主线 LUT，校验 WL3L 头；原样复制到 `LUT/<n>.WL3` |
| `.WL3L` | 历史线 LUT，要求 29,500 B 裸表 |
| `.cube` | 3D LUT 文本，转成当前配置的目标格式；装备/生成时转换并缓存 |
| `.WAV` | 48 kHz / 16 bit / 双声道，≤约 1.28 s |

`.cube` 第一版只支持 **纯 3D** 表（`LUT_3D_SIZE` + 数据行，允许 `DOMAIN_MIN/MAX`）。带 `LUT_1D_SIZE` shaper 的 cube 会明确报错，不会静默生成错误文件。转换器是纯 Python，不引入 numpy/ffmpeg。

主线 `.WL3` 在裸 WL3L 表后追加：

```text
Z5NM + 中文名 32 B（UTF-16LE，最多 16 字）+ 英文名 16 B（ASCII）
Z5TH + u32 长度 + 72×36 PNG 缩略图
```

缩略图由转换器按 LUT 生成近似预览；不修改卡模块内部结构。

## 4. 生成衔接

`core.write_card(..., loadout=...)` 对每个选中的卡文件判断槽位：

```python
resolved = loadout.resolve_slot_asset(kind, slot, profile_id, rel)
if resolved.custom:
    target.write_bytes(resolved.source.read_bytes())
else:
    # 原有内置资源校验/复制
```

目标路径仍是原来的 `LUT/<n>.WL3` / `SHUTTER/<n>.WAV`，所以：

- 不改 `Z5APP.BIN`；
- 不改 `MENU.DAT`；
- 不改固件侧协议；
- 不选自定义时行为与 v1.1.1 完全一致。

生成前事件流打印：

```text
配装：LUT 自定义 3/10，声音 自定义 1/5
```

## 5. 恢复默认与限制

- 「卸下」只移除该槽位；「全部恢复默认」清空全部槽位，背包保留。
- `.cube` 转换结果按 `<id>-<profile>` 缓存在 `custom_assets/`；换配置会重新生成对应格式。
- 未实机验证自定义 LUT 的相机显示/缩略图；卡模块文件结构未改。
- 声音试听用 `winsound.PlaySound(path, winsound.SND_FILENAME)`；非 Windows 源码运行只提示不支持。
- 自定义资源不进入仓库，也不上传网络。
