"""Deployment-level feature configuration.

Reads features.yaml at startup and provides helpers for feature gating
and plugin whitelisting throughout the application.

Design decisions:
- Features not listed in features.yaml default to enabled (opt-out model).
- enabled_plugins: empty list = no restriction, non-empty = hard whitelist.
- On parse/validation error, raises FeaturesConfigError with a clear message
  (already printed to stderr at the exact failure site).
- Hot reload (get_features/get_branding with a last-good config in memory)
  degrades on failure: warn once + keep serving the previous valid config
  (features-hot-reload-hardening). First load stays fail-fast (sys.exit).
"""

import sys
from pathlib import Path

import yaml

# ── Known feature names ────────────────────────────────────────────────
# Used for validation: any unknown feature name in features.yaml causes a
# startup error.  Add new features here when introducing them.
KNOWN_FEATURES: frozenset[str] = frozenset({
    "edge_client",
    "edge_import",
    "tools",
    "install_openresty",
    "install_edge",
    "plugin_switches",
    "metrics",
    "edge_env",
    "edge_env_expert_mode",
    "stream_proxy",
    "ssl_cert",
    "dns_proxy_udp",
    "dns_proxy_http",
    "task_center",
    "database_management",
    "db_migration",
    "db_backup",
    "edge_autostart",
    "ansible_inventory",
    "clickhouse_config",
    "audit_log",
    "relay_gateway",
    "force_default_password_change",
    # 待发布聚合页入口开关（pending-changes-feature-gate）：无自有端点的纯前端只读聚合，
    # 只控制菜单/路由/⌘K 三处入口；数据端点由各域自身特性键门控
    "pending_changes",
})

# Known concurrency parameter names in the `concurrency` namespace.
# Add new tunables here when introducing them.
KNOWN_CONCURRENCY_KEYS: frozenset[str] = frozenset({
    "max_playbooks",
    "batch_action",
})

# Branding namespace (branding-configuration): deployment-level display name
# and version consumed by the login page, sidebar and browser tab title via
# GET /system/features.  Same contract as `concurrency`: unknown keys are a
# startup error; missing namespace / keys fall back to the built-in defaults
# (which reproduce the historical hardcoded strings verbatim).
KNOWN_BRANDING_KEYS: frozenset[str] = frozenset({
    "system_name",
    "brand_name",
    "product_name",
    "version",
})

BRANDING_DEFAULTS: dict[str, str] = {
    "system_name": "磐石",
    "brand_name": "磐石 Gateway",
    "product_name": "Panshi Gateway Admin",
    "version": "v1.0",
}

# 容量上限命名空间（static-zip-limit-config / page-size-policy）：部署级策略，每实例一值。
# 语义与 `concurrency` 同款：未知键 / bool / 非 int / 越界 → 启动报错退出；
# 未配置 → 校验阶段回写缺省值（GET /system/features 恒定透出完整键集）。
# 调大 `static_zip_max_mb` 前必须同步调大 nginx 侧上限，否则上传能过、发布 413：
#   经中继发布腿 → 网关 nginx `client_max_body_size`；
#   直连发布腿   → 各 Edge 节点 edge.env 的 `client_max_body_size`（未配置时 nginx 默认 1m）。
KNOWN_LIMIT_KEYS: frozenset[str] = frozenset({
    "static_zip_max_mb",
    "page_size_max",
})

LIMIT_DEFAULTS: dict[str, int] = {
    "static_zip_max_mb": 32,
    # 分页单页上限（page-size-policy P1）：部署可调，缺省沿用历史值 500
    "page_size_max": 500,
}

# 各键合法区间（闭区间）
LIMIT_RANGES: dict[str, tuple[int, int]] = {
    "static_zip_max_mb": (1, 2048),
    # 低于 100 会让表格分页不可用；高于 5000 与发版级硬上限 PAGE_SIZE_HARD_MAX 冲突
    "page_size_max": (100, 5000),
}

