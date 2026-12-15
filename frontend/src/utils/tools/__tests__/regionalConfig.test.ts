import { describe, it, expect } from 'vitest'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import {
  REGIONAL_BASE_SERVICES,
  REGIONAL_BASE_SUB_SERVICES,
  generateRegionalRoutes,
  parseRegionalAddress,
  validateRegionalInput,
  buildRegionalMarkdown,
  buildCommonRewriteDocs,
} from '../regionalConfig'

/**
 * 基线夹具 = 上海局活动库逐条提取（2026-12-15 重建，27 条含上游 timeout）。
 * 与生成器的预期差异（有意修正，见 regionalConfig.ts 头注）：
 * ① 生成器每条路由多 log_process: {}（按文档，现网未配）；
 * ② 50001-config-js 生成器补 server_port vars（活动库缺配，恢复副本已有）；
 * ③ 50001-main body 16→14 归一化。
 */
const EXPECTED = JSON.parse(
  readFileSync(resolve(__dirname, 'fixtures/shanghai-regional-routes.json'), 'utf-8'),
) as Record<
  string,
  { uri: string; vars: unknown[][] | null; ws: boolean; plugins: Record<string, any>; nodes: Record<string, number> }
>

const gen = () =>
  generateRegionalRoutes(
    JSON.parse(JSON.stringify(REGIONAL_BASE_SERVICES)),
    { weight: 100 },
    JSON.parse(JSON.stringify(REGIONAL_BASE_SUB_SERVICES)),
  )

const stripLog = (pl: Record<string, any>) => {
  const c = { ...pl }
  delete c.log_process
  return c
}
const canon = (v: any): any =>
  Array.isArray(v)
    ? v.map(canon)
    : v && typeof v === 'object'
      ? Object.fromEntries(
          Object.keys(v)
            .sort()
            .map((k) => [k, canon(v[k])]),
        )
      : v
const deq = (a: any, b: any) => JSON.stringify(canon(a)) === JSON.stringify(canon(b))

