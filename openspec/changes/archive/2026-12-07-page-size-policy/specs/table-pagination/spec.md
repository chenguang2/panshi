## ADDED Requirements

### Requirement: 服务端单页上限可配置

分页端点的单页上限 SHALL 由部署配置 `features.yaml` 的 `limits.page_size_max` 决定（整数，闭区间 100–5000，缺省 500，mtime 热加载，与 `limits.static_zip_max_mb` 同机制）。配置值非法（越界/非整数）SHALL 在启动校验阶段报错退出。

请求 `page_size` 大于当前部署上限 SHALL 返回 422，`detail` SHALL 指明当前部署上限与配置项名。为防止滥用与内存失控，实现 SHALL 另设一个发版级硬上限（5000）；硬上限 SHALL NOT 作为「用户可请求的最大值」对外表达。

#### Scenario: 超出部署上限被拒绝

- **WHEN** 部署配置 `page_size_max = 500`，客户端请求 `page_size=501`
- **THEN** 端点 SHALL 返回 422，且 `detail` 说明当前部署上限为 500（来源 `features.yaml limits.page_size_max`）

#### Scenario: 调整配置即时生效

- **WHEN** 运维把 `limits.page_size_max` 改为 800（不重启）
- **THEN** 下一次请求 `page_size=800` SHALL 成功，`page_size=801` SHALL 返回 422

#### Scenario: 上限超过硬上限

- **WHEN** 客户端请求 `page_size` 超过硬上限 5000
- **THEN** 端点 SHALL 返回 422（即使部署上限配置被误改得更大）

### Requirement: 前端全量取数必须分页循环

凡「需要某资源的全部数据」的前端取数（卡片页全量呈现、下拉/选择器候选集、删除与批量操作的目标清单、页面统计），SHALL 经共享工具 `utils/fetchAllPages` 分页循环拉取；SHALL NOT 以单页请求（无论批量取 20、500 或任何配置值）充当全量。工具 SHALL 在返回总数与合并结果不一致时抛错，SHALL 对页数设兜底上限，SHALL 在任一页失败时整体失败。

#### Scenario: 超过单页上限仍取全

- **WHEN** 某资源总数超过后端单页上限（实测集群路由 1406 条 > 500）
- **THEN** 依赖该资源的表单下拉与卡片页 SHALL 展示全部条目
- **AND** Network 中 SHALL 可见多次分页请求（批次大小 = 后端上限）

#### Scenario: 聚合数与总数不一致

- **WHEN** 循环结束时合并的条目数不等于后端 `total`
- **THEN** 工具 SHALL 抛错，调用方 SHALL 进入错误态，SHALL NOT 以部分数据静默渲染

#### Scenario: 源码守卫禁止回流

- **WHEN** 运行前端源码守卫
- **THEN** 生产代码中 SHALL NOT 出现把 `PAGE_SIZE_CARD_GRID` / `PAGE_SIZE_DROPDOWN` 直接作为单页 `page_size` 入参的取数写法（`fetchAllPages` 内部除外）
