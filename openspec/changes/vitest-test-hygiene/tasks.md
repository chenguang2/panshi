# Tasks

> 依据：`docs/refactoring/vitest-flakiness-investigation-2026-12-07.md`（P2）。`skip_specs: true`。每批独立 commit；验收基线 = 全量 3 轮 × `--maxWorkers=4` 失败集收敛到 0（或仅剩隔离复跑证实的稳定回归）。

## 批 1 · 解剖定因（只读，不改代码）

- [x] 1.1 解剖 `CaCertList.test.ts > Linux 单条命令复制`：**已定因（2026-12-07，探针法）**——机制与 CaCertList 代码无关，是 **Vue 3.5 事件 invoker 的 #9862 时间戳去重守卫在测试环境下的静默丢点击**：
  - 机制：`runtime-dom` 的 `createInvoker` 在挂载瞬间打点 `invoker.attached = getNow()`；事件派发时守卫 `if (!e._vts) e._vts = Date.now(); else if (e._vts <= invoker.attached) return` ——当「挂载→点击派发」之间墙钟未前进（同一粗粒度 tick）或回跳（WSL2 时钟漂移，负载下偶发），handler 被静默跳过：无 warning、无报错、元素/绑定/clipboard 全部健康、断言踩空。
  - 证据链（`/tmp/opencode/probe-v3-4.log`）：`elListenerFired=true`（事件到达元素）+ `bubbleDoc/capture=true`（传播完整）+ `invokerValue=function 且非 null` + `clipIsMock=true` + `warn+=0` + `writeText=0`——唯一能同时满足这组的解释就是守卫 return。
  - 复现条件：受控负载（6×yes 满核）+ 竞争池内连跑，v1 探针 200 次 1 中、v3 探针 ~104 次 1 中；空载单文件 5/5 绿。
  - 波及面：**所有「mount → flushPromises → click」形态的测试用例**——与轮换名单跨文件、失败集逐轮漂移的现象完全吻合。
  - 修复方向（批 2）：共享 helper 在 mount 后遍历元素 `_vei`（Symbol 键）把各 invoker 的 `attached` 归零——守卫 `e._vts <= 0` 恒假，handler 必跑；确定性、不依赖墙钟、不动产品代码。**本结论升级批 2 的 helper 设计（原计划只做 unmount/restore 清理）。**
- [x] 1.2 盘点首批 4 文件：
  - `UserList.pagination.test.ts`：268 行 / mount×10 / flushPromises×9 / 无 afterEach、无 unmount、无 fakeTimers——泄漏挂载 + 单次 flush 断言形态；页面含 300ms 搜索防抖（用例走回车直触发路径，防抖计时器为泄漏源之一）。
  - `useClusterUtils.test.ts`：1794 行 / **vi.waitFor×18（多数吃默认 1000ms 预算）** / 无 mount（composable 级）——预算敏感形态；被测 composable 内含 30ms/400ms 真实 sleep（:883/:1090）。
  - `CaCertList.test.ts`：220 行 / mount×13 / flushPromises×4 / 无清理——泄漏挂载 + 无 flush 直断言（剪贴板用例）；已定因见 1.1。
  - `CentralList.test.ts`：791 行 / mount×21 / flushPromises×38 / unmount 仅 7 处提及（非系统化）——泄漏挂载 + 双 flush 假设形态（连接测试助手）。

## 批 2 · helper + 高频 4 文件

> 批 1 定因升级本批范围：helper 除清理外新增 `primeEventInvokers`（mount 后遍历元素 `_vei` Symbol 表、归零各 invoker 的 `attached`，抵消 Vue #9862 守卫对同 tick 点击的静默跳过——机制见批 1.1）。

- [x] 2.1 新增 `src/__tests__/helpers/`：①`cleanupAfterEach.ts`（`mountTracked` 登记式 wrapper 收集 + 文件级 afterEach unmount + `vi.restoreAllMocks()`）；②**升级为全局 setupFile** `src/__tests__/setup/eventVtsGuard.ts`（对派发事件预盖未来 `_vts` 使 #9862 守卫恒不触发——比逐 mount 调 `primeEventInvokers` 覆盖全部 260 文件，批 2 验收「全量 3 轮零轮换」必须全覆盖；配套确定性守卫测试 `eventVtsGuard.test.ts` 冻结 `Date.now` 复现同 tick 场景，守卫被移除必红）【实施 2026-12-07】
- [x] 2.2 首批 4 文件接入：UserList.pagination / CaCertList / CentralList 三文件 `mount` 换 `mountTracked as mount`（import 别名、调用点零改动）；useClusterUtils 无 mount（waitFor 预算归批 3）。触碰文件定向 42/42 绿、`vue-tsc -b` exit 0【实施 2026-12-07】
- [x] 2.3 全量 3 轮验收：**空载 83.1s / 满载（6×yes 满核）119.6s / 空载 83.9s——三轮 262 文件 × 3796 用例零失败、`Test timed out` 0 例**；无断言反转需要（既有用例无依赖泄漏状态者）【实施 2026-12-07，日志 /tmp/opencode/hygiene-round{1,2,3}-*.log】

## 批 3 · vi.waitFor 预算核查

- [ ] 3.1 13 个 `vi.waitFor` 文件核查默认 1000ms 预算的用例：在满载下实测是否触顶，触顶者显式 5000ms（与仓内既有先例同构）

## 批 4 · 防抖路径 fake timers

- [ ] 4.1 UserList 搜索防抖、useDebouncedSearch 消费用例改 `useFakeTimers` + `advanceTimersByTime(300)`（仅防抖用例，不整文件启用）

## 批 5 · 产品代码 sleep 评估（允许空批）

- [ ] 5.1 按 design D4 判据评估 `useClusterUtils.ts:883/1090` 两处 sleep；结论（改/不改 + 理由）写回本文件；决定改则独立 commit + 该域既有测试回归（约定 #51④）

## 收口

- [ ] 6.1 全量 3 轮 × `--maxWorkers=4` 最终验收；AGENTS.md #58 如需补充「测试卫生」条目随本批落稿；`openspec validate --all` 0 error
