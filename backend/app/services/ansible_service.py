import asyncio
import base64
import getpass
import io
import json
import logging
import os
import re
import shutil
import signal
import sys
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, AsyncGenerator, Awaitable, Callable
import queue

import yaml

from app.core.features import get_concurrency

logger = logging.getLogger(__name__)

# Resolve ansible project root: backend/ansible/ relative to this file
_ANSIBLE_DIR = Path(__file__).resolve().parent.parent.parent / "ansible"
# Allow override via env var for non-standard deployment layouts
PRIVATE_DATA_DIR = os.getenv("PANSHI_ANSIBLE_DIR", str(_ANSIBLE_DIR))

DEFAULT_JOB_TIMEOUT = 60
MAX_CONCURRENT_PLAYBOOKS = 5

_INVENTORY_PATH = Path(PRIVATE_DATA_DIR) / "inventory" / "host"

_SSH_CONTROL_PATH_DIR = "/tmp/panshi-cp"
# ansible ssh 插件会把此模板做一次 `template % dict(directory=...)`（见
# ansible/plugins/connection/ssh.py），故每个字面量 `%` 必须写成 `%%`：`%%h` 交给
# ssh 才是 `%h` 并按其变量展开。若写成 `%%%%h` → ssh 收到 `%%h` 当字面量，所有
# 连接（不同 host / remote_user）会复用**同一个** ControlMaster socket——root
# sshd 通道会静默复用 jboss 的 master 并以 jboss 执行（2026-09-23 aoh「配置跳板
# 转发」报 mkdir /root 权限不够的根因）。须与 ansible/ansible.cfg 保持一致。
SSH_CONTROL_PATH = "/tmp/panshi-cp/%%h-%%p-%%r"

from app.services import relay_registry  # noqa: E402  （仅 stdlib/sqlalchemy 顶层依赖，无循环）
from app.services import task_log_store  # noqa: E402  （叶子模块，无循环依赖）


def _relay_key_path() -> str:
    """跳板专用密钥路径（部署建议：网关只放公钥、平台持有私钥）。"""
    return os.path.expanduser(os.getenv("EDGE_RELAY_SSH_KEY", "~/.ssh/relay_ed25519"))


def _relay_key_args() -> list[str]:
    """跳板 `-i` 参数：**仅当密钥文件存在时**返回 ``["-i", path]``，否则返回 ``[]``。

    设计要求（专用 `tunnel` 账号 + `relay_ed25519` + `PermitOpen` 白名单）是**建议**；
    现实部署常用普通账号 + 平台默认密钥/agent。缺密钥文件时若仍注入 `-i`，ssh 会打印
    「Identity file ... not accessible」告警并污染命令回显（且实际仍回退默认身份）。
    """
    path = _relay_key_path()
    return ["-i", path] if os.path.isfile(path) else []


def _relay_ssh_common_args(ips: list[str]) -> str | None:
    """为目标 ip 列表构造 ansible_ssh_common_args（经路局网关 ProxyCommand）。

    跨区域批量（ips 分属不同区域）整体注入不支持：返回 None 回退直连并告警。
    """
    if not relay_registry.relay_enabled():
        return None
    jumps = {relay_registry.ssh_jump_for_ip(ip) for ip in ips}
    jumps.discard(None)
    if not jumps:
        return None
    if len(jumps) > 1:
        logger.warning("relay: 跨区域批量跳板不一致 %s，不注入 ProxyCommand（回退直连）", jumps)
        return None
    jump = jumps.pop()
    assert jump is not None  # discard(None) 后必非空
    if ":" in jump:
        user_host, gw_port = jump.rsplit(":", 1)
    else:
        user_host, gw_port = jump, "22"
    key = " ".join(_relay_key_args())
    key_part = f"{key} " if key else ""
    return f'-o ProxyCommand="ssh -W %h:%p -p {gw_port} {key_part}{user_host}"'


def _inventory_inject_relay(ip: str) -> str | None:
    """临时为 *ip* 写入 ansible_ssh_common_args（中继跳板），返回原值（无则 None）。

    与 _inventory_inject_port 同款先例：用户管理的 inventory 不落盘修改，
    运行前注入、finally 恢复；无路由时不做任何修改。
    """
    args = _relay_ssh_common_args([ip])
    if args is None:
        return None
    with _inventory_lock:
        try:
            with open(_INVENTORY_PATH) as f:
                data = yaml.safe_load(f) or {}
            hosts = (
                data.get("all", {})
                .get("children", {})
                .get("edge_cluster", {})
                .get("hosts", {})
            )
            host_entry = hosts.get(ip)
            if not isinstance(host_entry, dict):
                return None
            previous = host_entry.get("ansible_ssh_common_args")
            if previous == args:
                return str(previous) if previous is not None else None
            host_entry["ansible_ssh_common_args"] = args
            with open(_INVENTORY_PATH, "w") as f:
                yaml.safe_dump(data, f, allow_unicode=True, sort_keys=False)
            logger.info("Injected relay ProxyCommand for %s into inventory", ip)
            return str(previous) if previous is not None else None
        except (FileNotFoundError, OSError, yaml.YAMLError) as e:
            logger.warning("relay: 注入 ansible_ssh_common_args 失败 %s: %s", ip, e)
            return None


def _inventory_restore_relay(ip: str) -> None:
    """移除为 *ip* 注入的中继跳板参数。

    仅当当前值等于"本会话将注入的值"才移除；运维自行配置的
    ansible_ssh_common_args（与现注入值不同）原样保留。
    """
    injected = _relay_ssh_common_args([ip])
    with _inventory_lock:
        try:
            with open(_INVENTORY_PATH) as f:
                data = yaml.safe_load(f) or {}
            hosts = (
                data.get("all", {})
                .get("children", {})
                .get("edge_cluster", {})
                .get("hosts", {})
            )
            host_entry = hosts.get(ip)
            if not isinstance(host_entry, dict):
                return
            current = host_entry.get("ansible_ssh_common_args")
            if current is None:
                return
            if injected is not None and current != injected:
                return  # 运维自行配置，保留
            del host_entry["ansible_ssh_common_args"]
            with open(_INVENTORY_PATH, "w") as f:
                yaml.safe_dump(data, f, allow_unicode=True, sort_keys=False)
        except (FileNotFoundError, OSError, yaml.YAMLError) as e:
            logger.warning("relay: 恢复 inventory 失败 %s: %s", ip, e)


def _append_relay_hint(ip: str, rc: int, stderr: str) -> str:
    """连接类失败且节点区域中继被禁用时，追加可解释提示（G2，不 fail-fast）。"""
    if rc != 0 and relay_registry.disabled_hint_for(ip):
        base = stderr + "\n" if stderr else ""
        return base + "提示: 该区域中继已禁用，直连通常不可达。请检查设置页中继开关与区域状态"
    return stderr


def ssh_relay_note(ip: str) -> str:
    """SSH 腿展示用中继标记：经跳板时返回一行说明，直连返回空串。

    与 _build_ssh_cmd 的 -J 注入同源（relay_enabled + ssh_jump_for_ip，含自跳
    守卫），调用方须在发起 SSH 前取一次；语义对齐 run_playbook 展示 command 的
    `# [中继] 经跳板 …` 后缀（那边是 ansible_ssh_common_args 腿，这边是 SSH -J 腿）。
    """
    if relay_registry.relay_enabled():
        jump = relay_registry.ssh_jump_for_ip(ip)
        if jump:
            return f"# [中继] 经跳板 {jump}（SSH -J）"
    return ""


def _ensure_control_path_dir() -> None:
    """Ensure the SSH ControlMaster socket dir exists (self-healing).

    /tmp is volatile (reboot, systemd-tmpfiles-clean); recreate on every
    run so a cleaned dir never breaks ansible operations.
    """
    os.makedirs(_SSH_CONTROL_PATH_DIR, exist_ok=True)

# ── SSH helper functions ──────────────────────────────────────────────

SSH_KEY_PATH = os.path.expanduser("~/.ssh/id_rsa")


def _build_ssh_cmd(ip: str, ssh_user: str, cmd: str, password: str | None = None, port: int | None = None) -> list[str]:
    """Build SSH command list, optionally wrapping with sshpass.

    密码经 ``sshpass -e`` + 环境变量 ``SSHPASS`` 传递，**不出现在 argv**：
    ``sshpass -p <密码>`` 会把密码暴露在 ``ps`` / ``/proc/<pid>/cmdline``
    （world-readable）；环境变量只出现在 ``/proc/<pid>/environ``（0400，仅属主）。

    SSHPASS 经子进程级 env 注入（code-review-2026-10-04 M21）：调用方在
    spawn 时以 env 参数叠加（本模块 _run_subprocess*/cluster_install 执行器
    均支持 env_extra），**不再写全局 os.environ**——父进程环境外溢会传给
    之后所有子进程，且并发不同密码的密码腿曾可能互相串值。本函数只负责
    构造 argv，不产生任何环境副作用。
    """
    base_opts = [
        "-o", "ConnectTimeout=30",
        "-o", "StrictHostKeyChecking=no",
        "-o", "UserKnownHostsFile=/dev/null",
    ]
    if port and port != 22:
        base_opts += ["-p", str(port)]
    # 跨中心中继（openspec: relay-channel-routing）：总开关开启且节点区域配置了
    # 跳板时经 -J 走路局网关；disabled/歧义/无路由 → 现状直连。
    if relay_registry.relay_enabled():
        jump = relay_registry.ssh_jump_for_ip(ip)
        if jump:
            base_opts += ["-J", jump, *_relay_key_args()]
    if password:
        return [
            "sshpass", "-e", "ssh",
            *base_opts,
            f"{ssh_user}@{ip}", cmd,
        ]
    return [
        "ssh", "-i", SSH_KEY_PATH,
        "-o", "BatchMode=yes",
        *base_opts,
        f"{ssh_user}@{ip}", cmd,
    ]


def _sshpass_available() -> bool:
    """Check whether ``sshpass`` is installed and in PATH."""
    return shutil.which("sshpass") is not None


