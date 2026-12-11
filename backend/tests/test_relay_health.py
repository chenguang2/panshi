"""链路体检测试（openspec: add-relay-gateway / relay-health-check）。"""
import asyncio

import pytest

pytestmark = pytest.mark.xdist_group("shared-resources")  # 并行测试：端口/共享目录类用例固定同 worker 串行

from app.models.cluster import Cluster, Node
from app.models.relay import RelayGateway
from app.services import relay_health


class _AsyncBytes:
    def __init__(self, data: bytes):
        self._data = data

    async def read(self) -> bytes:
        return self._data


class _FakeJumpProc:
    def __init__(self, rc: int, stderr: bytes = b""):
        self.returncode = rc
        self.stderr = _AsyncBytes(stderr)
        self.killed = False

    async def wait(self) -> int:
        return self.returncode

    def kill(self) -> None:
        self.killed = True


@pytest.mark.asyncio
async def test_probe_jump_marks_ssd_forward_denial(monkeypatch):
    """sshd 禁转发（administratively prohibited）→ 报错携带精确标记（拓扑跳板框的证据，2026-11-10）。"""

    async def fake_exec(*args, **kwargs):
        assert kwargs.get("stderr") == asyncio.subprocess.PIPE
        return _FakeJumpProc(
            255, stderr=b"channel 0: open failed: administratively prohibited: open request rejected by rule"
        )

    monkeypatch.setattr(asyncio, "create_subprocess_exec", fake_exec)
    with pytest.raises(ConnectionError) as ei:
        await relay_health._probe_node_ssh_via_jump("tunnel@10.10.1.1", "10.10.2.2", 22, 5)
    assert "跳板转发建立失败" in str(ei.value)
    assert "administratively prohibited" in str(ei.value)


@pytest.mark.asyncio
async def test_probe_jump_plain_failure_has_no_marker(monkeypatch):
    """节点不可达（普通 Connection refused）→ 不携带标记（避免误导跳板框）。"""

    async def fake_exec(*args, **kwargs):
        return _FakeJumpProc(255, stderr=b"ssh: connect to host 10.10.2.2 port 22: Connection refused")

    monkeypatch.setattr(asyncio, "create_subprocess_exec", fake_exec)
    with pytest.raises(ConnectionError) as ei:
        await relay_health._probe_node_ssh_via_jump("tunnel@10.10.1.1", "10.10.2.2", 22, 5)
    msg = str(ei.value)
    assert "跳板转发建立失败" in msg
    assert "administratively prohibited" not in msg


async def _seed(test_db):
    test_db.add(RelayGateway(id=1, code="luju", name="路局A",
                             http_base_url="https://10.10.1.1:8443", ssh_jump="tunnel@10.10.1.1:22"))
    test_db.add(RelayGateway(id=2, code="dead", name="失联局",
                             http_base_url="https://10.10.9.9:8443", ssh_jump="tunnel@10.10.9.9:22"))
    for cid in (1, 2):
        c = await test_db.get(Cluster, cid)
        if c is None:
            c = Cluster(id=cid, name=f"c{cid}", status=1)
            test_db.add(c)
        c.region_code = "luju"  # conftest 预 seed 集群 1/2/3，原地写 region
    test_db.add(Node(id=1, cluster_id=1, ip="10.1.1.1", service_port=80, management_port=9180,
                     ssh_port=22, edge_path="/e"))
    test_db.add(Node(id=2, cluster_id=2, ip="10.1.2.2", service_port=80, management_port=9180,
                     ssh_port=22, edge_path="/e"))
    await test_db.commit()


# ── 自跳节点：跳板==目标（网关机自身也是业务节点）→ SSH 腿不适用，走直连 ──
#
# 实测事故：aoh 网关 jboss@192.168.0.13 同时是该集群节点 192.168.0.13。实际节点
# 操作走直连（relay_registry.ssh_jump_for_ip 自跳守卫），体检却仍按跳板探测并把
# 该节点误报为失败。

def _seed_self_region(test_db):
    import asyncio

    async def _seed():
        test_db.add(Cluster(id=7, name="c7", region_code="selfreg", status=1))
        test_db.add(RelayGateway(id=7, code="selfreg", name="自跳局",
                                 http_base_url="https://10.7.7.7:8443",
                                 ssh_jump="tunnel@10.7.7.7:22"))
        test_db.add(Node(id=7, cluster_id=7, ip="10.7.7.7", service_port=80,
                         management_port=9180, ssh_port=22, edge_path="/e"))
        await test_db.commit()

    asyncio.run(_seed())


