# 贡献指南

本文件说明代码、数据和文档的修改规则。

## 范围

- 本项目处理本地文件，不连接相机，不访问网络。
- 不修改固件侧协议，不修改卡模块内部文件结构。
- 生成结果必须通过 `selftest`、单元测试和哈希校验。

## 目录

| 目录 | 内容 |
| --- | --- |
| `z5toolkit/` | Python 源码 |
| `data/` | profile 补丁、卡文件和字体数据 |
| `docs/` | 用户和开发文档 |
| `tests/` | 单元测试 |
| `tools/` | 打包和同步检查脚本 |
| `licenses/` | 第三方许可证文本 |

## 修改流程

1. 修改前运行 `python -m unittest discover -s tests -v` 和 `python -m z5toolkit selftest`。
2. 修改 profile 数据时同步更新 `firmware-manifest.json` 和相关 `patches.json`。
3. 生成结果变化时更新 `CHANGELOG.md`。
4. 功能覆盖变化时更新 `SYNC_STATUS.md`。
5. 提交信息说明修改对象和结果。

## 测试

```powershell
python -m unittest discover -s tests -v
python -m z5toolkit selftest
python -m z5toolkit verify --source Z_5_0150.bin
```

未实机验证的结果必须标记为候选。

## 文档规则

- 每篇文档开头说明用途。
- 使用标准术语：导入、替换、生成、恢复默认、写入。
- 不使用夸张、比喻或游戏类词汇。
- 错误说明包含发生了什么、原因、下一步。
- 同一概念使用同一个词。

## 许可

贡献的代码按 MIT 许可发布。见根目录 `LICENSE`。