# ansible-runner artifacts 保留策略（code-review-2026-10-04 M22）：artifacts 无
# 自动清理，曾累积 1182 份 / 83MB 运行工件（command 文件含 env 落盘），按
# mtime 倒序保留最新 N 份。
ARTIFACTS_KEEP_DEFAULT = int(os.getenv("PANSHI_ANSIBLE_ARTIFACTS_KEEP", "100"))


def cleanup_artifacts(keep: int | None = None, artifacts_dir: str | Path | None = None) -> int:
    """Prune ansible-runner artifacts run dirs, keep newest ``keep`` by mtime.

    Returns removed count. Never raises for missing dir (fresh envs).
    """
    keep_n = ARTIFACTS_KEEP_DEFAULT if keep is None else keep
    base = Path(artifacts_dir) if artifacts_dir else Path(PRIVATE_DATA_DIR) / "artifacts"
    if not base.is_dir():
        return 0
    entries = [p for p in base.iterdir() if p.is_dir()]
    entries.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    removed = 0
    for stale in entries[keep_n:]:
        shutil.rmtree(stale, ignore_errors=True)
        removed += 1
    return removed


def _prune_artifacts_safe() -> None:
    """Best-effort artifacts 清理：失败只记 debug，绝不影响业务流。"""
    try:
        cleanup_artifacts()
    except Exception:
        logger.debug("ansible artifacts 清理失败", exc_info=True)


def classify_ansible_failure(result: dict, ip: str, rc: int | None = None) -> str | None:
    """把一次 ansible 执行结果归因为中文失败原因（rc 任意都判）。

    背景（openspec: node-task-ux-optimization 1.1）：`_ansible_false_success_error`
    只在 rc==0 时被调用，故真实失败（rc≠0）且 stderr 为空时，前端只看到「失败」
    两字而无任何原因——实机案例：rc=4、stderr 空、真实原因（ssh connect timed out）
    只藏在 stdout 的 ANSI 文本里。

    按**优先级**做子串匹配（顺序即语义，勿随意调整）：
    清单缺失 → 认证失败 → 无法连接（含连接超时）→ 执行超时 → 磁盘不足 → 权限不足
    → rc 非 0 兜底 → 无归因（None）。

    注意：「connection timed out」属于**连接**类，必须先于通用的「timeout」判定命中，
    否则会把「连不上」误报成「命令跑太久」，把用户引向错误的排查方向。
    """
    raw = "\n".join(
        str(result.get(k) or "") for k in ("stdout", "shell_stdout", "stderr")
    ).lower()
    if rc is None:
        rc = result.get("rc")

    # 1) 节点不在主机清单（ansible 对空匹配 rc 常为 0，故不看 rc）
    if "no hosts matched" in raw or "could not match supplied host pattern" in raw:
        return f"节点 {ip} 不在 Ansible 主机清单中，请在 inventory/host 文件中添加该节点的 SSH 连接信息"
    # 2) 认证失败（**必须先于「无法连接」判定**：ansible 把 SSH 认证失败包在
    #    `UNREACHABLE! => {... Permission denied (publickey,password)}` 里，若先命中
    #    unreachable，用户会被引去查网络/端口，而真正要改的是清单里的密码或密钥）
    if "permission denied" in raw or "authentication failed" in raw:
        return f"节点 {ip} SSH 认证失败，请检查免密登录或清单中的密码"
    # 3) 无法连接（先于「执行超时」判定：连接超时不是命令超时）
    if (
        "unreachable!" in raw
        or '"unreachable": true' in raw
        or "failed to connect" in raw
        or "connection timed out" in raw
        or "connection refused" in raw
    ):
        return f"节点 {ip} 无法连接，请检查网络与 SSH 服务（22 端口）"
    # 4) 执行超时（命令层面）
    if "timed out" in raw or "timeout" in raw or "exit code 124" in raw:
        return f"节点 {ip} 执行超时，请检查命令或调大超时时间"
    # 5) 磁盘空间不足
    if "no space left" in raw:
        return f"节点 {ip} 磁盘空间不足，请清理后重试"
    # 6) 权限不足（sudo 缺失/需要密码/非 root）
    if (
        "sudo: command not found" in raw
        or "must be run as root" in raw
        or "a password is required" in raw
    ):
        return f"节点 {ip} 缺少必要权限，请以 root 或配置 sudo 免密执行"
    # 7) 兜底：仅当确实是非 0 返回码（rc 未知/成功时不编造原因）
    if rc is not None and rc != 0:
        return f"节点 {ip} 执行失败（返回码 {rc}），请查看日志详情"
    return None


def _ansible_false_success_error(result: dict, ip: str) -> str | None:
    """ansible rc==0 但 playbook 实际未执行目标主机时，返回友好错误信息。

    #21②：节点 IP 不在 ansible inventory 时 playbook 输出
    "Could not match supplied host pattern / skipping: no hosts matched"，
    ansible-playbook 仍以 rc=0 退出——rc=0 ≠ 执行成功。本函数在 rc==0 时扫描
    输出标记，命中即返回对应错误文案。
    P2①：自 node_task_service 下沉至此——由 run_playbook 唯一出口统一调用，
    新调用方自动免疫（调用侧逐点补守卫会漏，S4/M24 两次实证）。

    **标记只认「清单缺失」与「UNREACHABLE」两类（2026-11-05 收窄）**：曾封装
    `classify_ansible_failure(rc=0)` 全量标记，「timeout」等宽泛子串命中了
    **载荷本身**——edge_read_env 腿的 stdout 就是 edge.env 文件内容，配置里
    `resolver_timeout: 5` 被当「执行超时」，成功读取被翻转成失败。超时/认证/
    权限/磁盘等宽泛归因只属于 classify 的 rc≠0 路径，不得翻转 rc=0 的有内容输出。
    UNREACHABLE 两标记保留：`UNREACHABLE!` 与 `"unreachable": true` 是 ansible
    特有 token（cmd_exec_bugs 钉定的真实假成功形态），载荷内容不可能出现。
    """
    raw = "\n".join(
        str(result.get(k) or "") for k in ("stdout", "shell_stdout", "stderr")
    ).lower()
    if "no hosts matched" in raw or "could not match supplied host pattern" in raw:
        return f"节点 {ip} 不在 Ansible 主机清单中，请在 inventory/host 文件中添加该节点的 SSH 连接信息"
    if "unreachable!" in raw or '"unreachable": true' in raw:
        return f"节点 {ip} 无法连接（UNREACHABLE），请检查网络与 SSH 服务（22 端口）"
    return None


# ── 取消通道（openspec node-task-center D3）─────────────────────────────
# 取消必须真的杀掉正在跑的子进程（SSH 腿：软件查询降级 / 脚本执行 /
# install_openresty 第二阶段），否则点了「取消」任务仍会跑到自然结束。
# 实现要点：
#   1. 子进程以 start_new_session=True 启动 → 独立进程组，才能 killpg 整组
#      （ssh 会再 fork，只杀 ssh 会留下远端连接/本地残留进程）；
#   2. watcher 先 SIGTERM（给 ssh 收尾机会），宽限 3 秒仍未退出再 SIGKILL；
#   3. watcher 必须在 finally 里取消，否则子进程正常退出后 watcher 仍挂着。
CANCELLED_NOTE = "已按用户请求取消执行"
CANCEL_KILL_GRACE_SECONDS = 3.0


def _signal_process_group(proc: asyncio.subprocess.Process, sig: int) -> None:
    """向子进程所在进程组发信号；进程已消失时静默忽略。"""
    try:
        os.killpg(os.getpgid(proc.pid), sig)
    except (ProcessLookupError, PermissionError):
        # 进程组已不存在（或无权）→ 退化为单进程信号
        try:
            proc.send_signal(sig)
        except (ProcessLookupError, RuntimeError):
            pass


def _start_cancel_watcher(
    proc: asyncio.subprocess.Process, cancel_event: asyncio.Event | None
) -> asyncio.Task | None:
    """启动「等取消 → 杀进程组」watcher；未传 cancel_event 时不启动。"""
    if cancel_event is None:
        return None

    async def watch() -> None:
        await cancel_event.wait()
        _signal_process_group(proc, signal.SIGTERM)
        try:
            await asyncio.wait_for(proc.wait(), timeout=CANCEL_KILL_GRACE_SECONDS)
        except asyncio.TimeoutError:
            _signal_process_group(proc, signal.SIGKILL)
        except ProcessLookupError:
            pass

    return asyncio.ensure_future(watch())


async def _stop_cancel_watcher(watcher: asyncio.Task | None) -> None:
    """取消并回收 watcher（避免子进程正常退出后 watcher 泄漏）。"""
    if watcher is None:
        return
    if not watcher.done():
        watcher.cancel()
    # return_exceptions=True：子任务被取消（CancelledError 是 BaseException）
    # 不应向外抛；父协程自身的取消仍然会传播
    await asyncio.gather(watcher, return_exceptions=True)


def _append_cancel_note(stderr: str) -> str:
    """在 stderr 末尾追加中文取消说明（幂等）。"""
    if CANCELLED_NOTE in stderr:
        return stderr
    return f"{stderr}\n{CANCELLED_NOTE}".strip()


# ── ansible 腿的硬杀（2026-11-01 实机取证）───────────────────────────────
# 上面那套 killpg 只覆盖 SSH 子进程腿。ansible 腿走 ansible-runner，其
# ``cancel_callback`` 只在**任务边界**被轮询：单个长命令（``sleep 45``）内部
# 无法中断 → 界面显示「已取消」，节点上的命令仍跑到自然结束（实测 45s 才消失）。
# 对重启/安装类改动型命令这是危险的不准确，故按唯一标记硬杀进程。
RUN_TOKEN_KEY = "panshi_run_token"


def _proc_cmdline_tokens(pid: int) -> tuple[str, ...]:
    """读 /proc/<pid>/cmdline（\\0 分隔）并按 UTF-8 解码；不可读时抛 OSError 由调用方兜住。"""
    with open(f"/proc/{pid}/cmdline", "rb") as fh:
        return tuple(
            part.decode("utf-8", errors="replace") for part in fh.read().split(b"\0") if part
        )


