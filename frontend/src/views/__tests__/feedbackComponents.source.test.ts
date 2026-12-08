import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'

// 反馈层组件源码守卫（feedback-components）：骨架基元 token 化 + 试点页接线钉死。
// 改组件契约或接线清单必须连同本守卫与 openspec 一起改。
const root = process.cwd()
const css = readFileSync(resolve(root, 'src/style.css'), 'utf-8')
const read = (rel: string) => readFileSync(resolve(root, rel), 'utf-8')

const SKELETON_PAGES: [string, string][] = [
  ['src/views/RouteList.vue', 'TableSkeleton'],
  ['src/views/UpstreamList.vue', 'TableSkeleton'],
  ['src/views/NodeList.vue', 'TableSkeleton'],
  ['src/views/StreamProxyList.vue', 'CardGridSkeleton'],
  ['src/views/Dashboard.vue', 'StatSkeleton'],
]

describe('骨架基元（style.css 单点）', () => {
  it('pulse 1.6s 环境节奏（非交互过渡三档，防频闪）', () => {
    expect(css).toMatch(/@keyframes feedback-pulse/)
    expect(css).toMatch(/animation: feedback-pulse 1\.6s/)
    expect(css).not.toMatch(/animation: feedback-pulse 0\.\d+s/)
  })

  it('占位底色 color-mix 挂 --muted（暗色跟随，禁硬编码色值）', () => {
    expect(css).toMatch(/\.skel\s*\{[^}]*background: color-mix\([^)]*var\(--muted\)[^)]*\)/)
  })

  it('prefers-reduced-motion 下 .skel 停动画', () => {
    expect(css).toMatch(/@media \(prefers-reduced-motion: reduce\)\s*\{\s*\.skel\s*\{[^}]*animation: none/)
  })
})

describe('试点页骨架接线（firstLoading 契约：数据空 + loading 才替换）', () => {
  it.each(SKELETON_PAGES.filter(([f]) => f !== 'src/views/Dashboard.vue'))('%s 接线 %s', (file, comp) => {
    const src = read(file)
    expect(src, `${file} 缺少 <${comp} 接线`).toContain(`<${comp}`)
    expect(src, `${file} 缺少 firstLoading 计算态（首次加载契约）`).toMatch(/firstLoading/)
    expect(src, `${file} firstLoading 必须含「loading &&」空数据守卫`).toMatch(
      /firstLoading = computed\(\(\) => loading\.value &&/,
    )
  })

  it('Dashboard 复用既有 statsFirstLoading 契约（loading && !statsLoaded，刷新不动已渲染卡）', () => {
    const src = read('src/views/Dashboard.vue')
    expect(src).toMatch(/statsFirstLoading = computed\(\(\) => loading\.value && !statsLoaded\.value\)/)
    expect(src).toContain('<StatSkeleton')
  })

  it('接线页 #emptyText 槽内容换 EmptyState（空态契约见 emptyStateWiring）', () => {
    for (const [file] of SKELETON_PAGES.slice(0, 4)) {
      expect(read(file), `${file} 缺少 <EmptyState`).toContain('<EmptyState')
    }
  })
})
