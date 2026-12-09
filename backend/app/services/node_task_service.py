"""Node operation task execution engine.

Drives persistent async tasks (install/start/stop/...) created via the
node-task-center API. Design decisions (openspec/changes/node-operation-task-center):

- Holds the shared ``AnsibleRunnerService`` singleton so the max_playbooks
  semaphore stays a process-wide limit (V1/V6). When constructed for tests,
  ``_ansible=None`` and an injected ``executor`` replaces real ansible calls.
- Per-node mutex: a node never runs two task items concurrently (V-1, design D2).
- Cancel: sets a per-task asyncio.Event; the executor is expected to observe
  it (run_playbook wraps it into ansible's cancel_callback, V2).
- ``_running`` holds strong Task references so asyncio does not GC them.
"""

import asyncio
import json
import logging
import queue as _queue
import re
import shlex
import threading
from datetime import datetime
from pathlib import Path
from typing import Any, Awaitable, Callable

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.cluster import Node
from app.models.node_task import NodeTask, NodeTaskItem
from app.services import task_log_store
from app.services.ansible_service import (
    resolve_ssh_port,  # noqa: F401 — P2① 守卫已下沉至 run_playbook 出口，旧名保留供本模块与既有测试引用
    _ansible_false_success_error,
    classify_ansible_failure,
)
from app.config.script_upload import TASK_SCRIPTS_DIR

logger = logging.getLogger(__name__)

# 终态判定（D6）：只有终态任务可重试。与删除端点共用同一集合语义。
TERMINAL_STATUSES = {"success", "failed", "partial", "cancelled"}
RETRY_NOT_TERMINAL_MESSAGE = "任务仍在执行中，请先取消或等待结束"
RETRY_INVALID_NODES_MESSAGE = "指定的节点不属于该任务"

NodeExecutor = Callable[[int, NodeTaskItem, dict, asyncio.Event | None, Callable[[dict], None]], Awaitable[dict]]


