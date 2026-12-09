"""Tests for deployment feature configuration (features.yaml)."""

import os
import sys
import tempfile
from pathlib import Path
import pytest
import yaml


def _point_features_at(monkeypatch, path: Path) -> None:
    """让 feature_enabled/get_* 读取指定 yaml（适配 get_features 的 mtime 热重载缓存）。

    背景：555f6fa 引入 mtime 失效机制后，get_features() 会 stat _FEATURES_PATH，
    与缓存 mtime 不符即重载默认路径的真实配置——直接 load_features(临时文件) 的
    旧隔离方式失效，必须 patch _FEATURES_PATH 本身。
    """
    import app.core.features as fmod
    fmod._features = None
    fmod._features_mtime = 0.0
    monkeypatch.setattr(fmod, "_FEATURES_PATH", path)


class TestFeaturesModule:
    """Unit tests for app.core.features module."""

    @pytest.fixture(autouse=True)
    def reset_features(self):
        """Reset the module-level cache before each test."""
        import app.core.features as fmod
        fmod._features = None
        yield

    # ── File not exists ──────────────────────────────────

    def test_features_not_exists_returns_defaults(self, tmp_path: Path):
        """When features.yaml does not exist, should return default config (all enabled)."""
        from app.core.features import (
            APPEARANCE_DEFAULTS,
            BRANDING_DEFAULTS,
            LIMIT_DEFAULTS,
            load_features,
        )

        nonexistent = tmp_path / "nonexistent.yaml"
        result = load_features(str(nonexistent))

        assert result == {
            "features": {},
            "enabled_plugins": [],
            "branding": dict(BRANDING_DEFAULTS),
            # static-zip-limit-config：缺省值随默认配置一并透出
            "limits": dict(LIMIT_DEFAULTS),
            # modal-universal-redesign + accent-preset-theme：appearance 缺省值随默认配置一并透出
            "appearance": dict(APPEARANCE_DEFAULTS),
        }

    # ── Valid YAML ───────────────────────────────────────

    def test_valid_yaml_parsed_correctly(self, tmp_path: Path):
        """A valid features.yaml should be parsed correctly."""
        from app.core.features import load_features

        cfg = tmp_path / "features.yaml"
        cfg.write_text(yaml.dump({
            "features": {"edge_client": False, "tools": True},
            "enabled_plugins": ["proxy_rewrite", "cors"],
        }))

        result = load_features(str(cfg))
        assert result["features"]["edge_client"] is False
        assert result["features"]["tools"] is True
        assert result["enabled_plugins"] == ["proxy_rewrite", "cors"]

    # ── feature_enabled ──────────────────────────────────

    def test_feature_enabled_default_true(self, tmp_path: Path, monkeypatch):
        """Unknown feature should default to enabled."""
        from app.core.features import feature_enabled

        cfg = tmp_path / "features.yaml"
        cfg.write_text(yaml.dump({"features": {}}))
        _point_features_at(monkeypatch, cfg)
        assert feature_enabled("nonexistent_feature") is True

    def test_feature_enabled_known_feature(self, tmp_path: Path, monkeypatch):
        """Known feature should return its configured value."""
        from app.core.features import feature_enabled

        cfg = tmp_path / "features.yaml"
        cfg.write_text(yaml.dump({"features": {"tools": False}}))
        _point_features_at(monkeypatch, cfg)
        assert feature_enabled("tools") is False

    # ── get_enabled_plugins ──────────────────────────────

    def test_get_enabled_plugins_empty_by_default(self, tmp_path: Path, monkeypatch):
        """get_enabled_plugins should return empty list when not configured."""
        from app.core.features import get_enabled_plugins

        cfg = tmp_path / "features.yaml"
        cfg.write_text(yaml.dump({"features": {}}))
        _point_features_at(monkeypatch, cfg)
        assert get_enabled_plugins() == []

    def test_get_enabled_plugins_returns_list(self, tmp_path: Path, monkeypatch):
        """get_enabled_plugins should return the configured list."""
        from app.core.features import get_enabled_plugins

        cfg = tmp_path / "features.yaml"
        cfg.write_text(yaml.dump({
            "features": {},
            "enabled_plugins": ["proxy_rewrite", "cors"],
        }))
        _point_features_at(monkeypatch, cfg)
        assert get_enabled_plugins() == ["proxy_rewrite", "cors"]

    # ── Unknown feature name ─────────────────────────────

    def test_unknown_feature_name_raises_systemexit(self, tmp_path: Path):
        """Unknown feature name in features.yaml should cause SystemExit."""
        from app.core.features import load_features

        cfg = tmp_path / "features.yaml"
        cfg.write_text(yaml.dump({
            "features": {"edge_clinet": False},  # typo!
        }))

        with pytest.raises(SystemExit):
            load_features(str(cfg))

    # ── Wrong value type ─────────────────────────────────

    def test_non_boolean_value_raises_systemexit(self, tmp_path: Path):
        """Non-boolean value for a feature should cause SystemExit."""
        from app.core.features import load_features

        cfg = tmp_path / "features.yaml"
        cfg.write_text(yaml.dump({
            "features": {"tools": "yes"},  # string, not boolean
        }))

        with pytest.raises(SystemExit):
            load_features(str(cfg))

    # ── Malformed YAML ──────────────────────────────────

    def test_malformed_yaml_raises_systemexit(self, tmp_path: Path):
        """Malformed YAML should cause SystemExit."""
        from app.core.features import load_features

        cfg = tmp_path / "features.yaml"
        cfg.write_text("features:\n  edge_client: tru")  # invalid yaml value

        with pytest.raises(SystemExit):
            load_features(str(cfg))

    # ── enabled_plugins not a list ───────────────────────

    def test_enabled_plugins_not_list_raises_systemexit(self, tmp_path: Path):
        """enabled_plugins that is not a list should cause SystemExit."""
        from app.core.features import load_features

        cfg = tmp_path / "features.yaml"
        cfg.write_text(yaml.dump({
            "features": {},
            "enabled_plugins": "proxy_rewrite",  # string, not list
        }))

        with pytest.raises(SystemExit):
            load_features(str(cfg))

    # ── Invalid top-level type ───────────────────────────

    def test_non_dict_yaml_raises_systemexit(self, tmp_path: Path):
        """YAML with non-dict top-level should cause SystemExit."""
        from app.core.features import load_features

        cfg = tmp_path / "features.yaml"
        cfg.write_text(yaml.dump(["list", "not", "dict"]))

        with pytest.raises(SystemExit):
            load_features(str(cfg))

    # ── known features: recognized + default enabled ─────

    @pytest.mark.parametrize(
        ("feature_name", "default"),
        [
            pytest.param("metrics", True, id="metrics"),
            pytest.param("ssl_cert", True, id="ssl_cert"),
            pytest.param("dns_proxy_udp", True, id="dns_proxy_udp"),
            pytest.param("dns_proxy_http", True, id="dns_proxy_http"),
            pytest.param("task_center", True, id="task_center"),
        ],
    )
    def test_known_feature_recognized_and_default_enabled(
        self, tmp_path: Path, monkeypatch, feature_name: str, default: bool
    ):
        """已知功能名：显式配置 False 被识别（不 SystemExit）；未配置时回落默认值。"""
        from app.core.features import feature_enabled

        cfg = tmp_path / "features.yaml"
        cfg.write_text(yaml.dump({"features": {feature_name: False}}))
        _point_features_at(monkeypatch, cfg)
        assert feature_enabled(feature_name) is False

        # 未配置场景：重置缓存强制重读（同秒内两次写入 mtime 可能不变，不能依赖热重载）
        cfg.write_text(yaml.dump({"features": {}}))
        _point_features_at(monkeypatch, cfg)
        assert feature_enabled(feature_name) is default

    # ── features not a dict ──────────────────────────────

    def test_features_not_dict_raises_systemexit(self, tmp_path: Path):
        """features field that is not a dict should cause SystemExit."""
        from app.core.features import load_features

        cfg = tmp_path / "features.yaml"
        cfg.write_text(yaml.dump({
            "features": ["not", "a", "dict"],
        }))

        with pytest.raises(SystemExit):
            load_features(str(cfg))

    # ── concurrency: get_concurrency ─────────────────────

    def test_get_concurrency_configured_value(self, tmp_path: Path, monkeypatch):
        """get_concurrency should return the configured value."""
        from app.core.features import get_concurrency

        cfg = tmp_path / "features.yaml"
        cfg.write_text(yaml.dump({
            "features": {},
            "concurrency": {"max_playbooks": 10, "batch_action": 7},
        }))
        _point_features_at(monkeypatch, cfg)
        assert get_concurrency("max_playbooks", 5) == 10
        assert get_concurrency("batch_action", 5) == 7

    def test_get_concurrency_default_when_missing(self, tmp_path: Path, monkeypatch):
        """get_concurrency should return default when param not configured."""
        from app.core.features import get_concurrency

        cfg = tmp_path / "features.yaml"
        cfg.write_text(yaml.dump({"features": {}}))
        _point_features_at(monkeypatch, cfg)
        assert get_concurrency("max_playbooks", 5) == 5
        assert get_concurrency("batch_action", 5) == 5

    def test_get_concurrency_after_empty_concurrency_mapping(self, tmp_path: Path, monkeypatch):
        """concurrency: {} or null should be treated as empty config."""
        from app.core.features import get_concurrency

        cfg = tmp_path / "features.yaml"
        cfg.write_text(yaml.dump({
            "features": {},
            "concurrency": {},
        }))
        _point_features_at(monkeypatch, cfg)
        assert get_concurrency("max_playbooks", 5) == 5

    # ── concurrency: validation errors ───────────────────

    def test_concurrency_not_dict_raises_systemexit(self, tmp_path: Path):
        """concurrency that is not a mapping should cause SystemExit."""
        from app.core.features import load_features

        cfg = tmp_path / "features.yaml"
        cfg.write_text(yaml.dump({
            "features": {},
            "concurrency": "not-a-mapping",
        }))

        with pytest.raises(SystemExit):
            load_features(str(cfg))

    def test_concurrency_unknown_key_raises_systemexit(self, tmp_path: Path):
        """Unknown concurrency key (e.g. typo) should cause SystemExit."""
        from app.core.features import load_features

        cfg = tmp_path / "features.yaml"
        cfg.write_text(yaml.dump({
            "features": {},
            "concurrency": {"max_playbook": 5},  # typo!
        }))

        with pytest.raises(SystemExit):
            load_features(str(cfg))

    def test_concurrency_boolean_value_raises_systemexit(self, tmp_path: Path):
        """Boolean concurrency value (bool is int subclass) should be rejected."""
        from app.core.features import load_features

        cfg = tmp_path / "features.yaml"
        cfg.write_text(yaml.dump({
            "features": {},
            "concurrency": {"max_playbooks": True},
        }))

        with pytest.raises(SystemExit):
            load_features(str(cfg))

    def test_concurrency_zero_raises_systemexit(self, tmp_path: Path):
        """concurrency value 0 should be rejected (must be 1-50)."""
        from app.core.features import load_features

        cfg = tmp_path / "features.yaml"
        cfg.write_text(yaml.dump({
            "features": {},
            "concurrency": {"max_playbooks": 0},
        }))

        with pytest.raises(SystemExit):
            load_features(str(cfg))

    def test_concurrency_over_50_raises_systemexit(self, tmp_path: Path):
        """concurrency value > 50 should be rejected."""
        from app.core.features import load_features

        cfg = tmp_path / "features.yaml"
        cfg.write_text(yaml.dump({
            "features": {},
            "concurrency": {"max_playbooks": 51},
        }))

        with pytest.raises(SystemExit):
            load_features(str(cfg))

    def test_concurrency_string_value_raises_systemexit(self, tmp_path: Path):
        """String concurrency value should be rejected."""
        from app.core.features import load_features

        cfg = tmp_path / "features.yaml"
        cfg.write_text(yaml.dump({
            "features": {},
            "concurrency": {"max_playbooks": "5"},
        }))

        with pytest.raises(SystemExit):
            load_features(str(cfg))

    # ── mtime hot-reload ─────────────────────────────────

    def test_get_features_reloads_on_file_change(self, tmp_path: Path, monkeypatch):
        """修改 features.yaml 后 get_features 应感知 mtime 变化并重载（555f6fa 热重载守卫）。"""
        import app.core.features as fmod
        from app.core.features import feature_enabled

        cfg = tmp_path / "features.yaml"
        cfg.write_text(yaml.dump({"features": {"tools": True}}))
        _point_features_at(monkeypatch, cfg)
        assert feature_enabled("tools") is True

        cfg.write_text(yaml.dump({"features": {"tools": False}}))
        # 确定性触发 mtime 变化（同秒内写入 mtime 可能不变）
        st = cfg.stat()
        os.utime(cfg, (st.st_atime + 10, st.st_mtime + 10))
        assert feature_enabled("tools") is False


