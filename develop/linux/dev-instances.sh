#!/usr/bin/env bash
# 开发实例清场工具（dev-instance-hygiene，2026-12-07）
#
# 用法:
#   dev-instances.sh                      列出本仓库 uvicorn 开发实例（默认，无副作用）
#   dev-instances.sh --kill-stale <min>   清理存活 ≥ <min> 分钟的非白名单实例（杀前回显清单）
#   dev-instances.sh --kill-stale <min> --dry-run
#                                         只回显将杀清单，不执行（清场前判读）
#
# 白名单: 12344/12345 常驻开发服务（develop/linux/start.sh，AGENTS 约定 #8）永不触碰。
# 发现面: ① cmdline 含 `uvicorn app.main:app`；② ss 监听端口进程名 python/uvicorn
#         且端口非白名单——②覆盖「reloader 已死、spawn worker 孤儿存活」的残留形态
#         （孤儿 cmdline 是 spawn_main，①抓不到）。按进程组（PGID）归组去重。
# 机制背景: docs/refactoring/vitest-flakiness-investigation-2026-12-07.md §八.3
set -u

MODE="list"
THRESHOLD=""
DRY_RUN=0
while [ $# -gt 0 ]; do
  case "$1" in
    --kill-stale)
      MODE="kill"
      THRESHOLD="${2:?用法: --kill-stale <分钟>}"
      shift 2
      ;;
    --dry-run) DRY_RUN=1; shift ;;
    -h|--help) sed -n '2,13p' "$0"; exit 0 ;;
    *) echo "未知参数: $1（-h 看用法）" >&2; exit 2 ;;
  esac
done

WHITELIST=" 12344 12345 "

is_whitelist() { case "$WHITELIST" in *" $1 "*) return 0 ;; *) return 1 ;; esac; }

# ── 发现：收集候选 pid → 按进程组聚合 ────────────────────────────────────────
declare -A G_MEMBERS=()   # pgid -> 空格分隔成员 pid
declare -A G_PORTS=()     # pgid -> "+" 连接的端口
declare -A G_ET=()        # pgid -> 最老成员存活秒数
declare -A G_CWD=()       # pgid -> cwd

add_candidate() { # $1=pid
  local pid=$1 pgid et port cmd cwd
  [ -r "/proc/$pid/cmdline" ] || return 0
  pgid=$(ps -o pgid= -p "$pid" 2>/dev/null | tr -d ' ')
  [ -z "$pgid" ] && return 0
  case " ${G_MEMBERS[$pgid]:-} " in *" $pid "*) return 0 ;; esac
  cmd=$(tr '\0' ' ' < "/proc/$pid/cmdline")
  port=$(printf '%s' "$cmd" | grep -oE -- '--port[ =][0-9]+' | grep -oE '[0-9]+$' | head -1)
  if [ -z "$port" ]; then
    port=$(ss -tlnp 2>/dev/null | grep "pid=$pid," | grep -oE ':[0-9]+ ' | head -1 | tr -d ': ')
  fi
  et=$(ps -o etimes= -p "$pid" 2>/dev/null | tr -d ' ')
  [ -z "$et" ] && et=0
  cwd=$(readlink "/proc/$pid/cwd" 2>/dev/null || echo '?')
  G_MEMBERS[$pgid]="${G_MEMBERS[$pgid]:-} $pid"
  if [ -n "$port" ] && [ "$port" != "?" ]; then
    case " ${G_PORTS[$pgid]:-} " in
      *" $port "*) ;;
      *) G_PORTS[$pgid]="${G_PORTS[$pgid]:-}${G_PORTS[$pgid]:+ }$port" ;;
    esac
  fi
  [ "${et:-0}" -gt "${G_ET[$pgid]:-0}" ] && G_ET[$pgid]=$et
  [ "${G_CWD[$pgid]:-?}" = "?" ] && G_CWD[$pgid]=$cwd
  return 0
}

# ① cmdline 匹配
for pid in $(pgrep -f "[u]vicorn app.main:app" 2>/dev/null); do
  add_candidate "$pid"
done
# ② ss 监听端口（进程名 python/uvicorn，端口非白名单）——覆盖孤儿 spawn worker
if command -v ss >/dev/null 2>&1; then
  while IFS= read -r line; do
    lport=$(printf '%s' "$line" | grep -oE ':[0-9]+ ' | head -1 | tr -d ': ')
    [ -z "$lport" ] && continue
    is_whitelist "$lport" && continue
    for pid in $(printf '%s' "$line" | grep -oE 'pid=[0-9]+' | grep -oE '[0-9]+$'); do
      name=$(ps -o comm= -p "$pid" 2>/dev/null)
      case "$name" in python*|uvicorn*) add_candidate "$pid" ;; esac
    done
  done < <(ss -tlnp 2>/dev/null | grep 'pid=')
fi

if [ "${#G_MEMBERS[@]}" -eq 0 ]; then
  echo "无运行中的开发实例"
  exit 0
fi

# ── 输出行聚合：pgid | 端口 | 最老存活 | 白名单 | 成员 | cwd ──────────────────
printf "%-9s %-12s %-10s %-4s %-16s %s\n" PGID 端口 最老存活 白名单 成员PID cwd
kill_targets=()
for pgid in "${!G_MEMBERS[@]}"; do
  ports="${G_PORTS[$pgid]:-?}"
  et=${G_ET[$pgid]:-0}
  members=${G_MEMBERS[$pgid]}
  wl="否"
  for p in $ports; do is_whitelist "$p" && wl="是" && break; done
  [ "$ports" = "?" ] && wl="是"   # 无端口信息：宁可放过
  mins=$((et / 60))
  printf "%-9s %-12s %-10s %-4s %-16s %s\n" "$pgid" "$ports" "${mins}m" "$wl" "$(echo $members | tr ' ' ',')" "${G_CWD[$pgid]:-?}"
  if [ "$MODE" = "kill" ] && [ "$wl" = "否" ] && [ "$et" -ge $((THRESHOLD * 60)) ]; then
    kill_targets+=("$pgid")
  fi
done

if [ "$MODE" != "kill" ]; then
  exit 0
fi

echo
if [ "${#kill_targets[@]}" -eq 0 ]; then
  echo "无符合条件的清理目标（阈值 ${THRESHOLD}m）"
  exit 0
fi

if [ "$DRY_RUN" = "1" ]; then
  echo "[DRY-RUN] 将清理以下进程组（未执行）: ${kill_targets[*]}"
  exit 0
fi

echo "清理 ${#kill_targets[@]} 组:"
for pgid in "${kill_targets[@]}"; do
  members=${G_MEMBERS[$pgid]}
  echo "→ PGID $pgid 成员:$members"
  for pid in $members; do kill -TERM "$pid" 2>/dev/null; done
done
sleep 2
for pgid in "${kill_targets[@]}"; do
  for pid in ${G_MEMBERS[$pgid]}; do
    if [ -d "/proc/$pid" ]; then
      kill -9 "$pid" 2>/dev/null && echo "   KILL9 残余 $pid"
    fi
  done
done
echo "完成"