class NodeTaskService:
    def __init__(
        self,
        _ansible: Any = None,
        executor: NodeExecutor | None = None,
        semaphore: asyncio.Semaphore | None = None,
        db_factory: Callable[[], Any] | None = None,
    ):
        self._ansible = _ansible
        self._executor = executor or self._execute_node
        self._db_factory = db_factory
        # Default semaphore: reuse the shared AnsibleRunnerService's semaphore.
        # (V1) When no ansible instance is provided (tests), default to a
        # per-instance semaphore of size 5 so tests remain meaningful.
        if semaphore is None:
            if _ansible is not None and hasattr(_ansible, "_semaphore"):
                semaphore = _ansible._semaphore
            else:
                semaphore = asyncio.Semaphore(5)
        assert semaphore is not None
        self._semaphore: asyncio.Semaphore = semaphore
        self._node_locks: dict[int, asyncio.Lock] = {}
        self._cancel_flags: dict[int, asyncio.Event] = {}
        self._running: dict[int, asyncio.Task] = {}
        # SSE fan-out; queue.Queue because on_log runs on ansible worker threads
        self._subscribers: dict[int, set[_queue.Queue]] = {}
        self._closed = False

    # ── public API ──────────────────────────────────────────────

    async def _assert_no_duplicate_inflight(
        self,
        db: AsyncSession,
        cluster_id: int,
        task_type: str,
        node_ids: list[int],
        params: dict | None,
    ) -> None:
        """Reject creating an in-flight task with the same params (B2)."""
        stmt = select(NodeTask.id).where(
            NodeTask.cluster_id == cluster_id,
            NodeTask.task_type == task_type,
            NodeTask.status.in_(["pending", "running"]),
        )
        task_ids = (await db.execute(stmt)).scalars().all()
        if not task_ids:
            return
        items = (
            await db.execute(
                select(NodeTaskItem.node_id).where(NodeTaskItem.task_id.in_(task_ids))
            )
        ).scalars().all()
        existing_node_ids = set(items)
        same_params = False
        for tid in task_ids:
            task = await db.get(NodeTask, tid)
            if task is not None and task.get_params() == (params or {}):
                same_params = True
                break
        if existing_node_ids and existing_node_ids == set(node_ids) and same_params:
            raise ValueError("相同参数的节点任务已存在，请勿重复创建")

    async def create_task(
        self,
        db: AsyncSession,
        cluster_id: int,
        task_type: str,
        node_ids: list[int],
        params: dict | None = None,
        node_snapshots: dict[int, tuple[str, str | None]] | None = None,
        created_by: int | None = None,
    ) -> NodeTask:
        """Persist a new task (pending) with node items and start execution."""
        await self._assert_no_duplicate_inflight(db, cluster_id, task_type, node_ids, params)
        task = NodeTask(
            cluster_id=cluster_id,
            task_type=task_type,
            status="pending",
            total_nodes=len(node_ids),
        )
        task.set_params(params or {})
        if created_by is not None:
            task.created_by = created_by
        db.add(task)
        await db.flush()

        created_items: list[NodeTaskItem] = []
        for node_id in node_ids:
            ip, node_name = (node_snapshots or {}).get(node_id, (str(node_id), None))
            item = NodeTaskItem(
                task_id=task.id,
                node_id=node_id,
                ip=ip,
                node_name=node_name,
                status="pending",
            )
            item.set_logs([])
            db.add(item)
            created_items.append(item)
        await db.flush()
        # 创建即一致（D2）：total_nodes 取子项数，禁止与子项漂移
        self._recompute_stats(task, created_items)
        await db.commit()

        self._cancel_flags[task.id] = asyncio.Event()
        self._running[task.id] = asyncio.create_task(self._execute(task.id))
        return task

    async def wait_completed(self, task_id: int, timeout: float = 30.0) -> None:
        """Wait until the background task finishes (bounded by timeout)."""
        task = self._running.get(task_id)
        if task is None:
            return
        await asyncio.wait_for(asyncio.shield(task), timeout=timeout)

    async def cancel_task(self, task_id: int, db: Any = None) -> None:
        """置取消标志并持久化「取消已请求」（幂等：重复取消不覆盖首次时间）。

        持久化的意义：内存 Event 在刷新页面/重启后端后消失，「取消中」状态
        必须能从库里读回（D3）。

        终态任务（success/failed/partial/cancelled）取消是**幂等无副作用**的：
        不写 ``cancel_requested_at``（否则列表会给已结束任务挂「取消中」），
        也不置取消标志、不广播。

        ``db``: 请求作用域会话（端点注入）。审计骨架已在该会话 flush 并持
        SQLite 写锁，自建第二会话会自锁超时（"database is locked"，AGENTS #29）。
        """
        if not await self._is_active_task(task_id, db):
            return
        flag = self._cancel_flags.get(task_id)
        if flag is not None:
            flag.set()
        requested_at = await self._mark_cancel_requested(task_id, db)
        self._broadcast(task_id, {
            "type": "task_update", "task_id": task_id,
            "cancel_requested": True,
            "cancel_requested_at": requested_at.isoformat() if requested_at else None,
        })

    async def _is_active_task(self, task_id: int, db: Any = None) -> bool:
        """任务存在且未终态 → 才需要取消（终态/不存在一律幂等放过）。"""
        session_factory = self._db_factory or self._default_session_factory
        if db is not None:
            return await self._is_active_task_on(task_id, db)
        async with session_factory() as owned_db:
            return await self._is_active_task_on(task_id, owned_db)

    @staticmethod
    async def _is_active_task_on(task_id: int, db: Any) -> bool:
        task = await db.get(NodeTask, task_id)
        return task is not None and task.status not in TERMINAL_STATUSES

    async def _mark_cancel_requested(self, task_id: int, db: Any = None) -> datetime | None:
        """写 ``cancel_requested_at``（已有值不改），返回库中当前值。"""
        session_factory = self._db_factory or self._default_session_factory
        if db is not None:
            return await self._mark_cancel_requested_on(task_id, db)
        async with session_factory() as owned_db:
            return await self._mark_cancel_requested_on(task_id, owned_db)

    @staticmethod
    async def _mark_cancel_requested_on(task_id: int, db: Any) -> datetime | None:
        task = await db.get(NodeTask, task_id)
        if task is None:
            return None
        if task.cancel_requested_at is None:
            task.cancel_requested_at = datetime.utcnow()
            await db.commit()
        return task.cancel_requested_at

    async def retry_task(self, task_id: int, node_ids: list[int] | None = None, db: Any = None) -> None:
        """Reset failed/cancelled items to pending and re-execute them.

        ``db``: 请求作用域会话（端点注入）。必须贯穿使用——audit 骨架已在该
        会话上 flush 并持有 SQLite 写锁，reset 若走第二个会话会被阻塞至
        busy_timeout 超时（"database is locked" → 500）。

        前置校验（D6，与端点层有意冗余）：任务必须处于终态，``node_ids``
        必须全部是该任务的实际子项——否则运行中任务会被再起一个执行体覆盖
        ``self._running``，而无效 node_ids 会静默无操作。
        """
        await self._assert_retryable(task_id, node_ids, db)
        await self._reset_failed_items(task_id, node_ids, db=db)
        # 取消态必须整体换新：只 clear() 旧 Event 不够——若 _cancel_flags 里
        # 是上次取消留下的**已置位**对象（或该键根本不存在），新一次执行会在
        # 起跑瞬间被判「已取消」。故替换为新 Event（_execute 在其开头读取）。
        self._cancel_flags[task_id] = asyncio.Event()
        # 前端据 cancel_requested 显示「取消中」；重试后必须广播清除，
        # 否则界面一直挂着上一次的取消标记（库侧已在 reset 里清空）。
        self._broadcast(task_id, {
            "type": "task_update", "task_id": task_id, "cancel_requested": False,
        })
        self._running[task_id] = asyncio.create_task(self._execute(task_id))

    async def _assert_retryable(self, task_id: int, node_ids: list[int] | None, db: Any = None) -> None:
        """重试前置校验（service 层）：非终态 → ValueError，无效节点 → ValueError。"""
        session_factory = self._db_factory or self._default_session_factory
        if db is None:
            async with session_factory() as owned_db:
                await self._assert_retryable_on(task_id, node_ids, owned_db)
            return
        await self._assert_retryable_on(task_id, node_ids, db)

    @staticmethod
    async def _assert_retryable_on(task_id: int, node_ids: list[int] | None, db: Any) -> None:
        task = await db.get(NodeTask, task_id)
        if task is None:
            raise ValueError("任务不存在")
        if task.status not in TERMINAL_STATUSES:
            raise ValueError(RETRY_NOT_TERMINAL_MESSAGE)
        if node_ids is None:
            return
        existing = set(
            (
                await db.execute(
                    select(NodeTaskItem.node_id).where(NodeTaskItem.task_id == task_id)
                )
            ).scalars().all()
        )
        invalid = [nid for nid in node_ids if nid not in existing]
        if invalid:
            ids = "、".join(str(i) for i in invalid)
            raise ValueError(f"{RETRY_INVALID_NODES_MESSAGE}：{ids}")

    def shutdown_sync(self) -> None:
        """Cancel running tasks (called by tests / lifespan shutdown)."""
        self._closed = True
        for task in self._running.values():
            task.cancel()

    # ── SSE broadcast (thread-safe; on_log runs on ansible worker threads) ──

    def subscribe(self, task_id: int) -> _queue.Queue:
        q: _queue.Queue = _queue.Queue(maxsize=1000)
        self._subscribers.setdefault(task_id, set()).add(q)
        return q

    def unsubscribe(self, task_id: int, q: _queue.Queue) -> None:
        subs = self._subscribers.get(task_id)
        if subs is not None:
            subs.discard(q)
            if not subs:
                self._subscribers.pop(task_id, None)

    def _broadcast(self, task_id: int, event: dict) -> None:
        for q in list(self._subscribers.get(task_id, ())):
            try:
                q.put_nowait(event)
            except _queue.Full:
                try:
                    q.get_nowait()
                    q.put_nowait(event)
                except _queue.Empty:
                    pass

    # ── internals ───────────────────────────────────────────────

    async def _execute(self, task_id: int) -> None:
        session_factory = self._db_factory or self._default_session_factory
        cancel_flag = self._cancel_flags.get(task_id)
        try:
            async with session_factory() as db:
                task = await db.get(NodeTask, task_id)
                if task is None:
                    return
                task.status = "running"
                task.started_at = datetime.utcnow()
                await db.commit()
                self._broadcast(task_id, {"type": "task_update", "task_id": task_id, "status": "running"})

                items = (
                    await db.execute(
                        select(NodeTaskItem)
                        .where(NodeTaskItem.task_id == task_id)
                        .order_by(NodeTaskItem.id)
                    )
                ).scalars().all()
                params = task.get_params()

                pending_items = [i for i in items if i.status == "pending"]

                if not pending_items:
                    await self._finalize_task(db, task, items)
                    return

                # Batch execution for distribute_file: run_playbook once with all IPs
                if task.task_type == "distribute_file":
                    await self._execute_distribute_batch(db, task, pending_items, params, cancel_flag)
                    db.expire_all()
                    items = (
                        await db.execute(
                            select(NodeTaskItem)
                            .where(NodeTaskItem.task_id == task_id)
                            .order_by(NodeTaskItem.id)
                            .execution_options(populate_existing=True)
                        )
                    ).scalars().all()
                    await self._finalize_task(db, task, items)
                    return

                async def run_one(item: NodeTaskItem) -> str:
                    if self._closed or (cancel_flag is not None and cancel_flag.is_set()):
                        return "skipped"
                    # Each node gets its own session: async sessions are not
                    # safe for concurrent writes from gather().
                    async with session_factory() as item_db:
                        fresh = await item_db.get(NodeTaskItem, item.id)
                        try:
                            return await self._run_item(item_db, fresh, params, cancel_flag)
                        except Exception as e:  # noqa: BLE001 - engine must not die on node failure
                            logger.exception("task %s node %s failed: %s", task_id, item.node_id, e)
                            fresh.status = "failed"
                            # 异常兜底（openspec node-task-ux-optimization 1.3）：
                            # executor 抛异常时没有 stderr 可落，前端将只看到「失败」无原因；
                            # 这里补中文原因，保证「stderr 与 failure_reason 同时为空」的失败子项不存在。
                            fresh.failure_reason = f"节点 {fresh.ip} 执行异常：{e}"[:500]
                            await item_db.commit()
                            return "failed"

                # Concurrent node execution: distinct nodes run in parallel up to
                # the semaphore; the same node never runs two items at once
                # (per-node lock inside _run_item).
                await asyncio.gather(*(run_one(i) for i in pending_items))

                db.expire_all()
                items = (
                    await db.execute(
                        select(NodeTaskItem)
                        .where(NodeTaskItem.task_id == task_id)
                        .order_by(NodeTaskItem.id)
                        .execution_options(populate_existing=True)
                    )
                ).scalars().all()
                await self._finalize_task(db, task, items)
        except asyncio.CancelledError:
            async with session_factory() as db:
                task = await db.get(NodeTask, task_id)
                if task is not None:
                    task.status = "failed"
                    task.finished_at = datetime.utcnow()
                    await db.commit()
            raise
        finally:
            self._running.pop(task_id, None)

    async def _run_item(
        self,
        db: AsyncSession,
        item: NodeTaskItem,
        params: dict,
        cancel_flag: asyncio.Event | None,
    ) -> str:
        lock = self._node_locks.setdefault(item.node_id, asyncio.Lock())
        async with lock:
            if self._closed or (cancel_flag is not None and cancel_flag.is_set()):
                item.status = "skipped"
                await db.commit()
                return "skipped"

            async with self._semaphore:
                if self._closed or (cancel_flag is not None and cancel_flag.is_set()):
                    item.status = "skipped"
                    await db.commit()
                    return "skipped"

                item.status = "running"
                item.started_at = datetime.utcnow()
                await db.commit()
                self._broadcast(item.task_id, {
                    "type": "node_update", "task_id": item.task_id,
                    "node_id": item.node_id, "status": "running",
                })

                tail_chunks: list[str] = []
                line_count = 0
                tail_lock = threading.Lock()

                def on_log(event: dict) -> None:
                    nonlocal line_count
                    line = event.get("stdout", "") if isinstance(event, dict) else str(event)
                    if not line:
                        return
                    # 只累计实际落盘的行数（超过 MAX_LOG_LINES 的丢弃，D10）
                    saved = task_log_store.append_line(item.task_id, item.node_id, line)
                    with tail_lock:
                        tail_chunks.append(line)
                        line_count += saved
                    self._broadcast(item.task_id, {
                        "type": "log_line", "task_id": item.task_id,
                        "node_id": item.node_id, "line": line,
                    })

                result = await self._executor(item.node_id, item, params, cancel_flag, on_log)

                rc = result.get("rc", -1)
                # Bug 3（任务 6 排查）：ansible 可能 rc==0 但 playbook 未实际执行
                # （节点不在 inventory → "no hosts matched"；或 UNREACHABLE/认证失败）。
                # 这类情况必须判为 failed，不得误报 success。
                if rc == 0:
                    false_success_err = _ansible_false_success_error(result, item.ip)
                    if false_success_err:
                        rc = -1
                        result = dict(result, rc=-1, status="failed", stderr=false_success_err)
                # 中文失败归因（openspec node-task-ux-optimization D1）：**不区分 rc**。
                # 旧守卫只在 rc==0 时判，导致 rc≠0 的真实失败（任务 #11：rc=4、stderr 空，
                # 真因 ssh connect timed out 只在 stdout 文本里）没有任何原因可展示。
                reason = None if rc == 0 else classify_ansible_failure(result, item.ip, rc=rc)
                with tail_lock:
                    tail_text = "".join(tail_chunks)
                item.rc = rc
                if line_count > 0:
                    item.log_file = str(task_log_store.log_path(item.task_id, item.node_id).relative_to(task_log_store.log_root()))
                item.log_line_count = line_count
                item.stdout_tail = task_log_store.tail_bytes(tail_text)
                item.stdout = result.get("stdout")
                item.stderr = result.get("stderr")
                # stderr 为空时回填归因文案：既有前端「原因/stderr」页签无需改动即可读到中文原因
                if reason and not str(item.stderr or "").strip():
                    item.stderr = reason
                item.failure_reason = reason
                item.command = result.get("command")
                # 取消语义（D3）：用户取消且本节点未成功 → cancelled（而非 failed）。
                # 这是「取消」与「失败」的语义分界，也让 _finalize_task 的
                # cancelled_nodes 计数不再恒为 0。已成功的节点不受取消影响。
                cancelled = cancel_flag is not None and cancel_flag.is_set()
                if cancelled and rc != 0:
                    item.status = "cancelled"
                    item.failure_reason = "任务已被取消，执行已中断"
                    if not str(item.stderr or "").strip():
                        item.stderr = item.failure_reason
                else:
                    item.status = "success" if rc == 0 else "failed"
                item.finished_at = datetime.utcnow()
                await db.commit()
                self._broadcast(item.task_id, {
                    "type": "node_update", "task_id": item.task_id,
                    "node_id": item.node_id, "status": item.status, "rc": rc,
                })
                return item.status

    async def _finalize_task(
        self, db: AsyncSession, task: NodeTask, items: list[NodeTaskItem]
    ) -> None:
        """收尾：先按子项重算全部统计，再按既有规则判定任务状态（D2）。

        cancelled 子项自本组起才真实存在（此前恒 0），必须纳入状态判定：
        否则「1 台完成 + 2 台被取消」会因 failed/skipped 均为 0 被判成 success，
        与规格「取消后主任务 cancelled（全部未完成）或 partial（部分已完成）」矛盾。
        """
        self._recompute_stats(task, items)
        task.finished_at = datetime.utcnow()

        unfinished_but_not_failed = task.skipped_nodes + task.cancelled_nodes
        if task.failed_nodes == 0 and unfinished_but_not_failed == 0:
            task.status = "success"
        elif task.success_nodes == 0 and task.failed_nodes == 0 and unfinished_but_not_failed > 0:
            task.status = "cancelled"
        elif task.failed_nodes > 0 and task.success_nodes == 0:
            task.status = "failed"
        else:
            task.status = "partial"
        await db.commit()
        self._broadcast(task.id, {
            "type": "task_update", "task_id": task.id,
            "status": task.status,
            "total_nodes": task.total_nodes,
            "success_nodes": task.success_nodes,
            "failed_nodes": task.failed_nodes,
            "skipped_nodes": task.skipped_nodes,
            "cancelled_nodes": task.cancelled_nodes,
        })
        self._broadcast(task.id, {"type": "done", "task_id": task.id})

    @staticmethod
    def _recompute_stats(task: NodeTask, items: list[NodeTaskItem]) -> None:
        """统计算法唯一实现（D2）：只改内存对象，不 commit。

        ``total_nodes`` 取子项数（创建时的入参长度会与子项漂移，实机出现过
        「2/1 成功」这类物理不可能的口径）；其余四列按子项 status 计数。
        """
        task.total_nodes = len(items)
        task.success_nodes = sum(1 for i in items if i.status == "success")
        task.failed_nodes = sum(1 for i in items if i.status == "failed")
        task.skipped_nodes = sum(1 for i in items if i.status == "skipped")
        task.cancelled_nodes = sum(1 for i in items if i.status == "cancelled")

    async def _reset_failed_items(self, task_id: int, node_ids: list[int] | None, db: Any = None) -> None:
        session_factory = self._db_factory or self._default_session_factory
        # db 贯穿（见 retry_task docstring）：仅在未提供请求会话时才自建
        if db is not None:
            await self._reset_failed_items_on(task_id, node_ids, db)
            return
        async with session_factory() as owned_db:
            await self._reset_failed_items_on(task_id, node_ids, owned_db)

    async def _reset_failed_items_on(self, task_id: int, node_ids: list[int] | None, db: Any) -> None:
        stmt = select(NodeTaskItem).where(NodeTaskItem.task_id == task_id)
        items = (await db.execute(stmt)).scalars().all()
        for item in items:
            if node_ids is None or item.node_id in node_ids:
                if item.status in ("failed", "cancelled", "skipped"):
                    prev_attempt = item.attempt or 0
                    # 证据保留（D6）：旧日志改名留档（旧失败原因追加到留档末尾），
                    # 活动日志重新从空开始——不再 reset_log 直接删掉上次的证据。
                    note = (
                        f"失败原因：{item.failure_reason}"
                        if item.failure_reason and str(item.failure_reason).strip()
                        else None
                    )
                    task_log_store.rotate_log(task_id, item.node_id, prev_attempt, trailing_note=note)
                    item.attempt = prev_attempt + 1
                    item.status = "pending"
                    item.rc = None
                    item.stdout = None
                    item.stderr = None
                    item.command = None
                    item.started_at = None
                    item.finished_at = None
                    item.set_logs([])
                    item.log_file = None
                    item.log_line_count = 0
                    item.stdout_tail = None
                    # failure_reason 属「当前尝试」字段，随本次重试清空（旧值已在留档日志里）
                    item.failure_reason = None
        # 重置后任务统计必须同步（D2）：否则重试前主表仍显示上一次的
        # failed/success 计数（累加口径残留）。
        task = await db.get(NodeTask, task_id)
        if task is not None:
            # 取消态随本次重试清除：否则列表仍给新一次执行挂「取消中」
            task.cancel_requested_at = None
            self._recompute_stats(task, items)
        await db.commit()

    @staticmethod
    def _default_session_factory():
        from app.core.database import AsyncSessionLocal
        return AsyncSessionLocal()

