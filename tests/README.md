# tests

单元测试目录。

```powershell
python -m pip install -e .
python -m unittest discover -s tests -v
```

测试覆盖容器校验、profile 数据、卡文件哈希、loadout v1 迁移、v2 映射和生成覆盖逻辑。测试不连接相机，不访问网络。