def test_self_jump_node_ssh_leg_skipped(test_db, monkeypatch):
    import asyncio

    _seed_self_region(test_db)

    async def ok(*args, **kwargs):
        return None

    async def ssh_boom(jump, ip, ssh_port, timeout):
        raise ConnectionError("跳板转发建立失败 (rc=255)")

    monkeypatch.setattr(relay_health, "_tcp_probe", _fake_probe(ok=True))
    monkeypatch.setattr(relay_health, "_probe_node_mgmt_via_gateway", ok)
    monkeypatch.setattr(relay_health, "_probe_node_ssh_via_jump", ssh_boom)

    res = asyncio.run(relay_health.check_region("selfreg", db=test_db))
    seg3 = next(s for s in res["segments"] if s["name"] == "抽样节点两腿")
    assert seg3["ok"] is True, seg3
    assert seg3["nodes"][0]["ssh_skipped"] is True


def test_sampling_prefers_non_self_jump_node(test_db, monkeypatch):
    """全量探测下自跳节点跳过 SSH 腿（管理腿仍探测）、远端节点照常走跳板。"""
    import asyncio

    _seed_self_region(test_db)

    async def _add_remote_node():
        test_db.add(Node(id=8, cluster_id=7, ip="10.7.8.8", service_port=80,
                         management_port=9180, ssh_port=22, edge_path="/e"))
        await test_db.commit()

    asyncio.run(_add_remote_node())

    probed: list[str] = []

    async def ok(*args, **kwargs):
        return None

    async def ssh_probe(jump, ip, ssh_port, timeout):
        probed.append(ip)

    monkeypatch.setattr(relay_health, "_tcp_probe", _fake_probe(ok=True))
    monkeypatch.setattr(relay_health, "_probe_node_mgmt_via_gateway", ok)
    monkeypatch.setattr(relay_health, "_probe_node_ssh_via_jump", ssh_probe)

    asyncio.run(relay_health.check_region("selfreg", db=test_db))
    assert probed == ["10.7.8.8"]  # 选中远端节点，而非自跳的 10.7.7.7


@pytest.mark.asyncio
async def test_seg3_probes_all_nodes_and_summary_counts(test_db, test_db_factory, monkeypatch):
    """2026-11-30 用户裁决：正常节点也要可见——探测全部启用节点（原每集群抽 1 台），
    摘要 = 「N/M 台正常」+ 失败节点点名。"""
    test_db.add(RelayGateway(id=11, code="allreg", name="全量局",
                             http_base_url="https://10.6.1.1:8443",
                             ssh_jump="tunnel@10.6.1.1:22"))
    test_db.add(Cluster(id=11, name="c11", region_code="allreg", status=1))
    test_db.add(Node(id=11, cluster_id=11, ip="10.6.1.1", service_port=80,
                     management_port=9180, ssh_port=22, edge_path="/e"))
    test_db.add(Node(id=12, cluster_id=11, ip="10.6.2.2", service_port=80,
                     management_port=9180, ssh_port=22, edge_path="/e"))
    await test_db.commit()

    probed: list[str] = []

    async def ok(*args, **kwargs):
        return None

    async def mgmt(base_url, ip, mgmt_port, timeout):
        probed.append(ip)
        if ip == "10.6.2.2":
            raise TimeoutError("timed out")

    monkeypatch.setattr(relay_health, "_tcp_probe", _fake_probe(ok=True))
    monkeypatch.setattr(relay_health, "_probe_node_mgmt_via_gateway", mgmt)
    monkeypatch.setattr(relay_health, "_probe_node_ssh_via_jump", ok)

    res = await relay_health.check_region("allreg", db=test_db)
    seg3 = next(s for s in res["segments"] if s["name"] == "抽样节点两腿")
    assert sorted(probed) == ["10.6.1.1", "10.6.2.2"]  # 两台都探测
    assert len(seg3["nodes"]) == 2
    assert seg3["ok"] is False
    assert "1/2 台正常" in seg3["error"], seg3["error"]
    assert "节点 10.6.2.2" in seg3["error"]