# ── production executor (injected in tests) ─────────────────

    async def _execute_node(
        self,
        node_id: int,
        item: NodeTaskItem,
        params: dict,
        cancel_event: asyncio.Event | None,
        on_log: Callable[[dict], None],
    ) -> dict:
        """Real executor: dispatch to AnsibleRunnerService by task_type.

        Node-derived params (prefix/ports/edge_target) are resolved from the
        node record when not provided in ``params``. Operations on the edge
        program (start/stop/reload/check/statistic) use ``node.edge_path``,
        matching the per-node endpoints; install tasks use
        ``node.openresty_path`` (the openresty install location).
        """
        task_type = await _task_type_of(item)
        node = await _resolve_node(item.task_id, node_id)
        if node is None:
            return {"rc": -1, "status": "failed", "stderr": f"节点 {item.ip} 已不存在"}

        if task_type in ("start", "stop", "reload", "check", "statistic"):
            prefix = params.get("prefix") or node.edge_path
        else:
            prefix = params.get("prefix") or node.openresty_path or node.edge_path
        ports = str(params.get("ports") or node.management_port or "")

        if task_type in ("start", "stop", "reload", "check"):
            if self._ansible is None:
                raise ValueError("NodeTaskService has no ansible instance")
            return await self._ansible.nginx_cmd(
                node.ip, task_type, prefix, ports,
                cancel_event=cancel_event, on_progress=on_log,
                ssh_port=resolve_ssh_port(node),
            )
        if task_type == "statistic":
            if self._ansible is None:
                raise ValueError("NodeTaskService has no ansible instance")
            return await self._ansible.statistic(
                node.ip, prefix, ports,
                cancel_event=cancel_event, on_progress=on_log,
                ssh_port=resolve_ssh_port(node),
            )

        if task_type == "software_check":
            # C2 修复：software_list 会拼进目标机 shell 命令行（playbook 与
            # SSH 降级两条路径的共同上游），必须先过白名单字符集校验。
            try:
                cmd_str = _validate_software_list(params.get("software_list"))
            except ValueError as e:
                return {"rc": -1, "status": "failed", "stderr": str(e)}
            return await self._software_check_node(node, cmd_str, on_log, cancel_event=cancel_event)

        if task_type == "cmd_exec":
            script_file = params.get("script_file")
            script_content_raw = params.get("script_content")
            if script_file or script_content_raw:
                # Script mode: content from inline param or migrated file
                if script_content_raw:
                    script_content = script_content_raw
                else:
                    from app.config.script_upload import TASK_SCRIPTS_DIR
                    script_path = TASK_SCRIPTS_DIR / str(item.task_id) / f"{script_file}.sh"
                    if not script_path.exists():
                        return {"rc": -1, "status": "failed", "stderr": f"脚本文件不存在: {script_file}"}
                    script_content = script_path.read_text(encoding="utf-8")
                if not script_content.strip():
                    return {"rc": -1, "status": "failed", "stderr": "脚本内容为空"}
                # M1 修复：脚本模式同样接入安全校验（此前完全未接，仅 cmd 模式有）。
                # 语义与 cmd 模式一致：security 缺省 blacklist，命中黑名单命令
                # （rm/mkfs/dd/shutdown/reboot/init/halt/poweroff）或白名单模式下
                # 不在白名单的命令 → 直接失败，不发起执行。systemctl/tar 等
                # 正常运维命令不受影响。
                security = params.get("security") or "blacklist"
                whitelist = _build_cmd_exec_whitelist(params.get("whitelist") or [])
                block_err = _validate_script_security(script_content, security, whitelist)
                if block_err:
                    return {"rc": -1, "status": "failed", "stderr": block_err}
                try:
                    timeout = int(params.get("timeout") or 30)
                except (TypeError, ValueError):
                    timeout = 30
                # Execute via SSH + base64 pipeline (no file on disk)
                from app.services.ansible_service import (
                    get_ssh_user, _run_ssh_with_fallback,
                    ssh_relay_note,
                )
                ssh_user = get_ssh_user(node.ip)
                ssh_port = resolve_ssh_port(node)
                import base64
                b64 = base64.b64encode(script_content.encode("utf-8")).decode()
                ssh_cmd = f"echo '{b64}' | base64 -d | bash"
                on_log({"stdout": f"$ [script] bash -c '<base64_encoded_script>'"})
                _note = ssh_relay_note(node.ip)
                if _note:
                    on_log({"stdout": _note})
                try:
                    rc, stdout, stderr = await asyncio.wait_for(
                        _run_ssh_with_fallback(
                            node.ip, ssh_user, ssh_cmd,
                            on_line=on_log, port=ssh_port,
                            cancel_event=cancel_event,
                        ),
                        timeout=timeout,
                    )
                except asyncio.TimeoutError:
                    return {"rc": -1, "status": "failed", "stderr": f"脚本执行超时（{timeout}s）"}
                return {
                    "rc": rc, "status": "success" if rc == 0 else "failed",
                    "stdout": stdout, "stderr": stderr,
                }
            # Normal cmd mode
            cmd = params.get("cmd") or ""
            if not cmd.strip():
                return {"rc": -1, "status": "failed", "stderr": "缺少 cmd 参数"}
            if self._ansible is None:
                raise ValueError("NodeTaskService has no ansible instance")
            security = params.get("security") or "blacklist"
            try:
                timeout = int(params.get("timeout") or 30)
            except (TypeError, ValueError):
                timeout = 30
            whitelist = _build_cmd_exec_whitelist(params.get("whitelist") or [])
            import base64

            ev = {
                "cmd_security": security,
                "cmd_timeout": timeout,
                "cmd_exec": base64.b64encode(cmd.encode()).decode(),
                "cmd_whitelist": base64.b64encode(whitelist.encode()).decode(),
            }
            result = await self._ansible.run_playbook(
                node.ip, "cmd_exec_run", ev,
                cancel_event=cancel_event, on_progress=on_log,
                job_timeout=timeout + 10,
                ssh_port=resolve_ssh_port(node),
            )
            return _cmd_exec_result_from_playbook(result)

        if task_type == "install_openresty":
            srcpath = f"{_SOFT_DIR()}"
            destpath = str(Path(prefix).parent) + "/"
            ev = {"prefix": prefix, "srcpath": srcpath, "destpath": destpath}
            openresty_file = params.get("openresty_file")
            if openresty_file:
                ev["openresty_file"] = openresty_file
            copy_result = await self._ansible.run_playbook(
                node.ip, "install_openresty_copy", ev,
                cancel_event=cancel_event,
                on_progress=on_log,
                job_timeout=600,
                ssh_port=resolve_ssh_port(node),
            )
            if copy_result.get("rc") != 0:
                return copy_result
            return await _install_openresty_ssh(node, prefix, on_log, cancel_event=cancel_event)

        edge_target = node.edge_path
        if task_type == "install_edge":
            ev = {"prefix": prefix, "edge_target": edge_target}
            return await self._ansible.run_playbook(
                node.ip, "install_edge", ev, cancel_event=cancel_event,
                on_progress=on_log, job_timeout=600,
            
                ssh_port=resolve_ssh_port(node),
            )
        if task_type == "associate_new_openresty":
            if not prefix:
                return {"rc": -1, "status": "failed", "stderr": "节点安装路径为空"}
            ev = {"prefix": prefix, "edge_target": edge_target}
            return await self._ansible.run_playbook(
                node.ip, "upgrade_openresty", ev, cancel_event=cancel_event,
                on_progress=on_log, job_timeout=600,
            
                ssh_port=resolve_ssh_port(node),
            )
        if task_type == "edge_pack_add":
            pack_file = params.get("pack_file")
            if not pack_file:
                return {"rc": -1, "status": "failed", "stderr": "缺少 pack_file 参数"}
            ev = {
                "srcpath": f"{_SOFT_DIR()}",
                "destpath": str(Path(prefix).parent) + "/",
                "pack_file": pack_file,
                "prefix": prefix,
            }
            return await self._ansible.run_playbook(
                node.ip, "edge_pack_add", ev, cancel_event=cancel_event,
                on_progress=on_log, job_timeout=600,
            
                ssh_port=resolve_ssh_port(node),
            )
        if task_type == "edge_pack_rebase":
            version = params.get("version")
            if not version:
                return {"rc": -1, "status": "failed", "stderr": "缺少 version 参数"}
            ev = {"edge_target": edge_target, "version": version}
            return await self._ansible.run_playbook(
                node.ip, "edge_pack_rebase", ev, cancel_event=cancel_event,
                on_progress=on_log, job_timeout=600,
            
                ssh_port=resolve_ssh_port(node),
            )
        if task_type == "edge_env_deploy":
            env_content = params.get("env_content")
            if env_content is None:
                return {"rc": -1, "status": "failed", "stderr": "缺少 env_content 参数"}
            ev = {"env_content": env_content, "destpath": edge_target}
            return await self._ansible.run_playbook(
                node.ip, "edge_init_env", ev, cancel_event=cancel_event,
                on_progress=on_log, job_timeout=120,
            
                ssh_port=resolve_ssh_port(node),
            )

        raise ValueError(f"unknown task type: {task_type}")

    async def _execute_distribute_batch(
        self,
        db: AsyncSession,
        task: NodeTask,
        items: list,
        params: dict,
        cancel_flag: asyncio.Event | None,
    ) -> None:
        """Execute distribute_file: run_playbook once with all IPs, then map results to items."""
        srcpath = params.get("srcpath", "")
        destpath = params.get("destpath", "")
        if not srcpath or not destpath:
            for item in items:
                item.status = "failed"
                item.rc = -1
                item.stderr = "缺少 srcpath 或 destpath 参数"
                item.finished_at = datetime.utcnow()
            await db.commit()
            for item in items:
                self._broadcast(task.id, {
                    "type": "node_update", "task_id": task.id,
                    "node_id": item.node_id, "status": item.status, "rc": item.rc,
                })
            return

        # Resolve the actual file path from srcpath (format: "temp/{upload_id}" → "task-scripts/{task_id}/{upload_id}")
        task_script_dir = TASK_SCRIPTS_DIR / str(task.id)
        file_name = srcpath.split("/")[-1]
        actual_src = task_script_dir / file_name
        if not actual_src.exists():
            for item in items:
                item.status = "failed"
                item.rc = -1
                item.stderr = f"文件不存在: {file_name}"
                item.finished_at = datetime.utcnow()
            await db.commit()
            for item in items:
                self._broadcast(task.id, {
                    "type": "node_update", "task_id": task.id,
                    "node_id": item.node_id, "status": item.status, "rc": item.rc,
                })
            return

        # Build comma-separated IPs. srcpath/destpath repeat per node: the edge
        # role zips ips/src/dest with with_together (zip truncates to the
        # shortest list) and matches each host via
        # when: inventory_hostname == item.0 — single-element src/dest would
        # deliver the file to the first node only.
        ips = ",".join(item.ip for item in items)
        src_per_node = ",".join([str(actual_src)] * len(items))
        # 落地名：优先原始文件名（srcfilename，用户上传时的名字），只取 basename
        # 杜绝目标端路径穿越；缺失/净化为空时回退存储名（UUID，兼容旧任务）。
        # dest 精确到文件路径（而非目录），使节点上文件名 = 原始文件名。
        raw_name = str(params.get("srcfilename") or "").replace("\\", "/")
        landing_name = Path(raw_name).name
        if not landing_name or landing_name in (".", ".."):
            landing_name = file_name
        if not destpath.endswith("/"):
            destpath += "/"
        dest_full = f"{destpath}{landing_name}"
        dest_per_node = ",".join([dest_full] * len(items))
        ev = {"ips": ips, "srcpath": src_per_node, "destpath": dest_per_node}

        # 日志按节点路由（node-task-ux-review §11.5）：批量输出行的归属判定与
        # _parse_distribute_results 的 [ip] 前缀语义完全同口径。
        ip_to_node_id = {item.ip: item.node_id for item in items}
        current_ip: str | None = None

        def _on_log(event: dict) -> None:
            nonlocal current_ip
            line = event.get("stdout", "") if isinstance(event, dict) else str(event)
            if not line:
                return
            targets, current_ip = route_distribute_line(line, current_ip, ip_to_node_id)
            for node_id in targets:
                task_log_store.append_line(task.id, node_id, line)
                self._broadcast(task.id, {
                    "type": "log_line", "task_id": task.id,
                    "node_id": node_id, "line": line,
                })

        if self._ansible is None:
            raise ValueError("NodeTaskService has no ansible instance")

        try:
            timeout = int(params.get("timeout") or 600)
        except (TypeError, ValueError):
            timeout = 600

        # 启动语义对齐单节点腿 _run_item：全部 items 置 running + started_at
        # （每节点耗时锚点）落库后，再逐项广播 node_update，详情页行内状态
        # 才会从快照播种的 pending 翻转为「执行中」。先 commit 再广播，顺序一致。
        for item in items:
            item.status = "running"
            item.started_at = datetime.utcnow()
        await db.commit()
        for item in items:
            self._broadcast(task.id, {
                "type": "node_update", "task_id": task.id,
                "node_id": item.node_id, "status": "running",
            })

        # 批量分发多主机：逐主机 SSH 端口注入（ssh-port-threading 审计修复——
        # 此前 ip="" 多主机腿整体走默认 22，非标准端口节点分发必失败）
        node_rows = (
            await db.execute(select(Node).where(Node.id.in_([it.node_id for it in items])))
        ).scalars().all()
        port_map = {n.ip: resolve_ssh_port(n) for n in node_rows}

        result = await self._ansible.run_playbook(
            "", "edge_master_copy_to_slaves", ev,
            cancel_event=cancel_flag, on_progress=_on_log,
            job_timeout=timeout,
            ssh_port_map=port_map,
        )

        rc = result.get("rc", -1)
        stderr = result.get("stderr", "")
        stdout = result.get("stdout", "")

        # 假成功守卫（镜像 _run_item 单节点腿）：rc==0 但 playbook 实际未匹配
        # 任何主机（节点不在清单）时，按全体失败落库，不得假成功（S4）
        if rc == 0 and items:
            fs_err = _ansible_false_success_error(result, ", ".join(i.ip for i in items))
            if fs_err:
                rc = -1
                stderr = fs_err

        # Parse per-node results from ansible output
        # ansible with_together gives per-node output lines prefixed with [ip]
        node_results = _parse_distribute_results(stdout, stderr, items, rc)

        for item in items:
            nr = node_results.get(item.ip, {"rc": rc, "success": rc == 0})
            item.rc = nr.get("rc", rc)
            item.status = "success" if nr.get("success", False) else "failed"
            item.stdout = nr.get("stdout", stdout)
            # 批量命令对全体节点相同，透传 run_playbook 的 command（含
            # `# [中继] 经跳板 …` 标记）供前端命令 tab 显示。
            item.command = result.get("command")
            item.stderr = nr.get("stderr", stderr if not nr.get("success", False) else "")
            # 归因与单节点腿同口径（openspec node-task-ux-optimization D1）：批量分发
            # 失败时 stderr 常为空，同样需要中文原因，否则前端只见「失败」。
            reason = None if item.status == "success" else classify_ansible_failure(result, item.ip, rc=item.rc)
            if reason and not str(item.stderr or "").strip():
                item.stderr = reason
            item.failure_reason = reason
            # 取消语义与单节点腿一致（D3）：用户取消导致未成功的子项落 cancelled，
            # 否则批量分发任务的「取消」与「失败」在列表里分不开（此前恒 failed）。
            if cancel_flag is not None and cancel_flag.is_set() and item.status == "failed":
                item.status = "cancelled"
                item.failure_reason = "任务已被取消，执行已中断"
                if not str(item.stderr or "").strip():
                    item.stderr = item.failure_reason
            item.finished_at = datetime.utcnow()
        await db.commit()
        # 收尾语义对齐单节点腿：落库后逐项广播终态 node_update（含 rc），
        # 详情页「执行中」行在完成瞬间翻转；cancelled 子项自然带上 cancelled。
        for item in items:
            self._broadcast(task.id, {
                "type": "node_update", "task_id": task.id,
                "node_id": item.node_id, "status": item.status, "rc": item.rc,
            })

    async def _software_check_node(
        self, node, cmd_str: str, on_log, cancel_event: asyncio.Event | None = None
    ) -> dict:
        """Run software_check via ansible, falling back to direct SSH on failure.

        cancel_event 同时透传给 ansible 腿与 SSH 降级腿；**已取消时不再降级**
        ——否则取消后 task 会换条链路继续跑，等于没取消。
        """
        from app.services.ansible_service import (
            CANCELLED_NOTE, get_ssh_user, _run_ssh_with_fallback,
            PRIVATE_DATA_DIR, ssh_relay_note,
        )

        def _cancelled() -> bool:
            return cancel_event is not None and cancel_event.is_set()

        if _cancelled():
            return {"rc": -1, "status": "failed", "stdout": "", "stderr": CANCELLED_NOTE}

        if self._ansible is not None:
            result = await self._ansible.run_playbook(
                node.ip, "software_check_run",
                {"software_list": cmd_str}, on_progress=on_log,
                cancel_event=cancel_event,
            
                ssh_port=resolve_ssh_port(node),
            )
            raw = result.get("shell_stdout") or ""
            if result.get("rc") == 0 and raw:
                return {
                    "rc": 0, "status": "successful",
                    "stdout": json.dumps(parse_software_check_output(raw), ensure_ascii=False),
                    "stderr": result.get("stderr", ""),
                    # 透传展示用 command（含 run_playbook 的 `# [中继] 经跳板 …` 标记），
                    # 供前端命令 tab 显示；此前被丢弃导致成功路径看不到中继信息。
                    "command": result.get("command") or "",
                }
            if _cancelled():
                stderr = str(result.get("stderr") or "")
                if CANCELLED_NOTE not in stderr:
                    stderr = f"{stderr}\n{CANCELLED_NOTE}".strip()
                return {
                    "rc": result.get("rc") or -1,
                    "status": "failed",
                    "stdout": result.get("stdout") or "",
                    "stderr": stderr,
                    "command": result.get("command") or "",
                }
            # 降级路径实际路由由 -J 注入决定（可能经中继），不得硬编码「直连」。
            _note = ssh_relay_note(node.ip)
            on_log({"stdout": f"ansible 软件查询失败，降级为 SSH 执行（{'经中继' if _note else '直连'}）"})
            if _note:
                on_log({"stdout": _note})

        ssh_user = get_ssh_user(node.ip)
        ssh_port = resolve_ssh_port(node)
        script_path = Path(PRIVATE_DATA_DIR) / "cmd_scripts" / "software_check.sh"
        script_content = script_path.read_text(encoding="utf-8")
        rc, stdout, stderr = await _run_ssh_with_fallback(
            node.ip, ssh_user, _software_check_ssh_command(cmd_str, script_content),
            on_line=on_log, port=ssh_port, cancel_event=cancel_event,
        )
        return {
            "rc": rc, "status": "successful" if rc == 0 else "failed",
            "stdout": json.dumps(parse_software_check_output(stdout), ensure_ascii=False) if rc == 0 else stdout,
            "stderr": stderr,
        }



