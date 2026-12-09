# 前端全量 vitest 波动根因调查（2026-12-07）

> 调查起因：page-size-policy 收口跑全量 vitest 三轮 3787 用例，失败集逐轮互不重叠（4 → 2 → 5 个文件）、隔离复跑全绿，波动面略大于历史基线。本文记录根因结论与处置方案；AGENTS.md #58 的机制化修订以本文为依据。

## 一、结论（三问三答）

| 问题 | 答案 |
|---|---|
| 是超时设置的问题吗？ | **只是极端负载下的次要凶手**。日常轮换三轮的失败全部不是超时（历史 6 份全量日志 `Test timed out` 计数为 0，失败全是 AssertionError，失败用例耗时 49–132ms，远未触及 5s 默认 testTimeout）。超时只在机器极端过载时成批出现（见 §三 A/B 实测：默认并发下 29 例超时）。 |
| 是时序问题吗？ | **是，中等负载下轮换失败的主因**。两类真实时间敏感性：① 生产代码/共享 composable 里的真实定时器（UserList 300ms 搜索防抖、useClusterUtils 30ms/400ms 进度 sleep、13 个测试文件用 `vi.waitFor` 真实时间预算）；② 测试卫生欠账——260 个测试文件仅 25 个有 `afterEach`、47 个会 unmount，带 `setInterval` 轮询（9 处）与防抖定时器（12 处）的组件跨用例存活，其定时器晚触发会往后续用例的 mock 调用记录里塞幽灵调用。**谁撞线取决于墙钟时刻表**，每轮不同 → 失败集逐轮漂移、互不重叠、与文件是否改动无关。隔离复跑绿是因为文件独占整机、墙钟时间短数倍，敏感性不触发——不是「碰巧过」。 |
| 不并行会好吗？ | **不需要完全串行，把并发钉到 4 即可；但并发设置消不掉残留的 2–5 例断言竞态**。同机同负载 A/B 实测：默认 15 worker → 28 文件/54 例失败（29 例 5s 超时）；`--maxWorkers=4` → 4 文件/4 例失败、0 例超时、160s。纯串行（`--no-file-parallelism`）收益边际（历史一轮也漂过 0–3 例）且全量时长涨到约 8–12 分钟。 |

## 二、根本原因链（按因果顺序）

1. **机器常驻高负载（土壤）**：4 个 `yes` 进程各吃满 1 核（泄漏的负载发生器，已跑 10.5h）+ 13 个以上陈旧 uvicorn 实例（随机高位端口、`--reload`，最长 21h；12344 常驻开发服务之外的残留）≈ 9–10 核被常驻占用；内存 ~8.2Gi 被后台占用，swap 常态在用（1.3–1.7Gi）。
2. **vitest 默认并发与机器错配（放大器）**：`vitest.config.ts` 无任何 test 级调优；vitest 4 非 watch 模式默认 `maxWorkers = availableParallelism − 1 = 15`（源码 `getDefaultThreadsCount`：watch→核数/2，run→核数−1）。单 worker RSS 200–560MB，15 worker ≈ 5–8GB → CPU 抢占 loadavg 16+、内存进 swap → 单用例墙钟时间膨胀 2–5 倍。
3. **模式 A · 超时撞线（极端负载）**：挂载链真实耗时 > 5s 默认 testTimeout → `Test timed out in 5000ms`。本轮默认并发实测 29 例（另有 2 例撞文件内自定义 15s 预算）。
4. **模式 B · 断言竞态 + 泄漏定时器（中等负载，日常轮换主体）**：单次 `flushPromises` 后立即断言的写法假设异步链是纯微任务；一旦链路含真实定时器/防抖/`vi.waitFor`，断言先于落地执行 → AssertionError（`expected '' to contain '经中继'`、`Number of calls: 0`、空 DOMWrapper 等）。泄漏组件的定时器落点随墙钟漂移 → 失败用例与文件逐轮轮换。
5. **page-size-policy 加重因子**：本批每页多 2–3 个分页请求（fetchAllPages 循环）拉长挂载链 → 敏感窗口变宽 → 波动面大于历史基线，与收口记录一致。

## 三、A/B 实测证据（2026-12-07，同机同代码同满载环境）

