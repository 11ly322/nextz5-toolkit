# Changelog

所有重要变更记录在本文件。格式参考 Keep a Changelog。

## [Unreleased]

## [2.1.0] - 2026-12-20

### Added

- 新增 `mainline-c140`：C125 固件 + C140 卡模块，默认配置切换到 v4.0.0。
- 支持 `LUT/1..10.L84` 内置资源和 `.L84` 自定义 LUT。
- 回原厂支持只含原厂 MAIN 的 `EG165050.BIN`。

### Changed

- 工具同步基线从 nextz5-fw v3.0.0 更新为 v4.0.0。

## [2.0.0] - 2026-12-11

### Added

- 新增 CustomTkinter 界面、浅色和深色模式、侧边导航、资源页和日志页。
- 新增原生 `winsound` 试听和资源映射操作。

### Changed

- 自定义资源配置文件从 `loadout.json` 迁移为 `config.json`，旧文件保留。
- 界面入口改为 `src/z5toolkit/ui/app.py`，`gui.py` 只保留兼容入口。
- README 增加徽章、Mermaid 数据流、截图和折叠技术说明。

### Removed

- 移除 Tkinter/ttk 界面和 `theme.py` 的 ttk 样式定义。

## [1.5.1] - 2026-12-11

### Added

- README 增加 License、Python、Release 徽章和 GitHub Alert。
- 增加 1px 水平分隔线样式。

### Changed

- 主背景改为 `#F3F4F6`，分割线改为 `#E5E7EB`。
- 顶部警示条改为浅红背景和深红文字。
- SECURITY、CONTRIBUTING、CHANGELOG 增加标题层级、引用块和检查表。

## [1.5.0] - 2026-12-11

### Added

- 新增 `SECURITY.md`、GitHub Issue 模板和 `pyproject.toml`。
- 新增 `src/z5toolkit` 包布局和 console script `nextz5-toolkit`。

### Changed

- 根目录只保留开源元数据和文档，运行与打包脚本移入包目录和 `tools/`。
- README 顶部改为 AS IS 免责声明和版权声明。
- 文档和 UI 文案统一为工程术语。

### Removed

- 删除根目录 `nextz5-toolkit.py` 和 `build_exe.ps1`。
- 删除未使用的 `theme.SPACE`、`lut_convert.make_thumb` 和 `loadout._item_by_file`。

## [1.4.2] - 2026-12-11

### Added

- 新增 `CONTRIBUTING.md`、`docs/README.md` 和各目录 README。

### Changed

- README、CHANGELOG、SYNC_STATUS 重写。
- `docs/` 重组为 `01-usage`、`02-safety`、`03-features`、`04-development`。
- 顶部风险与版权声明补齐数据丢失、保修失效和责任边界。

### Removed

- 删除重复的 `docs/SYNC_STATUS.md`。

## [1.4.1] - 2026-12-11

### Added

- 顶部固定风险提示与版权声明横幅。
- 资源界面显示目标文件和当前映射。

### Changed

- 资源管理术语统一为“系统内置资源文件”“已导入的自定义文件”“应用替换”“恢复默认”。
- 错误提示补齐原因和下一步。

### Removed

- 移除可选 `tkinterdnd2` 拖放依赖。

## [1.4.0] - 2026-12-11

### Added

- 自定义 LUT 和声音映射，`loadout.json` v2 目标路径映射。
- 资源管理 Tab。

### Changed

- 界面改为纯 ttk 两 Tab。
- 旧 v1 `loadout.json` 自动迁移到 v2。

### Removed

- 移除 CustomTkinter 和 darkdetect。

## [1.3.0] - 2026-12-10

### Added

- 单主卡片、步骤指示、折叠次级操作和统一事件流。

### Changed

- 界面改为 CustomTkinter 三区布局。

## [1.2.1] - 2026-12-10

### Fixed

- 修复资源管理界面刷新时把文件对象当数组访问的问题。

## [1.2.0] - 2026-12-10

### Added

- 自定义 LUT 和快门声音映射。
- 支持 `.WL3`、`.WL3L`、`.cube` 和 `.WAV`。

## [1.1.1] - 2026-12-10

### Added

- profile 清单校验，拦截尺寸错误、重叠补丁和卡文件哈希不匹配。

## [1.1.0] - 2026-12-10

### Added

- 同步 nextz5-fw v3.0.0。
- 主线 B113 和历史线 1.9.2 两套配置。
