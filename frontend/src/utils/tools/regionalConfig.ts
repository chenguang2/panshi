/**
 * 路局路由配置生成（regional-route-config-generator）。
 *
 * 基线 = 上海局现行库（2026-12-11 逐字核对）：6 个对外端口 / 23 条路由，
 * 各局之间只有内网 ip:port 与对外端口不同。按文档裁决的有意修正（与现网库的差异，
 * 比对/交付时需标注）：
 * ① 每条路由附加 `log_process: {}`（文档每条都有，现网库全未配）；
 * ② `config-js` 路由按文档带 `["server_port","==","<端口>"]`（现网曾漏配，库数据已于 2026-12-11 修正）；
 * ③ `50001-main` body 规则 16 → 14 条（合并 50004/50005 的重复 `[Hh]ttp` 变体，语义等价）。
 *
 * 范围外（不生成）：`50002-menu-getRouters`（改写 50082/50083/50085/50095 外部子服务）、
 * `50023` / `50085` / `50095`（上游在 10.3.x 段，另一个交付面）。
 *
 * 纯前端工具：本文件禁止任何 `api` / `fetch` 引用（工具页「0 外发请求」契约，守卫钉死）。
 */

/** 静态资源扩展名（assets/resources/favicon 仅重写 header，不改正文） */
export const REGIONAL_STATIC_EXT = 'css|txt|json|eot|ttf|woff|woff2|gif|jpg|jpeg|bmp|png|ico|svg'

export interface RegionalService {
  /** 稳定标识（usercenter/bizfront/gateway/ops/keypsn/keycloak） */
  key: string
  /** 对外端口（也是路由 name 前缀与上游名） */
  port: number
  /** 展示名 */
  label: string
  /** 内网地址 ip:port */
  addr: string
  /** 响应体含 `"path":"a/b/c/d/port/"` 斜杠形式 → 生成 path 改写规则（仅 50001/50002） */
  pathRule?: boolean
  /** body 规则用大小写不敏感的 [Hh]ttp（50001/50002 现网写法） */
  ci?: boolean
}

/** 上海局基线（地址以 10.5.46.65 系列为准；10.5.12.161 / 10.5.3.105 为已废弃测试地址） */
export const REGIONAL_BASE_SERVICES: RegionalService[] = [
  { key: 'usercenter', port: 50001, label: '用户中心', addr: '10.5.46.65:9006', pathRule: true, ci: true },
  { key: 'bizfront', port: 50002, label: '局业务前端', addr: '10.5.46.65:9112', pathRule: true, ci: true },
  { key: 'gateway', port: 50003, label: '网关', addr: '10.5.45.65:8091' },
  { key: 'ops', port: 50004, label: '运维菜单', addr: '10.5.46.65:9003' },
  { key: 'keypsn', port: 50005, label: '重点旅客', addr: '10.5.46.65:9004' },
  { key: 'keycloak', port: 50008, label: 'keycloak', addr: '10.5.45.65:8180' },
]

export interface ParsedRegionalAddress {
  ip: string
  port: number
  hostPort: string
}

export function parseRegionalAddress(addr: string): ParsedRegionalAddress | null {
  const m = /^(\d{1,3}(?:\.\d{1,3}){3}):(\d{1,5})$/.exec((addr || '').trim())
  if (!m) return null
  const octs = m[1].split('.').map(Number)
  const port = Number(m[2])
  if (octs.some((n) => n < 0 || n > 255) || port < 1 || port > 65535) return null
  return { ip: m[1], port, hostPort: `${m[1]}:${port}` }
}

const esc = (s: string): string => String(s).replace(/[.*+?^${}()|[\]\\]/g, '\\$&')

export interface RegionalRouteVar {
  0: string
  1: string
  2: string | string[]
  length: 3 | 4
}

export interface RegionalRoute {
  name: string
  uri: string
  vars?: unknown[][]
  enable_websocket?: boolean
  plugins: Record<string, unknown>
  upstream: { nodes: Record<string, number>; timeout?: { connect: number; send: number; read: number } }
}

