# SM4 抓包演示脚本逐行解读（sm4-capture-demo.sh）

> 日期：2026-12-15 · 配套脚本：[sm4-capture-demo.sh](./sm4-capture-demo.sh) · 演示文档：[SM4 国密加密通道演示脚本](./sm4-channel-demo.md)
> 读者假设：不熟悉 tcpdump / awk / shell 语法。按脚本从上到下的顺序逐块逐参数讲。

---

## 〇、脚本整体在干什么（五步流水线）

```
起抓包(tcpdump监听63.213:16620) → 触发一次发布(产生SM4加密流量) → 停抓包
   → 从抓包文件里提取base64密文 → 用通道密钥SM4解密 → 打印明文JSON
```

解决的问题：发布时线上传输的配置是密文，人眼看到的抓包是一堆乱码 base64。脚本把「抓→提→解」自动化，验收时直接展示「报文是密文 + 解密得到明文配置」。

---

## 一、头部（第 1–18 行）

### 第 1 行

```bash
#!/usr/bin/env bash
```

**shebang**：告诉系统「这个文件用 bash 解释执行」。没有它，`./xx.sh` 不知道用什么程序跑。`/usr/bin/env bash` 是固定写法，比 `/bin/bash` 更可移植（env 去 PATH 里找 bash）。

### 第 10 行

```bash
set -uo pipefail
```

三个安全开关（逐字母）：

- `-u`：**用未定义变量就报错退出**。防止把 `$CLUSTER_ID` 拼错成 `$CLUSTERID` 时静默用空值继续跑。
- `-o pipefail`：**管道里任何一环失败，整条管道算失败**。bash 默认只看管道最后一个命令的成败，grep 失败会被吞掉；开了就能暴露。
- 故意**没有** `-e`（遇错即退）：解密阶段本来就是「逐个尝试、失败很正常」，加 `-e` 会在第一次解密失败时杀掉整个脚本。

### 第 12–16 行：参数与可覆盖变量

```bash
MODE="${1:-manual}"
```

- `$1` = 命令行第 1 个参数（`auto` 或 `manual`）。
- `${1:-manual}` 语法 = **如果 $1 没传或为空，就用 manual**。所以不带参数也能跑（进手动模式）。

```bash
NODE_IP="${NODE_IP:-192.168.63.213}"
NODE_PORT="${NODE_PORT:-16620}"
KEY="${KEY:-a16bc20453da220f}"
BASE="${BASE:-http://localhost:12344/api/v1}"
```

同样语法，但读的是**环境变量**。换环境不用改脚本：

```bash
NODE_IP=10.1.2.3 NODE_PORT=18080 ./sm4-capture-demo.sh auto 1 12
```

临时覆盖，脚本一行不动。四个值含义：

| 变量 | 含义 |
|---|---|
| `NODE_IP / NODE_PORT` | Edge 节点地址 = 抓包过滤目标（哪台机器哪个端口的流量） |
| `KEY` | SM4 密钥，必须等于**该平台实例**的 `EDGE_SM4_KEY`（`backend/.env.development` 的默认值 = 工具箱「恢复默认」那串） |
| `BASE` | 平台后端 API 地址（auto 模式调发布接口用） |

### 第 17 行：输出目录

```bash
OUT="$(mktemp -d /tmp/sm4cap.XXXXXX)"
```

- `$(...)` = **命令替换**：把括号里命令的输出当作值。
- `mktemp -d /tmp/sm4cap.XXXXXX`：在 /tmp 下建**随机名字的空目录**（`XXXXXX` 替换为随机字符，如 `/tmp/sm4cap.Kx7bQ2`），每次运行互不覆盖。

### 第 18 行：仓库根

```bash
REPO_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
```

- `$0` = 脚本自身路径；`dirname "$0"` = 脚本所在目录（`docs/acceptance`）。
- `cd 目录/../..` = 进到上两级（→ 仓库根）；`&& pwd` = 成功后打印绝对路径。
- **为什么需要**：第 5 步要用 `uv run --project 仓库根/backend` 找后端 Python 环境。此写法保证**任何目录执行都算对**——曾因多写一级 `../` 算到仓库外，报 `ModuleNotFoundError: cryptography`。

---

## 二、第 1 步：起抓包（第 20–23 行）

```bash
sudo tcpdump -i any -s0 -w "$OUT/sm4.pcap" "host $NODE_IP and port $NODE_PORT" 2>"$OUT/tcpdump.log" &
TCPDUMP_PID=$!
sleep 1
```

