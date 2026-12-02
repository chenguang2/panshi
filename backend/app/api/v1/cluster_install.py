"""Install OpenResty / Edge endpoints — split from cluster_nodes.py.

Two independent routers are exported so they can be conditionally
registered based on deployment feature configuration:
  install_openresty_router  — install-openresty + cancel-install
  install_edge_router      — install-edge
"""

import asyncio
import json
import os
import re
import shlex
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, AsyncGenerator

from fastapi import APIRouter, Body, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.database import get_db
from app.services import edge_sync
from app.services.ansible_service import (
    get_ansible_runner_service,
    _run_ansible_stream,
    _build_ssh_cmd,
    _sshpass_available,
    _run_ssh_with_fallback,
    get_ssh_user,
    get_ssh_password,
    resolve_ssh_port,
)


# ── shared module-level helpers ────────────────────────────────────────

_ansible_service = get_ansible_runner_service()

# Edge version names look like "3.1.1.26072208" (dotted numbers); anything
# else is SSH login banner / motd noise from the shell.
_VERSION_LIKE_RE = re.compile(r"^\d+(\.\d+)+$")


def _parse_pack_versions(stdout: str) -> list[dict]:
    """解析 ``bin/edge pack-list`` 输出为版本列表。

    - 每行 ``[*]<version>`` 表示当前版本；跳过 SSH banner/motd 与非版本行。
    - 同名版本去重：实测同一版本会被 edge 二进制输出两次（current + 非 current），
      原样透传会让前端下拉出现重复项（模板 ``:key="v.name"`` 重复键）。
      current 标记取并集，保持首次出现顺序。
    """
    versions: dict[str, dict] = {}
    for line in stdout.strip().splitlines():
        line = line.strip()
        if not line:
            continue
        current = line.startswith("[*]")
        name = line.replace("[*]", "").strip()
        # Skip SSH login banner / system motd lines; keep version-like names
        if not name or len(name) > 64:
            continue
        if not _VERSION_LIKE_RE.match(name):
            continue
        if name in versions:
            if current:
                versions[name]["current"] = True
            continue
        versions[name] = {"name": name, "current": current}
    return list(versions.values())


def list_openresty_files(soft_dir: str) -> list[dict]:
    """List openresty-*.tar.gz files in soft_dir with name, size, size_display, mtime."""
    soft_path = Path(soft_dir)
    if not soft_path.is_dir():
        return []

    files = []
    for p in sorted(soft_path.glob("openresty-*.tar.gz"), key=lambda f: f.stat().st_mtime, reverse=True):
        st = p.stat()
        size = st.st_size
        if size >= 1048576:
            size_display = f"{size / 1048576:.1f} MB"
        elif size >= 1024:
            size_display = f"{size / 1024:.1f} KB"
        else:
            size_display = f"{size} B"
        mtime_dt = datetime.fromtimestamp(st.st_mtime, tz=timezone.utc)
        files.append({
            "name": p.name,
            "size": size,
            "size_display": size_display,
            "mtime": mtime_dt.isoformat(),
        })
    return files


def list_edge_pack_files(soft_dir: str) -> list[dict]:
    """List edge-pack-*.tgz/tar.gz files in soft_dir with name, size, size_display, mtime."""
    soft_path = Path(soft_dir)
    if not soft_path.is_dir():
        return []

    files = []
    for p in sorted(soft_path.glob("edge-pack-*"), key=lambda f: f.stat().st_mtime, reverse=True):
        name = p.name
        if not (name.startswith("edge-pack-") and p.suffix in (".tgz", ".gz")):
            continue
        st = p.stat()
        size = st.st_size
        size_display = (
            f"{size / 1048576:.1f} MB" if size >= 1048576 else
            f"{size / 1024:.1f} KB" if size >= 1024 else
            f"{size} B"
        )
        mtime_dt = datetime.fromtimestamp(st.st_mtime, tz=timezone.utc)
        files.append({
            "name": name,
            "size": size,
            "size_display": size_display,
            "mtime": mtime_dt.isoformat(),
        })
    return files

# Registry mapping node_id -> SSH subprocess for install-openresty
# (used by cancel-install).  Shared across both routers.
_install_proc_registry: dict[int, asyncio.subprocess.Process] = {}

# Task-dimensioned reverse index (V3): task_id -> {node_id: Process}.
# The node_id index above keeps the existing cancel-install endpoint working;
# this index lets the task engine cancel/clean up all procs of a task.
_task_procs: dict[int, dict[int, asyncio.subprocess.Process]] = {}


