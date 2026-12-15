# SM4 国密加密通道演示脚本（配置管理接口）

> 日期：2026-12-14 · 用途：验收「实操验证——配置管理接口 SM4 国密加解密：抓取接口报文为密文，接收端可正确解密」现场演示
> 前置文档：[验收演示可行性分析](./acceptance-demo-analysis-2026-12-14.md) §四

---

## 一、机制速览（线上报文的真实形态）

| 报文部位 | 形态 | 说明 |
|---|---|---|
| 请求 URL（如 `/edge/admin/upstreams`） | **明文** | 传输层必需：网关需按路径路由（等价 TLS 也只加密载荷） |
| 请求头 `X-API-KEY` | **明文** | Edge 管理面鉴权凭据（`EDGE_ADMIN_KEY`，生产强制轮换） |
| 写请求 body（POST/PUT/PATCH） | **SM4 密文（base64）** | JSON 配置 → SM4-ECB+PKCS7 → base64，一整串无明文残留 |
| Edge→平台响应 body | **SM4 密文（base64）** | 同钥解密；平台拿到明文数据渲染界面 |

- 实现位置：平台侧 `backend/app/services/edge_client.py`（`_encrypt`/`_decrypt`，`cryptography` 库 SM4/ECB）。
- 密钥来源：`EDGE_SM4_KEY` 环境变量（16 字符）；开发缺省 `a16bc20453da220f`（与工具箱「恢复默认密钥」按钮一致）。
- 加密**恒开**：无明文模式、无开关——比大纲要求的「开启后密文」更强。

## 二、准备

1. 演示集群 ≥1 个活跃节点，拿到**节点管理端口**（示例统一 `16610`、节点 IP `<NODE_IP>`、平台 IP `<PLATFORM_IP>`）。
2. 双侧密钥一致：平台 `EDGE_SM4_KEY` = Edge 侧配置的密钥（不一致时发布会报解密/加密失败，本身就是反面演示素材）。
3. 触发动作选**发布一条上游或路由**（写请求才有密文 body；GET 无 body 属正常，但其响应仍是密文）。

## 三、步骤 1：抓包看密文

> **实测记录（2026-12-15，上海局 shj 集群 → 63.213:16620，直连腿）**：本机 `tcpdump -i any -s0 -A 'host 192.168.63.213 and port 16620'` 抓到发布 `test-8111` 的完整会话——`PUT /edge/admin/upstreams/42f1e660-…` + 明文头（X-API-KEY/Content-Type）+ 173 字符裸 base64 密文体；两条密文（请求体/响应体）用默认钥均解出 `{"type": "roundrobin", "name": "test-8111", "nodes": {"127.0.0.1:8111": 100}, …}`。可复用脚本：[sm4-capture-demo.sh](./sm4-capture-demo.sh)（`auto` 模式自动重发布指定上游并全程解密展示）。

在 **Edge 节点**上：

```bash
# 实时观看（-A 直接吐 ASCII，发布瞬间能看到成片的 base64 密文）
sudo tcpdump -i any -s0 -A "tcp port 16610 and host <PLATFORM_IP>"

tcpdump -i any -s0 -A "tcp port 16610 and host 192.168.61.22"
```

然后**平台界面发布一条上游/路由**。抓包里将看到：

- `POST /edge/admin/upstreams` 或 `PUT /edge/admin/upstreams/<id>` 的请求体是一整串 base64（无任何 JSON 花括号/字段名可读）；
- 紧随的 HTTP 响应体同样是一串 base64（Edge 的回执也是密文）。

提取一段完整密文（供步骤 2 解密互验）。**两阶段**：`-w` 写的二进制 pcap 打开全是乱码（不可复制）；可复制的文本来自 `-r ... -A` **回放**：

```bash
# 阶段 1：抓包（二进制 pcap；发布一条上游后 Ctrl+C）
sudo tcpdump -i any -s0 -w /tmp/sm4.pcap "tcp port 16620 and host <平台IP>"

# 阶段 2：回放成文本（可复制的就是这个产物；用编辑器打开复制，勿抄终端——折行会混入换行）
tcpdump -r /tmp/sm4.pcap -A -s0 > /tmp/sm4.txt
grep -oE '[A-Za-z0-9+/=_-]{40,}' /tmp/sm4.txt | head -3
```

> 实测样例（2026-12-15，上海局 8111 上游发布）：strings 提取的密文行为
> `qqgZ3t1kt…RcmzQ==`（153 字符）——行首的 `q` 是 pcap 记录头粘进来的字节，
> **剥掉后用默认钥解出**：`{"type": "roundrobin", "name": "8111", "nodes": {"127.0.0.1:8111": 100}, ...}`。
> 现有工具不解这条（不剥前缀）；工具箱增强提案（sm4-tool-enhance-demo.html）已实测可解。

