# ESAPM OTLP 采集端部署与双方案切换文档

> 更新日期：2026-12-21
> 数据库命名：Embrace定制方案库 `esapm_click`；Clickhouse官方方案库 `esapm_clickhouse`
> 适用主机：`192.168.61.13`（`monitor` 用户）
> 采集端目录：`/home/monitor/esapm-otlp-server`
> 目标 ClickHouse：`192.168.61.22:9000`

本文说明 `esapm-otel`（ESAPM OTLP Collector）的完整部署、两种 exporter 配置的区别、启动脚本用法，以及如何在 Embrace定制方案（`metrics_*` 表）与 Clickhouse官方方案（`otel_metrics_*` 表）之间安全切换。文末附完整配置模板与 `otel_ctl.sh` 原文，可直接复制落地。

---

## 一、两种模式一览（先看结论）

`esapm-otel` 二进制内同时包含两个 ClickHouse exporter：

| 项 | Embrace定制方案（自定义 `click` exporter） | Clickhouse官方方案（上游 OTel `clickhouse` exporter） |
|---|---|---|
| exporter 配置键 | `click` | `clickhouse` |
| Go 模块 | `es.com/opentelemetry/clickhouseexporter` | `github.com/open-telemetry/opentelemetry-collector-contrib/exporter/clickhouseexporter v0.167.0` |
| 配置模板文件 | `etc/config-click.yaml` | `etc/config-clickhouse.yaml` |
| 配置文件中的关键字段 | `connection.addrs / dbname / user / password`、`ttl_days`、`metrics_table_name`、`logs_table_name`、`traces_table_name` | `endpoint`、`database`、`username`、`password`、`create_schema`、`ttl`、`metrics_tables` |
| 写入 ClickHouse 的库 | `esapm_click` | `esapm_clickhouse` |
| 写入的表 | `metrics_samples`、`metrics_indexes`（+ `*_distributed`、`v_metrics_distributed`）；`logs`、`traces` | `otel_metrics_gauge`、`otel_metrics_sum`、`otel_metrics_histogram`、`otel_metrics_exponential_histogram`、`otel_metrics_summary` |
| 指标标签位置 | `metrics_indexes.labels` JSON | `Attributes` Map 列（如 `Attributes['route']`） |
| 时间字段 | `timestamp_ms`（毫秒） | `TimeUnix`（DateTime64(9)） |
| 平台直方图能力 | **不支持**（平台显示「当前数据源不支持直方图指标」占位） | **支持**（`edge_http_latency`、`edge_plugin_latency` 有桶边界与桶计数，平均耗时/快速响应占比/耗时分布可用） |
| 平台应连接的库 | `esapm_click` | `esapm_clickhouse` |

**关键原则：不要把两套表写进同一个 ClickHouse 库。** 平台的 schema 自动探测在同库同时存在 `metrics_samples/indexes` 与 `otel_metrics_*` 时，按既有规则**优先判定为 `metrics`（Embrace定制方案）**，会导致 OTel 表被忽略、直方图能力显示为不支持。两套方案应分别使用 `esapm_click` 与 `esapm_clickhouse` 两个库。

---

## 二、主机与环境信息

### 2.1 采集端主机

| 项 | 值 |
|---|---|
| 主机 | `192.168.61.13`（麒麟 Linux） |
| 登录账号 | `monitor`（密码由运维/交付方提供，**不要写入仓库文档**） |
| SSH 端口 | `22` |
| 部署目录 | `/home/monitor/esapm-otlp-server`（属主 `monitor`） |
| 可执行目录 | `/home/monitor/esapm-otlp-server/bin` → 符号链接到 `bin-x86_64`（aarch64 包在 `bin-aarch64`） |
| 主程序 | `bin/esapm-otel`（`esapm-otel version 0.167.0-esx`，约 408 MB） |
| 管理脚本 | `bin/otel_ctl.sh` |
| 配置目录 | `etc/` |
| 运行日志 | `/home/monitor/esapm-otlp-server/oltp-server.log` |
| PID 文件 | `/home/monitor/esapm-otlp-server/otel.pid` |
| 持久化队列目录 | `/data`（`file_storage` 扩展，需 `monitor` 可读写；文件形如 `exporter_click__metrics`、`exporter_clickhouse__metrics`） |
| 监听端口 | `4317`（OTLP gRPC）、`4318`（OTLP HTTP）、`8888`（Collector 自身 Prometheus metrics） |

### 2.2 ClickHouse 目标

| 项 | 值 |
|---|---|
| 地址 | `192.168.61.22:9000`（native TCP，非 HTTP 8123） |
| 用户 | `default` |
| 密码 | 本环境为空密码（若目标环境有密码，在配置里填写） |
| Embrace定制方案用库 | `esapm_click`（存放 Embrace定制方案表） |
| Clickhouse官方方案用库 | `esapm_clickhouse`（由上游 exporter 建表） |
| 历史遗留库 | 早期环境的旧库（如 `esapm` 等，旧 `metrics_*` 结构的历史数据，不是当前写入目标；除非明确要回看旧数据，不要切过去） |