def hard_kill_ansible_playbook(token: str, grace_seconds: float = CANCEL_KILL_GRACE_SECONDS) -> list[int]:
    """按唯一标记精确杀掉本次运行的 ansible-playbook 进程组。

    仅匹配「cmdline 同时含 ``ansible-playbook`` 与 token」的进程，避免误杀
    并发任务；``/proc`` 不可用（非 Linux / 权限受限）时返回空列表，调用方
    照旧走 cancel_callback 的软中断。

    实现要点：
    1. token 每次运行唯一（run_playbook 注入 extravars），故不会串杀；
    2. 进程组信号前有自保检查：pgid 等于本进程进程组时退化为单进程信号——
       ansible-runner 经 pexpect 启动 playbook（pty.fork → setsid，自成会话），
       正常情况不会命中，但若将来某路径不带 setsid，killpg 会连后端一起打死；
    3. SIGTERM 后最多等 ``grace_seconds``（0.1s 间隔）仍未退出则 SIGKILL；
    4. 全程 try/except：取消路径绝不能因为杀进程失败而崩。

    Returns:
        命中并已发信号的 pid 列表（按扫描顺序）。
    """
    marker = str(token or "")
    if not marker:
        return []
    try:
        my_pgid = os.getpgrp()
        my_pid = os.getpid()
        pids: list[int] = []
        for entry in os.listdir("/proc"):
            if not entry.isdigit():
                continue
            pid = int(entry)
            # 不杀自己（后端进程自身 cmdline 不含标记，此处再加一道保险）
            if pid == my_pid:
                continue
            try:
                parts = _proc_cmdline_tokens(pid)
            except OSError:
                continue  # 进程已退出 / 无权读取
            joined = "\0".join(parts)
            if "ansible-playbook" not in joined or marker not in joined:
                continue
            pids.append(pid)
        if not pids:
            return []

        for pid in pids:
            try:
                pgid = os.getpgid(pid)
                if pgid == my_pgid:
                    # 自保：与本进程同组时绝不 killpg（会连带后端/测试进程）
                    os.kill(pid, signal.SIGTERM)
                else:
                    os.killpg(pgid, signal.SIGTERM)
            except (ProcessLookupError, PermissionError):
                pass

        # 宽限期轮询；仍存活的补 SIGKILL
        deadline = time.monotonic() + max(0.0, grace_seconds)
        alive = list(pids)
        while alive and time.monotonic() < deadline:
            alive = [p for p in alive if _pid_alive(p)]
            if alive:
                time.sleep(0.1)
        for pid in alive:
            try:
                pgid = os.getpgid(pid)
                if pgid == my_pgid:
                    os.kill(pid, signal.SIGKILL)
                else:
                    os.killpg(pgid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
        logger.info("cancel: 已硬杀 ansible-playbook（token=%s, pids=%s）", marker, pids)
        return pids
    except Exception as exc:  # noqa: BLE001 —— 兜底：取消路径不得因此失败
        logger.debug("硬杀 ansible-playbook 失败（token=%s）：%s", marker, exc)
        return []


def _pid_alive(pid: int) -> bool:
    """pid 是否仍存在且未成僵尸（读 /proc/<pid>/stat 的 state 字段）。"""
    try:
        with open(f"/proc/{pid}/stat", "rb") as fh:
            fields = fh.read().rsplit(b") ", 1)[-1].split()
        return bool(fields) and fields[0] != b"Z"
    except OSError:
        return False


async def _run_subprocess(
    cmd: list[str],
    env_extra: dict[str, str] | None = None,
    cancel_event: asyncio.Event | None = None,
) -> tuple[int, str, str]:
    """Run a subprocess, return (rc, stdout, stderr).

    env_extra 叠加注入子进程环境（如 SSHPASS），不污染父进程全局环境（M21）。
    cancel_event 置位时中断子进程（SIGTERM 后宽限 3 秒再 SIGKILL 进程组），
    此时 rc 为负（信号号）且 stderr 末尾带中文取消说明。
    """
    if cancel_event is not None and cancel_event.is_set():
        return -1, "", CANCELLED_NOTE
    proc = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        env={**os.environ, **env_extra} if env_extra else None,
        # 独立进程组：取消时才能 killpg 整组，而不只是杀掉首进程
        start_new_session=True,
    )
    watcher = _start_cancel_watcher(proc, cancel_event)
    try:
        stdout, stderr = await proc.communicate()
    finally:
        await _stop_cancel_watcher(watcher)
    rc = proc.returncode or 0
    stderr_text = stderr.decode("utf-8", errors="replace").strip()
    if cancel_event is not None and cancel_event.is_set():
        stderr_text = _append_cancel_note(stderr_text)
    return rc, stdout.decode("utf-8", errors="replace").strip(), stderr_text


async def _run_subprocess_stream(
    cmd: list[str],
    on_line: Callable[[dict], None] | None = None,
    env_extra: dict[str, str] | None = None,
    cancel_event: asyncio.Event | None = None,
) -> tuple[int, str, str]:
    """Run a subprocess, streaming stdout/stderr lines to ``on_line`` as they arrive.

    Unlike ``_run_subprocess`` (which blocks until the process exits via
    ``communicate()``), this reads stdout line-by-line and invokes ``on_line``
    for each line in real time. Returns (rc, full_stdout, full_stderr).
    env_extra 叠加注入子进程环境（如 SSHPASS），不污染父进程全局环境（M21）。
    cancel_event 同 ``_run_subprocess``：置位即杀进程组，rc 为负。
    """
    if cancel_event is not None and cancel_event.is_set():
        return -1, "", CANCELLED_NOTE
    proc = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        env={**os.environ, **env_extra} if env_extra else None,
        start_new_session=True,
    )
    stdout_lines: list[str] = []
    stderr_lines: list[str] = []

    async def pump(stream: Any, collect: list[str], is_stderr: bool) -> None:
        while True:
            raw = await stream.readline()
            if not raw:
                break
            line = raw.decode("utf-8", errors="replace").rstrip("\n")
            collect.append(line)
            if on_line is not None and line.strip():
                on_line({"stderr": line} if is_stderr else {"stdout": line})

    watcher = _start_cancel_watcher(proc, cancel_event)
    try:
        await asyncio.gather(
            pump(proc.stdout, stdout_lines, False),
            pump(proc.stderr, stderr_lines, True),
        )
        rc = await proc.wait()
    finally:
        await _stop_cancel_watcher(watcher)
    stderr_text = "\n".join(stderr_lines)
    if cancel_event is not None and cancel_event.is_set():
        stderr_text = _append_cancel_note(stderr_text)
    return rc, "\n".join(stdout_lines), stderr_text


async def _run_ssh_with_fallback(
    ip: str,
    ssh_user: str,
    cmd: str,
    password: str | None = None,
    port: int | None = None,
    status_callback=None,
    on_line: Callable[[dict], None] | None = None,
    cancel_event: asyncio.Event | None = None,
) -> tuple[int, str, str]:
    """Run SSH command, retrying with password fallback on auth failure.

    When ``on_line`` is provided, stdout/stderr lines are streamed to it in
    real time (compile output etc.). Returns (rc, stdout, stderr). On fallback
    failure, merges both error outputs.

    ``cancel_event`` 透传到两个子进程执行器：用户取消后**不得**再发起第二轮
    （中继重试 / 密码降级）尝试——否则取消等于没取消。
    """

    def _cancelled() -> bool:
        return cancel_event is not None and cancel_event.is_set()

    # Round 1: key-based
    key_cmd = _build_ssh_cmd(ip, ssh_user, cmd, port=port)
    if on_line is not None:
        rc, stdout, stderr = await _run_subprocess_stream(key_cmd, on_line, cancel_event=cancel_event)
    else:
        rc, stdout, stderr = await _run_subprocess(key_cmd, cancel_event=cancel_event)
    if rc == 0:
        return rc, stdout, stderr
    if _cancelled():
        return rc, stdout, _append_cancel_note(stderr)

    # 档 1 HA 配套（openspec relay-channel-routing）：中继启用时，连接类失败
    # （VIP 漂移窗口 3~5s）立即原样重试一次；重试成功按成功处理。
    if (
        relay_registry.relay_enabled()
        and ("Connection refused" in stderr or "timed out" in stderr)
    ):
        if on_line is not None:
            rc1, stdout, stderr = await _run_subprocess_stream(key_cmd, on_line, cancel_event=cancel_event)
        else:
            rc1, stdout, stderr = await _run_subprocess(key_cmd, cancel_event=cancel_event)
        if rc1 == 0:
            return rc1, stdout, stderr
        if _cancelled():
            return rc1, stdout, _append_cancel_note(stderr)
        rc, stderr = rc1, stderr

    # Check whether to attempt password fallback
    is_auth_failure = (
        rc == 255
        or "Permission denied" in stderr
        or "Authentication failed" in stderr
    )
    if not is_auth_failure:
        return rc, stdout, _append_relay_hint(ip, rc, stderr)
    if password and not _sshpass_available():
        hint = "\n提示: 免密登录失败，且 sshpass 未安装，无法使用密码认证。请安装 sshpass 后重试: sudo apt-get install sshpass"
        return rc, stdout, stderr + hint
    if not password:
        return rc, stdout, stderr

    # Round 2: password-based
    if status_callback:
        await status_callback("免密登录失败，正在尝试密码认证...")
    pass_cmd = _build_ssh_cmd(ip, ssh_user, cmd, password=password, port=port)
    # SSHPASS 只进密码腿子进程环境，不写全局 os.environ（M21）
    pass_env: dict[str, str] = {"SSHPASS": password}
    if on_line is not None:
        rc2, stdout2, stderr2 = await _run_subprocess_stream(
            pass_cmd, on_line, env_extra=pass_env, cancel_event=cancel_event
        )
    else:
        rc2, stdout2, stderr2 = await _run_subprocess(pass_cmd, env_extra=pass_env, cancel_event=cancel_event)
    if rc2 == 0:
        return rc2, stdout2, stderr2
    if _cancelled():
        return rc2, stdout2, _append_cancel_note(stderr2)

    # Both failed — merge errors
    merged_stderr = f"免密登录失败: {stderr}\n--- 密码认证也失败 ---\n{stderr2}"
    return rc2, stdout2, _append_relay_hint(ip, rc2, merged_stderr)