def test_seg3_error_names_the_node(test_db, monkeypatch):
    """段摘要报错必须带节点 IP（2026-11-30 实测：摘要只有「管理腿(经网关): timed out」，
    无法定位是哪台节点；nodes[] 明细里有 IP 但摘要字符串没拼进去）。"""
    import asyncio

    async def _seed():
        test_db.add(RelayGateway(id=9, code="errreg", name="错报局",
                                 http_base_url="https://10.4.4.4:8443",
                                 ssh_jump="tunnel@10.4.4.4:22"))
        test_db.add(Cluster(id=9, name="c9", region_code="errreg", status=1))
        test_db.add(Node(id=9, cluster_id=9, ip="10.4.4.4", service_port=80,
                         management_port=9180, ssh_port=22, edge_path="/e"))
        await test_db.commit()

    asyncio.run(_seed())

    async def ok(*args, **kwargs):
        return None

    async def mgmt_boom(base_url, ip, mgmt_port, timeout):
        raise TimeoutError("timed out")

    monkeypatch.setattr(relay_health, "_tcp_probe", _fake_probe(ok=True))
    monkeypatch.setattr(relay_health, "_probe_node_mgmt_via_gateway", mgmt_boom)
    monkeypatch.setattr(relay_health, "_probe_node_ssh_via_jump", ok)

    res = asyncio.run(relay_health.check_region("errreg", db=test_db))
    seg3 = next(s for s in res["segments"] if s["name"] == "抽样节点两腿")
    assert seg3["ok"] is False
    assert "10.4.4.4" in seg3["error"], seg3["error"]


def test_normal_node_ssh_leg_still_probed(test_db, monkeypatch):
    """对照：跳板与节点不同主机时不得误跳过（SSH 腿失败仍计失败）。"""
    import asyncio

    async def _seed():
        test_db.add(RelayGateway(id=8, code="othreg", name="他局",
                                 http_base_url="https://10.9.9.9:8443",
                                 ssh_jump="tunnel@10.9.9.9:22"))
        test_db.add(Cluster(id=8, name="c8", region_code="othreg", status=1))
        test_db.add(Node(id=8, cluster_id=8, ip="10.8.8.8", service_port=80,
                         management_port=9180, ssh_port=22, edge_path="/e"))
        await test_db.commit()

    asyncio.run(_seed())

    async def ok(*args, **kwargs):
        return None

    async def ssh_boom(jump, ip, ssh_port, timeout):
        raise ConnectionError("跳板转发建立失败 (rc=255)")

    monkeypatch.setattr(relay_health, "_tcp_probe", _fake_probe(ok=True))
    monkeypatch.setattr(relay_health, "_probe_node_mgmt_via_gateway", ok)
    monkeypatch.setattr(relay_health, "_probe_node_ssh_via_jump", ssh_boom)

    res = asyncio.run(relay_health.check_region("othreg", db=test_db))
    seg3 = next(s for s in res["segments"] if s["name"] == "抽样节点两腿")
    assert seg3["ok"] is False
    assert "SSH腿" in seg3["error"]


@pytest.fixture
def all_up(monkeypatch):
    """段 1/2/3 全部可达。"""
    monkeypatch.setattr(relay_health, "_tcp_probe", _fake_probe(ok=True))

    async def fake_mgmt(base_url, ip, mgmt_port, timeout):
        return None

    async def fake_ssh(jump, ip, ssh_port, timeout):
        return None

    monkeypatch.setattr(relay_health, "_probe_node_mgmt_via_gateway", fake_mgmt)
    monkeypatch.setattr(relay_health, "_probe_node_ssh_via_jump", fake_ssh)


@pytest.fixture
def jump_down(monkeypatch):
    """段 2 跳板不可达（段 3 级联失败）。"""
    async def probe(host, port, timeout, tls=False):
        if port == 22 and host == "10.10.1.1":
            raise TimeoutError("timeout")
        return None
    monkeypatch.setattr(relay_health, "_tcp_probe", probe)


def _fake_probe(ok: bool):
    async def probe(host, port, timeout, tls=False):
        if not ok:
            raise ConnectionError("refused")
        return None
    return probe


@pytest.mark.asyncio
async def test_all_green(test_db, test_db_factory, all_up):
    await _seed(test_db)
    result = await relay_health.check_region("luju", db=test_db)
    assert result["region"] == "luju"
    assert [s["ok"] for s in result["segments"]] == [True, True, True]
    assert all("elapsed_ms" in s for s in result["segments"])


@pytest.mark.asyncio
async def test_jump_down_cascades(test_db, test_db_factory, jump_down):
    await _seed(test_db)
    result = await relay_health.check_region("luju", db=test_db)
    segs = result["segments"]
    assert segs[0]["ok"] is True   # 段 1 网关腿正常
    assert segs[1]["ok"] is False  # 段 2 跳板失败
    assert segs[2]["ok"] is False  # 段 3 级联失败（依赖段 2）


@pytest.mark.asyncio
async def test_timeout_marked_failed(test_db, test_db_factory, monkeypatch):
    await _seed(test_db)

    async def slow(host, port, timeout, tls=False):
        await asyncio.sleep(10)

    import asyncio
    monkeypatch.setattr(relay_health, "_tcp_probe", slow)
    monkeypatch.setattr(relay_health, "_SEGMENT_TIMEOUT", 0.05)
    result = await relay_health.check_region("luju", db=test_db)
    segs = result["segments"]
    for i in (0, 1):
        assert segs[i]["ok"] is False
        assert "超时" in segs[i].get("error", "")
    assert segs[2]["ok"] is False  # 段 3 级联跳过