## 四、步骤 2：解密互验（接收端正确解密的直接证明）

1. 平台 → **工具箱 → SM4 加解密（ECB + PKCS7）**；
2. 密钥填当前 `EDGE_SM4_KEY`（演示环境可点「恢复 Edge 通道默认密钥」）；
3. 把步骤 1 提取的密文粘入 → **解密** → 得到与刚发布的配置一致的 **JSON 明文**；
4. 反证：密钥任意改一位再解 → **乱码/解密失败**——证明「密文只有持钥方可读」。

> 台词：抓包抓到的是密文（第一步），持钥方解出的明文与平台发布的配置逐字一致（第二步），无钥者拿到的是乱码（第四步）——加解密双向闭环。

## 五、步骤 3：无钥不可读对照

```bash
# 在 Edge 节点本地直调管理面查询（GET 请求本身无 body，但响应是密文）
curl -s -H "X-API-KEY: <EDGE_ADMIN_KEY>" http://127.0.0.1:16610/edge/admin/upstreams | head -c 200
```

输出为一串 base64 密文；同一时刻平台「上游管理」页显示的是明文表格——**同一份数据、两种形态**，直观证明「密文传输 + 收端解密」。

## 六、步骤 4：生产守卫现场演示（密钥强制轮换）

守卫逻辑：`APP_ENV=production` 启动时，`EDGE_SM4_KEY` 或 `EDGE_ADMIN_KEY` **缺失或仍等于源码默认值** → `RuntimeError` 拒绝启动并点名缺项（`main.py` lifespan 调 `ensure_edge_secrets_configured`）。

```bash
# ⚠️ 在演示用独立实例上跑（勿动常驻开发服务；守卫在启动早期触发）
APP_ENV=production uv run uvicorn app.main:app --port 18999
# 预期：启动失败，输出「生产环境（APP_ENV=production）必须通过环境变量配置 Edge 通道密钥，
#        以下密钥缺失或仍为源码默认值：EDGE_SM4_KEY、EDGE_ADMIN_KEY。……」

# 补上非默认密钥后 → 启动成功
APP_ENV=production EDGE_SM4_KEY=<16位随机密钥> EDGE_ADMIN_KEY=<随机密钥> \
  uv run uvicorn app.main:app --port 18999
```

台词：大纲要求「开启后为密文」，本系统**恒开加密**且**生产环境不配非默认密钥连启动都过不去**——安全性优于验收线。

## 七、口径与边界（如实讲）

- 加密覆盖**平台↔Edge 配置管理通道**（配置下发/管理查询的双向载荷）；URL 与鉴权头明文是传输层必需，与 TLS 只加密载荷同理。
- 平台自身浏览器 REST 接口走 JWT 鉴权，未做 SM4 报文加密——若验收方口径指后者属新开发项（决策点 ②，先确认）。

## 八、常见问题

| 现象 | 原因/处理 |
|---|---|
| tcpdump 里密文断成多行 | TCP 分段；用 `-s0` 抓完整帧，或重发布一次看新块；`strings` 提取时合并相邻 base64 行 |
| 发布失败报加密/解密错误 | 双侧 `EDGE_SM4_KEY` 不一致——核对两侧环境变量 |
| GET 抓不到请求体 | GET 无 body 属正常；其**响应体仍是密文**，照样能演示 |
| 密文粘进工具箱解不出来 | 见下方「解不开排查」——按序自查 |

## 九、密文「解不开」排查（实测复盘 2026-12-14）

全链路已实测验证无恙（Python `EdgeClient._encrypt` 与前端 `utils/tools/sm4.ts` 互解通过；httpx 线上形态 = 裸 base64、`Content-Length` 定长非 chunked、单段传输）。解不开必是下述四因之一，按序自查：

### 0. 期望错位：Base64 工具「解出乱码」是预期行为

SM4 输出是**二进制**——把密文喂给「Base64 编解码」工具，解码成功也只会显示二进制乱码，**永远看不到明文**。Base64 工具在演示里的作用只有一件事：验证「这串是合法 base64」（解码不报错、长度 ≈ 4:3）。**看明文必须用「SM4 加解密」工具**。

### 1. 先验工具（排除工具/密钥因素）

把下面这条**已知基准向量**粘进 SM4 工具、密钥「恢复默认」（`a16bc20453da220f`）→ 应解出含 `demo-app` / `192.168.0.13` 的 JSON：