平台侧「监控 → ClickHouse 配置」的当前激活连接（`ck_default`）数据库必须与采集端当前写入库一致：
- Embrace定制方案激活连接选 `esapm_click`
- Clickhouse官方方案激活连接选 `esapm_clickhouse`

截至 2026-12-21，本机平台已切到 `esapm_clickhouse` 并验证正常。

---

## 三、目录结构

```text
/home/monitor/esapm-otlp-server/
├── bin -> bin-x86_64
│   ├── esapm-otel                  # 采集端主程序（0.167.0-esx）
│   ├── opamp-supervisor
│   ├── otel_ctl.sh                 # 启停脚本（见附录 A）
│   ├── bin-aarch64/                # ARM 版二进制（按架构选择）
│   └── bin-x86_64/                 # x86_64 版二进制（当前使用）
├── etc/
│   ├── config-click.yaml           # Embrace定制方案（自定义 click exporter）完整配置
│   ├── config-clickhouse.yaml      # Clickhouse官方方案（上游 clickhouse exporter）完整配置（当前生效）
│   ├── config-clickhouse.yaml-sample  # 厂商原始样例（click exporter 形态）
│   ├── config-clickhouse.yaml.bak-20261221                    # 2026-12-21 修复前原样备份
│   ├── config-clickhouse.yaml.bak-20261221-before-ip-transform # 首次修复后、加 transform 前备份
│   └── *.yaml-sample / *.service-sample # 厂商样例
├── lib/
├── oltp-server.log                 # 追加式运行日志（不覆盖历史）
└── otel.pid                        # otel_ctl.sh 写入的 PID
/data/                              # file_storage 持久化队列（也由 exporter 使用）
```

### 3.1 启动脚本管理说明

`otel_ctl.sh` **固定读取 `etc/config-clickhouse.yaml`** 作为当前生效配置。因此「切换方案」的本质就是：**用对应的配置模板覆盖 `etc/config-clickhouse.yaml`，然后重启服务**。

脚本行为要点：
- `start`：检查二进制与配置存在 → 若已在运行则提示并退出 → `setsid` 后台启动，日志追加写入 `oltp-server.log`，写 `otel.pid`，等待 2 秒确认存活。
- `stop`：先发 `SIGTERM` 优雅退出，等待 15 秒超时后 `SIGKILL`。
- `restart`：`stop` 后 `start`。
- `status`：显示 PID、运行时长、内存占用、`4317/4318/8888` 端口监听状态。
- `log`：`tail -f oltp-server.log`。

常用命令（在 61.13 上以 `monitor` 执行）：

```bash
cd /home/monitor/esapm-otlp-server/bin
bash otel_ctl.sh status
bash otel_ctl.sh start
bash otel_ctl.sh stop
bash otel_ctl.sh restart
bash otel_ctl.sh log
```

> 注意：`/home/monitor/esapm-otlp-server/bin` 是符号链接，如果从脚本里 `cd ../etc` 等相对路径访问，先确认当前目录层级。当前 `otel_ctl.sh` 内部全部使用绝对路径，不依赖当前工作目录。

### 3.2 可选：systemd 托管

当前部署使用 `otel_ctl.sh` 管理，**未安装 systemd 服务**。`etc/esapm-otel.service-sample` 是通用样例（路径 `/opt/esapm-otlp-server`、用户 `daemon`），如需开机自启请按实际环境修改：

```ini
[Unit]
Description=OpenTelemetry Collector
Requires=network-online.target
After=network-online.target

[Service]
Type=simple
User=monitor
Group=monitor
Restart=always
RestartSec=10
ExecStart=/home/monitor/esapm-otlp-server/bin/esapm-otel --config /home/monitor/esapm-otlp-server/etc/config-clickhouse.yaml

[Install]
WantedBy=multi-user.target
```

> 若同时使用 systemd 与 `otel_ctl.sh`，会因 `otel.pid`/进程名互不感知而重复拉起或互相杀进程，二选一。

---

## 四、两种配置方案详解

### 4.1 为什么之前启动会报错

`etc/config-clickhouse.yaml` 曾被改名成 `clickhouse:`，但保留旧 `click` exporter 的字段：

```text
'exporters' error reading configuration for "clickhouse": decoding failed:
'clickhouseexporter.Config' has invalid keys: connection, ttl_days
```

原因：**exporter 配置键名就是组件类型**。
- `click:` → 使用自定义 ESAPM exporter，字段是 `connection:` / `ttl_days:` / `metrics_table_name:` 等；
- `clickhouse:` → 使用上游 OTel ClickHouse exporter，字段是 `endpoint:` / `database:` / `username:` / `ttl:` / `create_schema:` 等；
- 把两者字段混用，Config 解码阶段直接失败，服务起不来（不是网络问题，端口 9000 本身是通的）。

另外两个 exporter 写的表结构完全不同（见第一节），**不能仅靠修改表名兼容**。

### 4.2 Embrace定制方案：`click` exporter（`config-click.yaml`）

