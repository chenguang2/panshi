/**
 * 中继区域管理「说明块」守卫（openspec: relay-action-guide-restyle）。
 *
 * 2026-12-04 用户实测该块「缺失格式」：根因不是样式没写，而是选择器挂错祖先——
 * 规则写成 `.relay-guide > summary` / `.relay-guide .guide-body`，而 `<details class="install-guide">`
 * 实际位于 `.relay-guide-body` 内、与 `.relay-guide`（首行横幅）平级，两条都不匹配；
 * `.install-guide` 壳本身只定义在 `views/ssl-page-shared.css`（SSL/CA 两页专用，本页未引入）。
 * 本守卫钉死六个回归面（design D7），防止同类漂移回流。
 */
import { describe, expect, it } from 'vitest'
import { existsSync, readFileSync, readdirSync, statSync } from 'node:fs'
import { join, resolve } from 'node:path'

const SRC = resolve(__dirname, '../..')
const REPO = resolve(SRC, '../..')
const COMPONENT = resolve(SRC, 'views/RelayGateways.vue')
const STYLE = resolve(SRC, 'style.css')
const SSL_SHARED = resolve(SRC, 'views/ssl-page-shared.css')
const DESIGN = resolve(REPO, 'docs/ui/Live-Artifact-5/proposal-c/relay-regions.html')

function walk(dir: string, exts: string[]): string[] {
  const out: string[] = []
  for (const name of readdirSync(dir)) {
    const full = join(dir, name)
    if (statSync(full).isDirectory()) {
      if (name === '__tests__') continue
      out.push(...walk(full, exts))
    } else if (exts.some((e) => name.endsWith(e))) {
      out.push(full)
    }
  }
  return out
}

const SOURCE = readFileSync(COMPONENT, 'utf8')

describe('说明块壳与选择器（P1 回归钉死）', () => {
  it('不得再出现挂错祖先的选择器', () => {
    expect(SOURCE).not.toMatch(/\.relay-guide\s*>\s*summary/)
    expect(SOURCE).not.toMatch(/\.relay-guide\s+\.guide-body/)
  })

  it('.install-guide 壳规则单点定义于 src/style.css', () => {
    const styleSrc = readFileSync(STYLE, 'utf8')
    expect(styleSrc).toMatch(/\.install-guide\s*\{/)
    expect(styleSrc).toMatch(/\.install-guide\s*>\s*summary\s*\{/)
    expect(styleSrc).toMatch(/\.chev/)

    const offenders = [...walk(SRC, ['.vue', '.css']), SSL_SHARED]
      .filter((f) => f !== STYLE)
      .filter((f) => existsSync(f) && /\.install-guide\s*\{/.test(readFileSync(f, 'utf8')))
      .map((f) => f.slice(SRC.length + 1))
    expect(offenders).toEqual([])
  })

  it('说明块使用共享壳与 chev 图标', () => {
    expect(SOURCE).toMatch(/<details[^>]*class="install-guide"/)
    expect(SOURCE).toMatch(/class="chev"[\s\S]{0,400}?<\/svg>/)
  })
})

describe('说明块标题与图标', () => {
  it('summary 不含与实际开合状态相反的文案', () => {
    const summary = SOURCE.match(/<summary>([\s\S]*?)<\/summary>/)
    expect(summary, '未找到 summary').not.toBeNull()
    expect(summary![1]).not.toContain('点击可收起')
    expect(summary![1]).not.toContain('点击可展开')
  })

  it('不再使用 emoji 图标（改 StrokeIcon 线稿）', () => {
    expect(SOURCE).not.toMatch(/🚀|📦|🔑/)
  })

  it('三个动作卡使用 StrokeIcon', () => {
    const icons = SOURCE.match(/<StrokeIcon name="(server|upload|key)"[^>]*\/>/g) ?? []
    expect(icons.length).toBeGreaterThanOrEqual(3)
  })
})

describe('说明块内容完整度（方案 A）', () => {
  it('三个写动作 + 只读动作 + 症状表锚点齐全', () => {
    for (const anchor of ['初始化网关', '下发配置', '配置跳板转发', '测试 / 全量体检', '查看配置', '症状 → 动作']) {
      expect(SOURCE).toContain(anchor)
    }
    expect(SOURCE).toMatch(/只读/)
  })

  it('含「一句话区分」与决策表', () => {
    expect(SOURCE).toContain('初始化网关 = 装服务')
    expect(SOURCE).toContain('下发配置 = 换名册')
    expect(SOURCE).toContain('配置跳板转发 = 开门')
    expect(SOURCE).toContain('我现在该点哪个')
  })

  it('展开区不重复首行标题（P4 回归钉死）', () => {
    const title = '哪些局需要建中继区域？—— 局内网络与平台不互通时'
    expect(SOURCE.split(title).length - 1).toBe(1)
  })

  it('首行链接文案改为「使用说明」', () => {
    expect(SOURCE).toContain('使用说明')
    expect(SOURCE).not.toContain('查看首次装机流程')
  })
})

describe('设计基线同步（D6）', () => {
  it('proposal-c/relay-regions.html 含说明块标志文案', () => {
    const design = readFileSync(DESIGN, 'utf8')
    expect(design).toContain('三个「写网关机」动作')
    expect(design).toContain('我现在该点哪个')
  })
})