def get_ssh_password(ip: str) -> str | None:
    """Resolve SSH password for *ip* from ansible inventory.

    Priority: host-level ``ansible_ssh_pass`` → group vars → ``None``.
    Returns ``None`` when no password is configured (key-based auth only).
    """
    try:
        with open(_INVENTORY_PATH) as f:
            data = yaml.safe_load(f)
    except (FileNotFoundError, yaml.YAMLError):
        return None

    try:
        hosts = (
            data.get("all", {})
            .get("children", {})
            .get("edge_cluster", {})
            .get("hosts", {})
        )
        host_entry = hosts.get(ip, {})
        if isinstance(host_entry, dict):
            pw = host_entry.get("ansible_ssh_pass")
            if pw:
                return str(pw)

        group_vars = (
            data.get("all", {})
            .get("children", {})
            .get("edge_cluster", {})
            .get("vars", {})
        )
        if isinstance(group_vars, dict):
            pw = group_vars.get("ansible_ssh_pass")
            if pw:
                return str(pw)
    except (AttributeError, TypeError):
        pass

    return None


def _load_edge_hosts() -> tuple[dict | None, str | None]:
    """Read ``all.children.edge_cluster.hosts`` from the inventory file.

    Returns ``(hosts_dict, None)`` on success; ``(None, reason)`` when the
    file is missing, unparseable as YAML, or lacks the expected structure.
    ``reason`` 总是携带实际路径，便于运维确认后端读取的就是自己编辑的文件
    （2026-10：自启动前置校验的四种静默失败入口需要可诊断）。
    """
    path = str(_INVENTORY_PATH)

    def _missing_structure() -> tuple[None, str]:
        return None, (
            f"清单缺少 all.children.edge_cluster.hosts 结构（清单: {path}；"
            "若与你编辑的文件不一致，说明后端读取的不是同一文件）"
        )

    try:
        with open(_INVENTORY_PATH) as f:
            data = yaml.safe_load(f)
    except FileNotFoundError:
        return None, f"清单文件不存在: {path}（请确认编辑的是后端实际读取的清单）"
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        loc = f"第 {mark.line + 1} 行" if mark is not None else "未知位置"
        problem = getattr(exc, "problem", None) or str(exc)
        return None, f"清单无法按 YAML 解析（{loc}）: {problem}（清单: {path}）"

    if not isinstance(data, dict):
        return _missing_structure()
    node = data.get("all")
    for key in ("children", "edge_cluster", "hosts"):
        if not isinstance(node, dict) or key not in node:
            return _missing_structure()
        node = node[key]
    if not isinstance(node, dict):
        return _missing_structure()
    return node, None


def is_node_in_inventory(ip: str) -> bool:
    """Return True if *ip* exists under ``edge_cluster.hosts`` in the inventory.

    Used as a pre-check before autostart enable/disable: root-credential
    injection relies on the host already being present in the inventory.

    裸键写法（``10.5.12.96:`` 无内联变量、凭据放组级 vars）是合法 ansible
    inventory 形态（PC2 部署即此形态），与 ``get_ssh_password`` 的容忍口径
    保持一致：判定的是「键是否存在」，不要求值为 dict（2026-10 实测修复）。

    查找按 ``ip.strip()`` 匹配：存量 Node.ip 可能带首尾空白（schema 无 trim
    的历史遗留），清单键是干净的，按原值精确比对会假性「未在清单」；读取
    失败/未命中时可经 :func:`describe_inventory_membership` 取得诊断（2026-10）。
    """
    hosts, _reason = _load_edge_hosts()
    if hosts is None:
        return False
    return ip.strip() in hosts


def describe_inventory_membership(ip: str) -> str:
    """Return ``""`` when *ip* is a member of the inventory, else a diagnostic.

    诊断组合：清单读取失败原因（如有）+ ``edge_cluster.hosts`` 现有主机列表
    （如清单可读）+ 首尾空白提示（如 ip 带空白）。供自启动 400 响应携带
    可行动信息（2026-10）。
    """
    hosts, reason = _load_edge_hosts()
    if hosts is not None and ip.strip() in hosts:
        return ""
    parts: list[str] = []
    if reason:
        parts.append(reason)
    if hosts is not None:
        parts.append(f"清单 edge_cluster.hosts 现有主机: {'、'.join(str(k) for k in hosts)}")
    if ip != ip.strip():
        parts.append(f"注意节点 IP {ip!r} 带首尾空格")
    return "；".join(parts)


def ip_sort_key(ip: str):
    """Return a sort key for numeric IPv4 ordering.

    String comparison would put 192.168.100.114 before 192.168.100.42;
    this splits into integer octets so 42 sorts before 114.
    """
    try:
        return [int(part) for part in ip.split(".")]
    except (ValueError, AttributeError):
        return [0, 0, 0, 0]


def get_ssh_user(ip: str) -> str:
    """Resolve SSH user for *ip* from ansible inventory, falling back to ``"jboss"``.

    Priority: host-level ``ansible_ssh_user`` → group vars → ``"jboss"``.
    """
    try:
        with open(_INVENTORY_PATH) as f:
            data = yaml.safe_load(f)
    except (FileNotFoundError, yaml.YAMLError):
        return "jboss"

    try:
        hosts = (
            data.get("all", {})
            .get("children", {})
            .get("edge_cluster", {})
            .get("hosts", {})
        )
        host_entry = hosts.get(ip, {})
        if isinstance(host_entry, dict):
            user = host_entry.get("ansible_ssh_user")
            if user:
                return user

        group_vars = (
            data.get("all", {})
            .get("children", {})
            .get("edge_cluster", {})
            .get("vars", {})
        )
        if isinstance(group_vars, dict):
            user = group_vars.get("ansible_ssh_user")
            if user:
                return user
    except (AttributeError, TypeError):
        pass

    return "jboss"


def get_default_run_user(ip: str) -> str:
    """Resolve the default run user for edge.service (决策 7).

    Uses the host-level ``ansible_ssh_user`` from the inventory ONLY when it is
    explicitly configured for that host; otherwise falls back to the user
    running this backend process (``getpass.getuser()``).

    Note: unlike ``get_ssh_user`` (which is about SSH connection and falls back
    to group vars / "jboss"), the run user is about which user edge.service
    should run as. A host without an explicit ansible_ssh_user has no per-host
    run user, so we default to the backend process user.
    """
    try:
        with open(_INVENTORY_PATH) as f:
            data = yaml.safe_load(f)
    except (FileNotFoundError, yaml.YAMLError):
        return getpass.getuser()
    try:
        hosts = (
            data.get("all", {})
            .get("children", {})
            .get("edge_cluster", {})
            .get("hosts", {})
        )
        host_entry = hosts.get(ip, {})
        if isinstance(host_entry, dict):
            user = host_entry.get("ansible_ssh_user")
            if user:
                return user
    except (AttributeError, TypeError):
        pass
    return getpass.getuser()


def get_ssh_port(ip: str) -> int | None:
    """Resolve SSH port for *ip* from ansible inventory.

    Priority: host-level ``ansible_port`` → group vars → ``None`` (default 22).
    """
    try:
        with open(_INVENTORY_PATH) as f:
            data = yaml.safe_load(f)
    except (FileNotFoundError, yaml.YAMLError):
        return None

    try:
        hosts = (
            data.get("all", {})
            .get("children", {})
            .get("edge_cluster", {})
            .get("hosts", {})
        )
        host_entry = hosts.get(ip, {})
        if isinstance(host_entry, dict):
            port = host_entry.get("ansible_port")
            if port:
                return int(port)

        group_vars = (
            data.get("all", {})
            .get("children", {})
            .get("edge_cluster", {})
            .get("vars", {})
        )
        if isinstance(group_vars, dict):
            port = group_vars.get("ansible_port")
            if port:
                return int(port)
    except (AttributeError, TypeError, ValueError):
        pass

    return None


def resolve_ssh_port(node) -> int:
    """Resolve the SSH port for a Node.

    Priority: ``node.ssh_port`` → inventory ``ansible_port`` → 22.
    """
    if getattr(node, "ssh_port", None):
        return int(node.ssh_port)
    inv_port = get_ssh_port(node.ip)
    return inv_port if inv_port else 22


# Serialize access to the inventory file for temporary ansible_port injection
_inventory_lock = threading.Lock()
# In-memory backup of original SSH creds per-IP, set by _inventory_inject_ssh
# and consumed by _inventory_restore_ssh to restore the ops-owned inventory.
_ssh_backup: dict[str, dict[str, str | None]] = {}


def _inventory_inject_port(ip: str, port: int) -> None:
    """Temporarily set ``ansible_port`` for *ip* in the inventory file.

    Injects the port before an ansible run and restores the original value
    afterwards, so the ops-owned inventory file is never left modified.
    No-op when the port matches what is already configured.
    """
    with _inventory_lock:
        try:
            with open(_INVENTORY_PATH) as f:
                data = yaml.safe_load(f) or {}
            hosts = (
                data.get("all", {})
                .get("children", {})
                .get("edge_cluster", {})
                .get("hosts", {})
            )
            host_entry = hosts.get(ip, {})
            if not isinstance(host_entry, dict):
                return
            current = host_entry.get("ansible_port")
            if current is not None and int(current) == port:
                return
            host_entry["ansible_port"] = port
            with open(_INVENTORY_PATH, "w") as f:
                yaml.safe_dump(data, f, allow_unicode=True, sort_keys=False)
            logger.info("Injected ansible_port=%s for %s into inventory", port, ip)
        except (FileNotFoundError, OSError, yaml.YAMLError, ValueError) as e:
            logger.warning("Failed to inject ansible_port for %s: %s", ip, e)


def _inventory_restore_port(ip: str, port: int) -> None:
    """Remove the injected ``ansible_port`` from *ip* in the inventory file.

    Only removes when the current value equals the injected *port* (i.e. we
    injected it); a port the ops team configured themselves is preserved.
    """
    with _inventory_lock:
        try:
            with open(_INVENTORY_PATH) as f:
                data = yaml.safe_load(f) or {}
            hosts = (
                data.get("all", {})
                .get("children", {})
                .get("edge_cluster", {})
                .get("hosts", {})
            )
            host_entry = hosts.get(ip, {})
            if not isinstance(host_entry, dict):
                return
            if host_entry.get("ansible_port") is not None and int(host_entry["ansible_port"]) == port:
                del host_entry["ansible_port"]
                with open(_INVENTORY_PATH, "w") as f:
                    yaml.safe_dump(data, f, allow_unicode=True, sort_keys=False)
                logger.info("Restored inventory (removed injected ansible_port for %s)", ip)
        except (FileNotFoundError, OSError, yaml.YAMLError, ValueError) as e:
            logger.warning("Failed to restore ansible_port for %s: %s", ip, e)