export interface RegionalOptions {
  /** 上游节点权重（现网为 100） */
  weight: number
  /** 超时；null/undefined = 不下发（现网即此形态） */
  timeouts?: { connect: number; send: number; read: number } | null
}

function proxyRewrite(svc: RegionalService): Record<string, unknown> {
  const a = parseRegionalAddress(svc.addr)
  if (!a) return {}
  return {
    headers: {
      'X-Forwarded-Proto': 'http',
      Host: a.hostPort,
      'X-Forwarded-Host': a.ip,
      'X-Forwarded-Port': a.port,
    },
  }
}

/** 通用改写：Location 6 条 + body 每服务（可选 path + http + 裸 host:port）= 14 条 */
function commonResponse(services: RegionalService[]): Record<string, unknown> {
  const Location: string[][] = []
  const regex_body: (string | number)[][] = []
  services.forEach((s) => {
    const a = parseRegionalAddress(s.addr)
    if (!a) return
    Location.push([`^http://${esc(a.hostPort)}\\b`, '${scheme}://${host}:' + s.port])
    if (s.pathRule) {
      regex_body.push([
        `"path":"${a.ip.replace(/\./g, '/')}/${a.port}/"`,
        '"path":"${host#gsub,[.],/}/' + s.port + '/"',
        0,
      ])
    }
    const httpLabel = s.ci ? '\\b[Hh]ttp://' : '\\bhttp://'
    regex_body.push([`${httpLabel}${esc(a.hostPort)}\\b`, '${scheme}://${host}:' + s.port, 0])
    regex_body.push([`\\b${esc(a.hostPort)}\\b`, '${host}:' + s.port, 0])
  })
  return { headers: { Location }, regex_body }
}

/** config.js body 改写（5 条；端口取网关对外端口；写法保持现网原样，字面 URL 的点不转义） */
function configJsResponse(services: RegionalService[]): Record<string, unknown> {
  const gw = services.find((s) => s.key === 'gateway')
  if (!gw) return { regex_body: [] }
  const a = parseRegionalAddress(gw.addr)
  if (!a) return { regex_body: [] }
  return {
    regex_body: [
      [`\\bvar\\s+host\\s*=\\s*"${esc(a.ip)}"`, 'var host = "${host}"', 0],
      [
        `\\bvar\\s+VITE_APP_BASE_URL\\s*=\\s*\`http://${a.hostPort}\``,
        'var VITE_APP_BASE_URL = `${scheme}://${host}:' + gw.port + '`',
        0,
      ],
      [
        `\\bvar\\s+VITE_APP_WEBSOCKET_URL\\s*=\\s*\`http://${a.hostPort}\``,
        'var VITE_APP_WEBSOCKET_URL = `${host}:' + gw.port + '`',
        0,
      ],
      [
        `\\bvar\\s+VITE_APP_BASE_URL\\s*=\\s*\`http://(\\$\\{host\\}):${a.port}\``,
        'var VITE_APP_BASE_URL = `${scheme}://$1:' + gw.port + '`',
        0,
      ],
      [
        `\\bvar\\s+VITE_APP_WEBSOCKET_URL\\s*=\\s*\`(\\$\\{host\\}):${a.port}\``,
        'var VITE_APP_WEBSOCKET_URL = `$1:' + gw.port + '`',
        0,
      ],
    ],
  }
}

/** 前端产物 ws 协议修补（/assets/index-*.js） */
function wsFixResponse(): Record<string, unknown> {
  return { regex_body: [['ws://(\\$\\{VITE_APP_WEBSOCKET_URL\\}/socketServer/)', '${scheme#gsub,http,ws}://$1', 0]] }
}

/** ws→wss 协议改写（http 下 = ws，https 下 = wss） */
function wsProtoResponse(): Record<string, unknown> {
  return { regex_body: [['\\bws://', '${scheme#gsub,http,ws}://', 0]] }
}

function upstream(svc: RegionalService, opts: RegionalOptions): RegionalRoute['upstream'] {
  const a = parseRegionalAddress(svc.addr)
  const nodes: Record<string, number> = {}
  if (a) nodes[a.hostPort] = opts.weight
  const u: RegionalRoute['upstream'] = { nodes }
  if (opts.timeouts) u.timeout = opts.timeouts
  return u
}