def parse_software_check_output(raw: str) -> dict:
    """Parse software_check.sh output lines into a structured dict.
    Input lines: ``OK|<cmd>|<pkg>|<ver>`` or ``MISS|<cmd>|未安装||``.
    Returns ``{cmd: {"installed": bool, "pkg": str, "ver": str}}``.
    """
    result: dict = {}
    if not raw:
        return result
    for line in raw.splitlines():
        line = line.strip()
        if not line or "|" not in line:
            continue
        parts = line.split("|")
        if len(parts) < 3:
            continue
        status, name = parts[0], parts[1]
        if status == "OK":
            pkg = parts[2] if len(parts) > 2 else ""
            ver = parts[3] if len(parts) > 3 else ""
            result[name] = {"installed": True, "pkg": pkg, "ver": ver}
        elif status == "MISS":
            result[name] = {"installed": False, "pkg": "未安装", "ver": ""}
    return result


CMD_EXEC_BUILTIN_WHITELIST = [
    "ls", "ps", "df", "free", "top", "cat", "head", "tail", "grep", "wc",
    "du", "stat", "whoami", "hostname", "uptime", "date", "uname",
]


def _build_cmd_exec_whitelist(custom: list[str]) -> str:
    """合并内置只读命令与任务自定义白名单，返回逗号分隔字符串（去重保序）。

    与前端 cmdBuiltinWhitelist 保持一致；服务端强制内置列表，不依赖前端传参。
    """
    seen: set[str] = set()
    merged: list[str] = []
    for name in list(CMD_EXEC_BUILTIN_WHITELIST) + [c.strip() for c in custom if str(c).strip()]:
        if name not in seen:
            seen.add(name)
            merged.append(name)
    return ",".join(merged)