def _inventory_inject_ssh(ip: str, user: str, password: str) -> None:
    """Temporarily set ``ansible_ssh_user``/``ansible_ssh_pass`` for *ip* in the inventory.

    Edits the inventory file at the line level, preserving comments/format of
    every other line (a yaml round-trip would drop comments and rewrite the
    whole file). Original credential lines are backed up in ``_ssh_backup`` so
    ``_inventory_restore_ssh`` can restore them verbatim.
    No-op if *ip* is not present in the inventory.
    """
    with _inventory_lock:
        try:
            with open(_INVENTORY_PATH) as f:
                lines = f.readlines()
            start = _find_host_line(lines, ip)
            if start is None:
                return
            backup = {
                "user": _get_cred_line(lines, start, "ansible_ssh_user"),
                "pass": _get_cred_line(lines, start, "ansible_ssh_pass"),
            }
            _ssh_backup[ip] = backup
            _set_cred_line(lines, start, "ansible_ssh_user", user)
            _set_cred_line(lines, start, "ansible_ssh_pass", password)
            with open(_INVENTORY_PATH, "w") as f:
                f.writelines(lines)
            logger.info("Injected root ssh creds for %s into inventory", ip)
        except (FileNotFoundError, OSError, TypeError) as e:
            logger.warning("Failed to inject ssh creds for %s: %s", ip, e)


def _inventory_restore_ssh(ip: str) -> None:
    """Restore the inventory entry for *ip* to its pre-injection state.

    Reverts the ``ansible_ssh_user``/``ansible_ssh_pass`` lines to the exact
    original text saved by ``_inventory_inject_ssh`` (preserving quotes and
    format). Removes the lines if the original had no credentials.
    """
    with _inventory_lock:
        try:
            with open(_INVENTORY_PATH) as f:
                lines = f.readlines()
            start = _find_host_line(lines, ip)
            if start is None:
                return
            backup = _ssh_backup.pop(ip, None)
            if backup is None:
                return
            _restore_cred_line(lines, start, "ansible_ssh_user", backup.get("user"))
            _restore_cred_line(lines, start, "ansible_ssh_pass", backup.get("pass"))
            with open(_INVENTORY_PATH, "w") as f:
                f.writelines(lines)
            logger.info("Restored inventory ssh creds for %s", ip)
        except (FileNotFoundError, OSError, TypeError) as e:
            logger.warning("Failed to restore ssh creds for %s: %s", ip, e)


def _find_host_line(lines: list[str], ip: str) -> int | None:
    """Return the index of the host line for *ip* under ``hosts:``, else None."""
    host_prefix = f"        {ip}:"
    for i, line in enumerate(lines):
        stripped = line.rstrip("\n")
        if stripped.startswith(host_prefix) or stripped == host_prefix:
            return i
    return None


def _get_cred_line(lines: list[str], start: int, key: str) -> str | None:
    """Return the raw credential line text for *key* inside the host block."""
    for i in range(start + 1, len(lines)):
        line = lines[i]
        if not line.startswith("          "):
            break
        if line.lstrip().startswith(f"{key}:"):
            return line
    return None


def _set_cred_line(lines: list[str], start: int, key: str, value: str) -> None:
    """Replace the *key* line in the host block, or append it under the host."""
    idx = None
    for i in range(start + 1, len(lines)):
        line = lines[i]
        if not line.startswith("          "):
            break
        if line.lstrip().startswith(f"{key}:"):
            idx = i
            break
    indent = "          "
    new_line = f"{indent}{key}: {value}\n"
    if idx is not None:
        lines[idx] = new_line
    else:
        lines.insert(start + 1, new_line)


def _restore_cred_line(lines: list[str], start: int, key: str, original: str | None) -> None:
    """Restore the *key* line in the host block to *original* (or remove it)."""
    idx = None
    for i in range(start + 1, len(lines)):
        line = lines[i]
        if not line.startswith("          "):
            break
        if line.lstrip().startswith(f"{key}:"):
            idx = i
            break
    if idx is None:
        return
    if original is not None:
        lines[idx] = original
    else:
        del lines[idx]


# Allowed tags for the generic /ansible-run endpoint
ALLOWED_TAGS = frozenset({
    "nginx_cmd_run",
    "edge_statistic",
    "edge_tail_log",
    "edge_master_copy_to_slaves",
    "edge_init_env",
    "script_cmd_run",
    "nginx_stream",
    "edge_plugins_md5",
    "edge_read_env",
    "edge_pack_list",
    "software_check_run",
    "cmd_exec_run",
    "edge_autostart",
})

# Mapping from nginx_cmd values to user-facing action names
NGINX_CMD_MAP = {
    "start": "nginx_start",
    "stop": "nginx_stop",
    "restart": "nginx_reload",
    "reload": "nginx_reload",
    "check": "nginx_check",
}


_SENTINEL = object()
# 日志行数上限的单一事实源在 task_log_store（D10），此处按原名复用，
# 避免两处常量各自漂移。
MAX_LOG_LINES = task_log_store.MAX_LOG_LINES


async def _stream_ansible_events(
    run_with_handler,
    initial_line: str = "正在连接远程主机并启动 Ansible...",
    final_extra: dict[str, Any] | None = None,
    fail_on_empty_hosts: bool = False,
    on_result: Callable[[dict[str, Any]], Awaitable[None]] | None = None,
) -> AsyncGenerator[str, None]:
    """把一次 ansible 执行转成 SSE 事件流（实时 stdout 行 + 进度 + 终态）。

    Args:
        run_with_handler: ``async (event_handler) -> dict``；内部用给定 event_handler
            执行 ansible 并返回 ``{"rc", "status"}``。
        initial_line: 首个事件行（确认连接建立）。
        final_extra: 合并进终态事件的附加字段（如 hosts_pattern / listen_port）。
        fail_on_empty_hosts: 空匹配守卫（默认关）。开启后若 rc=0 但输出中出现
            「Could not match supplied host pattern」/「no hosts matched」（AGENTS #21②：
            ansible 对空匹配以 rc=0 退出的假成功陷阱），终态改判 failed 并附 error 说明。

    Yields:
        ``data: {"line": "...", "percent": N}\n\n``
        终态 ``data: {"rc": N, "status": "...", "percent": 100, **final_extra}\n\n``
    """
    q: queue.Queue = queue.Queue()
    line_count = 0
    emitted: list[str] = []

    def event_handler(event_data: dict) -> None:
        # Ansible display line (e.g. "TASK [edge : Build edge server]")
        stdout = event_data.get("stdout", "")
        for line in stdout.splitlines():
            if line.strip():
                q.put(line)
        # Task result stdout/stderr (actual command output from raw/shell modules)
        res = event_data.get("event_data", {}).get("res", {})
        if res:
            for line in (res.get("stdout") or "").splitlines():
                if line.strip():
                    q.put(line)
            for line in (res.get("stderr") or "").splitlines():
                if line.strip():
                    q.put(f"[stderr] {line}")

    async def _run() -> dict[str, Any]:
        try:
            return await run_with_handler(event_handler)
        finally:
            q.put(_SENTINEL)

    yield f"data: {json.dumps({'line': initial_line, 'percent': 0})}\n\n"

    task = asyncio.create_task(_run())
    while True:
        line = await asyncio.to_thread(q.get)
        if line is _SENTINEL:
            break
        line_count += 1
        if fail_on_empty_hosts:
            emitted.append(line)
        pct = min(int(line_count / 200 * 100), 99) if line_count < 200 else min(50 + int((line_count - 200) / 20), 99)
        yield f"data: {json.dumps({'line': line, 'percent': pct})}\n\n"

    result = await task
    final: dict[str, Any] = {"rc": result.get("rc", -1), "status": result.get("status", "failed"), "percent": 100}
    if final_extra:
        final.update(final_extra)
    if (
        fail_on_empty_hosts
        and final["rc"] == 0
        and any(
            ("Could not match supplied host pattern" in ln) or ("no hosts matched" in ln)
            for ln in emitted
        )
    ):
        pattern = final.get("hosts_pattern") or "<未知>"
        final["status"] = "failed"
        final["error"] = (
            f"Ansible 空匹配（no hosts matched）：主机组 {pattern} 在网关清单中不存在或为空，"
            "未对任何主机执行（rc=0 假成功守卫，AGENTS #21②）"
        )
    yield f"data: {json.dumps(final)}\n\n"
    # 终态回调（relay-push-drift-preview）：在生成器体内、终态事件之后执行——
    # 写库等收尾不得放进 finally（客户端断连时 CancelledError 击穿，规则 #33）。
    if on_result is not None:
        await on_result(final)


async def _run_ansible_stream(
    runner_method,
    ip: str,
    tag: str,
    extravars: dict[str, Any] | None = None,
    job_timeout: int = 600,
    ssh_port: int | None = None,
) -> AsyncGenerator[str, None]:
    """Run ansible playbook and yield SSE-formatted events with real-time stdout lines.

    Args:
        runner_method: An ``AnsibleRunnerService`` instance (or compatible) used to
                       call ``run_playbook`` with an ``event_handler``.
        ip: Target node IP.
        tag: Ansible tag to execute (e.g. ``install_openresty``).
        extravars: Extra variables for the playbook.
        ssh_port: Optional SSH port forwarded to run_playbook for inventory injection.

    Yields:
        SSE event strings: ``data: {"line": "...", "percent": N}\\n\\n``
        Final event: ``data: {"rc": N, "status": "...", "percent": 100}\\n\\n``
    """
    async def _call(event_handler) -> dict[str, Any]:
        return await runner_method.run_playbook(
            ip=ip, tag=tag, extravars=extravars,
            event_handler=event_handler,
            job_timeout=job_timeout,
            ssh_port=ssh_port,
        )

    async for event in _stream_ansible_events(_call):
        yield event


