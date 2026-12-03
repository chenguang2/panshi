# Design: user-modal-twocol-fit（④-F）

## 布局定稿（= 已批准详版页 docs/ui/tmp/user-modal-xl-twocol.html）

```
m-xl 1000px；body grid: 320px | 1fr（gap 32px）
左栏（右边框分隔）                右栏
  账号                            资源权限（sec-title：27 项 · 组头全选/半选/取消）
   用户名* │ 密码*（编辑=重置密码+重置钮）   6 张 .perm-group 卡片（现网选择方式）
   角色*  │ 状态 启用│禁用 seg              · 组头：全选框+组名+计数（未选「9 项」，有选「9 项 · 已选 n/9」）
  ── 虚线分隔 ──                          · 卡体 auto-fill minmax(130px)（4 列）
   集群权限 · 已选 n/11                    · 「SSL 证书（CA / 服务器）」跨两列
   已选集群标签 × │ ＋ 选择集群
管理员态（v2，2026-12-03 用户裁决）：双栏骨架不变、控件零错位——左栏账号原位（集群权限块随现网行为隐藏），右栏原权限区整体替换为「权限」说明面板（管理员 = 全部资源与全部集群）
```

## 用户已裁决的三点（2026-12-03，详版页呈报时「可以」）

1. 状态控件：勾选框 → 分段选择（与 ① 对齐；`formState.status` 布尔不变，提交仍 `? 1 : 0`）
2. admin 态右栏：取「说明面板」方案；初版回落单列致控件错位，v2 修订为双栏保持（详版页状态 4 已批）
3. 集群多选：沿用现网 chips + 「选择集群」二次弹层（Cluster Picker Modal 不动）

## 实现要点

- **结构/类名保留**：`.permissions-section`（资源/集群两节，admin 隐藏断言依赖）、`.perm-groups/.perm-group/.perm-group-header/.perm-group-count/.perm-group-body/.perm-group-item`、`.selected-cluster-tag/.select-clusters-btn`、formErrors、togglePermGroup/togglePerm/onRoleChange/集群 picker 快照逻辑——全部不动
- **新增**：`um-cols/um-left/um-right/um-admin-note` 布局类；`setStatus(v: boolean)`（模板多语句禁令，#25）；`permCountText(items)` 计数文案；SSL 项 `perm-span2`
- **密度微调**（scoped CSS 原地改值，注释标现网值）：`.perm-groups` gap 10→5；`.perm-group-header` padding 9px 14px→4px 12px；`.perm-group-body` padding 8px 14px 10px→5px 12px 7px、minmax(150px)→minmax(130px)、gap 4px 8px→2px 8px；item 13px→12.5px/1.3
- **宽度**：`modal modal-wide` → `modal m-xl`（尺寸档唯一；modal-wide 是 m-lg 别名，此处不再用）
- **文案**：原「分配用户可操作的资源模块（勾选分类可全选/取消该分类下所有项目）」提示由 sec-title 括注「组头全选 / 半选 / 取消」承载（信息等价，单独提示行删除——报告中向用户标注，可否决）
- **测试反转**：UserList.test.ts `.modal-wide` → `.m-xl`；「启用 + 节点任务 ≥2 勾选」→「≥1」（启用勾选框已退役为分段）

## 验证

1. RED：modal-fit.spec.ts 增 ④ 用例（打开→断言零滚→切管理员→再断言零滚），实现前红
2. GREEN：e2e 全绿；UserList.test / UserList.pagination.test 绿；`npx vue-tsc -b` 零错误
3. 截图：创建态/勾选态（组头三态）/编辑态/管理员态 四张存 `verification/`
4. `openspec validate user-modal-twocol-fit` 0 error