# software_check 软件名白名单字符集：字母/数字/. _ + -。
# 软件名会被拼进目标机 shell 命令行（playbook script 模块 + SSH 降级两条路径），
# ; ` $() 空格 / 等元字符都会被远端 shell 解释（命令注入），在此源头拒绝。
_SOFTWARE_NAME_RE = re.compile(r"^[A-Za-z0-9._+-]+$")


def _validate_software_list(software_list: Any) -> str:
    """校验 software_check 软件名列表，返回逗号分隔串（供两条执行路径共用）。

    任一名字不匹配 ^[A-Za-z0-9._+-]+$ 即抛 ValueError（中文错误信息，与仓库
    错误风格一致）。字符串入参按单个软件名处理（不被逐字符拆散）。
    """
    if software_list is None:
        return ""
    names = [software_list] if isinstance(software_list, str) else [str(s) for s in software_list]
    for name in names:
        if not _SOFTWARE_NAME_RE.match(name):
            raise ValueError(
                f"软件名不合法: {name}（仅允许字母、数字及 . _ + - ，不得包含空格或特殊字符）"
            )
    return ",".join(names)


def _software_check_ssh_command(cmd_str: str, script_content: str) -> str:
    """构造 SSH 降级软件检查命令。

    cmd_str 必须已通过 _validate_software_list 校验；此处再对参数做
    shlex.quote 兜底（合法字符集下为无操作），即使校验被绕过，元字符也
    不会以裸形式进入远端 shell。脚本本体经 <<'EOF'（禁展开 heredoc）传递。
    """
    return f"bash -s {shlex.quote(cmd_str)} <<'SOFT_CHECK_EOF'\n{script_content}\nSOFT_CHECK_EOF"


