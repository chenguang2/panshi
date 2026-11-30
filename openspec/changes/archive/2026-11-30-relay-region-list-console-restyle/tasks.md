# Tasks

## 1. RED：源码守卫先行（mockupParity rr-①…）

- [x] 1.1 rr-① l5-card 单卡 + grid-table + 数值滚动（非 max-content）
- [x] 1.2 rr-② TableToolbar + 列配置（relay_region_standalone 键）+ 指引横幅 relay-guide + 旧 viewbar/card-header 退役
- [x] 1.3 rr-③ 状态 chips 行（启用/禁用/清单缺组）+ 旧状态下拉退役（前端聚合，全量页）
- [x] 1.4 rr-④ 页头徽标（挂接集群 + 网关主机）
- [x] 1.5 rr-⑤ 列顺序宇宙含 index + resolveOrderedColumns 单点
- [x] 1.6 rr-⑥ 行内动作家族：测试 btn-ghost、下发配置 op-pub、⋯ 三圆横排（表格与拓扑卡双处）、更多 ▾ 退役

## 2. 实现

- [x] 2.1 页头：PageStatBadges（挂接集群/网关主机，regions 派生）
- [x] 2.2 指引横幅一行化（relay-guide + 展开/收起，原 banner+install-guide 内容收进折叠）
- [x] 2.3 工具条：TableToolbar（搜索150 + seg 拓扑|表格 + 刷新 + 列配置 relay_region_standalone）；状态下拉退役 → chips 行（前端聚合）
- [x] 2.4 表格：grid-table + fit/drag/列配置 + 挂接列新增 + 客户端搜索/状态过滤（displayedRegions）
- [x] 2.5 行内动作：测试 btn-ghost、下发配置 op-pub、⋯ dots + l5-action-menu（更多 ▾ 退役）；静态分页条 共 N 个区域
- [x] 2.6 RelayTopologyCard：测试/下发配置 btn-ghost、更多 ▾ → dots + l5-action-menu（9 项文案不变）
- [x] 2.7 拓扑视图 v-for 改 displayedRegions（chips/搜索同时过滤两视图）

## 3. 测试反转与回归

- [x] 3.1 `RelayGateways.test.ts` 68 例断言反转（工具条/chips/动作形态）；补行选中…（无勾选）→ 补 chips 过滤/搜索/seg 切换用例
- [x] 3.2 `vue-tsc -b` + 定向 vitest 全绿

## 4. 真机验证与收口

- [x] 4.1 Playwright 双视图截图对照设计稿；chips/搜索过滤生效；seg 切换生效
- [x] 4.2 `openspec validate --all` 通过

- [x] 2.x 附带：页头保留「全量体检」次级按钮（设计稿漏画的真实能力，#90 合规）并同步设计稿；拓扑卡头部补 op-pub「下发配置」（设计稿动作家族）；「下发中…/测试中…」文案保留
- [x] 3.x 附带：RelayGateways.test 补 Pinia setup（拓扑卡无 Pinia 依赖但页内 useColumnConfig 需要）；6 例断言反转（说明卡收起态/health-time dash/行内动作家族/动作列宽 180/seg 选择器/新建两入口）
- [x] 4.x 补记：真机（1600×1000）默认拓扑视图 5 卡 ✓；chips 4 枚真实计数 ✓；表格 5 行 1:1（dash 时间）✓；行内动作家族量测 ✓（ghost/op-pub/dots 均 12px）；禁用过滤生效 ✓；无横向溢出 ✓；截图 `/tmp/opencode/rr-real-final.png`（表格）`/tmp/opencode/rr-real-topo.png`（拓扑）

- [x] 5. 拓扑重排裁决（2026-11-30 二轮，设计页 relay-regions.html 已确认）：三实体卡（平台/网关机/挂接集群）+ 两 edge 连线——SSH 跳板 chip 归平台→网关机 edge（登记即创建机器身份），HTTP 腿 chip 挪网关机→集群 edge 白名单 chips 前；grid 150/230/280/300/minmax(280,1fr)；nextStepOf 指引序列反转（SSH 跳板→HTTP 腿→补账号→初始化…，初始化执行仍不受 HTTP 门控）；卡头「下发配置」补 steady 门控（B″：非稳态无下发入口）；守卫 rr-⑩ 更新
- [x] 6. 8443 白名单 chip 可点击（用户裁决 A）：emit whitelist → 视图 openWhitelistPopover——bodyHtml 名单明细（whitelist_state 四态 dot+标签）+ 图例 + link「查看将写入内容」（config-preview）+ primary「重新初始化白名单」（既有下发确认流程）；pop 引擎加 bodyHtml 插槽（正文渲染于动作行之上，v-html 内容 :deep() 选择器）；守卫 rr-⑪

