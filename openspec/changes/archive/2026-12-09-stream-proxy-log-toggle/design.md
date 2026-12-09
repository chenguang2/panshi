# Design: stream-proxy-log-toggle

## D1 数据模型与迁移

- `StreamProxy.log_enabled = Column(Integer, nullable=True, default=0)`（0/1；NULL 视同 0，兼容存量）。
- `core/migrate.py` `COLUMN_MIGRATIONS` += `("ps_stream_proxy", "log_enabled", "INTEGER DEFAULT 0")`（AGENTS #118）。
- schema：
  - `StreamProxyBase.log_enabled: Optional[int] = Field(default=0, ge=0, le=1)`（Response 继承）
  - `StreamProxyUpdate.log_enabled: Optional[int] = Field(None, ge=0, le=1)`
- PG 方言冒烟必跑（#31）：新增列 + 写路径。

## D2 发布载荷（`publish_preview._build_stream_proxy_candidate`）

```python
if getattr(proxy, "log_enabled", 0):
    edge_body["plugins"] = {"log_process": {"logs": ["logs/process.stream.log"]}}
```

- 关闭（0/NULL）→ 不写 `plugins` 键（Edge 侧已有插件不被平台覆盖；与 DNS「关 = 不发 log_process」同语义，D-4）。
- 载荷单一事实源约束：#77 守卫（`test_publish_candidate_single_source.py`）无需改动（仍是同一构造器），但新增断言「勾选时 plugins 出现在候选载荷」。

## D3 往返一致

| 面 | 处理 |
|---|---|
| Edge 导入 normal stream（`convert_stream_proxy` 非 DNS 分支） | `log_proc = edge_plugins.get("log_process")`；命中 → `proxy_data["log_enabled"] = 1` |
| 回滚 | `restore_stream_proxy_common` 白名单 += `log_enabled`（两域共享恢复函数，DNS 行仅当快照含该键才恢复，无副作用；AGENTS #18 双形态核对） |
| 漂移检测 | `stream_proxy` 类型 normalize=identity；基线 `edge_payload` 将含 plugins，Edge 回传同形 → 一致；新增「仅单节点出现 log_process」判漂移用例（多节点均匀性规则照常） |
| 集群备份/导出 | 按模型列序列化，自动含新列（无需额外字段表） |

## D4 UI（2026-12-09 用户裁决：与「高级配置」平级的独立 checkbox 行）

普通类型（`form.proxy_type !== 'dns'`）在「高级配置」勾选框**同级**新增独立行（不放进 `advancedEnabled` 折叠区）：

```html
<!-- 生成日志（与「高级配置」平级，默认不勾选） -->
<div class="form-group" style="margin-bottom: 8px">
  <label class="checkbox-label">
    <input type="checkbox" v-model="streamEnableLog" />
    <span>生成日志（四层代理请求日志）</span>
  </label>
</div>
<div class="form-group">
  <label class="checkbox-label">
    <input type="checkbox" v-model="advancedEnabled" />
    <span>高级配置</span>
  </label>
</div>
```

- 位置顺序：**生成日志在上、高级配置在下**（常用开关靠前；两者同为 checkbox 行，视觉同级）。
- 样式与 DNS 区的日志行完全同构（`checkbox-label` + `margin-bottom: 8px`）。
- 文案与 DNS 区的「生成日志（DNS 请求日志）」并列同构。
- 提交：`submitData.log_enabled = streamEnableLog ? 1 : 0`（幂等，编辑与新建同）；
- 回填：编辑时 `streamEnableLog = !!p.log_enabled`；重置/新建置 false（默认不勾选）。
- `StreamProxyViewDrawer`：普通类型信息区追加「生成日志：开启/关闭」（DNS 保持既有「生成日志」展示口径）。

## D5 测试

后端：
1. 迁移：新库列存在 + 存量库补列（`run_migrations` 幂等）——沿用既有 ingest 测试范式。
2. 候选载荷：`log_enabled=1` → `plugins.log_process.logs == ["logs/process.stream.log"]`；`=0/NULL` → 无 `plugins` 键。
3. 导入：Edge stream 带 `plugins.log_process` → 落 `log_enabled=1`；不带 → 0。
4. 回滚：快照含 `log_enabled=1` → 恢复后为 1；DNS 行无该键不受影响。
5. PG 冒烟（`test_pg_dialect_smoke.py` 增加写路径覆盖或确认现有覆盖）。

前端：
6. 新建默认不勾选、提交 `log_enabled: 0`；勾选后 `log_enabled: 1`。
7. 编辑回填（`log_enabled=1` → 复选框勾选）。

## D6 真机验收

1. 新建四层代理（不勾）→ 发布 → Edge 详情 GET `/stream/edge/admin/routes/{id}` 无 `plugins`；
2. 编辑勾选「生成日志」→ 保存（待发布）→ 差异预览应显示新增 plugins → 发布 → Edge GET 出现 `plugins.log_process`；
3. 到 Edge 节点查看日志文件 `logs/process.stream.log` 增长（有流量时）；
4. 取消勾选 → 发布 → 平台不再发送 plugins（Edge 旧插件保留，说明按 D-4 语义）。
