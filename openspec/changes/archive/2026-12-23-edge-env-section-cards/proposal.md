# Proposal: edge-env-section-cards

## Why

用户对 edge.env 两页的视觉区隔与跨页一致性审查（2026-12-23，三轮设计页裁决）提出四个问题：

1. **跨页交互不一致**：高级配置中间区有「分组折叠 + 展开全部/收起全部」，常用配置没有——「edge.env 配置的中间的页面没有像 edge.env 高级配置 的中间的分类显示和全部打开/关闭按钮」。
2. **节内区隔混乱、大类归属不清**：节内三种容器语言混用（小节标题漂浮纯文本、＋添加按钮挂在列表盒外、上传上限行第三种自框），且「HTTP 层的东西没有包在一起，用户不知道这里面的都是 HTTP 层的」。
3. **专家页 string-list 字段裸行**：`lua.package.lpath/cpath/dpath` 等 11 处无框无分隔，「显示不好看」。
4. **`stream.admin.listen` 显示 `[object Object]`**：schema 把该字段定义为 string-list，而其真实形态是监听条目数组（`- addr: unix:…`），渲染器对对象元素 `String()` 序列化成字面量。

裁决过程（设计页 = 真实 DOM 快照 + 现网 CSS 提取 + 提案增量，`docs/ui/tmp/`）：
- 第一轮：折叠方案定为**方案 1**（页签条右端单颗上下文按钮）；区隔先按「子小节分卡 + 表格化列头」做，被否——「表格化列头没有必要」「还是没解决区隔的问题，我的意思是例如 HTTP 层都包在一起」。
- 第二轮（定稿）：**大类卡**——一个大类一张卡，节头变卡片头，全部内容收进卡体。
- 第三轮：专家页同构大类卡 + string-list 盒；期间发现并修复 flexbox 陷阱（点收起后卡片缩成 14px 细条）。

## What Changes

- **普通页（`/edge-env` 常用配置）**：
  - 五个配置节（HTTP 层 / 四层代理 / 插件开关 / 日志轮转 / 受信地址）改为**大类卡**：节头变卡片头（浅底条：标题 + 描述 + 计数 + 折叠箭头 ▾），全部小节收进卡体，小节间用分隔线 + 小节标题区隔；无表格列头；卡内元素（列表盒 / ＋添加按钮 / 上限行）样式保持。
  - 页签条右端新增**单颗「全部收起 / 全部展开」上下文按钮**（仅结构化 + 非专家模式显示）；节头可点击折叠（键盘 Enter/Space 可达，aria-expanded），收起只剩卡片头。
  - 右侧「配置摘要」定位联动：已折叠的目标节**自动展开**再滚动闪烁高亮。
  - 折叠为**纯呈现层**：不写 `editorContent`、不产生未发布修改；状态会话内保持（切节点 / 切 YAML 页签不重置）、不持久化、进页默认全展开。
- **专家页（`/edge-env/advanced` 全部参数）**：
  - 十个分组从「平铺段 + 胶囊按钮头」改为**大类卡**（同款卡片头，分组描述从卡体移入头条第二行；模块开关卡底色对齐 `var(--bg)`）；折叠 / 搜索 / 展开收起全部 / 摘要定位语义不变。
  - 分组卡带 **`flex-shrink: 0`**：`.ee-expert` 是高度受限纵向 flex 容器，`overflow: hidden` 的 flex 子项会失去「内容最小高度」自动保护而被压缩裁切（设计页实测教训，新增源码守卫钉死）。
  - `lua.package.lpath` 等 **11 处 string-list 字段表格盒化**：边框 + 行分隔线 + 输入列自适应拉宽 + 「＋添加项」收为盒底虚线行，与监听盒同构。
- **`stream.admin.listen` 修复**：`edgeEnvStructure` 新增 `streamAdmin` 监听目标（对象数组 / 裸字符串两形态兼容）；schema 字段改为 custom（`streamAdminListen`，label 管理面监听）；专家页新增四层管理面监听编辑器（addr 行 + UNIX 徽标 + 增删，新增默认 `unix:logs/edge_stream_monitor.sock`）；该字段为可选监控 socket，允许清空（`onRemoveListen` 守卫同步修正 target 取值错误）。
- 不在本变更：后端（零改动）、用户手册 16/17 章更新（卡片形态描述与重拍截图属后续手册批次）、普通页不渲染 streamAdmin 字段（低频监控 socket，保持 6 类）。

## Capabilities

### New Capabilities

- `edge-env-section-cards`：两页大类卡解剖、普通页配置节折叠与全部收起/展开、专家页分组卡（含 flex-shrink 防线）、string-list 表格盒、四层管理面监听编辑器。

### Modified Capabilities

（无——`edge-env-workbench` 与 `edge-env-expert-mode` 的既有场景全部保持：结构化双模、文本级写回、监听 ≥1 保留、分组折叠/搜索/摘要定位语义不变。）

## Impact

- **前端**：`EdgeEnv.vue`（模板节体包裹 + 折叠状态 + 页签按钮 + CSS）、`EdgeEnvExpertForm.vue`（卡片头重排 + CSS + streamAdmin 编辑器 + 守卫修正）、`config/edgeEnvSchema.ts`（字段类型修正）、`utils/edgeEnvStructure.ts`（streamAdmin 目标与解析）。
- **测试**：`EdgeEnv.test.ts`（+7 例）、`EdgeEnvExpertForm.source.test.ts`（新增源码守卫 3 例）、`edgeEnvStructure.test.ts`（+1 例）；合计 135/135 全绿。
- **兼容性**：普通页结构解析向后兼容（新增 streamAdmin 解析对既有配置无影响，真机验证）；折叠纯呈现层不触碰发布链路。
- **手册**：16/17 章卡片形态描述待手册批次更新（不阻塞）。
