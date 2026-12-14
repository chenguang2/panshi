# Design

## Context

全站弹窗/抽屉是常驻挂载（父组件用 `:visible`/`v-model:visible` 控制显隐，非 `v-if`），组件实例只创建一次，局部状态跨打开保留。表单类弹窗已按 `watch(visible)` 全量复位惯例处理（先例 `route-form-modal-state-reset`：全量复位 + `formSession` 自增作 `:key` 强制重挂载子组件）。本次盘查发现的两处残留均为**非表单状态**，逃过了以表单为中心的复位惯例：

- `NodeExecutionResultDrawer.vue`：`activeTab` 是组件级 ref，唯一写点是 `watch(props.result)` 的「rc≠0 → 跳 stderr」，打开时不复位。三个消费方（NodeList 安装、EdgeAutostart 自启动、RelayGateways 中继 init/push）都是「每次执行开/关一次抽屉」。
- `SslViewDrawer.vue`：`mtlsViewExpanded` 是折叠布尔，换证书的防串钥 watch（ssl-ux-review-fixes）复位了 `showPrivateKey`/`showSignKey`/`liveKeys`，漏了它。

## Goals / Non-Goals

**Goals:**

- 修复两处残留，行为可被组件测试钉死。
- 把「非表单状态也要复位」升格为仓库级约定（AGENTS.md），防未来新增弹窗重蹈。

**Non-Goals:**

- 不全量迁移存量弹窗到某种统一复位机制（触碰才改）。
- **不预建 `useModalSession` composable**：`:key` 重挂载只能复位子组件内部状态，抽屉自身的组件级 ref（如 `activeTab`）复位不了它；当前无真实消费方，预建即死代码（knip 红，#46）。机制先例已有（`formSession`），首个新增弹窗消费方出现时再抽取。
- 不改变「执行期间用户停留在 stdout watching、失败结果到达自动跳 stderr」的既有语义（本次只加「打开时复位」，不改 result 到达时的跳转逻辑）。

## Decisions

1. **① 的复位触发点 = `visible` false→true**：三消费方均为每任务开/关一次抽屉，打开即回概要最符合「打开抽屉 = 看当前任务的初始视图」。实现为组件内一行 watch；同一失败任务重开也回概要（可接受：打开即概要是标准起点）。
2. **② 的复位触发点 = `cert` prop 变化**：并入既有防串钥 watch，与私钥显示态同待遇（换记录即复位）。同一证书关开抽屉保留展开偏好（与列配置持久化同类，属查看偏好，不算残留）。
3. **守卫形式 = 组件测试**（行为级），不写全站 source test：「复位清单是否完整」静态分析证明不了，source test 只能拦「完全没写 watch」的新组件，价值有限（盘查报告已述）。

## Risks / Trade-offs

- ① 复位 watch 与 result 跳转 watch 的触发顺序：visible 复位在前（打开时 result 尚为 null 或旧值），result 到达在后，二者互不覆盖；若同一拍内同时发生（重开同一失败任务且 result 已在），以 visible watch 先回概要、result watch 后跳 stderr 结束——符合「失败任务看错误输出」的直觉。
- ② 一行复位无行为外溢：mTLS 折叠块只在该证书会话内有意义。
