# Changelog

## v1.4.1 — 2026-12-11

风险声明、版权声明与资源界面规范。

- 窗口顶部增加固定风险提示与版权声明横幅；
- 资源 Tab 改为“系统内置资源文件 / 已导入的自定义文件”，显示目标文件与当前映射；
- 移除“槽位、背包、装备”等词，统一为“目标文件、本地文件、应用替换、恢复默认”；
- 移除可选 tkinterdnd2 拖放，界面只使用标准库 tkinter/ttk；
- 错误提示补齐“发生了什么、原因、下一步”；
- 生成逻辑和 loadout.json v2 结构不变。

## v1.4.0 — 2026-12-11

界面与自定义资源管理重构。

- 移除 CustomTkinter；改用纯 `tkinter/ttk`，`theme.py` 统一颜色、字体、DPI、间距和 `clam` 样式；
- 主界面改为两个 Tab：`生成卡模块`、`管理自定义资源`；
- `loadout.json` 升级为 v2：按配置保存“目标相对路径 -> 本地文件”，旧 v1 自动迁移；
- 自定义资源 Tab：左槽位、右本地文件，导入、应用替换、恢复默认、试听；
- 生成逻辑继续使用 `core.write_card(..., loadout=...)`，不改卡模块结构；
- 保留可选 `tkinterdnd2` 拖放，其余第三方 UI 依赖移除。

## v1.3.0 — 2026-12-10

界面呈现与交互重设计，不改生成行为。

- 引入 CustomTkinter 6；新增 `theme.py` 集中调色板、字体、DPI 与缩放；
- 三区布局：顶部状态带/步骤、单主卡片、固定事件流；
- 主流程改为“导入固件 → 配置 → 生成 → 完成”；同屏只有一个强调色主按钮；
- 自定义装备和高级操作移入折叠区；危险操作加二次确认；
- 事件流改为 `[HH:MM:SS] INFO/OK/WARN/ERR  内容`；
- 深色/浅色统一切换；字体使用 Microsoft YaHei UI / Segoe UI / Consolas；
- 保留命令面板、文件选择、拖放和全部生成/配装功能。

## v1.2.1 — 2026-12-10

维护修复。

- 修复配装面板刷新时把 `InventoryItem` 当元组下标访问，导入后装备/卸下刷新会报 `TypeError`；
- 补做 GUI 装备/卸下/恢复默认冒烟验证；
- 不改变 `loadout.json` 格式、生成结果和槽位资源。

## v1.2.0 — 2026-12-10

自定义 LUT / 快门声音“背包 + 槽位 + 配装”。

- 新增 `z5toolkit/loadout.py`：`loadout.json`、`inventory`、`lut_slots`、`sound_slots`、导入/装备/卸下/恢复默认/解析；
- 新增 `z5toolkit/lut_convert.py`：纯 Python 的 17³ WL3L、Z5NM/Z5TH 包装与 3D `.cube` 转换；
- GUI“只生成卡上模块”卡片下新增双栏配装面板：槽位、背包、导入、装备、卸下、试听、日志；
- 声音 5 个槽位，对应相机“快门声音”类型 1..5；LUT 主线 10 槽、历史线 9 槽；
- `core.write_card()` 接受可选 `loadout`，按槽位替换 `LUT/<n>.WL3(L)` / `SHUTTER/<n>.WAV`；不选则完全沿用内置资源；
- 新增 `card.slots` 元数据与 `SYNC_STATUS` 状态；
- 新增 10 个 loadout/转换测试，测试总数 25；
- 未改卡模块内部结构、`MENU.DAT` 和固件协议。

## v1.1.1 — 2026-12-10

维护提交，不改变生成结果。

- 新增 `core.validate_profile()`：构建前校验 profile 清单的字段、哈希、尺寸关系、补丁偏移/重叠、卡文件与模块哈希；
- 校验 `restore.size == stock.main_size + appends_size`，提前拦截这次的 2 B 尺寸错误；
- 校验 `target.size`、`layout.payload_size`、追加区对齐；
- 新增 4 个反向单测（错误 restore 尺寸、错误 target 尺寸、缺 stock、卡模块哈希不符）；
- 测试总数 11 → 15；
- 未改动主线/历史线数据包、固件哈希、p3k/r55 模块。

## v1.1.0 — 2026-12-10

- 同步 nextz5-fw v3.0.0：主线 B113/B108 + p3k，历史线 1.9.2 + r55；
- 新增 `firmware-manifest.json`、`SYNC_STATUS.md`、上游 tag 提醒 Action；
- 主线字体重排 + 105 处补丁 + 11,348 B 追加；
- 原生 Tkinter 三区界面、`Ctrl+K` 命令面板、深浅色、可选拖放；
- exe 双配置端到端验证。