class AnsibleExecutionError(Exception):
    """Raised when ansible-runner execution fails."""
    def __init__(self, message: str, rc: int = -1, detail: str | None = None):
        self.rc = rc
        self.detail = detail
        super().__init__(message)


class AnsibleRunnerService:
    """Service for executing Ansible playbooks via ansible-runner.

    The ansible project lives at ``private_data_dir`` (default: ``backend/ansible/``).
    The ``inventory/hosts`` file inside that directory is maintained by the ops team
    and contains SSH credentials. Playbooks target specific hosts via the ``ips``
    extra variable (the playbook declares ``hosts: '{{ ips | default("edge_cluster") }}'``).
    """

    def __init__(
        self,
        private_data_dir: str = PRIVATE_DATA_DIR,
        job_timeout: int = DEFAULT_JOB_TIMEOUT,
    ):
        self._private_data_dir = private_data_dir
        self._job_timeout = job_timeout
        # 单例经 get_ansible_runner_service() 首次调用时构建，首个 get_concurrency()
        # 调用在此处加载 features.yaml，早于 main.py 的显式 load_features()。
        # 两者共享模块级缓存，等价于启动期单次读取。
        self._semaphore = asyncio.Semaphore(get_concurrency("max_playbooks", MAX_CONCURRENT_PLAYBOOKS))
        # Ensure SSH ControlPath directory exists for ControlMaster sockets
        _ensure_control_path_dir()
        # 启动即清理一次 artifacts（M22：长驻进程没有别的触发点）
        _prune_artifacts_safe()

    # ── public API ──────────────────────────────────────────────

    async def run_playbook(
        self,
        ip: str,
        tag: str,
        extravars: dict[str, Any] | None = None,
        event_handler: Any = None,
        job_timeout: int | None = None,
        cancel_event: asyncio.Event | None = None,
        on_progress: Any = None,
        ssh_port: int | None = None,
        ssh_port_map: dict[str, int] | None = None,
    ) -> dict[str, Any]:
        """Execute an ansible playbook tag against a single target host.

        Args:
            ip: Target node IP (injected into ``extravars.ips``).
            tag: Ansible tag to execute (e.g. ``nginx_cmd_run``).
        extravars: Extra variables merged with ``{"ips": ip}``.
        event_handler: Optional callback for real-time event streaming.
                       Called for each ansible-runner event.
        job_timeout: Playbook timeout in seconds (default 60, use 600+ for install).
        cancel_event: Optional asyncio.Event; when set, ansible-runner's
                      cancel_callback is armed so the playbook process group
                      gets SIGKILLed (only cancel_callback can stop the
                      playbook -- wait_for/to_thread cannot kill it).
        on_progress: Optional callback receiving each ansible event dict
                     (used by the task engine to collect per-line logs).
        ssh_port: Optional SSH port; when non-22, temporarily injects
                  ``ansible_port`` into the inventory for this run and
                  restores it afterwards.

        Returns:
            Dict with keys ``rc``, ``status``, ``stdout``, ``stderr``.
        """
        import ansible_runner

        # Self-heal: /tmp cleanup may have removed the ControlMaster socket
        # dir since process start; recreate before connecting.
        _ensure_control_path_dir()

        # Temporarily inject a non-standard SSH port into the inventory so the
        # ansible connection uses it; restored in finally.
        # ssh_port_map：批量多主机（distribute_file 等 ip="" 场景）逐主机端口注入，
        # 与单主机 ssh_port 互斥使用（ssh-port-threading 审计：批量分发曾整体走 22）。
        inject_port = ssh_port if (ssh_port and ssh_port != 22) else None
        injected_ports: list[tuple[str, int]] = []
        if inject_port:
            _inventory_inject_port(ip, inject_port)
        for _mip, _mport in (ssh_port_map or {}).items():
            if _mport and _mport != 22:
                _inventory_inject_port(_mip, int(_mport))
                injected_ports.append((_mip, int(_mport)))

        ev = dict(extravars or {})
        # playbook reads this to scope to a specific host. Only set when ip is
        # non-empty: distribute_file batch passes ip="" and supplies a
        # comma-separated multi-IP list via extravars["ips"] — overwriting it
        # with "" makes edge.yml hosts resolve empty → "cannot have empty values".
        if ip:
            ev["ips"] = ip

        # 本次运行的唯一标记（仅用于本机进程匹配，playbook 不使用）：取消时
        # ansible 腿无法在长命令内部被 cancel_callback 打断，需按此标记硬杀
        # 对应进程组，同时避免误杀并发任务。
        run_token = uuid.uuid4().hex
        ev[RUN_TOKEN_KEY] = run_token

        # 中继跳板（openspec relay-channel-routing）：目标 ip 运行期注入
        # ansible_ssh_common_args，finally 恢复（用户清单零落盘修改）。
        relay_injected_ips: list[str] = []
        if relay_registry.relay_enabled():
            relay_ips = [i.strip() for i in str(ev.get("ips") or "").split(",") if i.strip()]
            if not relay_ips and ip:
                relay_ips = [ip]
            if relay_ips and _relay_ssh_common_args(relay_ips) is not None:
                for _rip in relay_ips:
                    _inventory_inject_relay(_rip)
                    relay_injected_ips.append(_rip)

        logger.info(
            "Running ansible playbook tag=%s ip=%s extravars=%s",
            tag, ip, _sanitize_for_log(ev),
        )

        # Ensure ansible-playbook is findable in PATH even when the backend is
        # started without uv run (e.g. prepare/linux/start.sh uses raw python).
        _venv_bin = str(Path(sys.executable).parent.resolve())
        _current_path = os.environ.get("PATH", "")
        _runner_env = {
            "ANSIBLE_HOST_KEY_CHECKING": "False",
            "ANSIBLE_SSH_ARGS": "-C -o ControlMaster=auto -o ControlPersist=600s -o UpdateHostKeys=no",
            "ANSIBLE_SSH_CONTROL_PATH": SSH_CONTROL_PATH,
            "ANSIBLE_PIPELINING": "True",
        }
        if _venv_bin not in _current_path:
            _runner_env["PATH"] = f"{_venv_bin}:{_current_path}"

        # Build kwargs for ansible_runner.run, optionally adding event_handler.
        # When a custom handler is installed, ansible_runner no longer populates
        # result.events, so we wrap the handler to collect res.stdout here and
        # use it to fill shell_stdout later (cmd_exec/software_check rely on it).
        collected_stdout: list[str] = []

        def _wrapped_handler(event: dict) -> None:
            ed = event.get("event_data", {}) if isinstance(event, dict) else {}
            res = ed.get("res", {}) or {}
            out = res.get("stdout")
            if out:
                collected_stdout.append(out)
            handler = event_handler if event_handler is not None else on_progress
            if handler is not None:
                handler(event)

        effective_timeout = job_timeout if job_timeout is not None else self._job_timeout
        runner_kwargs = dict(
            private_data_dir=self._private_data_dir,
            playbook="edge.yml",
            # 精确指向 inventory/host 文件而非整个 inventory 目录——ansible 对目录
            # inventory 源会递归扫描其中所有文件，host.bak.* 备份（即使在 backups/
            # 子目录）都会被尝试解析，产生 "Invalid host pattern 'all:'" 告警并可能
            # 污染主机清单。
            inventory=str(Path(self._private_data_dir) / "inventory" / "host"),
            tags=tag,
            extravars=ev,
            envvars=_runner_env,
            settings={"job_timeout": effective_timeout},
        )
        if event_handler is not None or on_progress is not None:
            runner_kwargs["event_handler"] = _wrapped_handler
        if cancel_event is not None:
            # ansible 腿的取消有两条腿（硬杀同一份进程，_kill_once 保证只杀一次）：
            #   ① cancel_callback —— ansible-runner 的输出轮询边界才会被调用，
            #      静默期受 pexpect_timeout（默认 5s）限制 → 最长约 5 秒才轮到；
            #   ② watcher —— cancel_event 置位瞬间硬杀（见下方 _watch_cancel），
            #      把「点了取消但节点上还在跑」的窗口压到亚秒级。
            _cancel_state = {"killed": False}

            def _kill_once() -> bool:
                """按本次 token 硬杀一次；已杀过或本次未命中（进程未起/已退出）返回 False。"""
                if _cancel_state["killed"]:
                    return True
                if hard_kill_ansible_playbook(run_token):
                    _cancel_state["killed"] = True
                    return True
                return False

            def _cancel_cb() -> bool:
                if cancel_event.is_set():
                    _kill_once()
                    return True
                return False

            runner_kwargs["cancel_callback"] = _cancel_cb

            _run_done = {"done": False}

            async def _watch_cancel() -> None:
                await cancel_event.wait()
                while not _run_done["done"]:
                    # to_thread：/proc 扫描 + 宽限轮询最长 3 秒，绝不能阻塞事件循环
                    if await asyncio.to_thread(_kill_once):
                        return
                    # 取消可能发生在 playbook 进程起来之前 → 退避重试
                    await asyncio.sleep(0.2)

        async with self._semaphore:
            watcher: asyncio.Task | None = None
            if cancel_event is not None:
                watcher = asyncio.ensure_future(_watch_cancel())
            try:
                result = await asyncio.wait_for(
                    asyncio.to_thread(
                        ansible_runner.run,
                        **runner_kwargs,
                    ),
                    timeout=effective_timeout + 10,
                )
            except asyncio.TimeoutError:
                raise AnsibleExecutionError(
                    f"Playbook timed out after {self._job_timeout}s",
                    rc=-1, detail="timeout",
                )
            finally:
                if cancel_event is not None:
                    _run_done["done"] = True
                    if watcher is not None and not watcher.done():
                        watcher.cancel()
                        # 回收：CancelledError 是 BaseException，不能靠 except Exception
                        try:
                            await watcher
                        except BaseException:  # noqa: BLE001 —— 取消收尾不得干扰主流程
                            pass
                if inject_port:
                    _inventory_restore_port(ip, inject_port)
                for _mip, _mport in injected_ports:
                    _inventory_restore_port(_mip, _mport)
                for _rip in relay_injected_ips:
                    _inventory_restore_relay(_rip)
                _prune_artifacts_safe()  # M22：每次运行后按保留策略清理 artifacts

        _raw_stdout = getattr(result, "stdout", "")
        _raw_stderr = getattr(result, "stderr", "")
        # ansible-runner may return file handles (TextIOWrapper / IOBase) instead of
        # strings in some configurations; read them to avoid JSON serialization errors.
        if isinstance(_raw_stdout, io.IOBase):
            stdout = _raw_stdout.read() or ""
        elif not isinstance(_raw_stdout, str):
            stdout = str(_raw_stdout)
        else:
            stdout = _raw_stdout
        if isinstance(_raw_stderr, io.IOBase):
            stderr = _raw_stderr.read() or ""
        elif not isinstance(_raw_stderr, str):
            stderr = str(_raw_stderr)
        else:
            stderr = _raw_stderr
        rc = getattr(result, "rc", -1)
        status = getattr(result, "status", "failed")
        # Capture the full ansible-playbook command for diagnostic display
        command = getattr(result.config, "command", None)
        command_str = " ".join(command) if isinstance(command, list) else (command or "")
        # 中继是**运行期**以 ansible_ssh_common_args 注入节点清单的，不在 ansible-playbook
        # 命令行里，用户从「执行命令/输出」看不出是否走了中继 → 这里显式补一行说明。
        if relay_injected_ips:
            _jumps = sorted(
                {j for j in (relay_registry.ssh_jump_for_ip(i) for i in relay_injected_ips) if j}
            )
            if _jumps:
                _note = (
                    f"# [中继] 经跳板 {'、'.join(_jumps)}"
                    "（清单 ansible_ssh_common_args，运行期注入、已还原）"
                )
                command_str = f"{command_str}\n{_note}" if command_str else _note

        logger.info(
            "Ansible result tag=%s ip=%s rc=%d status=%s",
            tag, ip, rc, status,
        )

        # Extract structured shell/slurp module output from ansible-runner events.
        # The combined stdout includes ansible headers; use events to get clean output.
        shell_stdout = ""
        slurp_content = ""
        if collected_stdout:
            shell_stdout = collected_stdout[-1]
        event_list = getattr(result, "events", []) or []
        for event in event_list:
            ed = event.get("event_data", {}) if isinstance(event, dict) else {}
            if not ed:
                continue
            # shell/command module: stdout appears in runner_on_ok res
            res = ed.get("res", {}) or {}
            if res.get("stdout"):
                shell_stdout = res["stdout"]
            # slurp module: content is base64-encoded in res.content
            if res.get("content"):
                slurp_content = res["content"]

        # P2①（#21② 根治版）：假成功守卫下沉到唯一出口——rc=0 但输出含
        # 「no hosts matched / unreachable / permission denied」标记时按失败归档。
        # 此前守卫散在各调用侧，新调用方（S4 批量腿、M24 cluster_nodes）会绕过。
        if rc == 0:
            fs_err = _ansible_false_success_error(
                {"stdout": stdout, "stderr": stderr}, ip or "<全部主机>"
            )
            if fs_err:
                rc = -1
                status = "failed"
                stderr = f"{stderr}\n{fs_err}".strip()

        return {
            "rc": rc,
            "status": status,
            "stdout": stdout,
            "stderr": stderr,
            "command": command_str,
            "shell_stdout": shell_stdout,
            "slurp_content": slurp_content,
        }

    async def nginx_cmd(
        self,
        ip: str,
        action: str,
        prefix: str,
        ports: str = "",
        cancel_event: asyncio.Event | None = None,
        on_progress: Any = None,
        ssh_port: int | None = None,
    ) -> dict[str, Any]:
        """Execute nginx_cmd_run tag (start/stop/reload/check).

        cancel_event/on_progress 透传给 run_playbook：前者让「取消」能真正终止
        正在跑的 playbook，后者让这类任务产出实时日志（此前零日志，前端日志
        面板恒空）。
        """
        nginx_cmd = NGINX_CMD_MAP.get(action)
        if nginx_cmd is None:
            raise ValueError(f"Unknown nginx_cmd action: {action}")
        ev = {
            "nginx_cmd": nginx_cmd,
            "prefix": prefix,
            "ports": ports,
        }
        return await self.run_playbook(
            ip, "nginx_cmd_run", ev, cancel_event=cancel_event, on_progress=on_progress,
            ssh_port=ssh_port,
        )

    async def statistic(
        self,
        ip: str,
        prefix: str,
        ports: str,
        cancel_event: asyncio.Event | None = None,
        on_progress: Any = None,
        ssh_port: int | None = None,
    ) -> dict[str, Any]:
        """Execute edge_statistic tag to collect CPU/memory/disk/version."""
        ev = {"prefix": prefix, "ports": ports}
        return await self.run_playbook(
            ip, "edge_statistic", ev, cancel_event=cancel_event, on_progress=on_progress,
            ssh_port=ssh_port,
        )

    async def install_openresty(
        self,
        ip: str,
        prefix: str,
        srcpath: str,
        destpath: str,
        openresty_file: str | None = None,
        ssh_port: int | None = None,
    ) -> dict[str, Any]:
        """Execute install_openresty tag to deploy OpenResty on target node."""
        ev = {"prefix": prefix, "srcpath": srcpath, "destpath": destpath}
        if openresty_file:
            ev["openresty_file"] = openresty_file
        return await self.run_playbook(ip, "install_openresty", ev, ssh_port=ssh_port)

    async def install_edge(
        self,
        ip: str,
        prefix: str,
        ssh_port: int | None = None,
    ) -> dict[str, Any]:
        """Execute install_edge tag to deploy Edge service on target node."""
        ev = {"prefix": prefix}
        return await self.run_playbook(ip, "install_edge", ev, ssh_port=ssh_port)

    async def edge_autostart(
        self,
        ip: str,
        action: str,
        edge_service_content: str | None,
        ssh_user: str | None = None,
        ssh_pass: str | None = None,
        on_line: Callable[[dict], None] | None = None,
        ssh_port: int | None = None,
    ) -> dict[str, Any]:
        """Enable/disable/query Edge systemd self-start over SSH.

        enable/disable connect as root (ssh_user/ssh_pass, passed per-request
        and not persisted) to write edge.service and run systemctl.
        status 默认用 inventory SSH 用户读取 is-enabled；若传入 ssh_user/
        ssh_pass（前端"使用 root 查询"），则以 root 凭据查询——普通用户
        无 systemctl 权限时可借此读取真实状态。

        Returns dict with keys rc/status/stdout/stderr.
        """
        if action not in ("enable", "disable", "status"):
            raise ValueError(f"Unknown autostart action: {action}")

        if action in ("enable", "disable"):
            user = ssh_user or "root"
            password = ssh_pass or ""
        elif ssh_user:
            # 查询状态：显式传入 root 凭据时以 root 查询
            user = ssh_user
            password = ssh_pass or ""
        else:
            user = get_ssh_user(ip)
            password = get_ssh_password(ip) or ""

        if action == "enable":
            b64 = base64.b64encode((edge_service_content or "").encode()).decode()
            cmd = (
                f"echo {b64} | base64 -d > /etc/systemd/system/edge.service && "
                "systemctl daemon-reload && systemctl enable edge && "
                "systemctl is-enabled edge"
            )
        elif action == "disable":
            # systemctl disable 成功 rc=0；is-enabled 在 disabled 状态返回 rc=1。
            # 用 || true 保证整个命令 rc=0（否则前端误判失败），状态由 stdout 输出。
            cmd = "systemctl disable edge || true; systemctl is-enabled edge || true"
        else:
            cmd = "systemctl is-enabled edge"

        rc, stdout, stderr = await _run_ssh_with_fallback(
            ip, user, cmd, password=password, on_line=on_line, port=ssh_port,
        )
        # 构造完整可手工执行的 SSH 命令（含 sshpass/ssh），供前端命令 tab 展示
        full_cmd = " ".join(_build_ssh_cmd(ip, user, cmd, password=password, port=ssh_port))
        return {"rc": rc, "status": "successful" if rc == 0 else "failed",
                "stdout": stdout, "stderr": stderr, "command": full_cmd}

    async def generic_run(
        self,
        ip: str,
        tag: str,
        extravars: dict[str, Any] | None = None,
        ssh_port: int | None = None,
        ssh_port_map: dict[str, int] | None = None,
    ) -> dict[str, Any]:
        """Run an arbitrary allowed tag.

        ssh_port：节点配置的 SSH 端口（ssh-port-threading）——非 22 时由
        run_playbook 临时注入清单 ansible_port；缺省会以 22 连接。
        """
        if tag not in ALLOWED_TAGS:
            raise ValueError(f"Disallowed tag: {tag}")
        return await self.run_playbook(ip, tag, extravars, ssh_port=ssh_port, ssh_port_map=ssh_port_map)

    # ── helpers ────────────────────────────────────────────────

    @staticmethod
    def _parse_nginx_status(stdout: str) -> dict[str, Any]:
        """Parse nginx_cmd.sh stdout to determine nginx process status.

        Returns a dict with ``nginx_running`` (bool) and ``nginx_status`` (str).
        """
        # Strip ANSI escape codes before matching
        clean = _strip_ansi(stdout)
        # Running indicators (rc may be 0/1 but nginx IS running)
        if re.search(r"Nginx\s+process\s+.*\b running\b", clean, re.IGNORECASE):
            pid_match = re.search(r"PID\s*:\s*(\d+)", clean)
            return {
                "nginx_running": True,
                "nginx_status": "running",
                "nginx_pid": pid_match.group(1) if pid_match else None,
            }
        if re.search(r"Nginx\s+started\s+successfully", clean, re.IGNORECASE):
            pid_match = re.search(r"PID\s*:\s*(\d+)", clean)
            return {
                "nginx_running": True,
                "nginx_status": "started",
                "nginx_pid": pid_match.group(1) if pid_match else None,
            }
        if re.search(r"Nginx\s+configuration\s+has\s+been\s+reloaded", clean, re.IGNORECASE):
            return {
                "nginx_running": True,
                "nginx_status": "running",
                "nginx_pid": None,
            }
        # Stopped / not-running indicators
        if re.search(r"Nginx\s+process\s+does\s+not\s+exist", clean, re.IGNORECASE):
            return {"nginx_running": False, "nginx_status": "not_exist", "nginx_pid": None}
        if re.search(r"Nginx\s+process\s+has\s+been\s+stopped", clean, re.IGNORECASE):
            return {"nginx_running": False, "nginx_status": "stopped", "nginx_pid": None}
        if re.search(r"Failed\s+to\s+start\s+Nginx", clean, re.IGNORECASE):
            return {"nginx_running": False, "nginx_status": "start_failed", "nginx_pid": None}
        # Fallback: unknown
        return {"nginx_running": False, "nginx_status": "unknown", "nginx_pid": None}

    def build_status_detail(
        self,
        tag: str,
        result: dict[str, Any],
    ) -> dict[str, Any]:
        """Build the ``status_detail`` JSON payload from an ansible result."""
        detail: dict[str, Any] = {
            "last_execution": datetime.now(timezone.utc).isoformat(),
            "last_status": result.get("status", "unknown"),
            "last_rc": result.get("rc", -1),
            "last_tag": tag,
            "last_error": None if result.get("rc") == 0 else (
                result.get("stderr", "") or result.get("stdout", "")
            ),
        }
        if tag in ("nginx_cmd_run", "edge_statistic"):
            detail["nginx"] = self._parse_nginx_status(
                result.get("stdout", "")
            )
        if tag == "edge_statistic" and result.get("rc") == 0:
            detail["statistic"] = self._parse_statistic_stdout(
                result.get("stdout", "")
            )
        return detail


    @staticmethod
    def _parse_statistic_stdout(stdout: str) -> dict[str, str]:
        """Extract CPU/memory/disk/version from cron_check.sh stdout.

        The input is the full playbook stdout (with ANSI codes + JSON formatting).
        Strips ANSI codes and searches for target patterns across all lines.
        """
        clean = _strip_ansi(stdout)
        stats: dict[str, str] = {}
        for line in clean.splitlines():
            # Remove JSON quoting / commas / indentation from playbook debug output
            raw = line.strip().strip('",').strip()
            if "Total CPU usage for Nginx:" in raw:
                stats["cpu_usage"] = raw.split(":", 1)[1].strip().strip('",')
            elif "Total memory usage for Nginx:" in raw:
                stats["memory_usage"] = raw.split(":", 1)[1].strip().strip('",')
            elif "Total CPU usage for all processes:" in raw:
                stats["system_cpu_usage"] = raw.split(":", 1)[1].strip().strip('",')
            elif "Total memory usage for all processes:" in raw:
                stats["system_memory_usage"] = raw.split(":", 1)[1].strip().strip('",')
            elif "Edge version:" in raw:
                # Value is a JSON object like {"version":"2.7.5","boot_time":...}
                # Playbook debug output repr-escapes inner quotes (\"), undo that first.
                val = raw.split(":", 1)[1].strip().strip('",').replace('\\"', '"')
                try:
                    parsed = json.loads(val)
                    if isinstance(parsed, dict) and "version" in parsed:
                        stats["edge_version"] = parsed["version"]
                    else:
                        stats["edge_version"] = val
                except (json.JSONDecodeError, TypeError):
                    stats["edge_version"] = val
        return stats


