export interface User {
  id: number
  username: string
  role: string
  status: number
  created_at?: string
}

export interface LoginResponse {
  access_token: string
  token_type: string
  user: User
  permissions?: string[]
  /** 默认口令守卫（default-password-guard-switch）：开关开启且口令为种子默认值时 true */
  must_change_password?: boolean
}

/** 自助改密响应（POST /auth/change-password）：新 token + 刷新会话所需用户信息 */
export interface ChangePasswordResponse {
  access_token: string
  token_type: string
  user: User
  permissions?: string[]
}

interface NodePagination {
  total: number
  page: number
  pageSize: number
}

export interface Cluster {
  id: number
  name: string
  display_name?: string
  description?: string
  group_name?: string
  status: number
  region_code?: string | null
  /** 集群配置（edge.env）版本；子资源发布不推进此版本 */
  current_version?: number | null
  /** 任一资源有 ConfigVersion 即 true（集群卡片发布 chip 判定口径，2026-10-30 裁决 A） */
  has_published?: boolean
  admin_key?: string
  created_at?: string
  node_count: number
  healthy_node_count: number
  upstream_count: number
  route_count: number
  plugin_config_count: number
  global_rule_count: number
  static_resource_count: number
  plugin_metadata_count: number
  activeTab?: string
  /** 面板壳加载的节点子表数据（ClusterCard 节点预览区消费；由 useClusterNodes.loadNodes 写入） */
  nodes?: Node[]
  nodesLoading?: boolean
  nodesPagination?: NodePagination
  nodesSearch?: string
  nodesSearchField?: string
  nodesSortBy?: string
  nodesSortOrder?: 'asc' | 'desc'
  plugin_configs?: PluginConfig[]
  /** A3 失败态契约：plugin_configs 子表加载失败原因（undefined/null = 无失败；由 useClusterPluginEntity.loadItems 写入） */
  pluginConfigsLoadError?: string | null
  /** useClusterPluginEntity 的单选载体（插件组/全局规则共用同一键） */
  selectedPluginConfig?: PluginConfig | null
  global_rules?: GlobalRule[]
  /** A3 失败态契约：global_rules 子表加载失败原因（同 pluginConfigsLoadError） */
  globalRulesLoadError?: string | null
  /** 静态资源页上传流按 id 反查所属集群（useClusterStaticResources.uploadStaticResource） */
  static_resources?: StaticResource[]
}

export interface Node {
  id: number
  cluster_id: number
  ip: string
  service_port: number
  management_port: number
  ssh_port?: number
  edge_path?: string
  openresty_path?: string
  status: number
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态 JSON 结构（schema/config），成员访问按需
  status_detail?: Record<string, any>
  created_at?: string
  // ── 以下为视图运行时附加字段（非后端节点列表响应；fullstack-refactor XL-02 登记）──
  /** 分组视图附加：集群显示名（NodeList/EdgeAutostart 分组头写入） */
  cluster_name?: string
  /** 自启动页附加：记录行（结构 = api/edgeAutostart.ts 的 AutostartRecord，语义单一事实源） */
  autostart_record?: {
    node_id: number
    cluster_id: number
    status: string | null
    action: string | null
    command: string | null
    rc: number | null
    updated_at: string | null
    in_inventory?: boolean
  } | null
  /** 自启动页附加 */
  autostart_status?: string | null
  /** 自启动页附加：节点是否在 ansible 主机清单 */
  in_inventory?: boolean
}

interface UpstreamTarget {
  id?: number
  upstream_id?: number
  target: string
  weight: number
  status?: number
}

export interface Upstream {
  id: number
  edge_uuid: string
  cluster_id: number
  name: string
  load_balance: string
  description?: string
  created_at?: string
  targets?: UpstreamTarget[]
}

/** APISIX vars 高级匹配规则：3 元组 [var, op, value] 或 4 元组 [var, '!', op, value]，value 可为数组（IN/ip~） */
export type RouteVarRule = (string | string[])[]