`tcpdump` 逐参数：

| 片段 | 含义 |
|---|---|
| `sudo` | 抓包需 root 权限（网卡混杂模式读原始包） |
| `-i any` | **interface**：监听哪块网卡；`any` = 所有网卡（本机流量可能走 lo 回环或 eth0） |
| `-s0` | **snaplen**：每包抓多少字节；`0` = 不截断整包抓。截断会导致 base64 缺尾 |
| `-w 文件` | **write**：原始字节流写 pcap 文件（二进制格式）。不加 `-w` 时人可读文本打屏——正是「复制到折行污染」的来源；写文件+回放才是干净做法 |
| `"host IP and port N"` | **BPF 过滤表达式**：只保留「源或目标是该 IP **并且** 端口 16620」的包；and/or/not 可组合；引号防 shell 拆词 |

非 tcpdump 部分：

- `2>"$OUT/tcpdump.log"`：`2>` = **标准错误**（fd 2）重定向到文件；tcpdump 的提示与统计走 stderr，收进日志防刷屏。
- 行尾 `&`：**后台运行**。tcpdump 会一直抓下去，丢后台让脚本继续。
- `TCPDUMP_PID=$!`：`$!` = **最近一个后台进程的 PID**，供第 3 步杀掉。
- `sleep 1`：等 tcpdump 完成网卡绑定。**不能省**——tcpdump 就绪前发出的请求包会漏抓。

---

## 三、第 2 步：制造加密流量（第 25–35 行）

```bash
if [[ "$MODE" == "auto" ]]; then
```

`[[ ]]` = bash 增强版条件判断（比 `[ ]` 安全）。

```bash
CLUSTER_ID="${2:?需要 cluster_id}"; UPSTREAM_ID="${3:?需要 upstream_id}"
```

`${2:?提示}` = **第 2 个参数没传就打印提示并退出**。分号 `;` 允许两条语句同 行。

```bash
TOKEN=$(curl -s -X POST "$BASE/auth/login" -H 'Content-Type: application/json' \
    -d '{"username":"admin","password":"panshi123"}' | python3 -c "import json,sys;print(json.load(sys.stdin).get('access_token',''))")
```

登录拿 JWT：

- `curl -s`：**silent**，不显示进度条。
- `-X POST`：指定 HTTP 方法（默认 GET）。
- `-H '头: 值'`：加请求头。
- `-d '{...}'`：**data**，请求体。
- 行尾 `\`：**续行符**。
- `| python3 -c "..."`：把登录响应 JSON 喂给一行 Python，提取 `access_token` 字段。

```bash
curl -s -X POST "$BASE/clusters/$CLUSTER_ID/upstreams/$UPSTREAM_ID/publish" \
    -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d '{}' | head -c 200; echo