function mkRoute(
  svc: RegionalService,
  opts: RegionalOptions,
  name: string,
  uri: string,
  plugins: Record<string, unknown>,
  vars?: unknown[][],
  enableWs?: boolean,
): RegionalRoute {
  const r: RegionalRoute = { name, uri, plugins: {}, upstream: { nodes: {} } }
  if (vars && vars.length) r.vars = vars
  if (enableWs) r.enable_websocket = true
  // 按文档裁决：每条路由带 log_process（现网库未配，属有意补齐）
  r.plugins = { log_process: {}, ...plugins }
  r.upstream = upstream(svc, opts)
  return r
}

/**
 * 生成 23 条 Edge 直配路由。name 规则 `<对外端口>-<后缀>`，端口不变时与现网逐条同名：
 * 50001×5（main/index/config-js/static/icon）、50002×4、50003×3（含 webosocket/to-index）、
 * 50004×4、50005×4、50008×3。
 */
export function generateRegionalRoutes(services: RegionalService[], opts: RegionalOptions): RegionalRoute[] {
  const common = commonResponse(services)
  const full = (s: RegionalService) => ({ response_rewrite: common, proxy_rewrite: proxyRewrite(s) })
  const hdr = (s: RegionalService) => ({ proxy_rewrite: proxyRewrite(s) })
  const S = (k: string) => services.find((x) => x.key === k)
  const out: RegionalRoute[] = []
  const push = (
    svc: RegionalService,
    name: string,
    uri: string,
    plugins: Record<string, unknown>,
    vars?: unknown[][],
    ws?: boolean,
  ) => out.push(mkRoute(svc, opts, name, uri, plugins, vars, ws))
  const staticVars = (svc: RegionalService, base: string) => [
    ['server_port', '==', String(svc.port)],
    ['uri', '~~', `^${base}/.*\\.(${REGIONAL_STATIC_EXT})$`],
  ]

  // 50001 用户中心
  const uc = S('usercenter')
  if (!uc) return out
  push(uc, `${uc.port}-main`, '/*', full(uc), [['server_port', '==', String(uc.port)]])
  push(
    uc,
    `${uc.port}-index`,
    '/assets/index-*',
    { response_rewrite: wsFixResponse(), proxy_rewrite: proxyRewrite(uc) },
    [
      ['server_port', '==', String(uc.port)],
      ['uri', '~~', '^/assets/index[^/]*\\.js$'],
    ],
  )
  push(
    uc,
    `${uc.port}-config-js`,
    '/config.js',
    { response_rewrite: configJsResponse(services), proxy_rewrite: proxyRewrite(uc) },
    [['server_port', '==', String(uc.port)]],
  )
  push(uc, `${uc.port}-static`, '/assets/*', hdr(uc), staticVars(uc, '/assets'))
  push(uc, `${uc.port}-icon`, '/favicon.png', hdr(uc), [['server_port', '==', String(uc.port)]])

  // 50002 局业务前端
  const bf = S('bizfront')
  if (!bf) return out
  push(bf, `${bf.port}-main`, '/*', full(bf), [['server_port', '==', String(bf.port)]])
  push(bf, `${bf.port}-static`, '/assets/*', hdr(bf), staticVars(bf, '/assets'))
  push(bf, `${bf.port}-websocket`, '/subscribe/*', hdr(bf), [['server_port', '==', String(bf.port)]], true)
  push(
    bf,
    `${bf.port}-wss`,
    '/prod-api/system/dict/data/type/ws_url',
    { response_rewrite: wsProtoResponse(), proxy_rewrite: proxyRewrite(bf) },
    [['server_port', '==', String(bf.port)]],
  )

  // 50003 网关（webosocket 为现网真实 name，拼写沿用）
  const gw = S('gateway')
  if (!gw) return out
  push(gw, `${gw.port}-main`, '/*', full(gw), [['server_port', '==', String(gw.port)]])
  push(gw, `${gw.port}-webosocket`, '/socketServer/*', hdr(gw), [['server_port', '==', String(gw.port)]], true)
  push(gw, `${gw.port}-to-index`, '/', { redirect: { uri: '/index' } }, [['server_port', '==', String(gw.port)]])

  // 50004 运维菜单 / 50005 重点旅客
  for (const k of ['ops', 'keypsn']) {
    const s = S(k)
    if (!s) return out
    push(s, `${s.port}-main`, '/*', full(s), [['server_port', '==', String(s.port)]])
    push(s, `${s.port}-static`, '/assets/*', hdr(s), staticVars(s, '/assets'))
    push(s, `${s.port}-websocket`, '/subscribe/*', hdr(s), [['server_port', '==', String(s.port)]], true)
    push(
      s,
      `${s.port}-wss`,
      '/prod-api/system/dict/data/type/ws_url',
      { response_rewrite: wsProtoResponse(), proxy_rewrite: proxyRewrite(s) },
      [['server_port', '==', String(s.port)]],
    )
  }

  // 50008 keycloak
  const kc = S('keycloak')
  if (!kc) return out
  push(kc, `${kc.port}-main`, '/*', full(kc), [['server_port', '==', String(kc.port)]])
  push(kc, `${kc.port}-static`, '/resources/*', hdr(kc), staticVars(kc, '/resources'))
  push(kc, `${kc.port}-icon`, '/favicon.ico', hdr(kc), [['server_port', '==', String(kc.port)]])

  return out
}

