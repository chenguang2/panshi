# Tasks

## 1. 设计页（三轮裁决）

- [x] 1.1 第一轮设计页（真实 DOM 快照 + 现网 CSS 提取 + 应用外壳几何复刻）：方案 1/2/3 折叠按钮 + 形态 A/B 切换；忠实度验收五节高度与真实页逐像素一致
- [x] 1.2 第二轮按用户裁决修正为大类卡（v3）：列头去掉、大类整卡、小节分隔线；真机几何验收
- [x] 1.3 第三轮专家页设计页：分组大类卡 + string-list 盒；发现并修复 flexbox 最小高度陷阱（flex-shrink: 0）

## 2. 普通页实现（commit 68474df0）

- [x] 2.1 TDD 红灯：`EdgeEnv.test.ts` 新增 5 例（大类卡解剖 / 折叠纯呈现层 / 全部收起展开单按钮 / 定位联动自动展开 / 按钮显隐条件）
- [x] 2.2 `EdgeEnv.vue` 模板：五节 `:class` 折叠绑定 + 节头可点（role/tabindex/aria-expanded/键盘）+ 箭头 + `.ee-section-body` 包裹
- [x] 2.3 脚本：`collapsedSections` 会话态 + `toggleSection` / `anySectionExpanded` / `onToggleAllSections`；`onLocateSection` 自动展开
- [x] 2.4 CSS：节→卡（边框/圆角/卡头条/卡体/箭头/分隔线/间距）
- [x] 2.5 页签条右端单颗上下文按钮（`data-test="edge-collapse-all"`）

## 3. 专家页实现（commit cda610ce）

- [x] 3.1 TDD 红灯：专家页 2 例 + `EdgeEnvExpertForm.source.test.ts` 源码守卫 3 例（flex-shrink 陷阱 / 描述归位 / 盒形态）
- [x] 3.2 `EdgeEnvExpertForm.vue` 模板：卡片头重排（`headrow` + 描述入头条第二行）
- [x] 3.3 CSS：分组卡（含 `flex-shrink: 0` 防线）、string-list 盒（含盒底添加行，置于 `.ee-add-btn` 基座后靠源序取胜）、模块卡底色对齐
- [x] 3.4 真机验收：收起后卡片 54px 头条不缩没、十卡高度与真实页一致

## 4. streamAdmin 修复（commit c61a04ca）

- [x] 4.1 TDD 红灯：`edgeEnvStructure.test.ts` +1（对象数组 / 裸字符串 / 缺省三形态）、`EdgeEnv.test.ts` +1（监听编辑器渲染 + 全页无 [object Object] + 增删）
- [x] 4.2 `edgeEnvStructure.ts`：`streamAdmin` ListenTarget（LISTEN_PATH/解析/编辑链路）+ 裸字符串兼容
- [x] 4.3 `edgeEnvSchema.ts`：字段改 custom（`streamAdminListen`，label 管理面监听）
- [x] 4.4 `EdgeEnvExpertForm.vue`：四层管理面监听编辑器（addr 行 + UNIX 徽标 + 增删）+ `DEFAULT_ADD_ADDR` 补键 + `onRemoveListen` 守卫修正（streamAdmin 允许清空）
- [x] 4.5 `EdgeEnv.vue`：`DEFAULT_ADD_ADDR` 补键（TS 完备性）

## 5. 验证收口

- [x] 5.1 全部相关测试 135/135 全绿（EdgeEnv.test.ts / EdgeEnvExpertForm.source.test.ts / edgeEnvStructure.test.ts）
- [x] 5.2 `npx vue-tsc -b` 通过；ESLint 0 error（warn 均为测试文件既有 `any` 惯例）
- [x] 5.3 真机验收（192.168.63.213 真实配置）：普通页五卡 + 折叠 + 定位联动；专家页十卡 + 11 盒 + streamAdmin 字段值正确显示；两页 0 个 `[object Object]` 输入框；控制台零报错
- [-] 5.4 用户手册 16/17 章卡片形态更新与重拍截图：决定不做（属后续手册批次，不阻塞本变更归档）