# ── module-level helpers ──────────────────────────────────────

_ANSI_RE = re.compile(r"\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])")


def _strip_ansi(text: str) -> str:
    """Remove ANSI escape sequences from a string."""
    return _ANSI_RE.sub("", text)


# ── 进程级单例（fullstack-refactor BE-02）────────────────────────────
# 曾有 5 个 api 模块各自实例化，信号量随实例分裂 → 全局并发上限 = N×max_playbooks。
# 全部调用方统一经 get_ansible_runner_service() 取同一实例；测试仍按模块属性
# monkeypatch 各 api 模块的 _ansible_service（语义同前，patch 仅影响该模块）。
_runner_service: AnsibleRunnerService | None = None


def get_ansible_runner_service() -> AnsibleRunnerService:
    """进程级唯一实例：max_playbooks 信号量恢复真实的进程级并发上限。"""
    global _runner_service
    if _runner_service is None:
        _runner_service = AnsibleRunnerService()
    return _runner_service


def _sanitize_for_log(extravars: dict[str, Any]) -> dict[str, Any]:
    """Remove sensitive fields before logging."""
    safe = dict(extravars)
    for key in ("ansible_ssh_pass", "ansible_ssh_private_key_file", "ssh_password"):
        safe.pop(key, None)
    return safe