```

发布调用：`-H "Authorization: Bearer $TOKEN"` 带鉴权；`-d '{}'` 空 body；`| head -c 200` 只打印响应**前 200 字符**（发布响应很长）；`echo` 补换行（`head -c` 不带换行）。

同一份数据重复发布是**幂等**的（Edge 收到相同配置再应用一遍），不会弄脏环境。这次发布让平台向 Edge 发 SM4 加密请求——即抓包目标流量。

### manual 分支

```bash
echo "== 2. 去平台界面点「发布」... =="; read -r
```

`read -r` = **等用户敲一次回车**；`-r` = 不把 `\` 当转义（固定搭配）。适合演示现场：界面上点发布，抓包自然录到流量。

---

## 四、第 3 步：停抓包（第 37–38 行）

```bash
sudo kill "$TCPDUMP_PID" 2>/dev/null; sleep 1
sudo chown "$(id -un)" "$OUT/sm4.pcap" 2>/dev/null
```

- `kill PID`：发终止信号。tcpdump 收到后**把缓冲区没写完的包刷进文件**再退出（正常收尾）。
- `2>/dev/null`：错误丢「黑洞设备」（tcpdump 已自行退出时 kill 报「无此进程」，无所谓）。
- `sleep 1`：给 tcpdump 一秒完成刷盘。
- `chown "$(id -un)"`：**change owner**。tcpdump 以 root 跑、文件属于 root；`id -un` 打印当前用户名，把文件改归你，后续普通命令才能读写。

---

## 五、第 4 步：提取密文（第 40–43 行）——全场最精妙的一行

```bash
sudo tcpdump -r "$OUT/sm4.pcap" -A -s0 2>/dev/null | grep -oE '[A-Za-z0-9+/=_-]{40,}' | awk '!seen[$0]++' > "$OUT/b64.txt"
```

三个程序接力：

### tcpdump 回放

| 片段 | 含义 |
|---|---|
| `-r 文件` | **read**：不抓网卡，改为**读 pcap 文件**（回放模式） |
| `-A` | 每个包的内容按 **ASCII 文本**打印（二进制字节原样输出） |
| `2>/dev/null` | 回放警告丢掉 |

**为什么回放而非 `strings` 抽文件**：pcap 每条记录前有 16 字节二进制记录头，`strings` 扫文件时这些字节**恰好可打印就会和 base64 粘成一行**（实测粘出 `S]qgZ...==Q`）；tcpdump 自己知道记录边界，回放输出干净。实测踩坑后的选择。

### grep 提取

```bash
grep -oE '[A-Za-z0-9+/=_-]{40,}'
```

- `-E`：**扩展正则**（`{40,}` 量词需要它）。
- `-o`：**only-matching**，只输出匹配部分而非整行。**关键**——行里混着二进制杂质时，`-o` 把纯 base64 段单独抠出来。
- 正则逐段：`[A-Za-z0-9+/=_-]` = 字符集（大小写字母、数字、`+` `/` `=` `-` `_`）。**`-`/`_` 必须有**：Edge 响应用 URL-safe base64（`-`/`_` 代替 `+`/`/`），字符集不全会在每个 `-`/`_` 处把一条密文切成几段——「解不开」的主因之一。`{40,}` = 至少连续 40 字符（过滤零散杂质）。

### awk 去重

```bash
awk '!seen[$0]++'
```

**关联数组去重**，逐符号：

- `$0` = awk 当前处理的整行文本。
- `seen[$0]` = 以整行内容为下标的数组（awk 数组不用声明，首次使用自动建）。
- `!seen[$0]++`：先取 `seen[$0]` 的值做逻辑非，**再**计数加一。首次见到某行：值 0，`!0`=真 → **打印**；再见：值 1，`!1`=假 → 丢弃。
- 为什么需要：抓包会录到 **TCP 重传**（对方没及时确认，同一包重发），去完全相同的重复行。

```bash
NLINES=$(wc -l < "$OUT/b64.txt")
```

`wc -l` 数行数；`< 文件` 喂文件（只出数字不出文件名）。

---

## 六、第 5 步：SM4 解密（第 45–115 行）

### 怎么把 Python 嵌进 bash

```bash
KEY="$KEY" B64FILE="$OUT/b64.txt" uv run --project "$REPO_ROOT/backend" python - <<'PY'
...纯 Python...
PY
```

- 行首 `KEY="$KEY" B64FILE=...` = **只对本条命令生效的环境变量**（bash 变量传给 Python 的桥）。
- `uv run --project 仓库根/backend python`：用后端 uv 虚拟环境跑（cryptography 装在那里；系统 python 没有）。
- `python -`：`-` = **从标准输入读代码**。
- `<<'PY' ... PY`：**heredoc**，两标记之间的内容作为标准输入。**PY 加引号是重点**：带引号则 bash 原样传递、不展开 `$变量`。

### `decrypt()` 逐行

```python
p = text.strip() + '=' * ((4 - len(text.strip()) % 4) % 4)
```

base64 要求长度是 4 的倍数。`len%4` 算缺几个字符，`(4 - n) % 4` 算补几个 `=`（n=0 时补 0 个）。抓包截到的串经常丢尾部 `=`，这里自动补齐。

```python
c = Cipher(algorithms.SM4(KEY), modes.ECB(), backend=default_backend()); d = c.decryptor()
```

构造 SM4 解密器：SM4 算法 + 密钥 + **ECB 模式**（与 `EdgeClient` 完全同款）。

```python
out = d.update(base64.urlsafe_b64decode(p)) + d.finalize()
```

`urlsafe_b64decode` = **URL-safe 变体解码**（`-`→`+`、`_`→`/` 再解码）。**关键**：Edge 响应密文正是 URL-safe 编码，普通 `b64decode` 遇 `-`/`_` 直接报错。

```python
pad = out[-1]
if pad < 1 or pad > 16: raise ValueError('PKCS7 填充非法...')
body = out[:-pad]
body.decode('utf-8')  # 非明文时这里抛异常
return body.decode()
```

PKCS7 原理：明文不足 16 字节倍数时，尾部补 N 个值为 N 的字节 → **最后一个字节的数值 = 填充长度**，合法范围 1–16；超出 → 不是正确密钥解出的数据。`decode('utf-8')` 是第二道验证：密钥不对解出的是随机字节，几乎必然不是合法 UTF-8。**两层校验合起来 = 「钥不对」的可靠判据**。

### `decrypt_strip_glue()`——解决「行首粘字节」的坑

```python
for k in range(0, max(1, len(t) - 32)):
    try:
        return decrypt(t[k:]), k
    except Exception:
        continue