def _validate_script_security(script_content: str, security: str, whitelist: str = "") -> str | None:
    """Validate script content line-by-line against security policy.

    Returns error message string on block, None if allowed.
    Known limitation: variable assignment + indirect execution (e.g., `cmd="rm"; $cmd`)
    passes line-by-line checks. Documented in design.md D4.
    """
    if security == "none":
        return None

    blacklist_commands = {"rm", "mkfs", "dd", "shutdown", "reboot", "init", "halt", "poweroff"}
    whitelist_set = {w.strip() for w in whitelist.split(",") if w.strip()} if whitelist else set()

    for line in script_content.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        # Extract the command name (first word)
        parts = stripped.split()
        if not parts:
            continue
        cmd_name = parts[0].split("/")[-1]  # Handle paths like /bin/rm
        if security in ("blacklist", "all"):
            if cmd_name in blacklist_commands:
                return f"脚本包含黑名单命令: {cmd_name}"
        if security == "whitelist":
            if cmd_name not in whitelist_set:
                return f"脚本包含不在白名单中的命令: {cmd_name}"
    return None


def _cmd_exec_result_from_playbook(result: dict) -> dict:
    """将 run_playbook 结果映射为 cmd_exec 节点结果。

    修复 Bug 2：ansible 连接失败（UNREACHABLE，rc!=0）时 shell_stdout 首行是
    PLAY 头而非 ERROR 前缀，旧逻辑会误判为 ok。现以 rc 为首要判定：
    - rc != 0 → failed（stdout 保留，stderr 记录错误）
    - rc == 0 → 依 parse_cmd_exec_output（timeout/blocked/failed/ok）
    """
    raw = result.get("shell_stdout") or result.get("stdout") or ""
    rc = result.get("rc")
    # 透传展示用 command（含 run_playbook 的 `# [中继] 经跳板 …` 标记），
    # 供前端命令 tab 显示；此前三个分支都丢弃该键，界面看不到中继信息。
    command = result.get("command") or ""
    if rc != 0:
        stderr = result.get("stderr") or ""
        if not stderr:
            stderr = "命令执行失败（ansible rc=%s）" % rc
        return {"rc": rc, "status": "failed", "stdout": raw, "stderr": stderr, "command": command}
    parsed = parse_cmd_exec_output(raw, rc=rc)
    if parsed["status"] == "ok":
        return {"rc": 0, "status": "successful", "stdout": parsed["stdout"], "command": command}
    return {"rc": -1, "status": "failed", "stdout": parsed["stdout"], "stderr": parsed["error"], "command": command}