class TestBrandingConfig:
    """branding 命名空间：品牌/版本配置化（branding-configuration）。

    与 concurrency 同构的顶层命名空间：严格校验（未知 key / 类型错误 → 报错
    退出）、未配置回落内置默认值（行为与硬编码现状一致）、mtime 热加载。
    展示面（登录页/侧边栏/标签页标题）经 GET /system/features 的 branding
    对象消费；默认值下各展示面逐字符不变（侧边栏磐石 Admin → 磐石 Gateway
    为 D2 有意统一的唯一例外）。
    """

    DEFAULTS = {
        "system_name": "磐石",
        "brand_name": "磐石 Gateway",
        "product_name": "Panshi Gateway Admin",
        "version": "v1.0",
    }

    # ── 未配置回落默认值 ─────────────────────────────────

    def test_branding_defaults_when_namespace_missing(self, tmp_path: Path, monkeypatch):
        """branding 命名空间缺失时，get_branding() 返回内置默认值。"""
        from app.core.features import get_branding

        cfg = tmp_path / "features.yaml"
        cfg.write_text(yaml.dump({"features": {}}))
        _point_features_at(monkeypatch, cfg)
        assert get_branding() == self.DEFAULTS

    def test_branding_configured_values(self, tmp_path: Path, monkeypatch):
        """显式配置时 get_branding() 返回配置值。"""
        from app.core.features import get_branding

        configured = {
            "system_name": "星门",
            "brand_name": "星门 Gateway",
            "product_name": "Xingmen Gateway Admin",
            "version": "v2.1",
        }
        cfg = tmp_path / "features.yaml"
        cfg.write_text(yaml.dump({"features": {}, "branding": configured}))
        _point_features_at(monkeypatch, cfg)
        branding = get_branding()
        for key, val in configured.items():
            assert branding[key] == val

    def test_branding_partial_config_merges_defaults(self, tmp_path: Path, monkeypatch):
        """部分 key 缺失时，缺失 key 回落默认值（合并而非整组覆盖）。"""
        from app.core.features import get_branding

        cfg = tmp_path / "features.yaml"
        cfg.write_text(yaml.dump({"features": {}, "branding": {"brand_name": "星门 Gateway"}}))
        _point_features_at(monkeypatch, cfg)
        branding = get_branding()
        assert branding["brand_name"] == "星门 Gateway"
        assert branding["system_name"] == self.DEFAULTS["system_name"]
        assert branding["product_name"] == self.DEFAULTS["product_name"]
        assert branding["version"] == self.DEFAULTS["version"]

    # ── 校验报错退出 ─────────────────────────────────────

    def test_branding_not_dict_raises_systemexit(self, tmp_path: Path):
        """branding 不是映射（如字符串/列表）应 SystemExit。"""
        from app.core.features import load_features

        cfg = tmp_path / "features.yaml"
        cfg.write_text(yaml.dump({"features": {}, "branding": "not-a-mapping"}))

        with pytest.raises(SystemExit):
            load_features(str(cfg))

    def test_branding_unknown_key_raises_systemexit(self, tmp_path: Path):
        """未知 branding key（如 brandname 拼写错误）应 SystemExit。"""
        from app.core.features import load_features

        cfg = tmp_path / "features.yaml"
        cfg.write_text(yaml.dump({"features": {}, "branding": {"brandname": "星门"}}))

        with pytest.raises(SystemExit):
            load_features(str(cfg))

    @pytest.mark.parametrize(
        "value",
        [
            pytest.param(123, id="int"),
            pytest.param(True, id="bool"),
            pytest.param(["v1.0"], id="list"),
        ],
    )
    def test_branding_non_string_value_raises_systemexit(self, tmp_path: Path, value):
        """branding 值不是字符串应 SystemExit。"""
        from app.core.features import load_features

        cfg = tmp_path / "features.yaml"
        cfg.write_text(yaml.dump({"features": {}, "branding": {"version": value}}))

        with pytest.raises(SystemExit):
            load_features(str(cfg))

    # ── login-layout-variants（as-built：login_layout 与 login_features 均在 appearance）──

    def test_branding_login_features_unknown_key_raises_systemexit(self, tmp_path: Path):
        """login_features 已迁出 branding：误放 branding 应按未知键 SystemExit（用户实测两次踩坑后迁移）。"""
        from app.core.features import load_features

        cfg = tmp_path / "features.yaml"
        cfg.write_text(yaml.dump({"features": {}, "branding": {"login_features": []}}))

        with pytest.raises(SystemExit):
            load_features(str(cfg))


    # ── features-hot-reload-hardening：热加载失败降级 ──

    def test_hot_reload_invalid_keeps_last_good(self, tmp_path: Path, monkeypatch, capsys):
        """运行中改坏文件 → get_features 不退出、返回 last-good、stderr 告警一次。"""
        import app.core.features as fmod

        cfg = tmp_path / "features.yaml"
        cfg.write_text(yaml.dump({"features": {}, "appearance": {"login_layout": "split"}}))
        _point_features_at(monkeypatch, cfg)
        old = fmod.get_features()
        assert old["appearance"]["login_layout"] == "split"

        # 改坏：appearance 混入未知键
        cfg.write_text(yaml.dump({"features": {}, "appearance": {"login_layout": "split", "oops": 1}}))
        result = fmod.get_features()
        assert result is old, "应沿用内存中的上一份可用配置"
        assert result["appearance"]["login_layout"] == "split"
        err = capsys.readouterr().err
        assert "沿用上一份可用配置" in err

    def test_hot_reload_no_retry_spam(self, tmp_path: Path, monkeypatch, capsys):
        """坏文件期间连续多次 get_features，告警仅一次（失败 mtime 记账）。"""
        import app.core.features as fmod

        cfg = tmp_path / "features.yaml"
        cfg.write_text(yaml.dump({"features": {}}))
        _point_features_at(monkeypatch, cfg)
        fmod.get_features()
        capsys.readouterr()

        cfg.write_text(yaml.dump({"features": {}, "appearance": {"oops": 1}}))
        fmod.get_features()
        fmod.get_features()
        fmod.get_features()
        err = capsys.readouterr().err
        assert err.count("沿用上一份可用配置") == 1

    def test_hot_reload_recovers_after_fix(self, tmp_path: Path, monkeypatch):
        """坏文件修正保存后 get_features 自动恢复新配置（免重启）。"""
        import app.core.features as fmod

        cfg = tmp_path / "features.yaml"
        cfg.write_text(yaml.dump({"features": {}}))
        _point_features_at(monkeypatch, cfg)
        fmod.get_features()

        cfg.write_text(yaml.dump({"features": {}, "appearance": {"oops": 1}}))
        fmod.get_features()  # 降级
        cfg.write_text(yaml.dump({"features": {}, "appearance": {"login_layout": "split"}}))
        result = fmod.get_features()
        assert result["appearance"]["login_layout"] == "split"

    def test_hot_reload_malformed_yaml_keeps_last_good(self, tmp_path: Path, monkeypatch):
        """YAML 语法错误（非校验错误）同降级。"""
        import app.core.features as fmod

        cfg = tmp_path / "features.yaml"
        cfg.write_text(yaml.dump({"features": {}, "branding": {"brand_name": "旧名"}}))
        _point_features_at(monkeypatch, cfg)
        old = fmod.get_features()

        cfg.write_text("features: {broken: [")
        result = fmod.get_features()
        assert result is old
        assert result["branding"]["brand_name"] == "旧名"

    def test_first_load_invalid_still_exits(self, tmp_path: Path, monkeypatch):
        """首载（内存无可用配置）+ 坏文件 → SystemExit（D1 严格锚点，fail-fast 不回退）。"""
        import app.core.features as fmod

        cfg = tmp_path / "features.yaml"
        cfg.write_text(yaml.dump({"features": {}, "appearance": {"oops": 1}}))
        _point_features_at(monkeypatch, cfg)
        assert fmod._features is None

        with pytest.raises(SystemExit):
            fmod.get_features()

    def test_get_branding_hot_reload_keeps_last_good(self, tmp_path: Path, monkeypatch):
        """branding 链路（get_features 同源）：坏文件期间 get_branding 沿用 last-good。"""
        from app.core.features import get_branding

        cfg = tmp_path / "features.yaml"
        cfg.write_text(yaml.dump({"features": {}, "branding": {"brand_name": "旧名"}}))
        _point_features_at(monkeypatch, cfg)
        assert get_branding()["brand_name"] == "旧名"

        cfg.write_text(yaml.dump({"features": {}, "branding": {"brand_name": "新名", "bad_key": 1}}))
        assert get_branding()["brand_name"] == "旧名"

    # ── mtime 热加载 ─────────────────────────────────────

    def test_branding_reloads_on_file_change(self, tmp_path: Path, monkeypatch):
        """修改 branding 后 get_branding() 应感知 mtime 变化并重载。"""
        import os

        import app.core.features as fmod
        from app.core.features import get_branding

        cfg = tmp_path / "features.yaml"
        cfg.write_text(yaml.dump({"features": {}, "branding": {"version": "v1.0"}}))
        _point_features_at(monkeypatch, cfg)
        assert get_branding()["version"] == "v1.0"

        cfg.write_text(yaml.dump({"features": {}, "branding": {"version": "v2.0"}}))
        st = cfg.stat()
        os.utime(cfg, (st.st_atime + 10, st.st_mtime + 10))
        assert get_branding()["version"] == "v2.0"

        # 热加载不残留 monkeypatch 状态
        assert fmod._features is not None