| 指标 | 默认（15 worker） | `--maxWorkers=4` |
|---|---|---|
| 失败文件 / 用例 | 28 / 54 | 4 / 4 |
| 5s 超时类 | 29（+2 例 15s） | **0** |
| 失败性质 | 超时为主 + 断言竞态 | 全为断言竞态（弹窗未开即 find、列表未载完即断言「共 25 张」） |
| 总时长 | 明显更长 | 160s |

日志存档：`/tmp/opencode/vitest-flaky-invest.log`（15 worker）、`/tmp/opencode/vitest-flaky-invest-w4.log`（4 worker）。历史波动日志同型佐证：`/tmp/opencode/vitest-postcommit.log`、`vitest-run2.log`、`vitest-full-2.log`、`vitest-full-r4.log`、`vitest-batcha.log`、`vitest-batchc.log`（六份 `Test timed out` 均为 0）。

## 四、关键证据清单

- 进程现场（2026-12-07 取证时点）：4 × `yes`（99.7% CPU / 各占满 1 核 / elapsed 10h22m）；uvicorn 13+ 实例（35–43% 为 ps 生存期均值，随机端口 40583–56527，elapsed 最长 21h+，PPID 分属 385989 / 382948 两个会话壳）；loadavg ≈ 9–10（取证前）→ 16+（全量跑期间）。
- vitest 4 默认值源码：`node_modules/vitest/dist/chunks/cli-api.*.js::getDefaultThreadsCount`；默认 `testTimeout = 5000ms`（失败日志原文 `Test timed out in 5000ms`）。
- 测试卫生统计：`find src -name "*.test.ts" | wc -l` = 260；含 `afterEach` = 25；含 `.unmount()` = 47。
- 生产代码真实定时器：`setInterval` 9 处（NodeList / DbMigrationPage / NodeTaskCenter / RelayGateways / DbBackupCard×2 / DbMigrationCard / useNodeTaskStream）；`setTimeout` 12+ 处（UserList 300ms 防抖、DnsQueryList、CentralList swapTimer、SslFormDrawer、useDebouncedSearch 等）。
- 共享 composable 真实 sleep：`useClusterUtils.ts:883`（30ms，逐节点进度循环）、`:1090`（400ms）。
- `vi.waitFor` 使用文件 13 个，与轮换失败名单高度重叠（PluginMetadataList / NodeList / NodeBatchImportModal / SslFormDrawer / useClusterUtils / useClusterStaticResources 等）；timeout 自定义仅 5 处（4×5000ms、1×8000ms），其余吃默认 1000ms。
- 重复失败样本：`CaCertList.test.ts > Linux 单条命令复制` 在两轮独立全量中失败（148ms / 75ms，`writeText` 0 次调用）——P2 立项后的首个解剖样本。

## 五、处置方案与裁决记录（2026-12-07 用户批准「按建议逐项裁决」）

| 批次 | 内容 | 状态 |
|---|---|---|
| **P0 · 资源治理** | 杀 `yes` 残留与陈旧 uvicorn（保留 12344/12345 常驻开发服务；逐进程取证 cwd/归属后再清，疑似活跃会话的保留）；约定全量验证前 `cat /proc/loadavg`，>3 先清场 | 已执行（详见 §六） |
| **P1 · 钉并发** | `vitest.config.ts` test 块加 `maxWorkers: 4`；`testTimeout` 暂不动（非日常主因）。按约定 #309 走 openspec 立项 | openspec 已立项，待放行实施 |
| **P2 · 测试卫生** | openspec 立项：共享 afterEach 清理 helper、轮换名单用例改 `vi.waitFor` 条件等待、防抖路径 fake timers、评估 useClusterUtils 两处 sleep 改条件等待；从高频轮换文件（UserList.pagination / useClusterUtils / CaCertList / CentralList）做起 | openspec 已立项，待放行实施 |
| **AGENTS #58 修订** | 「CPU 争抢型波动」精确化为模式 A（超时）/ 模式 B（断言竞态）两型 + 触发条件 + 本文指针 | 已随本文落稿 |

## 六、P0 执行记录（2026-12-07，已执行）