# 各键单位（错误提示用）
LIMIT_UNITS: dict[str, str] = {
    "static_zip_max_mb": "MB",
    "page_size_max": "条",
}

# 外观命名空间（modal-universal-redesign）：部署级外观基线，每实例一值。
# 语义与 branding 同构：未知键 / 非映射 / 枚举外值 → 启动报错退出；
# 未配置 → 校验阶段回写缺省值（GET /system/features 恒定透出完整键集）。
# modal_header：通用弹窗头部形态——solid = 品牌色实底（默认），tint = 淡 accent 底。
# 前端启动经 /system/features 读取后挂 html.modal-header-tint 根类（页面刷新生效）。
KNOWN_APPEARANCE_KEYS: frozenset[str] = frozenset({
    "modal_header",
    "accent",
    "login_layout",
    "login_features",
})

APPEARANCE_DEFAULTS: dict[str, object] = {
    "modal_header": "tint",
    "accent": "cyan",
    # 登录页布局（login-layout-variants）：classic = 原版精修单卡（默认）/ split = 分屏叙事
    "login_layout": "classic",
    # 登录页分屏布局品牌面能力介绍：未配置用内置三条（均无门控能力，避开「可观测」类
    # 特性门控项）；条目 = {icon?, title, desc?}。与 login_layout 同居 appearance，
    # 登录页两处旋钮一处找（2026-12-08 用户实测两次错置后裁决迁移）。
    "login_features": [
        {"icon": "◈", "title": "多集群统一纳管", "desc": "集群 / 节点 / 上游 / 路由一站式配置管理"},
        {"icon": "⇄", "title": "发布先看差异", "desc": "保存 ≠ 发布：变更先预览，版本可回滚"},
        {"icon": "✓", "title": "待发布一站审阅", "desc": "跨集群待发布内容集中核对与发布"},
    ],
}

APPEARANCE_ENUMS: dict[str, frozenset[str]] = {
    "modal_header": frozenset({"solid", "tint", "white"}),
    "accent": frozenset({"cyan", "cyan-deep", "cyan-mist", "ocean", "slate"}),
    "login_layout": frozenset({"classic", "split"}),
}

# ── Module-level cache with mtime-based invalidation ──────────────────
_features: dict | None = None
_features_mtime: float = 0.0


class FeaturesConfigError(RuntimeError):
    """features.yaml 解析/校验失败（具体原因已在失败点打印到 stderr）。"""

# T4/M6：锚定 backend 根，与进程 CWD 无关（features.yaml 位于 backend/ 下）
_FEATURES_PATH = Path(__file__).resolve().parents[2] / "features.yaml"


# ── Public helpers ─────────────────────────────────────────────────────


def get_features() -> dict:
    """Return the full parsed features dict, re-reading when file changes."""
    global _features, _features_mtime
    p = _FEATURES_PATH
    try:
        current_mtime = p.stat().st_mtime if p.exists() else 0.0
    except OSError:
        current_mtime = 0.0
    if _features is None or current_mtime != _features_mtime:
        # 注意：必须显式传 p——load_features 的默认参数在定义时绑定，
        # 与 _FEATURES_PATH 脱节会导致"stat 一个文件、重载另一个文件"。
        # strict 仅在首载（无可用配置）时为 True；热加载失败沿用 last-good
        # （features-hot-reload-hardening），不再置空 _features 强制重载。
        return load_features(str(p), strict=_features is None)
    return _features


def feature_enabled(name: str) -> bool:
    """Return True if the given feature is enabled (default: True)."""
    return get_features().get("features", {}).get(name, True)


def is_default_password_guard_enabled() -> bool:
    """默认口令守卫总开关（default-password-guard-switch D1）。

    显式 opt-in：未列出/false = 关闭，不沿用 feature_enabled 的 opt-out 缺省
    （对齐 relay_gateway 先例）。mtime 热加载，改完即时生效免重启。
    登录标记（auth.py）与请求拦截（deps.py）同源读本助手，禁止两处各自读取。
    """
    return bool(
        get_features().get("features", {}).get("force_default_password_change", False)
    )


