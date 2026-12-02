/** 中继两腿路径标注——全站单点（fullstack-refactor XL-08）。
 *
 * 后端产出：HTTP 腿 `edge_sync._mark_route`（publish/delete/test/drift/edge-env
 * 读取诊断等 results[].route/route_state/route_detail/relay_via）与 SSH 腿
 * `_run_ansible_stream` 终态事件（install/autostart/relay 流）。
 * 消费方：useClusterUtils.routeLabel、EdgeEnv、EdgeClient、edgeEnv/edgeImport api 类型。
 */
export interface RelayRouteMeta {
  /** 实际执行路径：relay=经中继网关，direct=直连（后端提供；缺失时不显示标签） */
  route?: 'relay' | 'direct'
  /** 经中继时的跳板主机串，如 jboss@192.168.0.13 */
  relay_via?: string
  /** 直连原因状态（后端仅区域禁用/IP 歧义时提供；缺失 = 常态直连，不附原因） */
  route_state?: string
  /** 直连原因明细（如「区域 luju 已禁用」「IP 属于多个挂区域集群：a/x、b/y」） */
  route_detail?: string
}