- 用途：延续 Embrace定制方案的 ESAPM 采集/查询结构（`metrics_samples + metrics_indexes`），包含日志、链路、主机指标、OTLP 指标四条 pipeline。
- 目标库：`esapm_click`（存放 Embrace定制方案表；启用前需确保该库已按 Embrace定制方案表结构初始化）。
- 表结构特点：
  - `metrics_samples` 为窄表：`metric_name / fingerprint / timestamp_ms / value`；
  - `metrics_indexes` 为 ReplacingMergeTree：`labels` 为 JSON 字符串，查询需 `argMax(labels, timestamp_ms) GROUP BY metric_name, fingerprint` 去重；
  - 时间单位为毫秒。
- 平台表现：标量指标可查（QPS、错误率、连接数、基础设施卡等），但平台不能读取 OTLP 直方图桶，**平均耗时/快速响应占比/路由延迟视图会显示不支持占位**。
- 配置模板：见附录 B（与服务器现存 `etc/config-click.yaml` 一致）。
- 注意：该配置没有 `create_schema` 字段，依赖 `esapm_click` 已存在及表已创建（需提前准备好该库与表结构）。全新环境请先创建数据库并按现有表结构初始化，不能套用上游 exporter 的 `endpoint/database` 字段。

### 4.3 Clickhouse官方方案：`clickhouse` exporter（`config-clickhouse.yaml`，当前生效）

- 用途：使用上游 OpenTelemetry ClickHouse exporter v0.167.0，生成标准 OTel 表。
- 目标库：`esapm_clickhouse`（`create_schema: true` 自动建库建表，已创建）。
- 配置要点：
  - `endpoint: tcp://192.168.61.22:9000?dial_timeout=10s`（native 协议 9000）；
  - `database: esapm_clickhouse`、`username: default`、`password: ""`；
  - `create_schema: true`：首次启动自动创建数据库与 5 张指标表（gauge / sum / histogram / exponential_histogram / summary）；生产多实例时可改为 `false` 并手工维护 DDL；
  - `ttl: 336h`（14 天，对应 Embrace定制方案 `ttl_days: 14`）；
  - 持久化队列 `sending_queue.storage: file_storage`（目录 `/data`），`sizer: bytes`、`queue_size: 17179869184`（16 GiB）；
  - 当前只启用 `metrics` pipeline（OTLP receiver → transform → batch → clickhouse），因此只写 `otel_metrics_*`，不写 `otel_logs/otel_traces`。如需日志/链路，按上游 exporter 的 `logs_table_name` / `traces_table_name` 与对应 pipeline 追加；
  - `batch` 与 exporter 默认批量并发会产生一条启动告警 `double batching`（无害，可忽略，也可移除 batch processor）。
- **必须包含的 `transform` processor**：

```yaml
processors:
  transform:
    error_mode: ignore
    metric_statements:
      - context: datapoint
        statements:
          - set(attributes["ip"], resource.attributes["server.address"])
```

原因：当前 Edge 侧通过 OTLP 推送时，节点 IP 位于 `ResourceAttributes['server.address']`（例如 `192.168.63.213`），而平台 OTel 查询 SQL 依赖 `Attributes['ip']`（节点筛选、节点健康、资源占用、路由统计的 `_ip_where` 均使用）。不加这段 transform，平台 summary 的全局标量可能有值，但节点健康/节点筛选/资源占用会得到空 IP 或空结果（实测曾出现 `node_ip=''`）。加上后新写入行的 `Attributes` 会带 `ip`，例如 `{'ip': '192.168.63.213'}`。

- 直方图能力：上游 exporter 会把 OTLP Histogram 写入 `otel_metrics_histogram`；实测已有 `edge_http_latency` / `edge_plugin_latency`，带 `ExplicitBounds`、`BucketCounts`、`Count`、`Sum`，平台 `/api/v1/metrics/summary` 返回 `data_schema: "otel"`、`capabilities: {"histogram": true}`。
- 配置模板：见附录 C（与服务器现存 `etc/config-clickhouse.yaml` 一致）。

---

## 五、切换操作步骤（用户自助切换）

> 以下操作均在 `192.168.61.13` 以 `monitor` 用户执行；切换前如需保留当前现场，先做备份。切换会造成短暂采集中断（重启期间），但不会删除任何历史数据。

### 5.1 切换到 Clickhouse官方方案（上游 OTel 表）

目标：写入 `esapm_clickhouse` 的 `otel_metrics_*`，平台获得直方图能力。

```bash
cd /home/monitor/esapm-otlp-server

# 1) 备份当前生效配置
cp -p etc/config-clickhouse.yaml "etc/config-clickhouse.yaml.bak-$(date +%Y%m%d%H%M%S)"

# 2) 放入 Clickhouse官方方案完整配置（模板内容见附录 C；可直接用现有 config-clickhouse.yaml 备份/模板）
cp -p etc/config-clickhouse.yaml.new etc/config-clickhouse.yaml   # 若确需从模板重建

# 3) 启动前先校验配置（不产生运行副作用）
bin/esapm-otel validate --config etc/config-clickhouse.yaml
# 输出为空且退出码 0 即通过；失败则立即停手并恢复备份

# 4) 重启服务
cd bin && bash otel_ctl.sh restart
bash otel_ctl.sh status
```