- [x] 7. 体检可观测性（2026-11-30 用户两轮反馈）：①段摘要点名失败节点（「节点 <ip> …」）②探测全部启用节点（原每集群抽 1 台，正常节点无结果可看）③摘要带「N/M 台正常」④集群卡节点行健康标记对称（通过 ✓ 绿 / 失败 ✗ 红，自跳节点带「自跳直连 ✓」）——backend RED→GREEN（test_seg3_error_names_the_node / test_seg3_probes_all_nodes_and_summary_counts），_sample_nodes 死代码移除；真机 areatest 3/4 台正常 + 63.213 自跳✓ / 63.214 ✓ / 63.215 ✓ / 0.24 ✗
- [x] 8. 拓扑 grid 定宽改弹性 minmax 五列（用户实测：定宽最小总宽 ~1300px 窄窗必出横向滚动条，edge 列宽于内容留大空白）——六档视口扫描 1600/1536/1440/1366/1280/1200 全 0 溢出，1440 截图箭头紧贴集群卡；rr-⑩ 守卫与设计稿同步
- [x] 9. 网关清单备份迁出 inventory/（用户批准第 2 项）：`gateways.bak.*` → `ansible/inventory_backups/`（inventory 同级，逃出 runner 递归扫描）——实际落点与提案不同：`inventory/backups/` 仍在递归扫描内（本轮告警里 host.bak.* 被解析即实证），必须 inventory 之外才能根治；存量已迁移；service `_backup_dir_for` + 3 例测试更新（RED→GREEN）；复跑 areatest init rc=0 37.8s 无 gateways.bak 告警
- [x] 10. 白名单「未开始」状态（用户裁决：白名单步骤在挂接集群之后）：未挂接集群时 chip = dim「8443 白名单 · 未开始」不可点击（不再显示「0 节点 + 明细加载中」伪状态）；清单条 0 启用节点 → 「白名单 空 · 无启用节点 · 挂接集群并启用后下发」；popover 仅拓扑缺失时显示加载中
- [x] 11. 腿 chip「保存并测试」改单腿探活（用户裁决 A）：新增 GET /relay/health-check/leg（region+leg=http|ssh，复用 _tcp_probe，只读不触库不写快照）+ relay_health.check_leg_region + 匿名采样；前端两条腿 chip 保存链改调 probeRelayLeg，toast 回显「HTTP腿可达 · Nms / 不可达：<原因>」，卡头「测试」保持全量——真机验证保存后仅发 /health-check/leg 请求，63.214 不可达 toast 如实报错（平台 curl rc=7 实证）
- [x] 12. sshd PermitOpen chip 三态（用户裁决）：经跳板 SSH 转发探活成功 → ✓；体检证据含 administratively prohibited → ✗ 红（呼应跳板转发待配置黄框）；未体检/SSH 腿失败但归因节点侧 → dim「未验证」（ssh_skipped 自跳直连不算转发证据，不冒充结论）——HEALTH_OK 旧 ✓ 断言随之翻转（其 SSH 节点为自跳）；真机 areatest 体检后 ✓ / 未体检卡未验证
- [x] 13. 拓扑卡头部动作与表格行内动作统一（用户实测：测试钮 h25/pad3-10/r6、⋯ 退化浏览器默认——塑形规则锁在 .table-container.l5-card 下够不到 .topo-view）：style.css 增 .topo-card .th-actions 同款解剖块（btn-sm h24/pad 0 6/fw400/r4 + ⋯ 26×24 描边锚点 fs12 + hover accent 三件套），逐值量测两视图一致；设计稿三卡头部 测试→op-btn、下发配置→op-pub
