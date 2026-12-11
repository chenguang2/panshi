import pytest
pytestmark = pytest.mark.xdist_group("shared-resources")  # 并行测试：端口/共享目录类用例固定同 worker 串行

from types import SimpleNamespace

from app.models.cluster import Route, RoutePlugin, ConfigVersion, Upstream
from app.services.config_diff import EquivalenceRules
from app.services.config_diff import compare_route
from sqlalchemy import select


class TestRouteWebsocketSchema:
    """Schema tests for enable_websocket field."""

    def test_route_base_has_enable_websocket(self):
        from app.schemas.route import RouteBase

        fields = RouteBase.model_fields
        assert "enable_websocket" in fields

    def test_route_base_enable_websocket_optional(self):
        from app.schemas.route import RouteBase

        r = RouteBase(name="test", uri="/test")
        assert r.enable_websocket is None

    def test_route_create_has_enable_websocket(self):
        from app.schemas.route import RouteCreate

        fields = RouteCreate.model_fields
        assert "enable_websocket" in fields

    def test_route_update_has_enable_websocket(self):
        from app.schemas.route import RouteUpdate

        fields = RouteUpdate.model_fields
        assert "enable_websocket" in fields

    def test_route_response_has_enable_websocket(self):
        from app.schemas.route import RouteResponse

        fields = RouteResponse.model_fields
        assert "enable_websocket" in fields


class TestRouteWebsocketEdgeImport:
    """Tests for enable_websocket in Edge import (Task 4.1)."""

    def _make_import_service(self):
        from app.services.edge_import_service import EdgeImportService
        svc = EdgeImportService.__new__(EdgeImportService)
        svc.cluster_id = 1
        return svc

    def test_import_parses_enable_websocket_true(self):
        svc = self._make_import_service()
        edge_data = {
            "id": "uuid-123",
            "name": "ws-route",
            "uri": "/ws",
            "enable_websocket": True,
        }
        result = svc.convert_route(edge_data, {})
        rd = result["route"]
        assert rd.get("enable_websocket") is True

    def test_import_parses_enable_websocket_false(self):
        svc = self._make_import_service()
        edge_data = {
            "id": "uuid-456",
            "name": "no-ws",
            "uri": "/no-ws",
            "enable_websocket": False,
        }
        result = svc.convert_route(edge_data, {})
        rd = result["route"]
        assert rd.get("enable_websocket") is False

    def test_import_missing_websocket_defaults_none(self):
        svc = self._make_import_service()
        edge_data = {
            "id": "uuid-789",
            "name": "old-route",
            "uri": "/old",
        }
        result = svc.convert_route(edge_data, {})
        rd = result["route"]
        assert rd.get("enable_websocket") is None


class TestRouteWebsocketConfigDiff:
    """Tests for enable_websocket in config diff (Task 5.1).

    打真实现 compare_route（原为文件内手写副本，端点实现变更不会变红）。
    """

    @staticmethod
    def _make_route(**kwargs):
        base = dict(id=1, name="ws-route", edge_uuid="r1",
                    enable_websocket=False, vars=None, plugin_config_ids=None)
        base.update(kwargs)
        return SimpleNamespace(**base)

    @staticmethod
    def _websocket_field(result):
        return next(f for f in result["fields"] if f["name"] == "enable_websocket")

    def test_websocket_equal_true(self):
        r = self._make_route(enable_websocket=True)
        edge = {"uri": "/ws/*", "enable_websocket": True}
        result = compare_route(r, edge, EquivalenceRules())
        assert self._websocket_field(result)["status"] == "equal"

    def test_websocket_both_off_field_not_emitted(self):
        """双方均为 falsy（False/缺失）时真实现不发 enable_websocket 字段"""
        r = self._make_route(enable_websocket=False)
        edge = {"uri": "/ws/*", "enable_websocket": False}
        result = compare_route(r, edge, EquivalenceRules())
        assert not any(f["name"] == "enable_websocket" for f in result["fields"])
        assert result["status"] == "match"

    def test_websocket_diff(self):
        r = self._make_route(enable_websocket=True)
        edge = {"uri": "/ws/*", "enable_websocket": False}
        result = compare_route(r, edge, EquivalenceRules())
        assert self._websocket_field(result)["status"] == "diff"

    def test_websocket_only_in_db(self):
        r = self._make_route(enable_websocket=True)
        edge = {"uri": "/ws/*"}
        result = compare_route(r, edge, EquivalenceRules())
        field = self._websocket_field(result)
        assert field["status"] == "diff"
        assert field["db"] == "True"
        assert field["edge"] == ""


class TestRouteWebsocketMigration:
    """Migration tests for enable_websocket column."""

    def test_enable_websocket_in_column_migrations(self):
        from app.core.migrate import COLUMN_MIGRATIONS
        assert any(
            table == "ps_route" and col == "enable_websocket"
            for table, col, _ in COLUMN_MIGRATIONS
        ), "enable_websocket migration entry missing in COLUMN_MIGRATIONS"