```text
xcG+k6T/YCCOTNKAdizs7yUy5mbUMeRjAsxVqGGWyKS3MwOGa2L/43i0ibXItorb61eeCyh6u7265NNo/vxj+KdkKCGv28ICanbm9ULxOQtHvBuybRiXroRuOvg04a95OeNJk7sVz8OsBKqul3tLAb70fgEfWshLYF15tWahXqUq57Bv205g8o8v2korQP2fnoyuJv6tuckgdiIET+GD6luDvPbWUmTF4hImhB37RgOKUMMuYDRJDRrRloKEIb+PSt4McIJd79rNGBfkdOqnjQ==
```

- 解得出 → 工具与密钥没问题，问题在你粘的串（继续第 2 步）；
- 解不出 → 检查密钥是否被动过/短钥警告，或该平台实例用了非默认 `EDGE_SM4_KEY`（`cat backend/.env.development` 核对）。

### 2. 给抓到的串做「体检」（复制污染是最常见根因）

从 `tcpdump -A` **终端输出**直接复制时，终端折行会混入换行、包头行会混入杂质；工具只清理首尾空白、**不清理串内换行** → base64/SM4 一起失败。清洗后重试：

```bash
# 假设抓到的串存进了 cap.txt
tr -d ' \t\n\r' < cap.txt > cap-clean.txt   # 去掉全部空白
grep -qE '^[A-Za-z0-9+/=_-]+$' cap-clean.txt && echo "字符集合法" || echo "混入非法字符——不是完整 body"
LEN=$(wc -c < cap-clean.txt); echo "长度 $LEN（应为 4 的倍数，SM4 body 至少 24+）"
```

**规范提取**（从 pcap 文件取，不抄终端）：`strings /tmp/sm4.pcap | grep -E '^[A-Za-z0-9+/=]{100,}$' | tail -1`。

### 3. 确认抓的是那条腿

发布瞬间抓包窗口必须**有新数据滚动**——没有 = 抓错口/机器：

- 平台→节点直连：抓节点侧「节点管理端口」；
- 集群挂了中继区域：真实路径是 平台→**网关 8443**→节点，抓平台/网关侧看 8443，抓节点侧看管理端口；两边 body 相同（中继透传）；
- `127.0.0.1:16610` 仅当 Edge 与平台同机时成立，跨机请替换为真实节点 IP。

### 4. 密钥是第三把

「发布成功」只证明**平台钥 = Edge 钥**；工具里填的钥是第三把——必须等于**该平台实例**的 `EDGE_SM4_KEY`（开发环境见 `backend/.env.development`）。非默认钥实例上用「恢复默认」按钮必解不出。

### 5. 响应体是 URL-safe base64（实测坑，2026-12-15）

Edge **响应体**的 base64 用 URL-safe 字母表（`-`/`_` 代替 `+`/`/`，且可能无 `=` 补齐）——**用只含 `+/=` 的正则提取会在每个 `-`/`_` 处把一条密文切成多段**，拼接时丢了分隔符必然解不开（前端 sm4.ts 与平台 `_decrypt` 都用 urlsafe_b64decode，能正确处理两种字母表；坏在提取环节）。正确姿势：提取字符集写全 `[A-Za-z0-9+/=_-]`。另注意请求 URL 路径（`/edge/admin/upstreams/<uuid>`）也含 `-`，会被宽字符集捞成假令牌——按「能否解密」分类，别按位置假设。

### 6. tcpdump -A 的二进制头粘连（行首脏字符，随连接变化）

`tcpdump -A` 把 IP/TCP 二进制头**原样打印且与载荷间无换行**——TCP 头末尾字节（时间戳选项，逐连接变化）**恰好可打印时粘进 base64 行首**，整串解密必失败（实测：请求体 172→173 字符，剥前缀 1 字符后解出）。症状：同一路径时好时坏。脚本已内置 `decrypt_strip_glue`（逐字符剥前缀重试）；手工解密遇到时先 `tr -d` 清洗，或剥掉行首非 base64 起始的可疑字符再试。

### 7. 提取方式排序（踩坑实录）

| 方式 | 风险 |
|---|---|
| 抄 `tcpdump -A` 终端输出 | 折行/混入包头，最易污染 |
| `strings xx.pcap \| grep '^[base64]+$'` | pcap 记录头二进制**恰好可打印时**粘进行首行尾（`S]…==Q`）；URL-safe 字符集不全直接切断 |
| `tcpdump -r xx.pcap -A -s0` 回放 + `grep -oE '[A-Za-z0-9+/=_-]{40,}'` + 按解密验证分类 | **推荐**——tcpdump 自己懂记录边界；脚本 `sm4-capture-demo.sh` 已内置 |