- **清理判据**：`pgrep -x yes` 4 个（PID 2083654/2083656/2083658/2083661）无条件清除；随机端口 uvicorn 中 elapsed ≥10h 的 10 个（39543/45037/47871/56017/40583/41595/42511/42967/55599/56527，均起自主仓 backend 目录、10–21 小时前）判定为并行会话 setsid 残留，清除。1 个需 KILL9（2090266），其余 TERM 即退。
- **保留**：12344/12345 常驻开发服务；两个 ~44 分钟年轻实例（44151/49405，疑似并行活跃会话）。
- **效果**：1 分钟 loadavg 10.4 → 4.9（约 1 分钟内，持续衰减）；CPU 瞬时 93.8% idle；12344 `/health` 与 12345 首页均 200。
- **新观察**：两个保留的年轻 uvicorn 仍各烧 ~25% CPU（瞬时值）——「空闲 uvicorn 烧 CPU」为应用内真实行为（候选：relay 刷新循环 / ClickHouse 采集 / metrics 轮询），另立项排查。
- **新增约定（建议）**：全量验证（pytest / vitest）前先 `cat /proc/loadavg`，1 分钟负载 > 3 先清场再跑。

## 七、遗留观察项（不当缺陷、不重复上报）

- ~~空闲 uvicorn 生存期均值 CPU 35–43% 偏高~~ **已立项 `backend-idle-cpu-audit`**（清理后实测保留的年轻实例空闲态仍各烧 ~25% CPU 瞬时值，候选热源待排除法定位）
- ~~`CaCertList` 剪贴板用例的精确竞态机制未逐行定论~~ **已定因（2026-12-07 探针解剖）**：Vue 3.5 事件 invoker 的 #9862 时间戳去重守卫（`e._vts <= invoker.attached` 静默跳过 handler）在「mount→flushPromises→click」窗口内的墙钟同 tick/回跳时丢点击——非 CaCertList 缺陷；详见 `openspec/changes/vitest-test-hygiene/tasks.md` 批 1.1，修复随其批 2 helper。

## 八、未查/未解决问题清单（2026-12-07 排查全程盘点）

> 按严重度分组；「触碰才改」项的触发条件与口径见 `openspec/changes/archive/2026-12-07-vitest-test-hygiene/tasks.md` 批 3/4。

### 环境类（建议立项）

1. **应用自身空转烧 CPU——已定因并修复（2026-12-07，`backend-idle-cpu-audit`）**：热源 = uvicorn `--reload` 监督进程，**非应用代码**。venv 无 watchfiles 时退化为 StatReload（每秒对 backend/ 全树 `os.stat`，恒烧 ~27% CPU/实例）；装 watchfiles 后全树监视仍 9.3%（WSL2 观察器开销随监视面），`--reload-dir app` 后 **0.3%**（无 reload 对照 0.1–0.2%，app worker 0.2%）。修复 = watchfiles 入 dev 组 + AGENTS #102 口径（`--reload --reload-dir app`）。生产链无 `--reload` 不受影响；常驻 12344 实例（21h 前启动）仍在烧，待重启迁移。
2. **`yes` 进程来源未溯源**：4 个满核进程跑了 10.5h 后被直接清理，属哪次会话/什么命令泄漏已无现场。机制预防已入 AGENTS #58（全量验证前 loadavg>3 先清场）；复发再查。
3. **并行会话僵尸开发实例机制未根治**（已立项 `dev-instance-hygiene`）：随机端口临时实例 setsid 脱离后随会话结束存活（曾堆积 10 个 / 10–21h ≈ 4–5 核）；缺「用完即清」约定与清场工具。

### 测试卫生残余（已裁决触碰才改）

4. 泄漏挂载存量面：260 文件仅 25 个有 afterEach，`mountTracked` 已接入 3 个；其余文件的幽灵定时器机制仍在（被 maxWorkers=4 + #9862 免疫压住症状）。同文件内轮换红时优先怀疑。
5. 13 个 vi.waitFor 文件默认 1000ms 预算未逐个核查（满载全绿证明当前不触顶）。
6. 纯时序断言（等真实定时器落地类）在其他文件仍存在——#9862 免疫只覆盖「点击丢 handler」类，等定时器类靠并发钉死缓解。
7. `mountTracked` 覆盖边界：`shallowMount`/未别名接入的 `mount` 不受追踪（纯记录）。

### 范围外同型风险（未查，提示）

8. E2E（Playwright）层时序敏感面未审视（`waitForTimeout`/动画等待跑在更重的浏览器进程上）。
9. 后端 pytest 波动特性未审计（有 `--timeout=90` + 全局 DB 隔离；历史 PG 模式出现过 1 例并发时序 flake）。
10. WSL2 时钟粗粒度/回跳未量化——前端测试已免疫（eventVtsGuard），但机器上其他墙钟依赖面（日志时序推断等）理论暴露；是否量化取决于风险接受度。