def get_enabled_plugins() -> list[str]:
    """Return the enabled-plugins whitelist (empty list = no restriction)."""
    return get_features().get("enabled_plugins", [])


def get_global_rule_plugins() -> list[str]:
    """Return the global-rule plugin whitelist (empty list = no restriction).

    专用清单（global-rule-ux-close-loop D8）：约束全局规则两入口的可用插件
    选择，不承担 enabled_plugins 的部署级全平台启用语义。空/未配置 = 不限制。
    """
    return get_features().get("global_rule_plugins", [])


def get_plugin_metadata_plugins() -> list[str]:
    """Return the plugin-metadata plugin whitelist (empty list = no restriction).

    专用清单（plugin-metadata-plugins-config）：约束插件元数据两添加入口的
    可用插件选择，不承担 enabled_plugins 的部署级全平台启用语义。
    空/未配置 = 不限制；写死字段 enable_metadata 已退役，本清单是唯一事实源。
    """
    return get_features().get("plugin_metadata_plugins", [])


def get_concurrency(name: str, default: int) -> int:
    """Return a concurrency parameter value (default when not configured)."""
    return get_features().get("concurrency", {}).get(name, default)


def get_branding() -> dict[str, str]:
    """Return the branding dict with all 4 keys (defaults filled in at load time)."""
    return get_features().get("branding") or dict(BRANDING_DEFAULTS)


def page_size_max() -> int:
    """分页单页上限（page-size-policy P1 唯一读取点）。

    mtime 热加载：改 features.yaml 即生效免重启。未配置/缺键回落 500
    （load_features 已在校验阶段回写缺省，此处兜底防御）。硬上限
    `app.config.PAGE_SIZE_HARD_MAX` 是发版级防线，不在此处收紧。
    """
    limits = get_features().get("limits")
    if not isinstance(limits, dict):
        return LIMIT_DEFAULTS["page_size_max"]
    value = limits.get("page_size_max", LIMIT_DEFAULTS["page_size_max"])
    return int(value)


def static_zip_max_mb() -> int:
    """静态资源 zip 上传体积上限（MB，static-zip-limit-config 唯一读取点）。

    mtime 热加载：改 features.yaml 即生效免重启。未配置/缺键回落 32
    （load_features 已在校验阶段回写缺省，此处兜底防御）。
    """
    limits = get_features().get("limits")
    if not isinstance(limits, dict):
        return LIMIT_DEFAULTS["static_zip_max_mb"]
    value = limits.get("static_zip_max_mb", LIMIT_DEFAULTS["static_zip_max_mb"])
    return int(value)


# ── Loading & validation ──────────────────────────────────────────────