平台侧：
1. 打开「监控 → ClickHouse 配置」，选中当前连接（或新建连接），数据库填 `esapm_clickhouse`，保存；
2. 点击「测试连接」：应返回成功且 `detected_schema: "otel"`；
3. 确认激活该连接；然后刷新指标总览/查询页，直方图卡应恢复显示数值，而非「当前数据源不支持直方图指标」。

### 5.2 切换到 Embrace定制方案（自定义 `click` / `metrics_*` 表）

目标：写入 `esapm_click` 的 `metrics_samples/metrics_indexes`，符合 Embrace定制方案结构。

```bash
cd /home/monitor/esapm-otlp-server

# 1) 备份当前生效配置
cp -p etc/config-clickhouse.yaml "etc/config-clickhouse.yaml.bak-$(date +%Y%m%d%H%M%S)"

# 2) 用 Embrace定制方案模板覆盖生效配置
cp -p etc/config-click.yaml etc/config-clickhouse.yaml

# 3) 校验
bin/esapm-otel validate --config etc/config-clickhouse.yaml

# 4) 重启并确认状态
cd bin && bash otel_ctl.sh restart
bash otel_ctl.sh status
```

平台侧：
1. 「监控 → ClickHouse 配置」把连接数据库改为 `esapm_click`，保存并测试（应返回 `detected_schema: "metrics"`），必要时重新激活；
2. 刷新页面：标量指标正常；平均耗时/快速响应占比/耗时分布将显示「当前数据源不支持直方图指标」占位（这是预期行为，不是故障）。

### 5.3 切换前后检查清单

- [ ] 配置文件键名与模板一致：Embrace定制方案 exporter 键必须是 `click`，Clickhouse官方方案必须是 `clickhouse`。
- [ ] `bin/esapm-otel validate --config etc/config-clickhouse.yaml` 退出码 0。
- [ ] `bash otel_ctl.sh status` 显示运行中且 4317/4318/8888 监听。
- [ ] 日志 `oltp-server.log` 无 `error` 启动失败（`Everything is ready` 为准）。
- [ ] 目标 ClickHouse 库的建表/写入存在（见第六节验证 SQL）。
- [ ] 平台 ClickHouse 激活连接数据库与当前采集库一致。
- [ ] `/api/v1/metrics/summary` 的 `data_schema` 与当前模式一致（`otel` 或 `metrics`），`source_ok: true`。
- [ ] 若 Clickhouse官方方案下节点健康为空，检查 transform processor 是否加载、新写入行 `Attributes['ip']` 是否存在。

---

## 六、验证与排障

### 6.1 采集端检查

```bash
# 进程/端口状态
cd /home/monitor/esapm-otlp-server/bin
bash otel_ctl.sh status

# 看日志最后 50 行（确认无 Error / 有 Everything is ready）
tail -n 50 ../oltp-server.log

# 仅校验当前配置（不启动）
/home/monitor/esapm-otlp-server/bin/esapm-otel validate \
  --config /home/monitor/esapm-otlp-server/etc/config-clickhouse.yaml

# 可达性
timeout 3 bash -c 'cat < /dev/null > /dev/tcp/192.168.61.22/9000' && echo CK_OK || echo CK_FAIL
```

### 6.2 ClickHouse 数据验证 SQL

```sql
-- 查看库/表
SHOW DATABASES;
SHOW TABLES FROM esapm_clickhouse;
SHOW TABLES FROM esapm_click;

-- Clickhouse官方方案（OTel）：各表最新数据
SELECT count(), max(TimeUnix) FROM esapm_clickhouse.otel_metrics_gauge;
SELECT count(), max(TimeUnix) FROM esapm_clickhouse.otel_metrics_sum;
SELECT count(), max(TimeUnix) FROM esapm_clickhouse.otel_metrics_histogram;

-- Clickhouse官方方案：节点 IP 是否正确写入 Attributes（应为 192.168.63.213 这类节点 IP，不能为空）
SELECT DISTINCT Attributes['ip'] FROM esapm_clickhouse.otel_metrics_gauge
WHERE MetricName = 'up' AND TimeUnix > now() - INTERVAL 1 HOUR;

-- Clickhouse官方方案：直方图桶
SELECT MetricName, count(), max(TimeUnix)
FROM esapm_clickhouse.otel_metrics_histogram
GROUP BY MetricName;

-- Embrace定制方案（metrics_*）
SELECT count(), max(toDateTime(intDiv(timestamp_ms, 1000)))
FROM esapm_click.metrics_samples;
```

### 6.3 平台侧验证

1. 登录平台，「监控 → ClickHouse 配置」：
   - 测试连接成功；
   - 返回 `detected_schema`：`otel` = Clickhouse官方方案库，`metrics` = Embrace定制方案库；
   - 若数据库里没有指标表，测试连接会返回失败并提示「连接成功，但数据库 X 中未检测到指标表…」。
2. 登录后访问「指标总览」/「指标查询」：
   - Clickhouse官方方案：`source_ok: true, data_schema: "otel", capabilities.histogram: true`；有数据后 QPS、连接数、平均耗时、快速响应占比、耗时分布正常渲染；
   - Embrace定制方案：`data_schema: "metrics", capabilities.histogram: false`；直方图卡显示「当前数据源不支持直方图指标」占位，其余指标正常。
