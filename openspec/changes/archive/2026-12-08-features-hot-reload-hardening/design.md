# Design: features-hot-reload-hardening

## D1 异常与退出点收敛

- 新增 `class FeaturesConfigError(RuntimeError)`（模块级）。
- 五个校验器（`_validate` / `_validate_concurrency` / `_validate_branding` / `_validate_limits` / `_validate_appearance`）与 `load_features` 的 yaml 解析错误：**保留现有中文 stderr 打印**，`sys.exit(1)` → `raise FeaturesConfigError("features.yaml 校验失败")`（23 处机械替换；具体原因已在打印行）。
- `load_features(path, *, strict: bool = True)`：
  - `strict=True`（缺省，启动/首载）：捕获 `FeaturesConfigError` / `yaml.YAMLError` → `sys.exit(1)`（单一退出点，现状语义）。
  - `strict=False`（热加载）：捕获后打印 `错误: features.yaml 热加载失败，沿用上一份可用配置（修正 features.yaml 后将自动恢复重载）`，**返回旧 `_features`**，并把失败文件的当前 mtime 写入 `_features_mtime`（防逐请求重试刷屏；文件再改即自然重试）。
  - 失败路径**不触碰 `_features`**（校验器全部抛在交换之前，成功才整体替换——现状已保证）。

## D2 get_features / get_branding 热加载分支

- `get_features()`：移除重载前 `_features = None` 强制置空；判定 `strict = _features is None`（首载严格、热加载降级）。
- `get_branding()`：其自带的一份独立 mtime 重载逻辑（features.py L247-292 区域）同款改造（D4），退出点同样收敛。

## D3 时序保证（回归锚点）

| 场景 | 预期 |
|---|---|
| 启动/首载 + 坏文件 | SystemExit（现状不变） |
| 运行中改坏文件 → get_features | 返回 last-good；stderr 告警一次；不退出 |
| 同一坏文件重复 get_features | 不重复告警刷屏（mtime 已记账） |
| 修正文件 → get_features | 新配置生效（mtime 变化 → 重新加载成功） |
| get_branding 同链路 | 同 last-good 行为 |

## D4 测试

`backend/tests/test_features.py` 追加（复用 `_point_features_at` 夹具）：

1. `test_hot_reload_invalid_keeps_last_good`：先加载合法 → 覆写为未知 appearance 键 → `get_features()` 不抛且返回旧值；stderr 含「沿用上一份可用配置」
2. `test_hot_reload_recovers_after_fix`：接上例 → 写回合法 → 新值生效
3. `test_hot_reload_malformed_yaml_keeps_last_good`：YAML 语法错误（非校验错误）同降级
4. `test_hot_reload_no_retry_spam`：坏文件期间多次调用仅告警一次（用 capsys 计数）
5. `test_first_load_invalid_still_exits`：`_features=None` + 坏文件 → SystemExit（D1 严格锚点）
6. `test_get_branding_hot_reload_keeps_last_good`：branding 同链路