def sanitize_command_for_store(command: str) -> str:
    """Mask sshpass passwords before persisting a command for audit.

    The executed SSH command contains ``sshpass -p <password>``; storing it
    verbatim would leak the root password. Replace the password with *****.
    Commands without an sshpass password are returned unchanged.
    """
    return re.sub(r"sshpass -p (\S+)", "sshpass -p *****", command)


def _edge_service_prestart_script(edge_path: str) -> str:
    """``ExecStartPre`` 脚本体：启动前自愈残留 unix socket / pid 文件。

    2026-11-13 事故（节点关机重启后 nginx 起不来）：nginx 只在**正常退出**时
    unlink 监听 unix socket（``ngx_close_listening_sockets`` 要求
    ``ngx_process <= NGX_PROCESS_MASTER && ngx_new_binary == 0``），断电/强杀后
    ``conf/edge_events.sock`` 等残留在磁盘上；``bin/edge`` 的残留清理只在
    ``stop`` 分支执行（`start` 不清），于是开机 ``ExecStart`` 必然报
    ``bind() ... (98: Address already in use)`` 并留下 ``logs/nginx.pid``
    → systemd 判 ``result 'protocol'``（"New main PID ... does not exist"）。

    脚本约束（由 ``tests/test_edge_service_stale_socket.py`` 钉住）：
    - 不出现 ``$``/``%``/单引号：Exec 行外层用单引号包裹，systemd 会先做变量与
      说明符展开，脚本自身的 shell 变量会被提前吞掉；
    - 「是否已有实例在跑」只看命令行 ``bin/openresty -p <edge_path>``（模式写成
      ``[b]in`` 以免匹配到执行本脚本的 bash 自身），**不看 pid 文件**——pid 文件
      恰是残留物本身，且旧 PID 可能被复用；
    - 有实例在跑则显式失败（拒绝同前缀起第二个实例，也绝不删在跑实例的 socket，
      否则其新连接全断）；否则清理 ``conf/*.sock`` / ``logs/*.sock`` 与 pid 文件。
    """
    pidfile = f"{edge_path}/logs/nginx.pid"
    return (
        f'if pgrep -f "[b]in/openresty -p {edge_path}" >/dev/null 2>&1; then '
        f'echo "Edge 已在运行，跳过残留清理" 1>&2; '
        f"exit 1; fi; "
        f"rm -f {pidfile} {edge_path}/conf/*.sock {edge_path}/logs/*.sock; "
        f'echo "已清理 Edge 残留 socket / pid 文件"'
    )


def build_edge_service_content(run_user: str, edge_path: str) -> str:
    """Build the /etc/systemd/system/edge.service content.

    Type=forking + PIDFile because ``bin/edge start`` daemonizes (forks nginx).

    ExecStartPre 清理上次异常退出残留的 unix socket 与 pid 文件（见
    ``_edge_service_prestart_script``）——没有它，断电/强杀后的下一次开机必挂。

    ExecStop 直接用 ``bin/edge stop``（calls ``openresty -s stop``，随后自行清理
    socket）。用 ``-`` 前缀忽略退出码：停一个已经停掉的实例应是幂等成功。
    不要写成 ``/bin/bash -c "…"$PID"…"`` 这类嵌套引号——systemd 会在内层第一个
    双引号处截断命令（历史实现即因此从未真正执行过，兜底 kill 变成死代码）；
    ExecStop 失败时 systemd 仍会向 cgroup 发 SIGTERM，兜底 kill 本身冗余。
    """
    pidfile = f"{edge_path}/logs/nginx.pid"
    prestart = _edge_service_prestart_script(edge_path)
    return (
        "[Unit]\n"
        "Description=Edge Gateway\n"
        "After=network.target\n"
        "\n"
        "[Service]\n"
        "Type=forking\n"
        f"User={run_user}\n"
        f"Group={run_user}\n"
        f"WorkingDirectory={edge_path}\n"
        f"ExecStartPre=/bin/bash -c '{prestart}'\n"
        f"ExecStart={edge_path}/bin/edge start\n"
        f"ExecStop=-{edge_path}/bin/edge stop\n"
        f"ExecReload={edge_path}/bin/edge reload\n"
        f"PIDFile={pidfile}\n"
        "\n"
        "[Install]\n"
        "WantedBy=multi-user.target\n"
    )


def parse_autostart_status(stdout: str) -> str:
    """Normalize ``systemctl is-enabled`` output to a four-state status.

    - contains "enabled" → "enabled"
    - contains "disabled" → "disabled"
    - contains "No such file or directory" → "not_configured" (no service file)
    - otherwise → "unknown"

    Note: disabled and "no file" both exit with rc=1, so they are told apart
    by output content (实测 192.168.0.24, 决策 3).
    """
    if "No such file or directory" in stdout:
        return "not_configured"
    if "enabled" in stdout:
        return "enabled"
    if "disabled" in stdout:
        return "disabled"
    return "unknown"



def translate_ansible_error(ansible_stdout: str, ip: str) -> str | None:
    """共享 ansible 失败文案转译（部署/读取流单源，openspec edge-env-ux-review-fixes D7）。

    按原始 ansible 输出命中已知失败模式，返回面向用户的可读文案；
    未命中任何已知分支时返回 None，由调用方结合动作给兜底文案。
    """
    s = ansible_stdout or ""
    if "Could not match supplied host pattern" in s or "no hosts matched" in s:
        return f"节点 {ip} 不在 Ansible 主机清单中，请在 inventory/host 文件中添加该节点的 SSH 连接信息"
    if "UNREACHABLE" in s:
        return f"节点 {ip} 无法连接，请检查网络和 SSH 配置"
    if "Permission denied" in s:
        return f"节点 {ip} SSH 认证失败，请检查免密登录或 inventory/host 中的密码"
    return None