3. API 确认（可选，使用登录后的 Bearer token）：

```bash
curl -s http://localhost:12344/api/v1/metrics/summary \
  -H "Authorization: Bearer <token>" | python3 -m json.tool | head -40
```

重点看 `source_ok`、`data_schema`、`capabilities.histogram`。

### 6.4 常见故障速查

| 现象 | 原因 | 处理 |
|---|---|---|
| 启动日志 `'clickhouseexporter.Config' has invalid keys: connection, ttl_days` | exporter 键改成了 `clickhouse`，但仍使用 `click` 的字段 | 使用附录 C 的 Clickhouse官方方案模板（`endpoint/database/...`）；或要 Embrace定制方案则键名保持 `click` |
| 启动日志 `cannot configure clickhouse metrics exporter: dial tcp ... connect: connection refused` | ClickHouse 未启动/端口不通/地址写错 | 检查 `192.168.61.22:9000` 连通与 CK 服务；确认 `endpoint` 地址 |
| 启动日志 `cannot unmarshal` 或字段缺失 | YAML 缩进/字段名错误 | 用 `esapm-otel validate --config` 先校验；恢复备份 |
| 服务提示已在运行 | 已有 collector 进程或 PID 文件残留 | 先 `status`；必要时 `stop` 后再 `start`，不要手工重复拉起 |
| 平台连上但无数据 | 平台数据库与采集端写入库不一致（如采集写 `esapm_clickhouse`、平台仍连 `esapm_click`） | 在「ClickHouse 配置」修改并激活正确数据库 |
| 平台 `source_ok: true` 但节点健康/集群筛选为空，或 `node_ip` 为空 | Clickhouse官方方案数据缺 `Attributes['ip']`（transform 未配置/未重启） | 确认 `metric_statements` 的 transform 在 metrics pipeline 中；重启后新数据才会带 `ip`；历史空 `ip` 行可清理或等 TTL |
| Clickhouse官方方案直方图卡仍显示不支持 | 平台连接指向了同时存在 Embrace定制方案表的库，schema 探测优先 `metrics`；或当前库没有 `otel_metrics_histogram` 数据 | 确认平台库为只含 OTel 表的 `esapm_clickhouse`；用 `SHOW TABLES` 与 `count()` 验证 |
| 日志出现 `Pipeline has both a batch processor and an exporter with batching enabled` | 上游 exporter 默认开启 batching + 配置也有 batch processor | 仅告警不影响功能；可忽略或移除 `batch` processor |
| 切换后旧队列 `/data/exporter_click__*` 仍在 | file_storage 持久化队列按 exporter 组件名分文件，两种 exporter 队列互不干扰 | 不要随意删除；确认旧 exporter 不再运行后可保留作历史残留 |

---

## 七、全新环境部署步骤（参考）

若需要在另一台主机从零部署同一套采集端：

1. **准备目录与账号**：
   - 创建用户（如 `monitor`）与目录 `/home/monitor/esapm-otlp-server`；
   - 将发布包中的 `bin-x86_64`（或 `bin-aarch64`）、`etc`、`lib` 放入；
   - 建立符号链接：`ln -sfn bin-x86_64 /home/monitor/esapm-otlp-server/bin`（ARM 机器选 `bin-aarch64`）；
   - 创建 `/data` 并保证运行用户可写。
2. **放置脚本**：将附录 A 的 `otel_ctl.sh` 放到 `bin/otel_ctl.sh` 并 `chmod +x`（若 `bin` 是符号链接，实际写入 `bin-x86_64/otel_ctl.sh`）。
3. **准备 ClickHouse**：
   - 确认目标 `host:9000` 可达；`default` 用户密码与权限；
   - Clickhouse官方方案：准备空库（或让 `create_schema: true` 自动建 `esapm_clickhouse`）；确保账号有 `CREATE DATABASE / CREATE TABLE / INSERT / SELECT` 权限；`ttl` 设为需要的天数（示例 14 天）；
   - Embrace定制方案：准备已有 Embrace定制方案表结构的 `esapm_click` 库（照现有环境的 `metrics_samples/metrics_indexes/logs/traces` 结构初始化；该 exporter 配置不提供 `create_schema`）；
   - **两套表不要放同一库**。
4. **选择配置**：按需要复制附录 B（Embrace定制方案）或附录 C（Clickhouse官方方案）到 `etc/config-clickhouse.yaml`，修改地址/库名/密码；确保 `bin/esapm-otel validate --config ...` 退出码 0。
5. **启动**：`cd bin && bash otel_ctl.sh start`，检查 `status` 与 `oltp-server.log`。
6. **配置平台**：在平台「监控 → ClickHouse 配置」添加/编辑连接，数据库与所用方案一致；测试连接应返回对应 `detected_schema`（`metrics` 或 `otel`）；激活后验证指标页面。

---

## 附录 A：`otel_ctl.sh` 原文

> 存放位置：`/home/monitor/esapm-otlp-server/bin/otel_ctl.sh`（实际位于 `bin-x86_64/otel_ctl.sh`，因 `bin` 为符号链接）。脚本固定读取 `etc/config-clickhouse.yaml`，路径写死为 `/home/monitor/esapm-otlp-server`，如迁移目录需同步修改 `BASE_DIR`。