class TestAppearanceConfig:
    """appearance 命名空间（modal-universal-redesign）：部署级外观基线，branding 同构校验。"""

    def test_appearance_defaults_when_namespace_missing(self, tmp_path: Path, monkeypatch):
        """未配置 appearance → 回写默认 tint，并经 get_features 透出。"""
        from app.core import features as fmod

        cfg = tmp_path / "features.yaml"
        cfg.write_text(yaml.dump({"features": {}}))
        _point_features_at(monkeypatch, cfg)

        result = fmod.get_features()
        assert result["appearance"]["modal_header"] == "tint"
        assert result["appearance"]["accent"] == "cyan"
        assert result["appearance"]["login_layout"] == "classic"
        assert result["appearance"]["login_features"] == fmod.APPEARANCE_DEFAULTS["login_features"]

    def test_appearance_tint_configured(self, tmp_path: Path, monkeypatch):
        """合法枚举 tint 应被接受并透出。"""
        from app.core.features import load_features

        cfg = tmp_path / "features.yaml"
        cfg.write_text(yaml.dump({"features": {}, "appearance": {"modal_header": "tint"}}))

        from app.core import features as fmod

        result = load_features(str(cfg))
        assert result["appearance"]["modal_header"] == "tint"
        assert result["appearance"]["accent"] == "cyan"
        assert result["appearance"]["login_layout"] == "classic"
        assert result["appearance"]["login_features"] == fmod.APPEARANCE_DEFAULTS["login_features"]

    def test_appearance_invalid_enum_raises_systemexit(self, tmp_path: Path):
        """枚举外值（如 blue）应 SystemExit。"""
        from app.core.features import load_features

        cfg = tmp_path / "features.yaml"
        cfg.write_text(yaml.dump({"features": {}, "appearance": {"modal_header": "blue"}}))

        with pytest.raises(SystemExit):
            load_features(str(cfg))

    def test_appearance_white_configured(self, tmp_path: Path):
        """white（方案 B 白头部）应被接受并透出。"""
        from app.core.features import load_features

        cfg = tmp_path / "features.yaml"
        cfg.write_text(yaml.dump({"features": {}, "appearance": {"modal_header": "white"}}))

        result = load_features(str(cfg))
        assert result["appearance"]["modal_header"] == "white"

    def test_appearance_accent_configured(self, tmp_path: Path):
        """合法 accent 预设（cyan-deep）应被接受并透出。"""
        from app.core.features import load_features

        cfg = tmp_path / "features.yaml"
        cfg.write_text(yaml.dump({"features": {}, "appearance": {"accent": "cyan-deep"}}))

        result = load_features(str(cfg))
        assert result["appearance"]["accent"] == "cyan-deep"

    def test_appearance_accent_invalid_raises_systemexit(self, tmp_path: Path):
        """accent 枚举外值（多色相/暗色不在范围内）应 SystemExit。"""
        from app.core.features import load_features

        cfg = tmp_path / "features.yaml"
        cfg.write_text(yaml.dump({"features": {}, "appearance": {"accent": "red"}}))

        with pytest.raises(SystemExit):
            load_features(str(cfg))

    def test_appearance_partial_config_merges_defaults(self, tmp_path: Path):
        """部分配置 → 缺失键补默认（modal_header 与 accent 互不影响）。"""
        from app.core.features import load_features

        cfg = tmp_path / "features.yaml"
        cfg.write_text(yaml.dump({"features": {}, "appearance": {"modal_header": "solid"}}))

        from app.core import features as fmod

        result = load_features(str(cfg))
        assert result["appearance"]["modal_header"] == "solid"
        assert result["appearance"]["accent"] == "cyan"
        assert result["appearance"]["login_layout"] == "classic"

    def test_appearance_not_dict_raises_systemexit(self, tmp_path: Path):
        """appearance 不是映射应 SystemExit。"""
        from app.core.features import load_features

        cfg = tmp_path / "features.yaml"
        cfg.write_text(yaml.dump({"features": {}, "appearance": "solid"}))

        with pytest.raises(SystemExit):
            load_features(str(cfg))

    def test_appearance_unknown_key_raises_systemexit(self, tmp_path: Path):
        """未知 appearance key（拼写错误）应 SystemExit。"""
        from app.core.features import load_features

        cfg = tmp_path / "features.yaml"
        cfg.write_text(yaml.dump({"features": {}, "appearance": {"header_style": "solid"}}))

        with pytest.raises(SystemExit):
            load_features(str(cfg))

    def test_appearance_non_string_value_raises_systemexit(self, tmp_path: Path):
        """appearance 值非字符串（如 bool/int）应 SystemExit。"""
        from app.core.features import load_features

        cfg = tmp_path / "features.yaml"
        cfg.write_text(yaml.dump({"features": {}, "appearance": {"modal_header": True}}))

        with pytest.raises(SystemExit):
            load_features(str(cfg))