describe('regionalConfig 基线逐字回归（上海局 27 条）', () => {
  it('生成 27 条路由，name 与现网逐条一致', () => {
    const routes = gen()
    expect(routes).toHaveLength(27)
    // 注意：EXPECTED 的键顺序不可依赖——50023/50085/50095 是纯数字字符串键，
    // V8 枚举时整数型键恒排在字符串键之前（JS [[OwnPropertyKeys]] 规范），
    // 因此名单断言用排序集合相等，生成顺序由下方逐字回归的遍历隐式覆盖。
    expect(routes.map((r) => r.name).sort()).toEqual(Object.keys(EXPECTED).sort())
    expect(routes.map((r) => r.name).slice(-3)).toEqual(['50023', '50085', '50095'])
  })

  it('26 条与现网结构逐字一致（仅差 log_process）；config-js 补 server_port；50001-main 呈归一化 14 条', () => {
    const routes = gen()
    let logOnly = 0
    routes.forEach((r) => {
      const exp = EXPECTED[r.name]
      expect(r.uri).toBe(exp.uri)
      expect(!!r.enable_websocket).toBe(exp.ws)
      expect(r.upstream.nodes).toEqual(exp.nodes)
      // 上游超时基线：与现网库一致（12/12/12；50023=300/300/300）
      expect(r.upstream.timeout).toEqual(exp.timeout)
      // log_process 按文档附加
      expect(r.plugins.log_process).toEqual({})
      const norm = stripLog(r.plugins)
      if (r.name === '50001-config-js') {
        // 例外②：生成器按文档补 server_port vars（活动库缺配）
        expect(r.vars).toEqual([['server_port', '==', '50001']])
        expect(exp.vars).toEqual([])
        expect(deq(norm, exp.plugins)).toBe(true)
        return
      }
      if (deq(norm, exp.plugins)) {
        logOnly++
        return
      }
      // 唯一例外：50001-main body 16→14（合并 9003/9004 的重复 [Hh]ttp 变体）；
      // 若 menu-getRouters 也落到这里，说明生成结构与现网夹具不一致（由专门用例钉住细节）
      const gr = norm.response_rewrite as any
      const er = exp.plugins.response_rewrite as any
      expect(gr.regex_body).toHaveLength(14)
      expect(er.regex_body).toHaveLength(16)
      const dedup = er.regex_body.filter(
        (rule: any[]) =>
          !(
            String(rule[0]).includes('[Hh]ttp') &&
            (String(rule[0]).includes(':9003') || String(rule[0]).includes(':9004'))
          ),
      )
      expect(canon(gr.regex_body)).toEqual(canon(dedup))
      expect(canon(gr.headers)).toEqual(canon(er.headers))
    })
    expect(logOnly).toBe(25)
  })

  it('改地址后跨服务改写全量重建、旧值零残留', () => {
    const services = JSON.parse(JSON.stringify(REGIONAL_BASE_SERVICES))
    services[0].addr = '10.9.9.9:9999'
    const routes = generateRegionalRoutes(
      services,
      { weight: 100 },
      JSON.parse(JSON.stringify(REGIONAL_BASE_SUB_SERVICES)),
    )
    const s = JSON.stringify(routes)
    expect(s).not.toContain('10.5.46.65:9006')
    expect((s.match(/10\.9\.9\.9:9999/g) || []).length).toBeGreaterThanOrEqual(4)
    const gw = routes.find((r) => r.name === '50003-main')!
    expect((gw.plugins.response_rewrite as any).headers.Location[0]).toEqual([
      '^http://10\\.9\\.9\\.9:9999\\b',
      '${scheme}://${host}:50001',
    ])
    expect(Object.keys(routes.find((r) => r.name === '50001-main')!.upstream.nodes)).toEqual(['10.9.9.9:9999'])
  })

  it('改端口后 name 前缀 / server_port / config.js 网关引用同步', () => {
    const services = JSON.parse(JSON.stringify(REGIONAL_BASE_SERVICES)).map((s: any) => ({
      ...s,
      port: s.port + 10000,
    }))
    const routes = generateRegionalRoutes(
      services,
      { weight: 100 },
      JSON.parse(JSON.stringify(REGIONAL_BASE_SUB_SERVICES)),
    )
    const s = JSON.stringify(routes)
    expect(s).not.toContain('"50001"')
    expect(routes[0].name).toBe('60001-main')
    const cfg = routes.find((r) => r.name === '60001-config-js')!
    expect(cfg.vars).toEqual([['server_port', '==', '60001']])
    // config.js 的改写目标端口随网关对外端口走（旧引用 :50003 不得残留）
    expect(JSON.stringify(cfg.plugins)).toContain(':60003`')
    expect(JSON.stringify(cfg.plugins)).not.toContain(':50003')
  })

  it('超时基线 12/12/12：未显式传入即下发基线；显式值覆盖；50023 固定 300s 三节点', () => {
    const routes = gen()
    for (const r of routes.filter((x) => x.name !== '50023')) {
      expect(r.upstream.timeout).toEqual({ connect: 12, send: 12, read: 12 })
    }
    const std23 = routes.find((x) => x.name === '50023')!
    expect(std23.upstream.timeout).toEqual({ connect: 300, send: 300, read: 300 })
    expect(std23.upstream.nodes).toEqual({
      '10.128.216.160:8333': 100,
      '10.128.216.161:8333': 100,
      '10.128.216.162:8333': 100,
    })
    expect(std23.enable_websocket).toBe(true)
    expect(std23.vars).toEqual([['server_port', '==', '50023']])
    expect(std23.plugins).toEqual({ log_process: {} })
    const withTo = generateRegionalRoutes(JSON.parse(JSON.stringify(REGIONAL_BASE_SERVICES)), {
      weight: 100,
      timeouts: { connect: 3, send: 3, read: 3 },
    })
    expect(withTo.find((x) => x.name === '50001-main')!.upstream.timeout).toEqual({ connect: 3, send: 3, read: 3 })
    // 独立路由超时不受全局覆盖影响（固定基线）
    expect(withTo.find((x) => x.name === '50023')!.upstream.timeout).toEqual({ connect: 300, send: 300, read: 300 })
  })

  it('独立路由 50085/50095 与现网逐字一致（仅差 log_process）', () => {
    const routes = gen()
    for (const name of ['50085', '50095']) {
      const r = routes.find((x) => x.name === name)!
      const exp = EXPECTED[name]
      expect(r.uri).toBe(exp.uri)
      expect(r.vars).toEqual([['server_port', '==', name]])
      expect(!!r.enable_websocket).toBe(exp.ws)
      expect(r.upstream.nodes).toEqual(exp.nodes)
      expect(r.upstream.timeout).toEqual(exp.timeout)
      expect(deq(stripLog(r.plugins), exp.plugins)).toBe(true)
    }
  })
})