@pytest.mark.asyncio
async def test_region_filter_and_all(test_db, test_db_factory, all_up, monkeypatch):
    await _seed(test_db)
    one = await relay_health.check_region("luju", db=test_db)
    assert one["region"] == "luju"

    everything = await relay_health.check_all(db=test_db)
    regions = {r["region"] for r in everything["regions"]}
    assert {"luju", "dead"} <= regions


@pytest.mark.asyncio
async def test_seg1_tls_follows_scheme(test_db, test_db_factory, monkeypatch):
    """段 1 仅 https 走 TLS 握手；http 部署强推 TLS 会误报 WRONG_VERSION_NUMBER。"""
    await _seed(test_db)
    seen: list[bool] = []

    async def probe(host, port, timeout, tls=False):
        seen.append(tls)
        return None

    monkeypatch.setattr(relay_health, "_tcp_probe", probe)
    # 种子是 https://
    await relay_health.check_region("luju", db=test_db)
    assert seen and seen[0] is True

    seen.clear()
    # 改成 http://
    from sqlalchemy import update
    from app.models.relay import RelayGateway

    await test_db.execute(
        update(RelayGateway).where(RelayGateway.code == "luju").values(http_base_url="http://10.10.1.1:8443")
    )
    await test_db.commit()
    await relay_health.check_region("luju", db=test_db)
    assert seen and seen[0] is False  # http 不得走 TLS


@pytest.mark.asyncio
async def test_health_ends_db_transaction_before_probe(test_db, test_db_factory, monkeypatch):
    """单区域体检：网络探测前必须结束读事务，避免 SQLite SHARED 锁横跨探测
    阻塞并发写请求提交（AGENTS #29 同类隐患）。"""
    await _seed(test_db)
    seen = {}

    async def fake_probe(region, nodes):
        seen["in_transaction"] = test_db.in_transaction()
        return {"region": region.code, "ok": True, "segments": []}

    monkeypatch.setattr(relay_health, "_probe_region", fake_probe)
    await relay_health.check_region("luju", db=test_db)
    assert seen["in_transaction"] is False


@pytest.mark.asyncio
async def test_check_all_ends_db_transaction_before_probe(test_db, test_db_factory, monkeypatch):
    """全量巡检：并发探测前必须结束读事务（且探测不再共享会话）。"""
    await _seed(test_db)
    seen = {}

    async def fake_probe(region, nodes):
        seen[region.code] = test_db.in_transaction()
        return {"region": region.code, "ok": True, "segments": []}

    monkeypatch.setattr(relay_health, "_probe_region", fake_probe)
    await relay_health.check_all(db=test_db)
    assert seen, "应有区域被探测"
    assert all(v is False for v in seen.values())




@pytest.mark.asyncio
async def test_check_leg_probes_only_requested_leg(test_db, test_db_factory, monkeypatch):
    """腿 chip「保存并测试」只测自己那条腿（2026-11-30 用户裁决 A）：
    leg=http → 只 TCP 探 http_base_url；leg=ssh → 只探 ssh_jump。不跑全量三段。"""
    from app.services import relay_health as rh
    from app.models.relay import RelayGateway

    test_db.add(RelayGateway(id=21, code="legreg", name="单腿局",
                             http_base_url="https://10.21.1.1:8443",
                             ssh_jump="tunnel@10.21.2.2:2222"))
    await test_db.commit()

    seen: list[tuple[str, int, bool]] = []

    async def probe(host, port, timeout, tls=False):
        seen.append((host, port, tls))

    monkeypatch.setattr(rh, "_tcp_probe", probe)

    res = await rh.check_leg_region("legreg", "http", db=test_db)
    assert res["ok"] is True and res["leg"] == "http"
    assert seen == [("10.21.1.1", 8443, True)]  # 只探 HTTP 腿（https → TLS）

    seen.clear()
    res = await rh.check_leg_region("legreg", "ssh", db=test_db)
    assert res["ok"] is True and res["leg"] == "ssh"
    assert seen == [("10.21.2.2", 2222, False)]  # 只探 SSH 跳板

    seen.clear()
    res = await rh.check_leg_region("legreg", "bogus", db=test_db)
    assert res["ok"] is False
    assert seen == []  # 非法 leg 不探测

    res = await rh.check_leg_region("missing", "http", db=test_db)
    assert res["ok"] is False and "不存在" in res["error"]