def parse_cmd_exec_output(raw: str, rc: int = 0) -> dict:
    """Parse cmd_exec.sh output into a structured result.

    Status mapping (评审确认): 超时→timeout, 失败→failed, 拦截→blocked, 否则 ok.
    Returns ``{"status": str, "stdout": str, "error": str | None}``.
    """
    if not raw:
        if rc != 0:
            return {"status": "failed", "stdout": "", "error": "命令无输出（ansible rc=%s）" % rc}
        return {"status": "ok", "stdout": "", "error": None}
    first = raw.splitlines()[0].strip()
    if first.startswith("ERROR: 命令超时"):
        return {"status": "timeout", "stdout": raw, "error": first}
    if first.startswith("ERROR: 命令执行失败"):
        return {"status": "failed", "stdout": raw, "error": first}
    if (
        first.startswith("ERROR: 命令含")
        or first.startswith("ERROR: 白名单")
        or "不在白名单" in first
    ):
        return {"status": "blocked", "stdout": raw, "error": first}
    if rc != 0:
        return {"status": "failed", "stdout": raw, "error": "命令执行失败（ansible rc=%s）" % rc}
    return {"status": "ok", "stdout": raw, "error": None}

# ── module-level singleton (V1/V6；BE-02 起直连 services 层单例) ──────
# AnsibleRunnerService 全进程唯一实例由 ansible_service.get_ansible_runner_service()
# 提供，max_playbooks 信号量是真实进程级上限。惰性初始化仅为首次调用时机，
# 不再经 api/v1 反向取实例（BE-14 一半随此消除）。
_ansible_service: Any = None
_service_instance: NodeTaskService | None = None


def _get_shared_ansible():
    global _ansible_service
    if _ansible_service is None:
        from app.services.ansible_service import get_ansible_runner_service

        _ansible_service = get_ansible_runner_service()
    return _ansible_service


def get_node_task_service() -> NodeTaskService:
    global _service_instance
    if _service_instance is None:
        _service_instance = NodeTaskService(_ansible=_get_shared_ansible())
    return _service_instance


node_task_service = get_node_task_service()


async def recover_interrupted_tasks() -> None:
    """Mark pending/running tasks as failed on startup (process restart).

    同时给未完成子项写中文原因（openspec node-task-ux-optimization D5）：
    进程重启后这些子项既无 stderr 也无 failure_reason，前端只显示「执行中」
    却永远不再推进——必须改判 failed 并写明「进程重启中断」。
    """
    from app.core.database import AsyncSessionLocal

    interrupted_reason = "进程重启中断，任务未完成"
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            update(NodeTask)
            .where(NodeTask.status.in_(["pending", "running"]))
            .values(status="failed", finished_at=datetime.utcnow())
        )
        await db.commit()
        # 未完成子项：改判 failed + 写原因（stderr 为空时一并回填，与 D1 同口径）
        items = (
            await db.execute(
                select(NodeTaskItem).where(NodeTaskItem.status.in_(["pending", "running"]))
            )
        ).scalars().all()
        for item in items:
            item.status = "failed"
            item.failure_reason = interrupted_reason
            if not str(item.stderr or "").strip():
                item.stderr = interrupted_reason
            item.finished_at = item.finished_at or datetime.utcnow()
        if items:
            await db.commit()
        # 统计同步（D2）：改判 failed 的子项所属任务逐个重算（按 task_id 分组），
        # 否则重启恢复后的任务仍显示恢复前的陈旧计数。
        affected_task_ids = {item.task_id for item in items}
        for task_id in affected_task_ids:
            task = await db.get(NodeTask, task_id)
            if task is None:
                continue
            task_items = (
                await db.execute(
                    select(NodeTaskItem).where(NodeTaskItem.task_id == task_id)
                )
            ).scalars().all()
            NodeTaskService._recompute_stats(task, task_items)
        if affected_task_ids:
            await db.commit()
        logger.info(
            "recover_interrupted_tasks: %s 个任务改判失败，%s 个未完成子项写入中断原因",
            result.rowcount or 0,
            len(items),
        )