describe('regionalConfig 校验与导出', () => {
  it('非法地址 / 端口重复 → errors 且分条列出', () => {
    const services = JSON.parse(JSON.stringify(REGIONAL_BASE_SERVICES))
    services[0].addr = 'not-an-addr'
    services[1].port = 50001
    const v = validateRegionalInput(services)
    expect(v.errors.some((e) => e.includes('用户中心') && e.includes('不是合法 ip:port'))).toBe(true)
    expect(v.errors.some((e) => e.includes('50001 重复'))).toBe(true)
  })

  it('地址重复 / 与基线同值 → warnings', () => {
    const services = JSON.parse(JSON.stringify(REGIONAL_BASE_SERVICES))
    services[2].addr = services[3].addr
    const v1 = validateRegionalInput(services)
    expect(v1.warnings.some((w) => w.includes('内网地址重复'))).toBe(true)
    const v2 = validateRegionalInput(JSON.parse(JSON.stringify(REGIONAL_BASE_SERVICES)))
    expect(v2.warnings.some((w) => w.includes('上海局现状完全相同'))).toBe(true)
  })

  it('parseRegionalAddress：四段 0-255 + 端口 1-65535', () => {
    expect(parseRegionalAddress('10.5.46.65:9006')).toEqual({
      ip: '10.5.46.65',
      port: 9006,
      hostPort: '10.5.46.65:9006',
    })
    expect(parseRegionalAddress('256.1.1.1:80')).toBeNull()
    expect(parseRegionalAddress('10.5.46.65:0')).toBeNull()
    expect(parseRegionalAddress('10.5.46.65')).toBeNull()
  })

  it('Markdown 交付说明：服务表 + 上游清单（含独立路由）+ 27 个路由小节', () => {
    const md = buildRegionalMarkdown('成都局', JSON.parse(JSON.stringify(REGIONAL_BASE_SERVICES)), gen())
    expect(md).toContain('# 成都局 路由配置')
    expect(md).toContain('## 服务与地址')
    expect(md).toContain('## 上游清单')
    // 路由小节 27 个（### 50001-… 24 个 + ### 50023/50085/50095 3 个）；另加通用改写规则的 2 个 ### 小节
    expect((md.match(/^### \d{5}-/gm) || []).length).toBe(24)
    expect((md.match(/^### /gm) || []).length).toBe(29)
    expect(md).toContain('| 50023 | 10.128.216.160:8333、10.128.216.161:8333、10.128.216.162:8333 | 100 |')
    expect(md).toContain('| 50085 | 10.3.73.141:85 | 100 |')
    expect(md).toContain('log_process')
  })
})

describe('regionalConfig menu-getRouters（附加子服务）', () => {
  it('menu-getRouters 与现网逐字一致（仅差 log_process）：5 条规则次序 82/83/path85/85/95', () => {
    const routes = gen()
    const menu = routes.find((r) => r.name === '50002-menu-getRouters')!
    expect(menu.uri).toBe('/prod-api/system/menu/getRouters')
    expect(menu.vars).toEqual([['server_port', '==', '50002']])
    const rr = menu.plugins.response_rewrite as any
    expect(rr.regex_body.map((r: any[]) => r[0])).toEqual([
      '\\b[Hh]ttp://10\\.3\\.67\\.195:82\\b',
      '\\b[Hh]ttp://10\\.3\\.96\\.218:83\\b',
      '"path":\\s*"10/3/73/141/85/',
      '\\b[Hh]ttp://10\\.3\\.73\\.141:85\\b',
      '\\b[Hh]ttp://10\\.3\\.67\\.195:9005\\b',
    ])
    expect(deq(stripLog(menu.plugins), EXPECTED['50002-menu-getRouters'].plugins)).toBe(true)
    expect(menu.upstream.nodes).toEqual(EXPECTED['50002-menu-getRouters'].nodes)
  })

  it('子服务地址改动：menu 规则同步、旧地址零残留；改 50002 端口 → name/vars/上游跟随', () => {
    const subs = JSON.parse(JSON.stringify(REGIONAL_BASE_SUB_SERVICES))
    subs[0].addr = '10.9.9.9:82'
    const routes = generateRegionalRoutes(JSON.parse(JSON.stringify(REGIONAL_BASE_SERVICES)), { weight: 100 }, subs)
    const menu = routes.find((r) => r.name === '50002-menu-getRouters')!
    const rules = (menu.plugins.response_rewrite as any).regex_body as string[][]
    const plain = (x: string[]) => String(x[0]).replace(/\\./g, '.')
    expect(rules.some((x) => plain(x).includes('10.9.9.9:82'))).toBe(true)
    expect(rules.every((x) => !plain(x).includes('10.3.67.195:82'))).toBe(true)
    const svcs = JSON.parse(JSON.stringify(REGIONAL_BASE_SERVICES)).map((x: any) => ({ ...x, port: x.port + 10000 }))
    const routes2 = generateRegionalRoutes(svcs, { weight: 100 }, subs)
    const menu2 = routes2.find((r) => r.name === '60002-menu-getRouters')!
    expect(menu2.vars).toEqual([['server_port', '==', '60002']])
  })

  it('子服务端口可改：改写目标端口 / name / 路由计数同步', () => {
    const subs = JSON.parse(JSON.stringify(REGIONAL_BASE_SUB_SERVICES))
    subs[0].port = 60082
    const routes = generateRegionalRoutes(JSON.parse(JSON.stringify(REGIONAL_BASE_SERVICES)), { weight: 100 }, subs)
    const menu = routes.find((r) => r.name === '50002-menu-getRouters')!
    const rules = (menu.plugins.response_rewrite as any).regex_body as (string | number)[][]
    expect(rules[0][1]).toBe('${scheme}://${host}:60082')
    expect(routes).toHaveLength(27)
  })

  it('留空 = 未部署该子服务：规则跳过；全空则不生成本路由', () => {
    const subs = JSON.parse(JSON.stringify(REGIONAL_BASE_SUB_SERVICES))
    subs[0].addr = ''
    const routes = generateRegionalRoutes(JSON.parse(JSON.stringify(REGIONAL_BASE_SERVICES)), { weight: 100 }, subs)
    const menu = routes.find((r) => r.name === '50002-menu-getRouters')!
    expect((menu.plugins.response_rewrite as any).regex_body).toHaveLength(4)
    const allEmpty = JSON.parse(JSON.stringify(REGIONAL_BASE_SUB_SERVICES)).map((x: any) => ({ ...x, addr: '' }))
    const routes2 = generateRegionalRoutes(
      JSON.parse(JSON.stringify(REGIONAL_BASE_SERVICES)),
      { weight: 100 },
      allEmpty,
    )
    expect(routes2.find((r) => r.name === '50002-menu-getRouters')).toBeUndefined()
    expect(routes2).toHaveLength(26)
  })

  it('校验：子服务地址非法报错；markdown 含附加子服务表', () => {
    const bad = JSON.parse(JSON.stringify(REGIONAL_BASE_SUB_SERVICES))
    bad[1].addr = 'oops'
    const v = validateRegionalInput(JSON.parse(JSON.stringify(REGIONAL_BASE_SERVICES)), bad)
    expect(v.errors.some((e) => e.includes('子服务 50083'))).toBe(true)
    // 端口可编辑：范围 / 重复 / 与服务端口冲突
    const badPort = JSON.parse(JSON.stringify(REGIONAL_BASE_SUB_SERVICES))
    badPort[0].port = 60082
    badPort[1].port = 60082
    const v2 = validateRegionalInput(JSON.parse(JSON.stringify(REGIONAL_BASE_SERVICES)), badPort)
    expect(v2.errors.some((e) => e.includes('子服务对外端口 60082 重复'))).toBe(true)
    const clash = JSON.parse(JSON.stringify(REGIONAL_BASE_SUB_SERVICES))
    clash[0].port = 50001
    const v3 = validateRegionalInput(JSON.parse(JSON.stringify(REGIONAL_BASE_SERVICES)), clash)
    expect(v3.errors.some((e) => e.includes('子服务对外端口 50001 与服务端口冲突'))).toBe(true)
    const oob = JSON.parse(JSON.stringify(REGIONAL_BASE_SUB_SERVICES))
    oob[0].port = 0
    expect(
      validateRegionalInput(JSON.parse(JSON.stringify(REGIONAL_BASE_SERVICES)), oob).errors.some((e) =>
        e.includes('超出 1–65535'),
      ),
    ).toBe(true)
    const md = buildRegionalMarkdown(
      '成都局',
      JSON.parse(JSON.stringify(REGIONAL_BASE_SERVICES)),
      gen(),
      JSON.parse(JSON.stringify(REGIONAL_BASE_SUB_SERVICES)),
    )
    expect(md).toContain('## 附加子服务（menu-getRouters 改写目标）')
    expect(md).toContain('| 50085 | 10.3.73.141:85 |')
  })
})

describe('regionalConfig 通用改写规则文档化', () => {
  it('通用 response_rewrite 与 6 条 -main 路由内嵌完全一致；其余路由不使用', () => {
    const routes = gen()
    const docs = buildCommonRewriteDocs(JSON.parse(JSON.stringify(REGIONAL_BASE_SERVICES)), routes)
    expect(docs.responseRewriteUsedBy).toEqual([
      '50001-main',
      '50002-main',
      '50003-main',
      '50004-main',
      '50005-main',
      '50008-main',
    ])
    for (const name of docs.responseRewriteUsedBy) {
      const r = routes.find((x) => x.name === name)!
      expect(deq((r.plugins as any).response_rewrite, docs.responseRewrite)).toBe(true)
    }
    // 非 main 路由不嵌这份数据（wss 是 ws 协议改写、index 是前端产物修补）
    expect(docs.responseRewriteUsedBy.every((n) => n.endsWith('-main'))).toBe(true)
  })

  it('proxy_rewrite：除 to-index 外 22 条使用；模板占位符 + 按服务 6 行取值', () => {
    const routes = gen()
    const docs = buildCommonRewriteDocs(JSON.parse(JSON.stringify(REGIONAL_BASE_SERVICES)), routes)
    expect(docs.proxyRewriteUsedBy).toHaveLength(23)
    expect(docs.proxyRewriteNotUsedBy).toEqual(['50003-to-index', '50023', '50085', '50095'])
    expect(JSON.stringify(docs.proxyRewriteTemplate)).toContain('<内网 ip:port>')
    expect(docs.proxyRewritePerService).toHaveLength(6)
    const gw = docs.proxyRewritePerService.find((x) => x.port === 50003)!
    expect(deq(gw.proxyRewrite, routes.find((r) => r.name === '50003-main')!.plugins.proxy_rewrite)).toBe(true)
  })

  it('Markdown 含「通用改写规则」节（块 + 使用路由 + 按服务取值表）', () => {
    const md = buildRegionalMarkdown('成都局', JSON.parse(JSON.stringify(REGIONAL_BASE_SERVICES)), gen())
    expect(md).toContain('## 通用改写规则')
    expect(md).toContain('### 通用 response_rewrite（6 条 -main 路由共用）')
    expect(md).toContain('使用路由：50001-main、50002-main、50003-main、50004-main、50005-main、50008-main')
    expect(md).toContain('proxy_rewrite 模板（23 条路由使用：除 50003-to-index、50023、50085、50095 外全部）')
    expect(md).toContain('<内网 ip:port>')
  })
})

describe('regionalConfig 纯前端契约（源码守卫）', () => {
  const src = readFileSync(resolve(__dirname, '../regionalConfig.ts'), 'utf-8')
  it('零 api / fetch / http 客户端引用（工具页 0 外发请求契约）', () => {
    expect(src).not.toMatch(/from '@\/api'|from '\.\.\/\.\.\/api'|fetch\(|axios|XMLHttpRequest/)
  })
})
