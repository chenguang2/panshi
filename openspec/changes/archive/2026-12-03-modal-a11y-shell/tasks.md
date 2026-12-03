# Tasks

## 批次 1 · 表单/抽屉类 10 个（本次落地）

- [x] 1. 新增 `composables/useModalA11y.ts`（模块级栈、只关最上层、焦点进/出、卸载出栈）
- [x] 2. 新增 `composables/__tests__/useModalA11y.test.ts`（4 条：可见性、嵌套、焦点、卸载）
- [x] 3. 接入 10 个组件：`NodeFormModal` / `ClusterFormModal` / `DnsQueryFormModal` / `PluginEntityFormModal` / `RouteFormModal` / `SslFormDrawer` / `SslGenerateDialog` / `StaticResourceFormModal` / `StreamProxyFormWizard` / `UpstreamFormModal`（模板加 `ref/tabindex/role/aria-modal` + script 1 行调用，关闭语义沿用各自 handler）
- [x] 4. 验证：10 个组件既有测试 + composable 测试全绿（219 passed）；`vue-tsc -b` 0 error
- [x] 5. 真机：节点「添加节点」「添加上游」Esc 关闭成功；`role=dialog`/`aria-modal=true`/`tabindex=-1` 就位；焦点进入弹窗

## 批次 2 · 其余 31 个弹窗（后续）

- [x] 6. 只读/查看类（`*ViewDrawer` / `ClusterDetailModal` / `ZipContentsModal` / `SslViewDrawer` / `GlobalRuleViewDrawer` / `PluginConfigViewDrawer` / `NodeExecutionResultDrawer` / `NodeTaskLogDrawer`）接入
- [x] 7. 确认/进度类（`PublishConfirmModal` / `BatchActionProgressModal` / `DbBackupCard` 三处 / `DbMigrationCard` / `DbMigrationHistoryCard` / `NodeBatchImportModal` / `SwitchConnectionModal` / `ClusterBackupDialog` / `EdgePackManagementDialog` / `InstallOpenrestyDialog` / `SslCertDownloadDialog` / `VersionManagementModal` / `DbBackupRestoreWizard` / `CaCreateDialog` / `PluginMetadataCreateModal` / `PluginSelector`）接入
- [x] 8. 视图内联弹窗（`AnsibleInventory` / `AuditLog` / `CentralList` / `ClickHouseConfig` / `ClusterList` / `DatabaseManagement` / `DnsQueryList` / `EdgeClient`×3 / `EdgeEnv` / `NodeList` / `NodeTaskCenter` / `PluginSwitches` / `RelayGateways` / `UserList`×2）接入
- [x] 9. 收口：全站 41 个 `.modal-overlay` 均具备 `role/aria-modal/tabindex` + Esc；源码守卫（新增）扫描「有 modal-overlay 但无 useModalA11y」即红