export interface Route {
  id: number
  edge_uuid: string
  cluster_id: number
  upstream_id?: number
  name: string
  uri: string
  methods?: string
  priority: number
  status: number
  description?: string
  created_at?: string
  hosts?: string
  remote_addrs?: string
  vars?: RouteVarRule[]
  advanced_match_enabled?: boolean
  enable_websocket?: boolean
  current_version?: number
  published_at?: string
  /** 待发布（后端经 edge_sync.derive_pending_publish 统一推导，单一事实源） */
  pending_publish?: boolean
  /** 上次发布结果（publish-status-unify）：'partial'=部分/全部节点失败，全部成功为 NULL */
  last_publish_status?: string | null
  /** 上次发布结果明细 JSON（后端实发；列表页展示发布结果用） */
  last_publish_detail?: string | null
  /** 上游显示名（routes.py 列表计算字段；未挂上游为 null） */
  upstream_name?: string | null
  /** 集群显示名（routes.py 列表计算字段） */
  cluster_name?: string | null
  /** 分组名（routes.py 列表计算字段；未分组为 ""） */
  cluster_group_name?: string | null
  /** 关联插件组 edge_uuid 列表（后端 TEXT 列 JSON 序列化） */
  plugin_config_ids?: string[] | null
  plugins?: RoutePlugin[]
}

type MatchRuleType = 'header' | 'query' | 'postarg' | 'cookie' | 'builtin'

export type MatchOperator =
  | '=='
  | '==*'
  | '!='
  | '!=*'
  | '>'
  | '>='
  | '<'
  | '<='
  | 'v>'
  | 'v>='
  | 'v<'
  | 'v<='
  | '~~'
  | '~~*'
  | 'ip~'
  | 'not_ip~'
  | 'has'
  | 'has*'
  | 'in*'
  | 'rx~'
  | 'rx~*'
  | 'IN'
  | 'NOT IN'

export interface MatchRule {
  type: MatchRuleType
  key: string
  operator: MatchOperator
  value: string | string[]
}

export interface Plugin {
  name: string
  display_name?: string
  category?: string
  description: string
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态 JSON 结构（schema/config），成员访问按需
  schema: Record<string, any>
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态 JSON 结构（schema/config），成员访问按需
  metadata_schema?: Record<string, any>
}

export interface RoutePlugin {
  plugin_name: string
  config: string
}

export interface PluginConfig {
  id: number
  name: string
  description?: string
  plugins: Record<string, unknown>
  edge_uuid?: string
  cluster_id?: number
  current_version?: number | null
  published_at?: string | null
  /** 配置最近更新时间（后端 isoformat UTC；pending_publish 推导依据，前端不本地推导） */
  updated_at?: string | null
  /** 待发布（后端经 edge_sync.derive_pending_publish 统一推导，单一事实源） */
  pending_publish?: boolean
  /** 上次发布状态（'partial' = 发布未完全生效；NULL = 全部成功/未发布） */
  last_publish_status?: string | null
}

/** 全局规则（global_rules 资源） */
export interface GlobalRule {
  id: number
  name: string
  description?: string
  plugins: Record<string, unknown>
  edge_uuid?: string
  current_version?: number | null
  published_at?: string | null
  /** 配置最近更新时间（后端 isoformat UTC；pending_publish 推导依据，前端不本地推导） */
  updated_at?: string | null
  /** 待发布（后端经 edge_sync.derive_pending_publish 统一推导，单一事实源） */
  pending_publish?: boolean
  /** 上次发布状态（'partial' = 发布未完全生效；NULL = 全部成功/未发布） */
  last_publish_status?: string | null
}

