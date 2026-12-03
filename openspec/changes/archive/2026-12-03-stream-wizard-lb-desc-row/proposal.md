# Proposal: stream-wizard-lb-desc-row

## Why

四层代理向导第 2 步的「负载均衡」独占一个半宽行、「描述」独占一个整行，两项都只有一个控件却各占一行高度（768 视口下 step2 本就出现纵向滚动）。2026-12-03 用户指出：负载均衡与描述放同一行即可减少高度。

## What Changes

- `StreamProxyFormWizard.vue` 四层分支（`proxy_type !== 'dns'`）：把「描述」移入「负载均衡」所在的 `.form-row` 作为第二列，删除原独立描述行。
- chash 的 Hash Key 提示行保持在合并行下方（顺序：负载均衡│描述 → Hash Key）。
- 纯布局变更：字段、v-model（`form.load_balance` / `form.description`）、校验、提交载荷全部不变。
- 与 ⑥（四层向导双栏重设计，设计评审中）不冲突：⑥ 的左栏本就采用「负载均衡│描述」同行，本变更先落地该单点收益。

## Impact

- `frontend/src/components/StreamProxyFormWizard.vue` 一段模板
- 预期 step2 body 高度 −70px（一个 label+input+间距行）