def load_features(path: str = "features.yaml", *, strict: bool = True) -> dict:
    """Read and validate *path*, then cache and return the result.

    Rules:
    - File not found → default config (all enabled, no plugin restrictions).
    - Malformed YAML / invalid structure / unknown keys → 校验点打印具体原因并 raise
      FeaturesConfigError。
    - strict=True（缺省，启动/首载）：捕获后 sys.exit(1)——fail-fast 防拼写错误。
    - strict=False（热加载，features-hot-reload-hardening）：打印告警后**沿用内存中
      的上一份可用配置**（_features 不动），并把失败文件的 mtime 记入缓存——同一份
      坏文件不逐请求重试告警，文件再次修改后自动恢复重载。
    """
    global _features, _features_mtime

    p = Path(path)

    if not p.exists():
        _features = {
            "features": {},
            "enabled_plugins": [],
            "branding": dict(BRANDING_DEFAULTS),
            "limits": dict(LIMIT_DEFAULTS),
            "appearance": dict(APPEARANCE_DEFAULTS),
        }
        _features_mtime = 0.0
        return _features

    try:
        raw = yaml.safe_load(p.read_text(encoding="utf-8"))
        _validate(raw)
        _validate_concurrency(raw)
        _validate_branding(raw)
        _validate_limits(raw)
        _validate_appearance(raw)
    except FeaturesConfigError:
        if strict:
            sys.exit(1)
        print(
            "错误: features.yaml 热加载失败，沿用上一份可用配置"
            "（修正 features.yaml 后将自动恢复重载）",
            file=sys.stderr,
        )
        if _features is not None:
            # 失败 mtime 记账：同一份坏文件不逐请求重试告警；文件再改即自然重试
            try:
                _features_mtime = p.stat().st_mtime
            except OSError:
                _features_mtime = 0.0
            return _features
        raise
    except yaml.YAMLError as exc:
        print(f"错误: features.yaml 格式解析失败: {exc}", file=sys.stderr)
        if strict:
            sys.exit(1)
        print(
            "错误: features.yaml 热加载失败，沿用上一份可用配置"
            "（修正 features.yaml 后将自动恢复重载）",
            file=sys.stderr,
        )
        if _features is not None:
            try:
                _features_mtime = p.stat().st_mtime
            except OSError:
                _features_mtime = 0.0
            return _features
        raise FeaturesConfigError("features.yaml 格式解析失败")

    _features = raw  # type: ignore[assignment]
    try:
        _features_mtime = p.stat().st_mtime
    except OSError:
        _features_mtime = 0.0
    return _features


def _validate(config: dict) -> None:
    """Validate structure & values; prints error and exits on failure."""
    if not isinstance(config, dict):
        print("错误: features.yaml 必须是一个字典结构", file=sys.stderr)
        raise FeaturesConfigError("features.yaml 校验失败")

    features = config.get("features", {})
    if not isinstance(features, dict):
        print("错误: features.yaml 中 'features' 必须是映射（字典）", file=sys.stderr)
        raise FeaturesConfigError("features.yaml 校验失败")

    unknown = [k for k in features if k not in KNOWN_FEATURES]
    if unknown:
        print(
            f"错误: features.yaml 包含未知功能名 {unknown}。"
            f" 允许的功能名: {sorted(KNOWN_FEATURES)}",
            file=sys.stderr,
        )
        raise FeaturesConfigError("features.yaml 校验失败")

    for key, val in features.items():
        if not isinstance(val, bool):
            print(
                f"错误: features.yaml 中 '{key}' 的值必须是 true 或 false，"
                f" 当前值: {val} (类型: {type(val).__name__})",
                file=sys.stderr,
            )
            raise FeaturesConfigError("features.yaml 校验失败")

    plugins = config.get("enabled_plugins", [])
    if plugins is None:
        config["enabled_plugins"] = []
    elif not isinstance(plugins, list):
        print("错误: features.yaml 中 'enabled_plugins' 必须是列表", file=sys.stderr)
        raise FeaturesConfigError("features.yaml 校验失败")

    # 顶层专用清单 key（global-rule-ux-close-loop D8）：与 enabled_plugins 同级，
    # 非列表显式报错退出；未配置/None 归一为 []（= 不限制）。
    # 顶层未知 key 不拒绝（concurrency 先例：unknown 检查仅作用于 features 映射内部）。
    global_rule_plugins = config.get("global_rule_plugins", [])
    if global_rule_plugins is None:
        config["global_rule_plugins"] = []
    elif not isinstance(global_rule_plugins, list):
        print("错误: features.yaml 中 'global_rule_plugins' 必须是列表", file=sys.stderr)
        raise FeaturesConfigError("features.yaml 校验失败")

    # 顶层专用清单 key（plugin-metadata-plugins-config）：同 global_rule_plugins
    # 形态校验；约束插件元数据两添加入口（旧写死字段 enable_metadata 已退役）。
    plugin_metadata_plugins = config.get("plugin_metadata_plugins", [])
    if plugin_metadata_plugins is None:
        config["plugin_metadata_plugins"] = []
    elif not isinstance(plugin_metadata_plugins, list):
        print("错误: features.yaml 中 'plugin_metadata_plugins' 必须是列表", file=sys.stderr)
        raise FeaturesConfigError("features.yaml 校验失败")