```bash
#!/bin/bash
#============================================================================
# 脚本名称：otel_ctl.sh
# 功能描述：esapm-otel 服务启停管理脚本
# 适用系统：麒麟 / 通用 Linux（不依赖 psmisc，仅用 procps-ng 自带能力）
# 使用方式：
#   bash otel_ctl.sh start     # 启动
#   bash otel_ctl.sh stop      # 优雅停止
#   bash otel_ctl.sh restart   # 重启
#   bash otel_ctl.sh status    # 查看状态
#   bash otel_ctl.sh log       # 跟踪日志
#============================================================================

set -uo pipefail

#---------------------------- 可配置变量 -----------------------------------#
BASE_DIR="/home/monitor/esapm-otlp-server"
BIN="${BASE_DIR}/bin/esapm-otel"
CONF="${BASE_DIR}/etc/config-clickhouse.yaml"
LOG_FILE="${BASE_DIR}/oltp-server.log"
PID_FILE="${BASE_DIR}/otel.pid"

PROC_NAME="esapm-otel"        # 进程名（pkill -x 精确匹配）
STOP_TIMEOUT=15               # 优雅停止等待秒数，超时后强杀

#---------------------------- 工具函数 -------------------------------------#
info()  { echo -e "[\033[32mINFO\033[0m]  $*"; }
warn()  { echo -e "[\033[33mWARN\033[0m]  $*"; }
error() { echo -e "[\033[31mERROR\033[0m] $*"; }

# 前置检查：二进制与配置是否存在
precheck() {
    [ -x "$BIN" ]  || { error "可执行文件不存在或无执行权限：$BIN";  exit 1; }
    [ -f "$CONF" ] || { error "配置文件不存在：$CONF"; exit 1; }
}

# 获取当前运行中的 PID（优先 PID 文件，回退进程名扫描）
get_pid() {
    # 1. PID 文件方式
    if [ -f "$PID_FILE" ]; then
        local pid
        pid=$(cat "$PID_FILE" 2>/dev/null)
        if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then
            echo "$pid"
            return 0
        fi
        # PID 文件残留但进程已死，清理
        rm -f "$PID_FILE"
    fi

    # 2. 回退：按进程名扫描（不依赖 pgrep/pkill，纯 ps + awk）
    local pid
    pid=$(ps -eo pid=,comm= 2>/dev/null | awk -v n="$PROC_NAME" '$2==n {print $1; exit}')
    if [ -n "$pid" ]; then
        echo "$pid"
        return 0
    fi
    return 1
}

#---------------------------- start ----------------------------------------#
do_start() {
    precheck

    local pid
    if pid=$(get_pid); then
        warn "服务已在运行中，PID=$pid，无需重复启动"
        return 1
    fi

    info "正在启动 esapm-otel ..."
    cd "$BASE_DIR" || { error "无法进入目录：$BASE_DIR"; exit 1; }

    # 关键改进：
    #   >> 追加模式，不覆盖历史日志
    #   < /dev/null 显式断开标准输入
    #   setsid 脱离当前会话，SSH 断开不受影响
    setsid "$BIN" --config "$CONF" \
        >> "$LOG_FILE" 2>&1 < /dev/null &

    local new_pid=$!
    echo "$new_pid" > "$PID_FILE"

    # 等待 2 秒确认进程存活
    sleep 2
    if kill -0 "$new_pid" 2>/dev/null; then
        info "启动成功，PID=$new_pid"
        info "日志文件：$LOG_FILE"
        return 0
    else
        error "启动失败，进程已退出，请查看日志："
        tail -n 20 "$LOG_FILE" 2>/dev/null
        rm -f "$PID_FILE"
        return 1
    fi
}

#---------------------------- stop -----------------------------------------#
do_stop() {
    local pid
    if ! pid=$(get_pid); then
        warn "服务未在运行"
        rm -f "$PID_FILE"
        return 0
    fi

    info "正在停止服务，PID=$pid ..."

    # 第一步：发送 SIGTERM，给进程优雅退出的机会
    kill "$pid" 2>/dev/null

    # 第二步：等待优雅退出
    local waited=0
    while [ "$waited" -lt "$STOP_TIMEOUT" ]; do
        if ! kill -0 "$pid" 2>/dev/null; then
            info "服务已优雅停止（耗时 ${waited}s）"
            rm -f "$PID_FILE"
            return 0
        fi
        sleep 1
        waited=$((waited + 1))
    done

    # 第三步：超时仍未退出，强制 SIGKILL
    warn "优雅停止超时（${STOP_TIMEOUT}s），发送 SIGKILL 强制终止"
    kill -9 "$pid" 2>/dev/null
    sleep 1

    if kill -0 "$pid" 2>/dev/null; then
        error "强制终止失败，请手动排查：ps -ef | grep $PROC_NAME"
        return 1
    fi

    info "服务已强制停止"
    rm -f "$PID_FILE"
    return 0
}

#---------------------------- status ---------------------------------------#
do_status() {
    local pid
    if ! pid=$(get_pid); then
        warn "服务状态：未运行"
        return 1
    fi

    info "服务状态：运行中"
    echo "  PID        : $pid"
    echo "  可执行文件 : $BIN"
    echo "  配置文件   : $CONF"
    echo "  日志文件   : $LOG_FILE"
    echo "  PID 文件   : $PID_FILE"

    # 运行时长与资源占用
    local etime rss
    etime=$(ps -o etime= -p "$pid" 2>/dev/null | tr -d ' ')
    rss=$(ps -o rss= -p "$pid" 2>/dev/null | tr -d ' ')
    [ -n "$etime" ] && echo "  运行时长   : $etime"
    [ -n "$rss" ]   && echo "  内存占用   : $((rss / 1024)) MB"

    # 端口监听检查（常见 OTLP 端口）
    echo "  端口监听   :"
    for port in 4317 4318 8888; do
        if (echo >/dev/tcp/127.0.0.1/$port) 2>/dev/null; then
            echo "    - $port  LISTEN"
        else
            echo "    - $port  -"
        fi
    done
    return 0
}

#---------------------------- log ------------------------------------------#
do_log() {
    [ -f "$LOG_FILE" ] || { error "日志文件不存在：$LOG_FILE"; exit 1; }
    info "跟踪日志（Ctrl+C 退出）：$LOG_FILE"
    tail -f "$LOG_FILE"
}

#---------------------------- 主入口 ---------------------------------------#
case "${1:-}" in
    start)   do_start ;;
    stop)    do_stop ;;
    restart) do_stop; sleep 1; do_start ;;
    status)  do_status ;;
    log)     do_log ;;
    *)
        echo "用法：bash $0 {start|stop|restart|status|log}"
        exit 1
        ;;
esac
```

