"""
Edge Server Client Module

Provides encrypted communication with edge servers for upstream synchronization.
"""

import base64
import json
import os
from typing import Any, TYPE_CHECKING

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.backends import default_backend

if TYPE_CHECKING:
    from sqlalchemy.orm import Session


class EdgeConnectionError(Exception):
    """Raised when connection to edge server fails."""
    pass


class EdgeEncryptionError(Exception):
    """Raised when SM4 encryption or decryption fails."""
    pass


class EdgeAPIError(Exception):
    """Raised when edge API returns an error response."""

    def __init__(self, status_code: int, message: str, response_body: dict | None = None):
        self.status_code = status_code
        self.message = message
        self.response_body = response_body
        super().__init__(f"Edge API error {status_code}: {message}")


# 源码内默认密钥（仅非 production 环境兜底可用）。生产环境必须在启动前通过
# 环境变量覆盖，否则加密通道与管理面对拿到源码者透明（ensure_edge_secrets_configured 守卫）。
_SM4_KEY_DEFAULT = "a16bc20453da220f"
_ADMIN_KEY_DEFAULT = "f9357106bff442f89d4de7169c37c61e"


def ensure_edge_secrets_configured() -> None:
    """生产环境启动守卫：Edge 通道密钥不得缺失或仍为源码默认值。

    仿照 app/core/security.py 的 JWT 密钥守卫模式：APP_ENV=production 时，
    EDGE_SM4_KEY（Edge 加密通道 SM4 密钥）或 EDGE_ADMIN_KEY（Edge 管理 API Key）
    任一缺失或仍等于源码默认值即抛 RuntimeError 拒绝启动；非 production 环境
    保持现状完全可用（不改变类属性/实例行为的取值来源）。
    """
    if os.getenv("APP_ENV", "development") != "production":
        return

    problems: list[str] = []
    sm4_key = os.getenv("EDGE_SM4_KEY")
    if not sm4_key or sm4_key == _SM4_KEY_DEFAULT:
        problems.append("EDGE_SM4_KEY")
    admin_key = os.getenv("EDGE_ADMIN_KEY")
    if not admin_key or admin_key == _ADMIN_KEY_DEFAULT:
        problems.append("EDGE_ADMIN_KEY")

    if problems:
        raise RuntimeError(
            f"生产环境（APP_ENV=production）必须通过环境变量配置 Edge 通道密钥，"
            f"以下密钥缺失或仍为源码默认值：{'、'.join(problems)}。"
            "请设置 EDGE_SM4_KEY（Edge 加密通道 SM4 密钥）与 "
            "EDGE_ADMIN_KEY（Edge 管理 API Key）后重启。"
        )


