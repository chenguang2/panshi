# Design: stream-wizard-lb-desc-row

## 决定

| 项 | 值 |
|---|---|
| 行结构 | 一个 `.form-row`（两栏）：负载均衡 select │ 描述 input |
| Hash Key 行 | 保持在合并行之后（chash 时显示），不改 |
| 宽度 | 两栏各 50%，与向导内既有 form-row 原语一致 |
| 不改 | DNS 分支（`proxy_type === 'dns'`）的域名行布局 |

## 验证

1. `npx vue-tsc -b` 零错误；`StreamProxyFormWizard` 测试绿
2. 真机：四层代理 → 新建 → 第 2 步，负载均衡与描述同排；实测 body 高度下降 ~70px；chash 选中时 Hash Key 仍在下一行
