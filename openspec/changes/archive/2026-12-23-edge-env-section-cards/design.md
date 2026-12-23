# Design: edge-env-section-cards

## 依据

用户三轮设计页裁决（快照法：真实页面 DOM + 现网 CSS 提取 + 提案增量注入，验收含逐元素量测）；数据源为真实节点 192.168.63.213 SSH 读取的 edge.env（118 行典型配置）。

## D1 普通页折叠交互：方案 1（单颗上下文按钮）

- 备选：A1 页签条右端单颗上下文按钮（**定稿**）；A2 页签条右端双按钮（专家页同款文案）；A3 独立工具行（专家页同构、无搜索）。
- 理由：普通页无搜索框，双按钮/工具行在页签条显挤；单颗与列表页工具条「分组批量折叠」单按钮惯例一致；用户选 A1。
- 默认策略 B1：进页**默认全展开**（不改变现有视野、高频编辑零额外点击）；B2「未配置节默认收起」被否——会让「＋启用日志轮转配置」类空节引导多一次点击。折叠状态会话内保持、不持久化。

## D2 区隔形态：大类卡（v3 定稿）

- 被否方向 1：**表格化列头**（序号/地址/协议/操作 thead + grid 列对齐）——用户裁决「没有必要」。
- 被否方向 2：**子小节分卡**（每小节一张卡）——用户裁决「还是没解决区隔的问题，我的意思是例如 HTTP 层都包在一起，让用户知道这里面的都是 HTTP 层的东西」。
- 定稿：**一个大类一张卡**——原节头变卡片头（浅底条 `var(--bg)`：标题 + 描述 + 计数 + 折叠箭头），其余内容收进 `.ee-section-body`；小节间用「分隔线（`:not(:first-child)` border-top）+ 小节标题」；卡内列表盒/添加按钮/上限行样式不动。收起后只剩 ~54px 卡片头（计数码在）。
- 归因记录（现状为何「乱」）：节内三种容器语言混用——小节标题漂浮纯文本、＋按钮盒外虚线浮钮、上限行浅底自框；四层代理/受信地址无小节标题；插件区两列盒是第四种形态。

## D3 专家页同构 + string-list 表格盒

- 十个分组从「平铺段（border-top 细线）+ 胶囊按钮头」改为与普通页同款大类卡；分组描述（`.expert-group-desc`）从卡体首行移入卡片头第二行（`headrow` span 重排，button 内保持 phrasing 内容）。
- 模块开关卡底色 `oklch(98.5% 0.004 250)` → `var(--bg)` 对齐。
- string-list 字段（`lua.package.lpath/cpath/dpath` 等 11 处）从裸行（2px 缝隙、输入定宽 240px）盒化：边框 + 行分隔线（复用 `.ee-listen-row` border-bottom）+ 输入列自适应（`flex: 1 1 auto`）+ 添加按钮收为盒底虚线行（置于 `.ee-add-btn` 基座之后靠源序取胜）。

## D4 flex-shrink: 0 防线（flexbox 陷阱）

- 事故：设计页点收起后卡片缩成 14px 细条。根因：`.ee-expert` 是高度受限的纵向 flex 容器（`overflow-y: auto`）；分组卡为裁圆角加 `overflow: hidden` 后，**flex 子项失去「内容最小高度」自动保护**（该保护仅在 overflow: visible 时生效），10 张卡被按比例压缩进 ~900px 容器并被裁切。
- 修复：分组卡 `flex-shrink: 0`，恢复自然高度、由容器滚动。普通页无此问题（`.ee-form` 是 block 容器）。
- 防回潮：`EdgeEnvExpertForm.source.test.ts` 源码守卫钉住 `.expert-group` 块的 `flex-shrink: 0` + `overflow: hidden` + `border-radius` 三要素。

## D5 streamAdmin 监听目标

- 归因：`deploy.stream.admin.listen` 是 stream 模块管理监控 socket（Edge 手册第 538/711 行），真实形态 `- addr: unix:conf/edge_stream_monitor.sock`（与 `edge.listen` 同构的监听条目数组），Edge 默认写法亦接受裸字符串；schema 误定义为 `string-list` → `String({addr})` → `[object Object]`。
- 实现：`ListenTarget` 新增 `streamAdmin`（`LISTEN_PATH`/编辑函数全链路参数化自动生效，`Record<ListenTarget,…>` 的 TS 完备性倒逼两处 `DEFAULT_ADD_ADDR` 补键）；解析对裸字符串按单条监听兼容；新增默认地址 `unix:logs/edge_stream_monitor.sock`。
- 守卫语义：`onRemoveListen` 的「至少保留一条」仅约束 httpEdge/httpAdmin/streamEdge；streamAdmin 为可选监控 socket 允许清空（原实现三元漏该 target 回落 streamEdge 长度，误拦合法删除——修复）。
- 普通页不渲染该字段（低频，保持 6 类）。

## D6 折叠是纯呈现层

- 折叠状态 `collapsedSections`（Record<SectionKey, boolean>）为组件内会话态：不写 `editorContent`、不产生未发布修改（测试钉死「+0」）；切节点/切 YAML 页签不重置；`onLocateSection` 先展开目标节再滚动闪烁（对齐专家页 `locateGroup` 行为）。
- 按钮显隐条件：`!isExpert && structure && activeTab === 'form'`（专家页由其自带工具条承担；YAML 页签/未加载内容不显示）。

## D7 验证

- TDD：普通页 5 例（卡解剖/折叠/全部按钮/定位联动/显隐条件）、专家页 2 例（卡片头结构与折叠、string-list 盒结构）、源码守卫 3 例、structure 1 例（对象数组/字符串/缺省三形态）；先红后绿。
- 真机：192.168.63.213 真实配置逐项验收（卡解剖计算样式、收起 54px 头条、全部收起、定位闪烁、11 盒边框、streamAdmin 字段值正确、全页 0 个 `[object Object]` 输入框、控制台零报错）。
- 设计页工件：`docs/ui/tmp/edgeenv-section-collapse-design.html`、`edgeenv-expert-v3-design.html`（本地资产不入库，AGENTS #100）。