def _validate_concurrency(config: dict) -> None:
    """Validate the ``concurrency`` namespace; prints error and exits on failure."""
    cc = config.get("concurrency", {})
    if cc is None:
        config["concurrency"] = {}
        return
    if not isinstance(cc, dict):
        print("错误: features.yaml 中 'concurrency' 必须是映射（字典）", file=sys.stderr)
        raise FeaturesConfigError("features.yaml 校验失败")

    unknown = [k for k in cc if k not in KNOWN_CONCURRENCY_KEYS]
    if unknown:
        print(
            f"错误: features.yaml 包含未知并发参数 {unknown}。"
            f" 允许的参数名: {sorted(KNOWN_CONCURRENCY_KEYS)}",
            file=sys.stderr,
        )
        raise FeaturesConfigError("features.yaml 校验失败")

    for key, val in cc.items():
        if isinstance(val, bool) or not isinstance(val, int) or not (1 <= val <= 50):
            print(
                f"错误: features.yaml 中 'concurrency.{key}' 必须是 1-50 的整数，"
                f" 当前值: {val} (类型: {type(val).__name__})",
                file=sys.stderr,
            )
            raise FeaturesConfigError("features.yaml 校验失败")


def _validate_branding(config: dict) -> None:
    """Validate the ``branding`` namespace; prints error and exits on failure.

    branding-configuration：未配置 → 整组回落内置默认值（行为与历史硬编码一致）；
    部分配置 → 缺失 key 补默认值（合并语义）；未知 key / 值非字符串 → 报错退出，
    防止拼写错误导致配置静默失效（对齐 KNOWN_FEATURES / KNOWN_CONCURRENCY_KEYS 哲学）。
    校验通过后将合并结果写回 config，GET /system/features 由此透出完整 4 key。
    """
    branding = config.get("branding")
    if branding is None:
        config["branding"] = dict(BRANDING_DEFAULTS)
        return
    if not isinstance(branding, dict):
        print(
            "错误: features.yaml 中 'branding' 必须是映射（字典），"
            f" 当前值: {branding} (类型: {type(branding).__name__})",
            file=sys.stderr,
        )
        raise FeaturesConfigError("features.yaml 校验失败")

    unknown = [k for k in branding if k not in KNOWN_BRANDING_KEYS]
    if unknown:
        print(
            f"错误: features.yaml 包含未知品牌配置项 {unknown}。"
            f" 允许的配置项: {sorted(KNOWN_BRANDING_KEYS)}",
            file=sys.stderr,
        )
        raise FeaturesConfigError("features.yaml 校验失败")

    for key, val in branding.items():
        if not isinstance(val, str):
            print(
                f"错误: features.yaml 中 'branding.{key}' 必须是字符串，"
                f" 当前值: {val} (类型: {type(val).__name__})",
                file=sys.stderr,
            )
            raise FeaturesConfigError("features.yaml 校验失败")

    merged = dict(BRANDING_DEFAULTS)
    merged.update(branding)
    config["branding"] = merged