---

## 附录 B：Embrace定制方案配置模板（`etc/config-click.yaml`）

> 保存为 `etc/config-click.yaml`（需要切换时再复制为 `etc/config-clickhouse.yaml`）。`password:` 按实际 ClickHouse 账号填写；本环境 `default` 为空密码。

```yaml
receivers:
  # otlp 服务
  otlp:
    protocols: { grpc: { endpoint: 0.0.0.0:4317 }, http: { endpoint: 0.0.0.0:4318 } }
  jaeger:
    protocols: { grpc: { endpoint: 0.0.0.0:14250 }, thrift_http: { endpoint: 0.0.0.0:14268 } }
  # 收集主机指标
  hostmetrics:
    collection_interval: 60s
    scrapers: { cpu: {}, load: {}, memory: {}, disk: {}, filesystem: {}, network: {} }

processors:
  batch: { send_batch_size: 10000, send_batch_max_size: 11000,  timeout: 10s }
  resource_detection: { detectors: [env, system], timeout: 2s }

extensions:
  # 持久化存储扩展
  file_storage:
    # 设定存储路径
    directory: /data

exporters:
  # clickhouse exporter
  click:
    # 每次尝试发送数据到后端时的超时时间(默认 5s)
    timeout: 5s
    # 发送队列
    sending_queue:
      # 使用持久化队列
      storage: file_storage
      # 队列容量单位 (requests / items / bytes)
      sizer: bytes
      # 队列容量
      queue_size: 17179869184 # 16 GiB
    # 失败时重试
    retry_on_failure:
      # 允许(默认 true)
      enabled: true
      # 第一次失败后重试等待时间(默认 5s)
      initial_interval: 5s
      # 等待上限(默认 30s)
      max_interval: 30s
      # 尝试发送一批数据的最长时间(默认 300s，0 表示无限次重试)
      max_elapsed_time: 0
    # 日志表名(默认 logs)
    logs_table_name: logs
    # 链路追踪表名(默认 traces)
    traces_table_name: traces
    # 度量指标表名(默认 metrics)
    metrics_table_name: metrics
    # 数据存储天数(0 表示不删除，默认 14 天)
    ttl_days: 14
    # 数据库连接
    connection:
      # 数据库主机地址 (可提供多个节点，支持 tcp 协议或 http 协议)
      addrs:
        - 192.168.61.22:9000
      # 集群名称 (clickhouse 非集群部署请勿设置)
      cluster: cluster
      # 数据库名
      dbname: esapm_click
      # 数据库用户名
      user: default
      # 数据库密码(如需避免明文密码，应事先使用 esapm-otel -e 命令加密)
      password: ""
      # 复制表引擎
      replicated:
        # 创建复制表 (ReplicatedMergeTree / ReplicatedReplicatedMergeTree)
        enabled: false
        # zookeeper 路径
        path: '/clickhouse/tables/{shard}/{database}/{table}'
        # 复本名称
        replica: '{replica}'
      # JSON 字段类型 (旧版本 clickhouse 可使用 string 或 map，新版本 25.3+ 可使用 json)
      json_type: string
      # 连接选项
      options:
        # 调试
        debug: false
        # 压缩 (none / zstd / lz4 / lz4hc / gzip / deflate / br)
        compress: none
        # 压缩等级
        compress_level: 3
        # 最大压缩缓存
        max_compression_buffer: 10485760
        # 连接超时
        dial_timeout: 30s
        # 块缓存大小
        block_buffer_size: 2
        # 读超时
        read_timeout: 300s
        # tls 连接
        secure: false
        # 跳过证书验证
        skip_verify: false
        # 多节点连接策略 (in_order / round_robin / random)
        connection_open_strategy: in_order
        # 最大连接数
        max_open_conns: 10
        # 最大空闲连接数
        max_idle_conns: 5
        # 最大连接生命周期
        conn_max_lifetime: 1h
        # http 代理
        http_proxy: ""
        # http 请求路径
        http_path: ""

service:
  # 扩展
  extensions: [ file_storage ]
  # otel collector 自身的 metrics
  telemetry:
    metrics: { readers: [ { pull: { exporter: { prometheus: { host: 0.0.0.0, port: 8888 } } } } ] }
    # 调试日志，生产环境应关闭
    # logs: { level: "DEBUG", development: true, encoding: "json" }
  pipelines:
    metrics/host: { receivers: [hostmetrics], processors: [resource_detection, batch], exporters: [click] }
    logs: { receivers: [otlp], processors: [batch], exporters: [click] }
    traces: { receivers: [otlp, jaeger], processors: [batch], exporters: [click] }
    metrics: { receivers: [otlp], processors: [batch], exporters: [click] }
```