def _register_proc(task_id: int | None, node_id: int, proc: asyncio.subprocess.Process) -> None:
    """Register an SSH subprocess in both indices."""
    _install_proc_registry[node_id] = proc
    if task_id is not None:
        _task_procs.setdefault(task_id, {})[node_id] = proc


def _unregister_proc(task_id: int | None, node_id: int) -> None:
    """Remove a node's process from both indices without touching sibling nodes."""
    _install_proc_registry.pop(node_id, None)
    if task_id is not None:
        procs = _task_procs.get(task_id)
        if procs:
            procs.pop(node_id, None)
            if not procs:
                _task_procs.pop(task_id, None)


# ── request schemas ───────────────────────────────────────────────────

class InstallOpenrestyRequest(BaseModel):
    prefix: str
    openresty_file: str


class InstallEdgeRequest(BaseModel):
    prefix: str


class EdgePackAddRequest(BaseModel):
    pack_file: str


class EdgePackRebaseRequest(BaseModel):
    version: str


# ── helper functions ──────────────────────────────────────────────────

async def _install_openresty_stream(
    ansible_svc: Any,
    node: Any,
    prefix: str,
    srcpath: str,
    destpath: str,
    request: Request | None = None,
    openresty_file: str | None = None,
) -> AsyncGenerator[str, None]:
    """Stream install_openresty: phase 1 = Ansible copy/decompress, phase 2 = SSH build."""
    extravars = {"prefix": prefix, "srcpath": srcpath, "destpath": destpath}
    if openresty_file:
        extravars["openresty_file"] = openresty_file
    ssh_proc: asyncio.subprocess.Process | None = None

    try:
        yield f"data: {json.dumps({'line': '阶段 1/2: 传输文件并解压...', 'percent': 0})}\n\n"
        ansible_rc = -1
        ansible_port = resolve_ssh_port(node)
        async for event in _run_ansible_stream(ansible_svc, ip=node.ip, tag="install_openresty_copy", extravars=extravars, ssh_port=ansible_port):
            import json as _json
            try:
                ev_data = _json.loads(event.removeprefix("data: ").removesuffix("\n\n"))
                if '"rc"' in event and '"status"' in event:
                    ansible_rc = ev_data.get("rc", -1)
            except Exception:
                pass
            if '"rc"' in event and '"line"' not in event:
                continue
            if '"percent"' in event:
                import re
                event = re.sub(r', "percent": \d+', '', event)
            yield event

        if ansible_rc != 0:
            yield f"data: {json.dumps({'line': f'❌ Ansible 传输/解压失败 (rc={ansible_rc})', 'percent': 100})}\n\n"
            yield f"data: {json.dumps({'rc': ansible_rc, 'status': 'failed', 'percent': 100})}\n\n"
            return

        build_dir = f"{destpath}soft/install-edge/"
        build_cmd = (
            f"source /etc/profile; "
            f"cd {build_dir} || {{ echo '❌ cd {build_dir} 失败'; exit 1; }} && "
            f"trap 'kill -- -\\$\\$ 2>/dev/null; exit' EXIT; "
            f"./install-edge.sh {prefix}; "
            f"wait"
        )
        ssh_user = get_ssh_user(node.ip)
        ssh_password = get_ssh_password(node.ip)
        ssh_port = resolve_ssh_port(node)

        _ssh_result: list[int] = []

        async def _stream_ssh(cmd_parts: list[str], env_extra: dict[str, str] | None = None) -> AsyncGenerator[str, None]:
            """Run cmd via subprocess and yield stdout as SSE lines, storing rc in _ssh_result.

            env_extra 叠加注入子进程环境（如 SSHPASS），不污染父进程全局环境（M21）。
            """
            proc = await asyncio.create_subprocess_exec(
                *cmd_parts,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env={**os.environ, **env_extra} if env_extra else None,
            )
            nonlocal ssh_proc
            ssh_proc = proc
            _install_proc_registry[node.id] = proc

            while True:
                if request is not None:
                    try:
                        if await request.is_disconnected():
                            _ssh_result.append(-1)
                            return
                    except RuntimeError:
                        pass
                try:
                    line_bytes = await asyncio.wait_for(proc.stdout.readline(), timeout=2.0)
                except asyncio.TimeoutError:
                    continue
                if not line_bytes:
                    break
                raw = line_bytes.decode("utf-8", errors="replace").rstrip()
                if raw:
                    yield f"data: {json.dumps({'line': raw})}\n\n"

            stderr_bytes, _ = await proc.communicate()
            stderr_text = stderr_bytes.decode("utf-8", errors="replace").strip() if stderr_bytes else ""
            proc_rc = await proc.wait()
            _install_proc_registry.pop(node.id, None)
            _ssh_result.append(proc_rc)
            nonlocal ssh_err
            ssh_err = stderr_text

        try:
            # Round 1: key-based SSH
            cmd_parts = _build_ssh_cmd(node.ip, ssh_user, build_cmd, port=ssh_port)
            yield f"data: {json.dumps({'line': f'$ {shlex.join(cmd_parts)}', 'percent': 40})}\n\n"
            yield f"data: {json.dumps({'line': '阶段 2/2: 执行 install-edge.sh（实时编译输出）...', 'percent': 40})}\n\n"
            rc = -1
            ssh_err = ""
            _ssh_result.clear()
            async for event in _stream_ssh(cmd_parts):
                yield event
            rc = _ssh_result[0] if _ssh_result else -1

            # Round 2: password fallback if needed
            needs_fallback = (
                rc != 0
                and ssh_password
                and _sshpass_available()
                and (rc == 255 or "Permission denied" in ssh_err or "Authentication failed" in ssh_err)
            )
            if needs_fallback:
                yield f"data: {json.dumps({'line': '免密登录失败，正在尝试密码认证...', 'percent': 40})}\n\n"
                cmd_parts = _build_ssh_cmd(node.ip, ssh_user, build_cmd, password=ssh_password, port=ssh_port)
                yield f"data: {json.dumps({'line': f'$ {shlex.join(cmd_parts)}', 'percent': 40})}\n\n"
                _ssh_result.clear()
                async for event in _stream_ssh(cmd_parts, {"SSHPASS": ssh_password or ""}):
                    yield event
                rc = _ssh_result[0] if _ssh_result else -1

            status_label = "success" if rc == 0 else "failed"
            yield f"data: {json.dumps({'line': f'✅ install-edge.sh 完成 (rc=0)' if rc == 0 else f'❌ install-edge.sh 失败 (rc={rc})', 'percent': 100})}\n\n"
            yield f"data: {json.dumps({'rc': rc, 'status': status_label, 'percent': 100})}\n\n"
        except FileNotFoundError:
            yield f"data: {json.dumps({'line': '❌ SSH 客户端未安装，无法执行远程编译', 'percent': 100})}\n\n"
            yield f"data: {json.dumps({'rc': -1, 'status': 'failed', 'percent': 100})}\n\n"
    except GeneratorExit:
        _install_proc_registry.pop(node.id, None)
        if ssh_proc is not None and ssh_proc.returncode is None:
            try:
                ssh_proc.terminate()
                await asyncio.wait_for(ssh_proc.wait(), timeout=3.0)
            except (asyncio.TimeoutError, ProcessLookupError):
                try:
                    ssh_proc.kill()
                    await ssh_proc.wait()
                except ProcessLookupError:
                    pass
        raise

