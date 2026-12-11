# 贡献指南

本文件说明代码风格、提交规范、测试和 PR 流程。

## 范围

- 本项目处理本地文件，不连接相机，不访问网络。
- 不修改固件侧协议，不修改卡模块内部文件结构。
- 生成结果必须通过 `selftest`、单元测试和哈希校验。

## 代码风格

- Python 3.10 或更高版本。
- 使用 4 个空格缩进，遵循 PEP 8。
- 公共函数写简短 docstring。
- UI 使用 CustomTkinter（CC0），颜色和字体集中在 `src/z5toolkit/ui/theme.py`。
- 颜色、字体和控件样式集中在 `src/z5toolkit/ui/theme.py`。
- 不在 UI 代码中写硬编码颜色值。
- 不修改生成逻辑时，不重构无关模块。

## 目录

| 目录 | 内容 |
| --- | --- |
| `src/z5toolkit/` | 核心源码 |
| `src/z5toolkit/ui/` | CustomTkinter 界面 |
| `data/` | profile 补丁、卡文件和字体数据 |
| `docs/` | 用户和开发文档 |
| `tests/` | 单元测试 |
| `tools/` | 打包和同步检查脚本 |
| `licenses/` | 第三方许可证文本 |

## 提交规范

使用 Conventional Commits：

```text
feat: add custom LUT mapping
fix: reject mismatched card hash
docs: rewrite security policy
refactor: move package to src
test: cover loadout v1 migration
build: update PyInstaller path
chore: remove unused constants
```

提交信息使用英文动词开头，正文可写中文。一个提交只处理一件事。

### 修改范围

- `feat`：新增用户可见功能。
- `fix`：修复缺陷。
- `docs`：文档和注释。
- `refactor`：不改变行为的结构调整。
- `test`：测试。
- `build`：打包和依赖配置。
- `chore`：清理和维护。

## 测试

```powershell
python -m pip install -e .
python -m unittest discover -s tests -v
python -m z5toolkit selftest
python -m z5toolkit verify --source Z_5_0150.bin
```

未实机验证的结果必须标记为候选。

## PR 流程

1. 从 `main` 创建分支。
2. 修改代码、测试和文档。
3. 运行测试和 `selftest`。
4. 更新 `CHANGELOG.md` 的 Unreleased 区块。
5. 提交 PR，说明修改对象、测试结果和风险。
6. 维护者检查生成结果、文档和许可声明后合并。

### PR 检查表

| 检查项 | 要求 |
| --- | --- |
| 单元测试 | 全部通过 |
| `selftest` | 通过 |
| 文档 | 相关文档已更新 |
| 变更记录 | Unreleased 已更新 |
| 许可声明 | 未引入不兼容资源 |
| 生成结果 | 哈希未意外变化 |

## 文档规则

- 每篇文档开头说明用途。
- 使用标准术语：导入、替换、生成、恢复默认、写入。
- 不使用夸张、比喻或游戏类词汇。
- 错误说明包含发生了什么、原因、下一步。
- 同一概念使用同一个词。

## 许可

贡献的代码按 MIT 许可发布。见根目录 `LICENSE`。