---

## 附录 C：Clickhouse官方方案配置模板（`etc/config-clickhouse.yaml`，当前生效）

> 保存为 `etc/config-clickhouse.yaml`。`password: ""` 本环境为空密码；如有 ClickHouse 密码请填写。`transform` processor 必须保留，用于把 `ResourceAttributes['server.address']` 映射为平台依赖的 `Attributes['ip']`。

```yaml
receivers:
  # otlp 服务
  otlp:
    protocols: { grpc: { endpoint: 0.0.0.0:4317 }, http: { endpoint: 0.0.0.0:4318 } }
  jaeger:
    protocols: { grpc: { endpoint: 0.0.0.0:14250 }, thrift_http: { endpoint: 0.0.0.0:14268 } }
  # 收集主机指标
  hostmetrics:
    collection_interval: 60s
    scrapers: { cpu: {}, load: {}, memory: {}, disk: {}, filesystem: {}, network: {} }

processors:
  transform:
    error_mode: ignore
    metric_statements:
      - context: datapoint
        statements:
          - set(attributes["ip"], resource.attributes["server.address"])
  batch: { send_batch_size: 10000, send_batch_max_size: 11000,  timeout: 10s }
  resource_detection: { detectors: [env, system], timeout: 2s }

extensions:
  # 持久化存储扩展
  file_storage:
    # 设定存储路径
    directory: /data

exporters:
  # upstream OpenTelemetry ClickHouse exporter（生成 otel_metrics_* 表）
  clickhouse:
    endpoint: tcp://192.168.61.22:9000?dial_timeout=10s
    database: esapm_clickhouse
    username: default
    password: ""
    create_schema: true
    ttl: 336h
    timeout: 5s
    sending_queue:
      storage: file_storage
      sizer: bytes
      queue_size: 17179869184
    retry_on_failure:
      enabled: true
      initial_interval: 5s
      max_interval: 30s
      max_elapsed_time: 0

service:
  # 扩展
  extensions: [ file_storage ]
  # otel collector 自身的 metrics
  telemetry:
    metrics: { readers: [ { pull: { exporter: { prometheus: { host: 0.0.0.0, port: 8888 } } } } ] }
    # 调试日志，生产环境应关闭
    # logs: { level: "DEBUG", development: true, encoding: "json" }
  pipelines:
    metrics: { receivers: [otlp], processors: [transform, batch], exporters: [clickhouse] }
```

---

## 附录 D：平台侧 ClickHouse 配置与双 schema 探测（简述）

- 平台后端按当前激活 ClickHouse 连接自动探测 schema（不写死在配置里）：
  - 存在 `otel_metrics_gauge` 且 `otel_metrics_sum` → `otel`；
  - 存在 `metrics_samples` 且 `metrics_indexes` → `metrics`；
  - 两者同时存在 → **优先 `metrics`**；
  - 都没有 → `unknown`，测试连接返回失败并提示未检测到指标表。
- 平台「监控 → ClickHouse 配置」的数据库变动后，保存/激活会触发 schema 缓存失效并重新探测，无需重启平台后端。
- `otel` 模式下平台使用 `Attributes['ip']` 做节点/集群筛选，使用 `Attributes['route']`、`Attributes['type']`、`Attributes['code']`、`Attributes['matched_uri']` 等做路由统计；这就是 Clickhouse官方方案配置中必须保留 `transform` 把节点 IP 写入 `Attributes['ip']` 的原因。
- `metrics` 模式下平台走 Embrace定制方案表翻译 SQL（`metrics_samples` JOIN 去重后的 `metrics_indexes`），直方图类卡片显示不支持占位。
- 平台自身不会写 ClickHouse，只做只读查询；采集端切换期间平台可能短暂出现「无上报数据」，属于采集切流间隙。
- 本次相关平台改动与设计记录见 `docs/design/metrics-dual-schema-proposal-2026-12-18.md`。
