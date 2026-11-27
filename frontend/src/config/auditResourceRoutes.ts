/**
 * 审计日志资源/动作中文标签与资源跳转映射（audit-log-ui spec：
 * 映射集中在单一配置文件，新增资源类型无需改抽屉代码）。
 */

/** 资源类型 → 中文名 */
const AUDIT_RESOURCE_LABELS: Record<string, string> = {
  cluster: '集群',
  route: '路由',
  route_plugins: '路由插件组',
  route_history: '路由历史',
  upstream: '上游',
  upstream_history: '上游历史',
  node: '节点',
  ssl_cert: 'SSL 证书',
  ssl_history: 'SSL 证书历史',
  plugin_config: '插件配置',
  plugin_config_history: '插件配置历史',
  plugin_metadata: '插件元数据',
  plugin_metadata_version: '插件元数据版本',
  global_rule: '全局规则',
  global_rule_history: '全局规则历史',
  stream_proxy: '四层代理',
  stream_proxy_history: '四层代理历史',
  dns_proxy: 'DNS 代理',
  dns_proxy_history: 'DNS 代理历史',
  static_resource: '静态资源',
  static_resource_history: '静态资源历史',
  user: '用户',
  user_permissions: '用户权限',
  user_clusters: '用户集群分配',
  db_connection: '数据库连接',
  db_migration: '数据库迁移',
  db_migration_log: '数据库迁移历史',
  db_archive: '数据库归档',
  clickhouse_config: 'ClickHouse 配置',
  ansible_inventory: 'Ansible 主机清单',
  node_task: '节点任务',
  autostart: '自启动',
  plugin_switch: '插件开关',
  edge_import: 'Edge 导入',
  edge_stream_route: 'Edge 四层代理',
  relay_gateway: '中继网关',
  db_backup: '数据库备份',
  audit_logs: '审计日志',
}

/** 动作词 → 中文（action = f"{resource}_{verb}" 的 verb 部分） */
const AUDIT_VERB_LABELS: Record<string, string> = {
  create: '创建',
  update: '更新',
  patch: '部分更新',
  delete: '删除',
  batch_delete: '批量删除',
  batch_publish: '批量发布',
  batch_create: '批量创建',
  batch_action: '批量操作',
  publish: '发布',
  rollback: '回滚',
  history_delete: '删除历史',
  sync: '同步',
  import: '导入',
  export: '导出',
  switch: '切换',
  migrate: '迁移',
  save: '保存',
  parse: '解析',
  render: '渲染',
  cancel: '取消',
  retry: '重试',
  set: '设置',
  activate: '激活',
  upload: '上传',
  generate: '生成',
  generate_ca: '生成 CA',
  check: '检测',
  reload: '重载',
  start: '启动',
  stop: '停止',
  deploy: '部署',
  install_edge: '安装 Edge',
  install_openresty: '安装 OpenResty',
  cancel_install: '取消安装',
  init: '初始化',
  ansible_run: '执行 Ansible',
  edge_pack_add: '添加 Edge 包',
  edge_pack_rebase: '重置 Edge 包',
  associate_new_openresty: '关联新 OpenResty',
  change_password: '修改密码',
  update_permissions: '更新权限',
  assign_clusters: '分配集群',
  execute: '执行',
  statistic: '流量统计',
  detect_ports: '端口探测',
  test: '测试',
  query: '查询',
  cleanup: '清理',
  backup: '备份',
  verify: '校验',
}

/** 旧命名全量中文表（历史存量行：verb_resource 动词在前，如 create_route）+ 规范命名外的特殊形态（真实 meta 词表实测） */
const LEGACY_ACTION_LABELS: Record<string, string> = {
  archive: '归档清理',
  create_route: '路由 创建',
  update_route: '路由 更新',
  delete_route: '路由 删除',
  create_cluster: '集群 创建',
  update_cluster: '集群 更新',
  delete_cluster: '集群 删除',
  create_user: '用户 创建',
  update_user: '用户 更新',
  delete_user: '用户 删除',
  reset_password: '用户 重置密码',
  assign_clusters: '用户 分配集群',
  update_permissions: '用户 更新权限',
  update_clickhouse_config: 'ClickHouse 配置 更新',
  save_inventory: 'Ansible 清单 保存',
  update_plugin_switches: '插件开关 更新',
  switch_database: '数据库连接 切换',
  migrate_database: '数据库 迁移',
  export_database: '数据库 导出',
  import_database: '数据库 导入',
  edge_import_execute: 'Edge 导入 执行',
  export_cluster: '集群 导出',
  download_key: '下载密钥',
  db_backup_manual_backup: '数据库备份 备份',
  db_backup_restore_verify: '数据库备份恢复 校验',
  // 位置测连/位置更新的复合后缀（*_test_target / *_update_target）无法按动词后缀解析（audit-log
  // 控制台改版实测刷屏「未识别」）：显式补录（audit-log-list-console-restyle）
  db_backup_test_target: '数据库备份 测试',
  db_backup_update_target: '数据库备份 更新位置',
  relay_gateway_push_config: '中继网关 下发',
  relay_gateway_sshd_setup: '中继网关 配置跳板转发',
  user_clusters_assign: '用户 分配集群',
  view_credential: '中继网关 查看凭据',
}

/** 特殊形态动作的资源段（auditActionResource 优先查；无法解析的动作只在「全部操作」出现） */
const ACTION_RESOURCE_OVERRIDES: Record<string, string | null> = {
  download_key: null,
  db_backup_manual_backup: 'db_backup',
  db_backup_restore_verify: 'db_backup',
  relay_gateway_push_config: 'relay_gateway',
  relay_gateway_sshd_setup: 'relay_gateway',
  view_credential: 'relay_gateway',
  user_clusters_assign: 'user_clusters',
}

