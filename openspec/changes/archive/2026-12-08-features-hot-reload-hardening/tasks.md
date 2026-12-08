# Tasks: features-hot-reload-hardening

## 1. 异常与收敛（D1）

- [x] 1.1 `FeaturesConfigError` 定义 + 五校验器/yaml 解析 23 处 `sys.exit(1)` → 打印后 raise（文案保留）
- [x] 1.2 `load_features(strict)`：strict=True 单点 exit（现状）；strict=False 降级（告警 + last-good + 失败 mtime 记账）

## 2. 热加载分支（D2）

- [x] 2.1 `get_features()`：移除 `_features = None` 置空；strict = 首载判定
- [x] 2.2 `get_branding()` 同款加固——实施确认：其实现为 get_features 单行透传（无独立重载逻辑，设计期误判），加固随 2.1 自动覆盖

## 3. 回归（D4）

- [x] 3.1 test_features.py 六用例：last-good / 修正恢复 / 语法错误降级 / 不刷屏 / 首载严格退出 / branding 同链路
- [x] 3.2 真机复现原事故：运行中写入坏文件 → 服务存活 + 接口 last-good + 告警；修正 → split 生效（免重启）

## 4. 收口

- [x] 4.1 `uv run pytest tests/test_features.py -q` 全绿 + 全量后端测试零失败
- [x] 4.2 `openspec validate --all` 收口 + tasks 勾选