/** 插件元数据（plugin_metadata 资源；集群端点与跨集群 /plugin_metadata 列表共用形状） */
export interface PluginMetadata {
  id: number
  cluster_id?: number
  cluster_name?: string
  cluster_group_name?: string
  plugin_name: string
  /** 集群端点返回键（跨集群端点同名语义为 config_data） */
  metadata?: Record<string, unknown>
  config_data?: Record<string, unknown>
  current_version?: number | null
  created_at?: string | null
  /** 配置最近更新时间（后端 isoformat UTC；pending_publish 推导依据，前端不本地推导） */
  updated_at?: string | null
  /** 最近发布时间（后端经 ConfigVersion 历史回查，非 updated_at） */
  published_at?: string | null
  /** 待发布（后端经 edge_sync.derive_pending_publish 统一推导，单一事实源） */
  pending_publish?: boolean
  /** 上次发布状态（'partial' = 发布未完全生效；NULL = 全部成功/未发布） */
  last_publish_status?: string | null
  is_published?: boolean
}

/** 静态资源（static_resources 资源） */
export interface StaticResource {
  id: number
  cluster_id?: number
  name: string
  url_path?: string
  description?: string
  route_id?: number
  edge_uuid?: string | null
  /** 绑定路由现名/现路径（列表端点经 Route 联查；孤儿路由为空。卡页「绑定 · 路由名」展示） */
  route_name?: string | null
  route_uri?: string | null
  storage_path?: string
  file_size?: number
  current_version?: number | null
  /** static-resources-ux-close-loop 组 5：发布结果持久化读回 */
  last_publish_ok?: boolean | null
  last_published_at?: string | null
  route_exists?: boolean | null
  last_publish_detail?: {
    total?: number
    success?: number
    failed?: number
    failed_nodes?: { node: string; node_id?: number; error?: string }[]
    route?: string | null
  } | null
  updated_at?: string | null
}

interface StreamProxyTarget {
  target: string
  weight: number
}

export interface StreamProxy {
  id: number
  edge_uuid: string
  cluster_id: number
  name: string
  description?: string
  listen_port: number
  load_balance: string
  hash_on?: string
  key?: string
  scheme: 'tcp' | 'udp' | 'tls'
  targets?: StreamProxyTarget[]
  timeout?: Record<string, number>
  keepalive_pool?: Record<string, number>
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态 JSON 结构（schema/config），成员访问按需
  checks?: Record<string, any> | string
  retries?: number
  retry_timeout?: number
  proxy_type?: string
  /** 四层代理生成日志开关（stream-proxy-log-toggle）：1 生成 / 0 不生成 */
  log_enabled?: number
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态 JSON 结构（schema/config），成员访问按需
  dns_config?: Record<string, any> | string
  remote_addr?: string
  sni?: string
  status: number
  current_version?: number
  /** 四态发布状态（stream-proxy-ux-review-fixes，后端 derive_pending_publish 推导） */
  pending_publish?: boolean
  last_publish_status?: string | null
  /** 上次发布逐节点结果（partial 时卡内提示取失败节点摘要） */
  last_publish_detail?: {
    total?: number
    success?: number
    failed?: number
    failed_nodes?: { node: string; node_id?: number; error?: string }[]
  } | null
  published_at?: string
  created_at?: string
  updated_at?: string
  cluster_name?: string
  cluster_group_name?: string
  ref_node_id?: number
}

// ── Health Check Types ──
export interface HealthCheckConfig {
  active?: ActiveHealthCheck
  passive?: PassiveHealthCheck
}

export interface ActiveHealthCheck {
  type?: 'http' | 'tcp'
  concurrency?: number
  http_path?: string
  https_verify_certificate?: boolean
  timeout?: number
  healthy: HealthThreshold
  unhealthy: UnhealthyThreshold
}

export interface PassiveHealthCheck {
  type?: 'http' | 'tcp'
  healthy: HealthThreshold
  unhealthy: UnhealthyThreshold
}

export interface HealthThreshold {
  http_statuses?: number[]
  successes?: number
  interval?: number
}

export interface UnhealthyThreshold {
  http_failures?: number
  http_statuses?: number[]
  interval?: number
  tcp_failures?: number
  timeouts?: number
}

export interface PortItem {
  port: number
  status: 'available' | 'in_use' | 'not_in_config'
  used_by?: string
  source?: 'db' | 'edge'
}