async def _ssh_run(ip: str, cmd: str, ssh_user: str = "jboss", port: int | None = None) -> tuple[int, str, str]:
    """Run a command on remote node via SSH with password fallback, return (rc, stdout, stderr)."""
    password = get_ssh_password(ip)
    return await _run_ssh_with_fallback(ip, ssh_user, cmd, password=password, port=port)


# ── Router A: install-openresty + cancel-install ─────────────────────

from app.core.deps import require_permission

install_openresty_router = APIRouter(prefix="/clusters", tags=["clusters-install-openresty"], dependencies=[Depends(require_permission('clusters'))])


@install_openresty_router.get("/{cluster_id}/nodes/openresty-files")
async def list_openresty_files_endpoint(cluster_id: int):
    """List available OpenResty installation packages in the soft directory."""
    from app.services.ansible_service import PRIVATE_DATA_DIR
    soft_dir = os.path.join(PRIVATE_DATA_DIR, "soft")
    files = list_openresty_files(soft_dir)
    return {"files": files}


@install_openresty_router.post("/{cluster_id}/nodes/{node_id}/install-openresty")
async def install_openresty_stream(
    cluster_id: int, node_id: int,
    body: InstallOpenrestyRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Install OpenResty on a target node via ansible + SSH, streaming real-time logs."""
    node = await edge_sync.verify_node(db, cluster_id, node_id)
    from app.services.ansible_service import PRIVATE_DATA_DIR
    prefix = node.openresty_path or body.prefix
    srcpath = f"{PRIVATE_DATA_DIR}/soft"
    destpath = str(Path(prefix).parent) + "/"
    await db.commit()  # 落审计骨架 + 释放写锁（#29：流内 ansible 期间不再持事务）
    return StreamingResponse(
        _install_openresty_stream(_ansible_service, node, prefix, srcpath, destpath, request, openresty_file=body.openresty_file),
        media_type="text/event-stream",
    )


@install_openresty_router.post("/{cluster_id}/nodes/{node_id}/cancel-install")
async def cancel_install(
    cluster_id: int, node_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Cancel install-openresty: kill SSH process, verify remote, pkill if still alive."""
    node = await edge_sync.verify_node(db, cluster_id, node_id)
    steps: list[dict] = []
    ssh_user = get_ssh_user(node.ip)
    ssh_port = resolve_ssh_port(node)
    await db.commit()  # 落审计骨架 + 释放写锁（#29：SSH 清理期间不再持事务）

    proc = _install_proc_registry.get(node_id)

    if proc is None or proc.returncode is not None:
        steps.append({
            "command": "检查安装进程",
            "status": "skipped",
            "stdout": "未找到运行中的安装进程，可能已完成",
            "stderr": "",
        })
        return {"status": "skipped", "steps": steps}

    pid = proc.pid
    try:
        proc.terminate()
        steps.append({
            "command": f"kill -TERM {pid}",
            "status": "success",
            "stdout": f"已发送 SIGTERM 到 SSH 进程 (PID {pid})",
            "stderr": "",
        })
        await asyncio.wait_for(proc.wait(), timeout=3.0)
    except asyncio.TimeoutError:
        steps[-1]["status"] = "partial"
        steps[-1]["stdout"] += "\nSIGTERM 超时，发送 SIGKILL"
        try:
            proc.kill()
            await proc.wait()
            steps[-1]["stdout"] += "\nSIGKILL 已发送，进程已终止"
        except ProcessLookupError:
            steps[-1]["stdout"] += "\n进程已不存在"
    except ProcessLookupError:
        steps[-1] = {
            "command": f"kill -TERM {pid}",
            "status": "failed",
            "stdout": f"进程 (PID {pid}) 已不存在",
            "stderr": "",
        }

    _install_proc_registry.pop(node_id, None)

    rc, ps_stdout, ps_stderr = await _ssh_run(node.ip, "ps aux | grep install-edge.sh", ssh_user=ssh_user, port=ssh_port)
    ps_lines = [l for l in ps_stdout.split("\n") if "grep" not in l and l.strip()]
    ps_output = "\n".join(ps_lines)

    steps.append({
        "command": f"ssh {ssh_user}@{node.ip} \"ps aux | grep install-edge.sh\"",
        "status": "success",
        "stdout": ps_output or "（无输出，进程已死）",
        "stderr": ps_stderr,
    })

    if any("install-edge.sh" in l for l in ps_lines):
        rc2, pkill_stdout, pkill_stderr = await _ssh_run(node.ip, "pkill -f install-edge.sh", ssh_user=ssh_user, port=ssh_port)
        steps.append({
            "command": f"ssh {ssh_user}@{node.ip} \"pkill -f install-edge.sh\"",
            "status": "success" if rc2 == 0 else "failed",
            "stdout": pkill_stdout or "（无输出）",
            "stderr": pkill_stderr,
        })
        _, ps2_stdout, _ = await _ssh_run(node.ip, "ps aux | grep install-edge.sh", ssh_user=ssh_user, port=ssh_port)
        ps2_lines = [l for l in ps2_stdout.split("\n") if "grep" not in l and l.strip()]
        steps.append({
            "command": f"ssh {ssh_user}@{node.ip} \"ps aux | grep install-edge.sh\"（验证）",
            "status": "success",
            "stdout": "\n".join(ps2_lines) or "（无输出，进程已彻底清除）",
            "stderr": "",
        })
    else:
        steps.append({
            "command": "pkill -f install-edge.sh",
            "status": "skipped",
            "stdout": "进程已确认停止，无需强制清理",
            "stderr": "",
        })

    return {"status": "success", "steps": steps}


# ── Router B: install-edge / upgrade edge / pack management ────────────

install_edge_router = APIRouter(prefix="/clusters", tags=["clusters-install-edge"], dependencies=[Depends(require_permission('clusters'))])


@install_edge_router.post("/{cluster_id}/nodes/{node_id}/associate-new-openresty")
async def associate_new_openresty_stream(
    cluster_id: int, node_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Associate an existing Edge instance with a new OpenResty installation.
    
    The node's openresty_path must already be updated to point to the new
    OpenResty before calling this endpoint. Ansible runs manager upgrade + init.
    """
    node = await edge_sync.verify_node(db, cluster_id, node_id)
    prefix = node.openresty_path
    if not prefix:
        raise HTTPException(status_code=422, detail="节点 Nginx安装路径为空，请先编辑节点")
    extravars = {"prefix": prefix, "edge_target": node.edge_path}
    await db.commit()  # 落审计骨架 + 释放写锁（#29：流内 ansible 期间不再持事务）
    return StreamingResponse(
        _run_ansible_stream(_ansible_service, ip=node.ip, tag="upgrade_openresty", extravars=extravars, ssh_port=resolve_ssh_port(node)),
        media_type="text/event-stream",
    )


@install_edge_router.get("/{cluster_id}/nodes/{node_id}/edge-pack-list")
async def edge_pack_list(
    cluster_id: int, node_id: int,
    db: AsyncSession = Depends(get_db),
):
    """List available edge version packs on the target node via ansible."""
    from app.api.v1.cluster_edge_env import _node_route_fields

    node = await edge_sync.verify_node(db, cluster_id, node_id)
    # 节点执行路径：发起 ansible 之前取一次（与注入同源，ansible 腿语义）。
    route_fields = _node_route_fields(node.ip)
    try:
        result = await _ansible_service.generic_run(
            ip=node.ip, tag="edge_pack_list",
            extravars={"edge_target": node.edge_path},
        )
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"节点 {node.ip} 连接失败: {str(e)}")

    stdout = result.get("shell_stdout") or ""
    return {"versions": _parse_pack_versions(stdout), **route_fields}


@install_edge_router.get("/{cluster_id}/nodes/edge-pack-files")
async def list_edge_pack_files_endpoint(cluster_id: int):
    """List available Edge pack files in the soft directory."""
    from app.services.ansible_service import PRIVATE_DATA_DIR
    soft_dir = os.path.join(PRIVATE_DATA_DIR, "soft")
    files = list_edge_pack_files(soft_dir)
    return {"files": files}


@install_edge_router.post("/{cluster_id}/nodes/{node_id}/edge-pack-add")
async def edge_pack_add_stream(
    cluster_id: int, node_id: int,
    body: EdgePackAddRequest,
    db: AsyncSession = Depends(get_db),
):
    """Add an edge version pack to the target node: copy file + manager pack-add."""
    from app.services.ansible_service import PRIVATE_DATA_DIR
    node = await edge_sync.verify_node(db, cluster_id, node_id)
    prefix = node.openresty_path
    srcpath = f"{PRIVATE_DATA_DIR}/soft"
    destpath = str(Path(prefix).parent) + "/"
    extravars = {
        "srcpath": srcpath, "destpath": destpath,
        "pack_file": body.pack_file, "prefix": prefix,
    }
    await db.commit()  # 落审计骨架 + 释放写锁（#29：流内 ansible 期间不再持事务）
    return StreamingResponse(
        _run_ansible_stream(_ansible_service, ip=node.ip, tag="edge_pack_add", extravars=extravars, ssh_port=resolve_ssh_port(node)),
        media_type="text/event-stream",
    )


@install_edge_router.post("/{cluster_id}/nodes/{node_id}/edge-pack-rebase")
async def edge_pack_rebase_stream(
    cluster_id: int, node_id: int,
    body: EdgePackRebaseRequest,
    db: AsyncSession = Depends(get_db),
):
    """Switch edge version: pack-rebase + init + reload."""
    node = await edge_sync.verify_node(db, cluster_id, node_id)
    extravars = {"edge_target": node.edge_path, "version": body.version}
    await db.commit()  # 落审计骨架 + 释放写锁（#29：流内 ansible 期间不再持事务）
    return StreamingResponse(
        _run_ansible_stream(_ansible_service, ip=node.ip, tag="edge_pack_rebase", extravars=extravars, ssh_port=resolve_ssh_port(node)),
        media_type="text/event-stream",
    )


@install_edge_router.post("/{cluster_id}/nodes/{node_id}/install-edge")
async def install_edge_stream(
    cluster_id: int, node_id: int,
    body: InstallEdgeRequest,
    db: AsyncSession = Depends(get_db),
):
    """Install Edge service on a target node via ansible, streaming real-time logs via SSE."""
    node = await edge_sync.verify_node(db, cluster_id, node_id)
    prefix = node.openresty_path or body.prefix
    extravars = {"prefix": prefix, "edge_target": node.edge_path}
    await db.commit()  # 落审计骨架 + 释放写锁（#29：流内 ansible 期间不再持事务）
    return StreamingResponse(
        _run_ansible_stream(_ansible_service, ip=node.ip, tag="install_edge", extravars=extravars, ssh_port=resolve_ssh_port(node)),
        media_type="text/event-stream",
    )