class EdgeClient:
    SM4_KEY = os.getenv("EDGE_SM4_KEY", _SM4_KEY_DEFAULT).encode()
    BLOCK_SIZE = 16

    def __init__(self, cluster_id: int, db: "Session | None" = None, node_ip: str | None = None, node_port: int | None = None):
        self.cluster_id = cluster_id
        self.db = db

        if node_ip and node_port:
            self.edge_url = f"http://{node_ip}:{node_port}"
        else:
            self._resolve_edge_url()

        # 跨中心区域路由（openspec: relay-channel-routing）：
        # 总开关关闭时保持现状直连；开启时按注册快照改写 edge_url 并记录目标头。
        self.relay_target: str | None = None
        self.relay_state: str = "off"
        self.relay_detail: str | None = None
        self._apply_relay(node_ip=node_ip, node_port=node_port)

        self._resolve_api_key()

    def _apply_relay(self, node_ip: str | None, node_port: int | None) -> None:
        """按区域注册快照应用网关路由。

        解析优先级（2026-11-13 集群上下文优先）：带集群上下文（cluster_id>0）时按
        **集群挂接区域**路由——发布/删除/连接测试/edge.env 等逐节点调用天然知道所属
        集群，不受全局 ip→区域 映射的跨集群同 IP 歧义误伤（实测：test 与 test-2
        共用节点分挂 qqq/bj，发布恒直连）。歧义防护保留给无集群上下文路径
        （Edge 直连页 cluster_id=0）：按显式 node_ip 解析，歧义/无路由 → 保持直连；
        disabled 保持直连（连接类失败会附"中继已禁用"提示），并记录 relay_detail
        供逐节点结果展示直连原因。
        """
        from app.services import relay_registry

        if not relay_registry.relay_enabled():
            return
        if self.cluster_id:
            route, state = relay_registry.route_for_cluster(self.cluster_id)
        elif node_ip:
            route, state = relay_registry.route_for_ip(node_ip)
        else:
            route, state = None, "none"
        self.relay_state = state
        if state == "active" and route and route.http_base_url:
            target_ip = node_ip or getattr(self, "_resolved_node_ip", None)
            target_port = node_port or getattr(self, "_resolved_node_port", None)
            if target_ip and target_port:
                self.edge_url = route.http_base_url
                self.relay_target = f"{target_ip}:{target_port}"
        elif state == "disabled" and route:
            self.relay_detail = f"区域 {route.code} 已禁用"
        elif state == "ambiguous":
            conflict = relay_registry.route_conflict_for_ip(node_ip) if node_ip else None
            self.relay_detail = (
                f"IP 属于多个挂区域集群：{conflict}" if conflict else "IP 属于多个挂区域集群"
            )

    def _conn_error_msg(self, msg: str) -> str:
        """连接类失败：区域被禁用时附可解释提示（G2，不 fail-fast）。"""
        if self.relay_state == "disabled":
            msg += "（该区域中继已禁用，直连通常不可达）"
        return msg

    def _resolve_edge_url(self) -> None:
        if self.db is None:
            raise EdgeConnectionError(
                f"node_ip/node_port not provided and no db session given "
                f"for cluster {self.cluster_id}"
            )
        from app.models.cluster import Node

        node = (
            self.db.query(Node)
            .filter(Node.cluster_id == self.cluster_id, Node.status == 1)
            .first()
        )
        if not node:
            raise EdgeConnectionError(f"No active node found for cluster {self.cluster_id}")

        self._resolved_node_ip = node.ip
        self._resolved_node_port = node.management_port
        self.edge_url = f"http://{node.ip}:{node.management_port}"

    def _resolve_api_key(self) -> None:
        """Resolve API key from environment variable."""
        api_key = os.getenv("EDGE_ADMIN_KEY", _ADMIN_KEY_DEFAULT)
        self.api_key = api_key

    def _pkcs7_pad(self, data: bytes) -> bytes:
        """Apply PKCS7 padding to data."""
        padding_length = self.BLOCK_SIZE - (len(data) % self.BLOCK_SIZE)
        return data + bytes([padding_length] * padding_length)

    def _pkcs7_unpad(self, data: bytes) -> bytes:
        """Remove PKCS7 padding from data."""
        if not data:
            raise EdgeEncryptionError("Empty data after decryption")
        padding_length = data[-1]
        if padding_length > self.BLOCK_SIZE or padding_length == 0:
            raise EdgeEncryptionError(f"Invalid PKCS7 padding length: {padding_length}")
        return data[:-padding_length]

    def _encrypt(self, data: bytes) -> str:
        """
        Encrypt data using SM4 ECB mode with PKCS7 padding.

        Args:
            data: Raw bytes to encrypt

        Returns:
            Base64 encoded encrypted string
        """
        try:
            padded_data = self._pkcs7_pad(data)
            cipher = Cipher(
                algorithms.SM4(self.SM4_KEY),
                modes.ECB(),
                backend=default_backend()
            )
            encryptor = cipher.encryptor()
            encrypted = encryptor.update(padded_data) + encryptor.finalize()
            return base64.b64encode(encrypted).decode()
        except Exception as e:
            raise EdgeEncryptionError(f"Encryption failed: {e}") from e

    def _decrypt(self, data: str) -> bytes:
        """
        Decrypt data using SM4 ECB mode with PKCS7 unpadding.

        Args:
            data: Base64 encoded encrypted string

        Returns:
            Decrypted raw bytes
        """
        try:
            padded = data + '=' * ((4 - len(data) % 4) % 4)
            encrypted = base64.urlsafe_b64decode(padded)
            cipher = Cipher(
                algorithms.SM4(self.SM4_KEY),
                modes.ECB(),
                backend=default_backend()
            )
            decryptor = cipher.decryptor()
            decrypted = decryptor.update(encrypted) + decryptor.finalize()
            return self._pkcs7_unpad(decrypted)
        except Exception as e:
            raise EdgeEncryptionError(f"Decryption failed: {e}") from e

    def _request(
        self,
        method: str,
        path: str,
        body: dict | None = None,
        timeout: float = 5.0,
    ) -> dict[str, Any]:
        """
        Make an encrypted request to the edge server.

        Args:
            method: HTTP method (GET, POST, PUT, PATCH, DELETE)
            path: API path (e.g., /edge/admin/upstreams)
            body: Request body dict (will be encrypted and sent as JSON string)
            timeout: 请求超时秒数；默认 5s 满足常规 CRUD，已知慢端点单独放宽
                （plugins/reload 热重载 30s，静态资源 raw_put 30s）

        Returns:
            Decrypted response dictionary
        """
        import httpx

        headers = {
            "X-API-KEY": self.api_key,
            "Content-Type": "application/json"
        }
        headers = self._relay_aware_headers(headers)

        url = f"{self.edge_url}{path}"

        try:
            if method == "GET":
                response = httpx.get(url, headers=headers, timeout=timeout, trust_env=False)
            elif method == "POST":
                encrypted_body = self._encrypt(json.dumps(body).encode())
                response = httpx.post(url, headers=headers, content=encrypted_body, timeout=timeout, trust_env=False)
            elif method == "PUT":
                encrypted_body = self._encrypt(json.dumps(body).encode())
                response = httpx.put(url, headers=headers, content=encrypted_body, timeout=timeout, trust_env=False)
            elif method == "PATCH":
                encrypted_body = self._encrypt(json.dumps(body).encode())
                response = httpx.patch(url, headers=headers, content=encrypted_body, timeout=timeout, trust_env=False)
            elif method == "DELETE":
                response = httpx.delete(url, headers=headers, timeout=timeout, trust_env=False)
            else:
                raise ValueError(f"Unsupported HTTP method: {method}")
        except httpx.TimeoutException as e:
            raise EdgeConnectionError(self._conn_error_msg(f"Edge 管理面请求超时：{url}（检查节点网络与 Edge 服务状态后重试）")) from e
        except httpx.ConnectError as e:
            raise EdgeConnectionError(self._conn_error_msg(f"无法连接 Edge 管理面：{url}（检查节点网络、防火墙与 Edge 服务状态）")) from e

        # 网关白名单拦截（网关对白名单外目标 return 403，body 非 Edge JSON 错误结构）：
        # 映射为可定位提示，避免运维把"忘下发配置"当 Edge 故障排障（G11）。
        self._check_relay_whitelist_403(response)

        if response.status_code not in (200, 201, 204):
            try:
                error_data = json.loads(response.text)
                raise EdgeAPIError(
                    response.status_code,
                    error_data.get("error_msg", "Unknown error"),
                    error_data
                )
            except json.JSONDecodeError:
                try:
                    error_body = self._decrypt(response.text)
                    error_data = json.loads(error_body)
                    raise EdgeAPIError(
                        response.status_code,
                        error_data.get("error_msg", "Unknown error"),
                        error_data
                    )
                except EdgeEncryptionError:
                    # 响应既非 JSON 也非密文：多为 HTML 错误页（节点未启用对应功能/管理面异常）——
                    # 转译为简洁中文，不把整页 HTML 塞进异常消息（2026-12-15 实测）
                    raise EdgeAPIError(
                        response.status_code,
                        "Edge 管理面返回 HTML 错误页——常见于该节点未启用对应功能（如 stream 模式未开启）或管理面异常",
                    )

        if response.status_code == 204 or not response.text:
            return {}

        try:
            decrypted = self._decrypt(response.text)
            return json.loads(decrypted)
        except EdgeEncryptionError:
            try:
                return json.loads(response.text)
            except json.JSONDecodeError:
                return {"raw_response": response.text}

    def _looks_like_edge_error(self, text: str) -> bool:
        """判断 403 响应体是否为 Edge API 的 JSON 错误结构（区分网关拦截与 Edge 拒绝）。"""
        try:
            data = json.loads(text)
        except (json.JSONDecodeError, TypeError):
            return False
        return isinstance(data, dict) and "error_msg" in data

    def _relay_aware_headers(self, headers: dict[str, str]) -> dict[str, str]:
        """经中继网关时统一补目标头（P2① 唯一赋值点；M9 教训：raw_delete 曾漏带）。"""
        if self.relay_target:
            headers["X-Edge-Target"] = self.relay_target
        return headers

    def _check_relay_whitelist_403(self, response) -> None:
        """403 且非 Edge 自身报错 → 统一转译白名单提示（P2① 文案唯一出处）。"""
        if response.status_code == 403 and self.relay_target and not self._looks_like_edge_error(response.text):
            raise EdgeAPIError(403, "目标不在该局网关白名单，请执行配置下发")

    def raw_put(
        self,
        path: str,
        data: bytes,
    ) -> dict[str, Any]:
        """Send raw bytes to edge server via PUT without SM4 encryption.

        Used for binary data transfer (e.g., ZIP files) where JSON
        serialization and encryption are not applicable.

        Args:
            path: API path (e.g., /edge/admin/static_resources/myapp)
            data: Raw binary data to send

        Returns:
            Decrypted or plain JSON response dictionary
        """
        import httpx

        headers = {
            "X-API-KEY": self.api_key,
            "Content-Type": "application/octet-stream",
        }
        headers = self._relay_aware_headers(headers)

        url = f"{self.edge_url}{path}"

        try:
            response = httpx.put(url, headers=headers, content=data, timeout=30.0, trust_env=False)
        except httpx.TimeoutException as e:
            raise EdgeConnectionError(self._conn_error_msg(f"Edge 管理面请求超时：{url}（检查节点网络与 Edge 服务状态后重试）")) from e
        except httpx.ConnectError as e:
            raise EdgeConnectionError(self._conn_error_msg(f"无法连接 Edge 管理面：{url}（检查节点网络、防火墙与 Edge 服务状态）")) from e

        self._check_relay_whitelist_403(response)

        if response.status_code not in (200, 201, 204):
            try:
                error_data = json.loads(response.text)
                raise EdgeAPIError(
                    response.status_code,
                    error_data.get("error_msg", "Unknown error"),
                    error_data
                )
            except json.JSONDecodeError:
                try:
                    error_body = self._decrypt(response.text)
                    error_data = json.loads(error_body)
                    raise EdgeAPIError(
                        response.status_code,
                        error_data.get("error_msg", "Unknown error"),
                        error_data
                    )
                except EdgeEncryptionError:
                    # 响应既非 JSON 也非密文：多为 HTML 错误页（节点未启用对应功能/管理面异常）——
                    # 转译为简洁中文，不把整页 HTML 塞进异常消息（2026-12-15 实测）
                    raise EdgeAPIError(
                        response.status_code,
                        "Edge 管理面返回 HTML 错误页——常见于该节点未启用对应功能（如 stream 模式未开启）或管理面异常",
                    )

        if response.status_code == 204 or not response.text:
            return {}

        try:
            decrypted = self._decrypt(response.text)
            return json.loads(decrypted)
        except EdgeEncryptionError:
            try:
                return json.loads(response.text)
            except json.JSONDecodeError:
                return {"raw_response": response.text}

    RESOURCE_PATHS = {
        "upstream": "/edge/admin/upstreams",
        "route": "/edge/admin/routes",
        "plugin_config": "/edge/admin/plugin_configs",
        "global_rule": "/edge/admin/global_rules",
        "plugin_metadata": "/edge/admin/plugin_metadata",
        "plugin": "/edge/admin/plugins",
        # stream 阶段同资源不同存储（plugin-metadata-dual-legs）
        "stream_plugin_metadata": "/stream/edge/admin/plugin_metadata",
        "stream_plugin": "/stream/edge/admin/plugins",
        "stream_route": "/stream/edge/admin/routes",
        "ssl": "/edge/admin/ssl",
    }

    ACTION_METHOD = {
        "list": "GET", "get": "GET", "create": "POST",
        "update": "PUT", "patch": "PATCH", "delete": "DELETE",
        "reload": "PUT",
    }

    def api(self, resource: str, action: str, resource_id: str | None = None, data: dict | None = None, sub_path: str | None = None) -> dict[str, Any]:
        """Generic Edge API resource method.

        Args:
            resource: Resource type key from RESOURCE_PATHS
            action: Action key from ACTION_METHOD
            resource_id: Optional resource identifier for single-resource operations
            data: Optional request body
            sub_path: Optional sub-path for targeted operations
        """
        base = self.RESOURCE_PATHS[resource]
        method = self.ACTION_METHOD[action]
        path = base
        if resource_id:
            path += f"/{resource_id}"
        if sub_path:
            path += f"/{sub_path}"
        if action == "list":
            response = self._request(method, path)
            return self._parse_node_list(response)
        return self._request(method, path, data)

    # ── Upstream API methods ──

    def get_upstream(self, upstream_id: str) -> dict[str, Any]:
        return self.api("upstream", "get", upstream_id)

    def list_upstreams(self) -> dict[str, Any]:
        return self.api("upstream", "list")

    def create_upstream(self, data: dict[str, Any]) -> dict[str, Any]:
        return self.api("upstream", "create", data=data)

    def update_upstream(self, upstream_id: str, data: dict[str, Any]) -> dict[str, Any]:
        return self.api("upstream", "update", upstream_id, data)

    def delete_upstream(self, upstream_id: str) -> dict[str, Any]:
        return self.api("upstream", "delete", upstream_id)

    def patch_upstream(self, upstream_id: str, data: dict[str, Any], path: str | None = None) -> dict[str, Any]:
        if path:
            return self.api("upstream", "patch", upstream_id, data, sub_path=path)
        return self.api("upstream", "patch", upstream_id, data)

    @staticmethod
    def convert_upstream_to_edge_format(
        upstream_id: int,
        name: str,
        load_balance: str,
        targets: list[dict],
        hash_on: str | None = None,
        key: str | None = None,
        checks: dict[str, Any] | None = None,
        retries: int | None = None,
        retry_timeout: int | None = None,
        timeout: dict[str, Any] | None = None,
        pass_host: str | None = None,
        upstream_host: str | None = None,
        scheme: str | None = None,
        keepalive_pool: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        type_mapping = {
            "weighted_roundrobin": "roundrobin",
            "chash": "chash",
            "roundrobin": "roundrobin",
            "ewma": "ewma",
            "least_conn": "least_conn",
        }
        upstream_type = type_mapping.get(load_balance, "roundrobin")

        edge_nodes = {}
        for t in targets:
            edge_nodes[t["target"]] = t.get("weight", 1)

        result = {
            "type": upstream_type,
            "name": name,
            "nodes": edge_nodes,
        }
        if load_balance == "chash":
            result["hash_on"] = hash_on or "vars"
            result["key"] = key or ""
        if checks:
            result["checks"] = checks
        if retries is not None:
            result["retries"] = retries
        if retry_timeout is not None:
            result["retry_timeout"] = retry_timeout
        if timeout:
            result["timeout"] = timeout
        if pass_host:
            result["pass_host"] = pass_host
        if upstream_host:
            result["upstream_host"] = upstream_host
        if scheme:
            result["scheme"] = scheme
        if keepalive_pool:
            result["keepalive_pool"] = keepalive_pool

        return result

    # ── Route API methods ──

    def update_route(self, edge_uuid: str, data: dict[str, Any]) -> dict[str, Any]:
        return self.api("route", "update", edge_uuid, data)

    def delete_route(self, edge_uuid: str) -> dict[str, Any]:
        return self.api("route", "delete", edge_uuid)

    def patch_route(self, edge_uuid: str, data: dict[str, Any]) -> dict[str, Any]:
        return self.api("route", "patch", edge_uuid, data)

    @staticmethod
    def convert_route_to_edge_format(
        edge_uuid: str,
        name: str,
        uri: str,
        methods: str | None,
        hosts: str | None,
        upstream_edge_uuid: str | None,
        priority: int,
        vars_json: str | None,
        plugins: list[dict] | None,
        status: int = 1,
        plugin_config_ids: list[str] | None = None,
        enable_websocket: bool | None = None,
    ) -> dict[str, Any]:
        """Convert local route format to edge API format."""
        edge_route = {
            "name": name,
            "uri": uri,
            "status": status,
        }

        if methods:
            edge_route["methods"] = methods.split(",") if isinstance(methods, str) else methods

        if hosts:
            edge_route["hosts"] = hosts.split(",") if isinstance(hosts, str) else hosts

        if upstream_edge_uuid:
            edge_route["upstream_id"] = upstream_edge_uuid

        if priority:
            edge_route["priority"] = priority

        if vars_json:
            try:
                parsed = json.loads(vars_json)
                if isinstance(parsed, list) and len(parsed) > 0:
                    edge_route["vars"] = parsed
            except json.JSONDecodeError:
                pass

        if plugin_config_ids:
            edge_route["plugin_config_ids"] = plugin_config_ids

        if enable_websocket:
            edge_route["enable_websocket"] = True

        if plugins:
            edge_plugins = {}
            for p in plugins:
                if isinstance(p, dict):
                    plugin_name = p.get('plugin_name')
                    plugin_config = p.get('config')
                else:
                    plugin_name = getattr(p, 'plugin_name', None)
                    plugin_config = getattr(p, 'config', None)
                if plugin_name:
                    try:
                        edge_plugins[plugin_name] = json.loads(plugin_config) if isinstance(plugin_config, str) else (plugin_config or {})
                    except (json.JSONDecodeError, TypeError):
                        edge_plugins[plugin_name] = {}
            if edge_plugins:
                edge_route["plugins"] = edge_plugins
                # DNS query routes with dns_upstream plugin but no upstream
                # need a dummy upstream for Edge API compatibility
                if not upstream_edge_uuid and "dns_upstream" in edge_plugins:
                    edge_route["upstream"] = {"nodes": {"127.0.0.1:1": 1}}

        return edge_route

    def _parse_node_list(self, response: dict[str, Any]) -> list[dict[str, Any]]:
        if not isinstance(response, dict):
            return []
        node = response.get("node", {})
        if isinstance(node, dict) and node.get("dir"):
            nodes = node.get("nodes", [])
            if isinstance(nodes, dict):
                return [nodes] if nodes else []
            return nodes if isinstance(nodes, list) else []
        if "list" in response:
            items = response["list"]
            return items if isinstance(items, list) else []
        if "nodes" in response:
            items = response["nodes"]
            return items if isinstance(items, list) else []
        return [node] if node else []

    def list_routes(self) -> list[dict[str, Any]]:
        return self.api("route", "list")

    def get_route(self, route_id: str) -> dict[str, Any] | None:
        return self.api("route", "get", route_id)

    def create_route(self, data: dict[str, Any]) -> dict[str, Any]:
        return self.api("route", "create", data=data)

    def list_plugins(self) -> list[dict[str, Any]]:
        return self.api("plugin", "list")

    def list_global_rules(self) -> list[dict[str, Any]]:
        return self.api("global_rule", "list")

    def get_global_rule(self, rule_id: str) -> dict[str, Any]:
        return self.api("global_rule", "get", rule_id)

    def create_global_rule(self, rule_id: str, data: dict[str, Any]) -> dict[str, Any]:
        return self.api("global_rule", "update", rule_id, data)

    def update_global_rule(self, rule_id: str, data: dict[str, Any]) -> dict[str, Any]:
        return self.api("global_rule", "patch", rule_id, data)

    def delete_global_rule(self, rule_id: str) -> dict[str, Any]:
        return self.api("global_rule", "delete", rule_id)

    # ── Plugin Configs API methods ──

    def list_plugin_configs(self) -> list[dict[str, Any]]:
        return self.api("plugin_config", "list")

    def get_plugin_config(self, config_id: str) -> dict[str, Any]:
        return self.api("plugin_config", "get", config_id)

    def create_plugin_config(self, config_id: str, data: dict[str, Any]) -> dict[str, Any]:
        return self.api("plugin_config", "update", config_id, data)

    def update_plugin_config(self, config_id: str, data: dict[str, Any]) -> dict[str, Any]:
        return self.api("plugin_config", "patch", config_id, data)

    def delete_plugin_config(self, config_id: str) -> dict[str, Any]:
        return self.api("plugin_config", "delete", config_id)

    # ── Stream Route API methods ──

    def list_stream_routes(self) -> list[dict[str, Any]]:
        return self.api("stream_route", "list")

    def get_stream_route(self, route_id: str) -> dict[str, Any] | None:
        return self.api("stream_route", "get", route_id)

    def create_stream_route(self, data: dict[str, Any]) -> dict[str, Any]:
        return self.api("stream_route", "create", data=data)

    def update_stream_route(self, route_id: str, data: dict[str, Any]) -> dict[str, Any]:
        return self.api("stream_route", "update", route_id, data)

    def delete_stream_route(self, route_id: str) -> dict[str, Any]:
        return self.api("stream_route", "delete", route_id)

    # ── Plugin Metadata API methods ──

    def list_plugin_metadata(self) -> list[dict[str, Any]]:
        return self.api("plugin_metadata", "list")

    # ── Stream 阶段（/stream 前缀，独立元数据存储）──────

    def list_plugin_metadata_stream(self) -> list[dict[str, Any]]:
        return self.api("stream_plugin_metadata", "list")

    def create_plugin_metadata_stream(self, plugin_name: str, data: dict[str, Any]) -> dict[str, Any]:
        return self.api("stream_plugin_metadata", "update", plugin_name, data)

    def delete_plugin_metadata_stream(self, plugin_name: str) -> dict[str, Any]:
        return self.api("stream_plugin_metadata", "delete", plugin_name)

    def reload_plugins_stream(self) -> dict[str, Any]:
        """stream 阶段插件热载（与 HTTP 腿同超时口径 30s）。"""
        return self._request("PUT", "/stream/edge/admin/plugins/reload", {}, timeout=30.0)

    def get_plugin_metadata(self, plugin_name: str) -> dict[str, Any]:
        return self.api("plugin_metadata", "get", plugin_name)

    def create_plugin_metadata(self, plugin_name: str, data: dict[str, Any]) -> dict[str, Any]:
        return self.api("plugin_metadata", "update", plugin_name, data)

    def delete_plugin_metadata(self, plugin_name: str) -> dict[str, Any]:
        return self.api("plugin_metadata", "delete", plugin_name)

    def update_plugin_metadata(self, plugin_name: str, data: dict[str, Any]) -> dict[str, Any]:
        return self.api("plugin_metadata", "patch", plugin_name, data)

    # ── SSL Certificate API methods ──

    def list_ssl(self) -> list[dict[str, Any]]:
        return self.api("ssl", "list")

    def delete_ssl(self, cert_id: str) -> dict[str, Any]:
        return self.api("ssl", "delete", cert_id)

    def raw_delete(self, path: str) -> dict[str, Any]:
        """Send a DELETE request without SM4 encryption."""
        import httpx

        headers = {
            "X-API-KEY": self.api_key,
        }
        # 经中继网关时必须携带目标头（与 raw_put 对齐），否则删除请求打到
        # 网关默认 vhost 而 404（code-review-2026-10-04 M9）。
        headers = self._relay_aware_headers(headers)

        url = f"{self.edge_url}{path}"

        try:
            response = httpx.delete(url, headers=headers, timeout=10.0, trust_env=False)
        except httpx.TimeoutException as e:
            raise EdgeConnectionError(self._conn_error_msg(f"Edge 管理面请求超时：{url}（检查节点网络与 Edge 服务状态后重试）")) from e
        except httpx.ConnectError as e:
            raise EdgeConnectionError(self._conn_error_msg(f"无法连接 Edge 管理面：{url}（检查节点网络、防火墙与 Edge 服务状态）")) from e

        self._check_relay_whitelist_403(response)

        if response.status_code not in (200, 201, 204):
            try:
                error_data = json.loads(response.text)
                raise EdgeAPIError(
                    response.status_code,
                    error_data.get("error_msg", "Unknown error"),
                    error_data,
                )
            except json.JSONDecodeError:
                raise EdgeAPIError(response.status_code, response.text)

        if response.status_code == 204 or not response.text:
            return {}

        return json.loads(response.text)

    def reload_plugins(self) -> dict[str, Any]:
        """Reload plugins on edge server.

        插件热重载是已知慢端点：节点磁盘慢/负载高时可远超常规 CRUD 耗时
        （2026-10-30 用户在 10.6.98.224 本地实测 20s），5s 必假失败（服务端
        重载实际完成、平台报超时）——单独放宽到 30s，对齐 raw_put 静态资源通道。
        """
        return self._request("PUT", "/edge/admin/plugins/reload", {}, timeout=30.0)

    def list_available_plugins(self) -> list[str]:
        """List available plugin names from edge server."""
        response = self._request("GET", "/edge/admin/plugins/list")
        if isinstance(response, list):
            return response
        return []