```

`tcpdump -A` 把 IP/TCP 二进制头原样打印且与载荷**之间没有换行**——头部最后一个字节若恰好可打印（值随每次连接的 TCP 时间戳变化）会粘在 base64 行首，整串解码错位。此函数剥掉前 0、1、2…个字符逐个试，哪个前缀长度能解就用哪个（返回 `解密结果, 剥了几字符`）。实测案例：请求体 172→173 字符，剥 1 字符解出。

### 分类处理

```python
tokens = [x.strip() for x in open(...) if x.strip()]     # 读入所有行、去首尾空白、跳过空行
tokens = [t for t in tokens if not t.startswith('/')]    # 剔除 URL 路径
```

第二行来历：抓包里 `PUT /edge/admin/upstreams/42f1e660-…` 的**请求路径**含 `-`（UUID），宽字符集会把它当「密文令牌」捞进来——但它不是密文（以 `/` 开头），剔除。

然后逐令牌解密：**成功 = 完整密文**（打印明文）；**失败 = 碎片**（响应被 HTTP chunked 分块传输拆开的半截），存 `frags`。**不预设「第几条是什么」**——位置假设会被行首粘字节打乱。

### 碎片救援

```python
joined = ''.join(frags)
try: print(decrypt(joined)[:400])
```

先按顺序整拼试一次（多数情况：一个响应拆 2–3 段，拼回来即完整密文）。

```python
idx, found = 0, 0
while idx < len(frags):
    acc = ''
    j = idx
    while j < len(frags):
        acc += frags[j]          # 累加碎片 idx..j
        try:
            txt, _ = decrypt_strip_glue(acc)
            print(f'碎片 #{idx+1}–#{j+1}: ...')
            found += 1
            idx = j + 1          # 这段成功，从下一段开始找下一条密文
            ok = True; break
        except Exception:
            j += 1               # 还不完整，多拼一片
    if not ok:
        idx += 1                 # 从 idx 起怎么拼都失败，起点后移
```

**连续窗口贪心**：应对一次发布产生**多条**响应密文交错（PUT 回执一条、插件热重载回执又一条，各被分块）。逻辑 = 每个起点不断往后拼，拼到能解密就输出一段、起点跳到其后继续找下一条。

### 第 115 行

```
PY
```

heredoc 结束标记（必须顶格）。

---

## 七、最容易踩的三个「为什么」

1. **为什么 `sleep 1` / `sleep 2` 不能省**——抓包必须先于流量就绪；停包必须晚于响应到达。
2. **为什么 grep 要 `-o`**——不加时输出整行（含二进制杂质），加了才输出纯 base64 段。
3. **为什么解密要两层校验（PKCS7+UTF-8）**——ECB 解错密钥不会报错、只会输出乱码；两层校验把「解出乱码」变成「明确报失败」，脚本才能据此自动分类完整密文/碎片。

## 八、想改脚本时的常见改法

| 想做什么 | 怎么改 |
|---|---|
| 抓别的节点/端口 | `NODE_IP=x.x.x.x NODE_PORT=nnnn ./sm4-capture-demo.sh ...`（不改文件） |
| 换密钥 | `KEY=新16位密钥 ./sm4-capture-demo.sh ...` |
| 演示路由发布而非上游 | auto 分支 URL 改 `$BASE/clusters/$CLUSTER_ID/routes/$ROUTE_ID/publish` |
| 抓中继腿 | 集群挂了中继区域时流量走 平台→网关:8443，`NODE_IP=网关IP NODE_PORT=8443` 即可，body 相同（网关透传） |
| 不想自动发布 | 用 `manual` 模式，界面上点发布后回车 |