async def test_route_enable_websocket_default_false(test_db):
    route = Route(
        cluster_id=1,
        name="ws-route",
        uri="/ws/*",
        priority=0,
        status=1,
    )
    test_db.add(route)
    await test_db.commit()
    await test_db.refresh(route)

    assert route.enable_websocket is False


async def test_route_enable_websocket_set_true(test_db):
    route = Route(
        cluster_id=1,
        name="ws-route-enabled",
        uri="/ws-enabled/*",
        priority=0,
        status=1,
        enable_websocket=True,
    )
    test_db.add(route)
    await test_db.commit()
    await test_db.refresh(route)

    assert route.enable_websocket is True

async def test_create_route(test_db):
    route = Route(
        cluster_id=1,
        name="test-route",
        uri="/api/*",
        methods="GET,POST",
        priority=0,
        status=1
    )
    test_db.add(route)
    await test_db.commit()
    await test_db.refresh(route)

    assert route.id is not None
    assert route.uri == "/api/*"
    assert route.status == 1

async def test_route_with_upstream_reference(test_db):
    upstream = Upstream(id=1, cluster_id=1, name="seed-upstream-1")
    test_db.add(upstream)
    await test_db.commit()
    route = Route(
        cluster_id=1,
        upstream_id=1,
        name="proxied-route",
        uri="/proxy/*",
        priority=10
    )
    test_db.add(route)
    await test_db.commit()
    await test_db.refresh(route)

    assert route.upstream_id == 1
    assert route.priority == 10

async def test_route_with_plugins(test_db):
    route = Route(
        cluster_id=1,
        name="route-with-plugins",
        uri="/api/plugins/*",
        priority=0,
        status=1
    )
    test_db.add(route)
    await test_db.commit()
    await test_db.refresh(route)

    plugin1 = RoutePlugin(
        route_id=route.id,
        plugin_name="ip-restriction",
        config='{"whitelist": ["127.0.0.1"]}'
    )
    plugin2 = RoutePlugin(
        route_id=route.id,
        plugin_name="cors",
        config='{"allow_origins": "*"}'
    )
    test_db.add(plugin1)
    test_db.add(plugin2)
    await test_db.commit()

    assert plugin1.id is not None
    assert plugin2.id is not None
    assert plugin1.plugin_name == "ip-restriction"
    assert plugin2.plugin_name == "cors"

async def test_route_with_multiple_plugins_crud(test_db):
    route = Route(
        cluster_id=1,
        name="route-multi-plugins",
        uri="/api/multi/*",
        priority=0,
        status=1
    )
    test_db.add(route)
    await test_db.commit()
    await test_db.refresh(route)

    plugins = [
        RoutePlugin(route_id=route.id, plugin_name="ip-restriction", config='{"whitelist": ["10.0.0.1"]}'),
        RoutePlugin(route_id=route.id, plugin_name="cors", config='{"allow_origins": "http://example.com"}'),
        RoutePlugin(route_id=route.id, plugin_name="limit-req", config='{"rate": 100}'),
    ]
    for p in plugins:
        test_db.add(p)
    await test_db.commit()

    result = await test_db.execute(select(RoutePlugin).where(RoutePlugin.route_id == route.id))
    saved_plugins = result.scalars().all()
    assert len(saved_plugins) == 3

    plugin_names = {p.plugin_name for p in saved_plugins}
    assert "ip-restriction" in plugin_names
    assert "cors" in plugin_names
    assert "limit-req" in plugin_names

    for p in saved_plugins:
        await test_db.delete(p)
    await test_db.commit()

    result = await test_db.execute(select(RoutePlugin).where(RoutePlugin.route_id == route.id))
    remaining = result.scalars().all()
    assert len(remaining) == 0

async def test_config_version_save(test_db):
    config_version = ConfigVersion(
        cluster_id=1,
        resource_type="route",
        resource_id=1,
        version=1,
        config='{"name": "test-route", "uri": "/api/*"}'
    )
    test_db.add(config_version)
    await test_db.commit()
    await test_db.refresh(config_version)

    assert config_version.id is not None
    assert config_version.version == 1
    assert config_version.resource_type == "route"

async def test_config_version_multiple_versions(test_db):
    versions = [
        ConfigVersion(cluster_id=1, resource_type="route", resource_id=1, version=1, config='{"v": 1}'),
        ConfigVersion(cluster_id=1, resource_type="route", resource_id=1, version=2, config='{"v": 2}'),
        ConfigVersion(cluster_id=1, resource_type="route", resource_id=1, version=3, config='{"v": 3}'),
    ]
    for v in versions:
        test_db.add(v)
    await test_db.commit()

    result = await test_db.execute(
        select(ConfigVersion).where(
            ConfigVersion.resource_type == "route",
            ConfigVersion.resource_id == 1
        ).order_by(ConfigVersion.version.desc())
    )
    saved = result.scalars().all()
    assert len(saved) == 3
    assert saved[0].version == 3
    assert saved[1].version == 2
    assert saved[2].version == 1