/** action → 所属资源段（resource_verb 规范命名解析；特殊形态查覆盖表；解析不出返回 null） */
export function auditActionResource(action: string | null | undefined): string | null {
  if (!action) return null
  if (action in ACTION_RESOURCE_OVERRIDES) return ACTION_RESOURCE_OVERRIDES[action]
  const verbs = Object.keys(AUDIT_VERB_LABELS).sort((a, b) => b.length - a.length)
  for (const verb of verbs) {
    if (action.endsWith(`_${verb}`)) return action.slice(0, action.length - verb.length - 1)
  }
  return null
}

/** 动作语义分族 → 标签色调（design §7：删除系 danger / 创建系 success / 其余中性；仅删除系用警示红避免全页焦虑） */
const DANGER_VERBS = new Set(['delete', 'batch_delete', 'history_delete', 'cleanup', 'archive'])
const SUCCESS_VERBS = new Set(['create', 'batch_create', 'import', 'generate', 'generate_ca', 'upload'])

export type AuditActionTone = 'danger' | 'success' | 'neutral'

/**
 * 动作 → 标签色调。提取 verb 的策略与 auditActionLabel 一致（新命名 resource_verb 后缀最长匹配），
 * 兼顾旧命名动词在前（delete_route）与裸词 tombstone（archive）。
 */
export function auditActionTone(action: string | null | undefined): AuditActionTone {
  if (!action) return 'neutral'
  const verbs = Object.keys(AUDIT_VERB_LABELS).sort((a, b) => b.length - a.length)
  for (const verb of verbs) {
    if (action === verb || action.endsWith(`_${verb}`)) return toneOfVerb(verb)
  }
  // 旧命名动词在前（delete_route）与裸词 tombstone（archive）：首个 token / 整词直接查分族
  const first = action.split('_')[0]
  if (DANGER_VERBS.has(first) || DANGER_VERBS.has(action)) return 'danger'
  if (SUCCESS_VERBS.has(first) || SUCCESS_VERBS.has(action)) return 'success'
  return 'neutral'
}

function toneOfVerb(verb: string): AuditActionTone {
  if (DANGER_VERBS.has(verb)) return 'danger'
  if (SUCCESS_VERBS.has(verb)) return 'success'
  return 'neutral'
}

/** action → 动词中文（仅动词部分；表格操作标签用——资源名由资源列承载，避免整列重复，2026-10-29 UX） */
export function auditVerbLabel(action: string | null | undefined): string {
  if (!action) return '-'
  // 旧命名/裸词直查旧表：取最后一个空格后的动词段（'archive' → '归档清理'，无空格全取）
  const legacy = LEGACY_ACTION_LABELS[action]
  if (legacy) return legacy.includes(' ') ? legacy.slice(legacy.lastIndexOf(' ') + 1) : legacy
  // 规范命名 resource_verb：最长后缀匹配取动词
  const verbs = Object.keys(AUDIT_VERB_LABELS).sort((a, b) => b.length - a.length)
  for (const verb of verbs) {
    if (action.endsWith(`_${verb}`)) return AUDIT_VERB_LABELS[verb]
  }
  // 旧命名 verb_resource：首个 token 即动词
  const first = action.split('_')[0]
  if (first && AUDIT_VERB_LABELS[first]) return AUDIT_VERB_LABELS[first]
  if (AUDIT_VERB_LABELS[action]) return AUDIT_VERB_LABELS[action]
  return `未识别（${action}）`
}

/** action（如 route_batch_delete / create_route）→ 中文标签（未知动作显示「未识别（raw）」而非裸英文） */
export function auditActionLabel(action: string | null | undefined): string {
  if (!action) return '-'
  // 旧命名（动词在前）直查中文表
  if (LEGACY_ACTION_LABELS[action]) return LEGACY_ACTION_LABELS[action]
  // 规范命名：resource_verb —— 从后往前找最长 verb 匹配，且资源段可解析
  const verbs = Object.keys(AUDIT_VERB_LABELS).sort((a, b) => b.length - a.length)
  for (const verb of verbs) {
    if (action.endsWith(`_${verb}`)) {
      const resSeg = action.slice(0, action.length - verb.length - 1)
      const resLabel = AUDIT_RESOURCE_LABELS[resSeg]
      if (resLabel) return `${resLabel} ${AUDIT_VERB_LABELS[verb]}`
    }
  }
  return `未识别（${action}）`
}

/** resource → 中文标签（未知原样返回） */
export function auditResourceLabel(resource: string | null | undefined): string {
  if (!resource) return '-'
  return AUDIT_RESOURCE_LABELS[resource] ?? resource
}

/** 资源 → 前端路由映射（audit-log-ux-review-fixes 批 2：cluster 锚定详情页；其余高频资源映射到其列表页——
 * 这些资源无 per-条目详情页。跳转走 SPA router.push，不再 window.location.href 整页刷新） */
const AUDIT_RESOURCE_ROUTES: Record<string, (id: number | null) => string> = {
  cluster: (id) => `/clusters/${id}`,
  upstream: () => '/upstreams',
  route: () => '/routes',
  user: () => '/users',
  ssl_cert: () => '/ssl',
  node_task: () => '/node-tasks',
  autostart: () => '/edge-autostart',
  relay_gateway: () => '/relay-gateways',
}

export function auditResourceLink(resource: string, resourceId: number | null): string | null {
  const fn = AUDIT_RESOURCE_ROUTES[resource]
  if (!fn || resourceId == null) return null
  return fn(resourceId)
}
