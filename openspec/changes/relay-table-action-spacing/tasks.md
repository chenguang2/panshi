# Tasks

- [x] 1. RelayGateways.vue scoped 样式：`.relay-gateways .action-cell { display: inline-flex; align-items: center; gap: 8px }` + `.relay-gateways .action-cell .action-trigger-btn { margin-left: 0 }`（注释记录根因：全站唯一无布局规则的动作容器，0px/6px 一近一远）
- [x] 2. RelayGateways.test.ts 补源码级断言（action-cell 容器 inline-flex/gap 8px + 触发器 margin 归零）
- [x] 3. 真机 Playwright 量测表格视图行内三钮两段间距相等（8px）+ 截图存档