export interface RegionalValidation {
  errors: string[]
  warnings: string[]
}

export function validateRegionalInput(services: RegionalService[]): RegionalValidation {
  const errors: string[] = []
  const warnings: string[] = []
  const ports = new Set<number>()
  services.forEach((s) => {
    if (!parseRegionalAddress(s.addr)) errors.push(`${s.label}：内网地址「${s.addr}」不是合法 ip:port`)
    if (!(s.port >= 1 && s.port <= 65535)) errors.push(`${s.label}：对外端口「${s.port}」超出 1–65535`)
    if (ports.has(s.port)) errors.push(`对外端口 ${s.port} 重复（多服务抢同一 server_port）`)
    ports.add(s.port)
  })
  const addrs = services.map((s) => s.addr)
  const dup = addrs.filter((m, i) => addrs.indexOf(m) !== i)
  if (dup.length) warnings.push(`内网地址重复：${[...new Set(dup)].join('、')}（改写规则会互相覆盖）`)
  const sameAsBaseline =
    services.length === REGIONAL_BASE_SERVICES.length &&
    services.every((s, i) => s.port === REGIONAL_BASE_SERVICES[i].port && s.addr === REGIONAL_BASE_SERVICES[i].addr)
  if (sameAsBaseline) warnings.push('当前输入与上海局现状完全相同——这就是上海局配置，改完再导出')
  return { errors, warnings }
}

/** 交付说明 Markdown：服务地址表 + 上游清单 + 全部路由小节 */
export function buildRegionalMarkdown(bureau: string, services: RegionalService[], routes: RegionalRoute[]): string {
  const rows = services.map((s) => `| ${s.port} | ${s.label} | ${s.addr} |`).join('\n')
  const ups = services
    .map(
      (s) =>
        `| ${s.port} | ${s.addr} | ${routes.find((r) => r.name === `${s.port}-main`)?.upstream.nodes[s.addr] ?? 1} |`,
    )
    .join('\n')
  const blocks = routes
    .map((r) => `### ${r.name}（${r.uri}）\n\n\`\`\`json\n${JSON.stringify(r, null, 4)}\n\`\`\``)
    .join('\n\n')
  return `# ${bureau || '未命名局'} 路由配置\n\n## 服务与地址\n\n| 对外端口 | 服务 | 内网地址 |\n|---|---|---|\n${rows}\n\n## 上游清单\n\n| 上游名 | 节点 | 权重 |\n|---|---|---|\n${ups}\n\n## 路由清单（${routes.length} 条）\n\n说明：每条路由按交付文档惯例附带 \`log_process: {}\`；\`50001-config-js\` 按文档带 \`server_port\` 匹配；\`50001-main\` 的 body 规则为归一化后的 14 条（合并重复大小写变体）。\n\n${blocks}\n`
}