async def backfill_task_stats() -> int:
    """回填历史任务的统计口径（幂等），返回被修正的任务数（D2）。

    ``total_nodes`` 此前写的是创建入参的长度、收尾计数又来自子项状态，两者会
    漂移（实机任务 #1/#2/#3：主表 total_nodes=1 而子项 3 条，列表显示
    「2/1 成功」）。这里对每个任务按子项重算五列，无脏数据时零修正，故可
    在每次启动时无条件调用。

    **不得加载整行对象**：``install_task_node.stdout`` 存的是完整 ansible 输出
    （单节点可达数 MB）、``install_task.params`` 存脚本全文——启动期把所有行读进
    内存会随历史积累线性膨胀。故用两条**聚合/窄列**查询：子项按
    ``(task_id, status)`` 分组计数，任务只取五个计数列。
    """
    from app.core.database import AsyncSessionLocal

    fixed = 0
    async with AsyncSessionLocal() as db:
        counts: dict[int, dict[str, int]] = {}
        grouped = await db.execute(
            select(NodeTaskItem.task_id, NodeTaskItem.status, func.count())
            .group_by(NodeTaskItem.task_id, NodeTaskItem.status)
        )
        for task_id, status, cnt in grouped.all():
            counts.setdefault(task_id, {})[status] = int(cnt)

        rows = (
            await db.execute(
                select(
                    NodeTask.id,
                    NodeTask.total_nodes,
                    NodeTask.success_nodes,
                    NodeTask.failed_nodes,
                    NodeTask.skipped_nodes,
                    NodeTask.cancelled_nodes,
                )
            )
        ).all()
        for task_id, total, success, failed, skipped, cancelled in rows:
            by_status = counts.get(task_id, {})
            want = (
                sum(by_status.values()),
                by_status.get("success", 0),
                by_status.get("failed", 0),
                by_status.get("skipped", 0),
                by_status.get("cancelled", 0),
            )
            if (total, success, failed, skipped, cancelled) == want:
                continue
            await db.execute(
                update(NodeTask)
                .where(NodeTask.id == task_id)
                .values(
                    total_nodes=want[0],
                    success_nodes=want[1],
                    failed_nodes=want[2],
                    skipped_nodes=want[3],
                    cancelled_nodes=want[4],
                )
            )
            fixed += 1
        if fixed:
            await db.commit()
    if fixed:
        logger.info("backfill_task_stats: 修正了 %s 个任务的统计口径", fixed)
    return fixed


# ── production executor helpers ────────────────────────────────────────


def _SOFT_DIR() -> str:
    from app.services.ansible_service import PRIVATE_DATA_DIR
    return str(Path(PRIVATE_DATA_DIR) / "soft")


async def _task_type_of(item: NodeTaskItem) -> str:
    """Look up the task_type of the task owning this item."""
    from app.core.database import AsyncSessionLocal

    async with AsyncSessionLocal() as db:
        task = await db.get(NodeTask, item.task_id)
        return task.task_type if task else "unknown"


async def _resolve_node(task_id: int, node_id: int):
    """Load the Node record by node_id (task_id unused here, kept for future use)."""
    from app.models.cluster import Node
    from app.core.database import AsyncSessionLocal

    async with AsyncSessionLocal() as db:
        return await db.get(Node, node_id)


async def _install_openresty_ssh(
    node, prefix: str, on_log: Callable[[dict], None], cancel_event: asyncio.Event | None = None
) -> dict:
    """Phase 2 of install_openresty: SSH build of install-edge.sh on the node."""
    from app.services.ansible_service import get_ssh_user, _run_ssh_with_fallback, resolve_ssh_port, ssh_relay_note

    ssh_user = get_ssh_user(node.ip)
    ssh_port = resolve_ssh_port(node)
    destpath = str(Path(prefix).parent) + "/"
    build_cmd = f"cd {destpath}soft/install-edge && ./install-edge.sh {prefix}"
    on_log({"stdout": f"$ {build_cmd}"})
    _note = ssh_relay_note(node.ip)
    if _note:
        on_log({"stdout": _note})
    rc, stdout, stderr = await _run_ssh_with_fallback(
        node.ip, ssh_user, build_cmd, on_line=on_log, port=ssh_port,
        cancel_event=cancel_event,
    )
    return {"rc": rc, "status": "success" if rc == 0 else "failed", "stdout": stdout, "stderr": stderr, "command": build_cmd}


def route_distribute_line(
    line: str, current_ip: str | None, ip_to_node_id: dict
) -> tuple[list, str | None]:
    """Route one batch-distribute ansible output line to per-node log targets.

    Prefix semantics mirror ``_parse_distribute_results`` exactly (node-task-ux
    review §11.5):

    - ``[ip]`` prefix（括号内含数字且长度 < 20）总是推进 ``current_ip``——即使
      该 ip 未命中任何 item；命中时只以该节点为目标。
    - 无前缀行且 ``current_ip`` 已设置 → 只给 current_ip 对应节点（未命中 item
      则不给任何节点）。
    - 无前缀行且 ``current_ip`` 为 None → 广播给全体节点（playbook 头部行）。
    - 括号内不含数字（如 ``[WARNING]``）→ 不算 ip 前缀，按无前缀行处理。

    空白行在 parse 中被整体跳过，这里同样不产生任何目标。
    Returns ``(target_node_ids, new_current_ip)``.
    """
    stripped = line.strip()
    if not stripped:
        return [], current_ip
    if stripped.startswith("[") and "]" in stripped:
        bracket_end = stripped.index("]")
        candidate_ip = stripped[1:bracket_end]
        # Validate it looks like an IP（与 _parse_distribute_results 同判定）
        if any(c.isdigit() for c in candidate_ip) and len(candidate_ip) < 20:
            current_ip = candidate_ip
            node_id = ip_to_node_id.get(candidate_ip)
            return ([node_id] if node_id is not None else []), current_ip
    if current_ip is None:
        return list(ip_to_node_id.values()), current_ip
    node_id = ip_to_node_id.get(current_ip)
    return ([node_id] if node_id is not None else []), current_ip


def _parse_distribute_results(stdout: str, stderr: str, items: list, overall_rc: int) -> dict:
    """Parse ansible distribute_file output to determine per-node success/failure.

    Ansible ``with_together`` output lines are prefixed with ``[ip]``.
    Returns ``{ip: {"rc": int, "success": bool, "stdout": str, "stderr": str}}``.
    """
    results: dict = {}
    # Initialize all items as failed (worst case)
    for item in items:
        results[item.ip] = {"rc": overall_rc, "success": False, "stdout": "", "stderr": stderr}

    if not stdout:
        return results

    current_ip = None
    for line in stdout.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        # Check for [ip] prefix
        if stripped.startswith("[") and "]" in stripped:
            bracket_end = stripped.index("]")
            candidate_ip = stripped[1:bracket_end]
            # Validate it looks like an IP
            if any(c.isdigit() for c in candidate_ip) and len(candidate_ip) < 20:
                current_ip = candidate_ip
                remaining = stripped[bracket_end + 1:].strip()
                if current_ip in results:
                    results[current_ip]["stdout"] += remaining + "\n"
                continue
        if current_ip and current_ip in results:
            results[current_ip]["stdout"] += stripped + "\n"

    # If overall rc is 0, assume success for nodes that didn't show errors
    if overall_rc == 0:
        for ip, nr in results.items():
            nr["success"] = True
            nr["rc"] = 0

    # Check for UNREACHABLE or failed messages per node
    for line in stdout.splitlines():
        stripped = line.strip()
        if "UNREACHABLE" in stripped or "Failed to connect" in stripped:
            for ip, nr in results.items():
                if ip in stripped:
                    nr["success"] = False
                    nr["rc"] = -1

    return results
