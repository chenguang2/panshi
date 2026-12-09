/**
 * ⌘K 命令注册表（frontend-power-features 批次③ / G4）。
 *
 * 设计裁决 D-1：动作**集中单点注册**——本文件是全部动作的唯一来源，
 * 业务页 SHALL NOT 自行散注册（可发现性 + 守卫面收敛，AGENTS #11 同源哲学）。
 * GlobalSearch 消费 collectCommands(clusters) 与 filterCommands(query)。
 *
 * section 现仅 'actions'（页面段沿用 navMeta 的 NavEntry，双段在 GlobalSearch 拼装）。
 */

export interface PaiCommand {
  id: string
  title: string
  /** 额外匹配词（如集群名），与 title 一起做大小写不敏感包含匹配 */
  keywords?: string
  section: 'pages' | 'actions'
  /** 执行动作；入参 push 由调用方注入（测试桩 / GlobalSearch 传 router.push） */
  run: (push: (path: string) => void) => void
  /**
   * 入口特性键（pending-changes-feature-gate）：声明后由消费者按 features.yaml 开关过滤
   * （与侧栏 navMeta 条目同模式——注册表保持纯数据，开关状态不进本模块）。
   */
  feature?: string
}

export interface ClusterOption {
  id: number
  name: string
}

/** 暗色/亮色切换（批次① data-theme 桥已通 MutationObserver → antd darkAlgorithm） */
function toggleTheme(): void {
  const el = document.documentElement
  const dark = el.dataset.theme === 'dark'
  if (dark) {
    delete el.dataset.theme
  } else {
    el.dataset.theme = 'dark'
  }
}

/** 跳集群子页：每集群生成 路由/节点/上游 三条深链（D-1 首批动作集） */
function clusterJumpCommands(clusters: ClusterOption[]): PaiCommand[] {
  const targets: Array<{ key: string; label: string; path: (id: number) => string }> = [
    { key: 'routes', label: '路由管理', path: (id) => `/routes?cluster_id=${id}` },
    { key: 'nodes', label: '节点管理', path: (id) => `/nodes?cluster_id=${id}` },
    { key: 'upstreams', label: '上游管理', path: (id) => `/upstreams?cluster_id=${id}` },
  ]
  const out: PaiCommand[] = []
  for (const cluster of clusters) {
    for (const t of targets) {
      out.push({
        id: `action.cluster-${cluster.id}-${t.key}`,
        title: `跳到集群 ${cluster.name} · ${t.label}`,
        keywords: cluster.name,
        section: 'actions',
        run: (push) => push(t.path(cluster.id)),
      })
    }
  }
  return out
}

/**
 * 全量动作集（GlobalSearch 打开时以最新集群清单调用）。
 *
 * 入口级动作声明 `feature` 键（pending-changes-feature-gate D2-④）：页面特性关闭时
 * 该动作不出现——否则命令面板会把用户送到已关闭页面。过滤由消费者（GlobalSearch）
 * 依 features store 执行，本模块保持纯数据（可单测、无 store 依赖）。
 */
export function collectCommands(clusters: ClusterOption[]): PaiCommand[] {
  return [
    {
      id: 'action.theme-toggle',
      title: '切换暗色 / 亮色主题',
      keywords: '暗色 dark 亮色 light 主题 theme',
      section: 'actions',
      run: () => toggleTheme(),
    },
    {
      id: 'action.pending-changes',
      title: '打开待发布聚合页',
      keywords: '待发布 pending 发布 publish',
      section: 'actions',
      feature: 'pending_changes',
      run: (push) => push('/pending-changes'),
    },
    ...clusterJumpCommands(clusters),
  ]
}

/** 按特性开关过滤动作（消费者单点：GlobalSearch）；feature 缺省的动作恒保留。 */
export function filterCommandsByFeature(commands: PaiCommand[], has: (feature: string) => boolean): PaiCommand[] {
  return commands.filter((c) => !c.feature || has(c.feature))
}

/** 大小写不敏感包含匹配：title + keywords（与 filterNavEntries 同款口径，空查询返回 []） */
export function filterCommands(commands: PaiCommand[], query: string): PaiCommand[] {
  const q = query.trim().toLowerCase()
  if (!q) return []
  return commands.filter((c) => `${c.title} ${c.keywords ?? ''}`.toLowerCase().includes(q))
}
