# Proposal: features-hot-reload-hardening（features.yaml 热加载校验失败不再杀后端）

## Why

2026-12-08 一天内两次实测事故：用户手改 `features.yaml`（login_layout 错放 branding / login_features 错放 appearance），**运行中的后端在下一次 `get_features()` 调用时直接 sys.exit**（热加载路径的严格校验原样触发退出）——健康 000、界面无变化且无任何前端可见提示。严格退出作为「启动期防拼写错误」是合理的，但运行期热加载失败杀掉整个服务是过度的：一次配置手改即全站不可用，且错误只留在后端 stderr。

## What Changes

1. **校验器改为抛异常**：`features.py` 内 23 处 `sys.exit(1)` 改为先打印现有中文错误信息、再 `raise FeaturesConfigError`（新模块异常类）；具体错误文案不变。
2. **启动期保持严格**：`load_features()` 默认 `strict=True`——任何校验/解析失败 → 打印 + `sys.exit(1)`（现状行为不变，main.py 启动与首载防呆不回退）。
3. **热加载路径降级为「沿用上一份可用配置」**：`get_features()` / `get_branding()` 的 mtime 重载分支改走 `strict=False`——失败时记一次告警（stderr，含「修正文件后将自动重载」指引），**沿用内存中的上一份可用配置**，并把失败文件的 mtime 记入缓存（同一份坏文件不逐请求重试刷屏；文件再次修改后自动恢复重载）。
4. `get_features()` 重载前 `_features = None` 的强制置空移除（失败时保住 last-good 的关键；成功路径本就会整体替换，置空无意义）。

## 决策记录

- D-1：启动期严格退出不回退（首次加载失败 = 部署错误，fail-fast 正确）。
- D-2：热加载失败**不回写错误配置、不改内存状态**——校验全部通过后才原子换新（现状成功路径语义，保持）。
- D-3：告警走 stderr print（与该文件现有错误输出形态一致，不引入 logging 依赖变更）。
- D-4：`get_branding()` 的独立 mtime 重载逻辑同款加固（不遗漏重复实现）。

## Capabilities

### 修改

- `features-hot-reload-hardening`（新能力）：热加载失败降级契约。

## Impact

- 仅 `backend/app/core/features.py` + 测试；无 API 形状变化（`/system/features` 失败期间返回 last-good）、无前端变化。
- 风险：低——23 处 exit→raise 为机械替换；热加载新路径有专项回归（坏文件 → last-good → 修正 → 自动恢复）。