class TestNoSaveFeedbackFeatureSwitch:
    """save-feedback-single-channel 守卫：保存提示类配置不得进 features.yaml。

    裁决（2026-11-12，openspec/specs/save-feedback-single-channel）：features.yaml 的键
    全部是「部署级能力闸门」（一实例一取值）；而「是否弹保存后发布引导 / 是否显示 toast」
    属个人交互偏好，且「配置尚未发布」是正确性提示——整体关闭会让用户重新误以为保存即
    生效。故禁止在此文件出现任何保存提示类开关；未来若需可配，只允许作用于呈现形式且
    必须保留持久形态（待行内「待发布」标签或集群级未发布变更条）。
    """

    # 命中任一即视为违规新键（保存提示/引导/toast/弹窗 相关）
    _FORBIDDEN_PATTERN = (
        "toast",
        "save_publish",
        "publish_guide",
        "save_guide",
        "save_feedback",
        "publish_confirm",
    )

    def test_real_features_yaml_has_no_save_feedback_switches(self):
        from app.core.features import _FEATURES_PATH

        data = yaml.safe_load(Path(_FEATURES_PATH).read_text()) or {}
        keys = list((data.get("features") or {}).keys())

        offenders = [k for k in keys if any(p in k.lower() for p in self._FORBIDDEN_PATTERN)]
        assert offenders == [], (
            "features.yaml 不得包含保存提示类开关（属个人交互偏好，且『配置尚未发布』不可关闭）："
            f"{offenders}；见 openspec/specs/save-feedback-single-channel"
        )


# ── pending-changes-feature-gate：入口开关白名单与缺省 ──
class TestPendingChangesFeatureGate:
    """待发布聚合入口开关（pending-changes-feature-gate）：白名单 + opt-out 缺省。"""

    def test_key_in_known_features(self):
        from app.core.features import KNOWN_FEATURES

        assert "pending_changes" in KNOWN_FEATURES

    def test_default_enabled_when_absent(self, tmp_path: Path, monkeypatch):
        from app.core.features import feature_enabled

        cfg = tmp_path / "features.yaml"
        cfg.write_text(yaml.dump({"features": {}}))
        _point_features_at(monkeypatch, cfg)
        assert feature_enabled("pending_changes") is True

    def test_disabled_when_false(self, tmp_path: Path, monkeypatch):
        from app.core.features import feature_enabled

        cfg = tmp_path / "features.yaml"
        cfg.write_text(yaml.dump({"features": {"pending_changes": False}}))
        _point_features_at(monkeypatch, cfg)
        assert feature_enabled("pending_changes") is False
