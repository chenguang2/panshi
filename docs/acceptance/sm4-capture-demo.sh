#!/usr/bin/env bash
# SM4 加密通道抓包演示脚本（验收用）
# 用法：
#   sudo 并非必须由本脚本调用——运行者需有 tcpdump 抓包权限（root 或 capabilities）
#
#   ./sm4-capture-demo.sh auto <cluster_id> <upstream_id>   # 自动：抓包期间重发布指定上游（幂等）
#   ./sm4-capture-demo.sh manual [监听端口]                  # 手动：起抓包后，你去平台界面点「发布」，回车继续
#
# 例：./sm4-capture-demo.sh auto 1 12
set -uo pipefail

MODE="${1:-manual}"
NODE_IP="${NODE_IP:-192.168.63.213}"     # Edge 节点 IP（直连腿；集群挂中继时改为抓网关 8443）
NODE_PORT="${NODE_PORT:-16620}"          # 节点管理口
KEY="${KEY:-a16bc20453da220f}"           # 平台实例的 EDGE_SM4_KEY（backend/.env.development）
BASE="${BASE:-http://localhost:12344/api/v1}"
OUT="$(mktemp -d /tmp/sm4cap.XXXXXX)"
REPO_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"       # docs/acceptance/ → 仓库根（两级）

echo "== 1. 起抓包（$NODE_IP:$NODE_PORT）=="
sudo tcpdump -i any -s0 -w "$OUT/sm4.pcap" "host $NODE_IP and port $NODE_PORT" 2>"$OUT/tcpdump.log" &
TCPDUMP_PID=$!
sleep 1

if [[ "$MODE" == "auto" ]]; then
  CLUSTER_ID="${2:?需要 cluster_id}"; UPSTREAM_ID="${3:?需要 upstream_id}"
  echo "== 2. 自动重发布 upstream $UPSTREAM_ID（同数据幂等）=="
  TOKEN=$(curl -s -X POST "$BASE/auth/login" -H 'Content-Type: application/json' \
    -d '{"username":"admin","password":"panshi123"}' | python3 -c "import json,sys;print(json.load(sys.stdin).get('access_token',''))")
  curl -s -X POST "$BASE/clusters/$CLUSTER_ID/upstreams/$UPSTREAM_ID/publish" \
    -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d '{}' | head -c 200; echo
  sleep 2
else
  echo "== 2. 去平台界面点「发布」，完成后回车 =="; read -r
fi

echo "== 3. 停抓包 =="; sudo kill "$TCPDUMP_PID" 2>/dev/null; sleep 1
sudo chown "$(id -un)" "$OUT/sm4.pcap" 2>/dev/null

echo "== 4. 提取密文（tcpdump 回放 pcap——懂记录边界，不受 strings 二进制粘连影响）=="
sudo tcpdump -r "$OUT/sm4.pcap" -A -s0 2>/dev/null | grep -oE '[A-Za-z0-9+/=_-]{40,}' | awk '!seen[$0]++' > "$OUT/b64.txt"
NLINES=$(wc -l < "$OUT/b64.txt")
echo "提取到 $NLINES 个密文令牌（按解密验证自动分类：完整密文直接解，碎片自动拼接）"

echo "== 5. SM4 解密（ECB+PKCS7，与 EdgeClient 同款）=="
KEY="$KEY" B64FILE="$OUT/b64.txt" uv run --project "$REPO_ROOT/backend" python - <<'PY'
import base64, os
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.backends import default_backend

KEY = os.environ["KEY"].encode()
def decrypt(text: str) -> str:
    p = text.strip() + '=' * ((4 - len(text.strip()) % 4) % 4)
    c = Cipher(algorithms.SM4(KEY), modes.ECB(), backend=default_backend()); d = c.decryptor()
    out = d.update(base64.urlsafe_b64decode(p)) + d.finalize()
    pad = out[-1]
    if pad < 1 or pad > 16:
        raise ValueError('PKCS7 填充非法（密钥不对或数据不完整）')
    body = out[:-pad]
    body.decode('utf-8')  # 非明文（钥不对）时这里抛 UnicodeDecodeError
    return body.decode()

def decrypt_strip_glue(t: str):
    """tcpdump -A 把 IP/TCP 二进制头原样打印且与载荷无换行分隔——末尾头字节若可打印会粘进
    base64 行首。解密失败时逐字符剥前缀重试（粘连通常 1–3 字符，全扫兜底）。"""
    for k in range(0, max(1, len(t) - 32)):
        try:
            return decrypt(t[k:]), k
        except Exception:
            continue
    raise ValueError('整串与全部剥前缀尝试均失败')

tokens = [x.strip() for x in open(os.environ['B64FILE']) if x.strip()]
tokens = [t for t in tokens if not t.startswith('/')]  # 剔除 URL 路径（含 - 的 UUID 会被字符集捞进来）
if not tokens:
    raise SystemExit('没提取到密文——确认发布瞬间抓包窗口有流量（抓错口/腿见演示文档 §九.3）')

frags = []
for i, t in enumerate(tokens, 1):
    try:
        txt, k = decrypt_strip_glue(t)
        note = f'，剥离前缀 {k} 字符后' if k else ''
        print(f'--- 密文 #{i}（{len(t)} 字符{note}）解密 ---')
        print(txt[:400])
    except Exception:
        frags.append(t)  # 完整密文解不开 → 是响应被分块/拆段的碎片，留给拼接

if frags:
    print(f'--- {len(frags)} 个解密失败的碎片，按序拼接重试 ---')
    joined = ''.join(frags)
    try:
        print(decrypt(joined)[:400])
    except Exception:
        # 逐段贪心：碎片可能是多条响应密文交错，按连续窗口切分重试
        idx, found = 0, 0
        while idx < len(frags):
            acc = ''
            j = idx
            ok = False
            while j < len(frags):
                acc += frags[j]
                try:
                    txt, _ = decrypt_strip_glue(acc)
                    print(f'碎片 #{idx + 1}–#{j + 1}: ' + txt[:300])
                    found += 1
                    idx = j + 1
                    ok = True
                    break
                except Exception:
                    j += 1
            if not ok:
                idx += 1
        if not found:
            print('碎片拼接仍失败——多为 KEY 与平台实例不一致（KEY 环境变量可覆盖）')
PY

echo "== 完成。密文与明文已存 $OUT =="