def _validate_limits(config: dict) -> None:
    """Validate the ``limits`` namespace; prints error and exits on failure.

    static-zip-limit-config：未配置 → 整组回落缺省（并回写，供 GET /system/features
    透出完整键集，对齐 branding 合并语义）；部分配置 → 缺失键补缺省；
    未知键 / 非映射 / bool / 非 int / 越界 → 报错退出，防拼写错误静默失效。
    """
    limits = config.get("limits")
    if limits is None:
        config["limits"] = dict(LIMIT_DEFAULTS)
        return
    if not isinstance(limits, dict):
        print(
            "错误: features.yaml 中 'limits' 必须是映射（字典），"
            f" 当前值: {limits} (类型: {type(limits).__name__})",
            file=sys.stderr,
        )
        raise FeaturesConfigError("features.yaml 校验失败")

    unknown = [k for k in limits if k not in KNOWN_LIMIT_KEYS]
    if unknown:
        print(
            f"错误: features.yaml 包含未知体积上限配置项 {unknown}。"
            f" 允许的配置项: {sorted(KNOWN_LIMIT_KEYS)}",
            file=sys.stderr,
        )
        raise FeaturesConfigError("features.yaml 校验失败")

    for key, val in limits.items():
        low, high = LIMIT_RANGES[key]
        if isinstance(val, bool) or not isinstance(val, int) or not (low <= val <= high):
            print(
                f"错误: features.yaml 中 'limits.{key}' 必须是 {low}-{high} 的整数（{LIMIT_UNITS.get(key, '')}），"
                f" 当前值: {val} (类型: {type(val).__name__})",
                file=sys.stderr,
            )
            raise FeaturesConfigError("features.yaml 校验失败")

    merged = dict(LIMIT_DEFAULTS)
    merged.update(limits)
    config["limits"] = merged


def _validate_appearance(config: dict) -> None:
    """Validate the ``appearance`` namespace; prints error and exits on failure.

    modal-universal-redesign：部署级外观基线（与 branding 同构）。未配置 → 整组回落
    默认值（solid）；部分配置 → 缺失键补默认；未知键 / 非映射 / 枚举外值 → 报错退出。
    校验通过后将合并结果写回 config，GET /system/features 由此透出完整键集。
    """
    appearance = config.get("appearance")
    if appearance is None:
        config["appearance"] = dict(APPEARANCE_DEFAULTS)
        return
    if not isinstance(appearance, dict):
        print(
            "错误: features.yaml 中 'appearance' 必须是映射（字典），"
            f" 当前值: {appearance} (类型: {type(appearance).__name__})",
            file=sys.stderr,
        )
        raise FeaturesConfigError("features.yaml 校验失败")

    unknown = [k for k in appearance if k not in KNOWN_APPEARANCE_KEYS]
    if unknown:
        print(
            f"错误: features.yaml 包含未知外观配置项 {unknown}。"
            f" 允许的配置项: {sorted(KNOWN_APPEARANCE_KEYS)}",
            file=sys.stderr,
        )
        raise FeaturesConfigError("features.yaml 校验失败")

    for key, val in appearance.items():
        if key == "login_features":
            # login-layout-variants：能力介绍数组——list[dict{icon?, title, desc?}]，
            # title 必填字符串，缺 title / 非 dict 条目跳过；其余键维持枚举断言
            if not isinstance(val, list):
                print(
                    f"错误: features.yaml 中 'appearance.login_features' 必须是列表，"
                    f" 当前值: {val} (类型: {type(val).__name__})",
                    file=sys.stderr,
                )
                raise FeaturesConfigError("features.yaml 校验失败")
            cleaned: list[dict[str, str]] = []
            for item in val:
                if not isinstance(item, dict) or not isinstance(item.get("title"), str) or not item["title"]:
                    continue
                entry = {"title": item["title"]}
                for opt in ("icon", "desc"):
                    if isinstance(item.get(opt), str):
                        entry[opt] = item[opt]
                cleaned.append(entry)
            appearance["login_features"] = cleaned
            continue
        if not isinstance(val, str) or val not in APPEARANCE_ENUMS[key]:
            allowed = "/".join(sorted(APPEARANCE_ENUMS[key]))
            print(
                f"错误: features.yaml 中 'appearance.{key}' 必须是 {allowed} 之一，"
                f" 当前值: {val} (类型: {type(val).__name__})",
                file=sys.stderr,
            )
            raise FeaturesConfigError("features.yaml 校验失败")

    merged = dict(APPEARANCE_DEFAULTS)
    merged.update(appearance)
    config["appearance"] = merged
