// parity-bk 第①步取证：1600×1000 双侧（设计页 file:// vs 实现 localhost:12345）逐元素量测
// 用法: node parity-measure.mjs
import { createRequire } from 'node:module'
import { mkdirSync, writeFileSync } from 'node:fs'
const require = createRequire('/home/qcg/panshi/frontend/package.json')
const { chromium } = require('playwright')

const OUT = '/home/qcg/panshi/openspec/changes/backup-dr-page-restyle/verification'
mkdirSync(OUT, { recursive: true })
const VIEW = { width: 1600, height: 1000 }

const DESIGN = 'file:///home/qcg/panshi/docs/ui/Live-Artifact-5/proposal-c/backup-dr.html'
const IMPL = 'http://localhost:12345/backup-management'

/** 量测选择器组：返回 { name, side, found, box, style } 列表 */
async function measure(page, specs) {
  const out = []
  for (const s of specs) {
    const el = page.locator(s.sel).first()
    try {
      await el.waitFor({ state: 'attached', timeout: 4000 })
      const data = await el.evaluate((node, props) => {
        const cs = getComputedStyle(node)
        const r = node.getBoundingClientRect()
        const o = { box: { x: r.x, y: r.y, w: r.width, h: r.height } }
        for (const p of props) o[p] = cs[p]
        // 归一颜色：oklch/rgb → 记录原串
        return o
      }, s.props || [])
      out.push({ name: s.name, found: true, ...data })
    } catch {
      out.push({ name: s.name, found: false })
    }
  }
  return out
}

const browser = await chromium.launch({ headless: true })
const report = {}

// ── 设计页 ──
{
  const ctx = await browser.newContext({ viewport: VIEW })
  const page = await ctx.newPage()
  await page.goto(DESIGN)
  const specs = [
    { name: '页头 h1', sel: '.page-header h1', props: ['fontSize', 'fontWeight', 'color'] },
    { name: 'ph-lite 徽标', sel: '.ph-lite', props: ['fontSize', 'height', 'padding', 'borderRadius'] },
    { name: 'bk-tabs', sel: '.bk-tabs', props: ['padding', 'borderBottom', 'gap'] },
    { name: 'bk-tab', sel: '.bk-tab', props: ['height', 'padding', 'fontSize', 'color'] },
    { name: 'bk-tab.active', sel: '.bk-tab.active', props: ['color', 'fontWeight'] },
    { name: 'bk-tabn', sel: '.bk-tabn', props: ['fontSize', 'fontFamily', 'color'] },
    { name: 'bk-tabbar', sel: '.bk-tabbar', props: ['padding', 'gap', 'borderBottom'] },
    { name: 'bk-zone-hint', sel: '.bk-zone-hint', props: ['fontSize', 'color'] },
    { name: 'bk-danger-outline', sel: '.bk-danger-outline', props: ['height', 'padding', 'fontSize', 'color', 'border'] },
    { name: '立即备份 primary', sel: '.bk-tabbar .btn-primary', props: ['height', 'fontSize'] },
    { name: 'bk-stats', sel: '.bk-stats', props: ['gridTemplateColumns', 'border', 'borderRadius', 'marginBottom'] },
    { name: 'bk-stat', sel: '.bk-stat', props: ['padding'] },
    { name: 'bk-slabel', sel: '.bk-slabel', props: ['fontSize', 'fontWeight', 'color'] },
    { name: 'bk-svalue', sel: '.bk-svalue', props: ['fontSize'] },
    { name: 'bk-hint-warn', sel: '.bk-hint-warn', props: ['fontSize', 'color'] },
    { name: '位置表 # 表头', sel: '.bk-pane th.c-c', props: ['width'] },
    { name: 'op-btn', sel: '.op-btn', props: ['height', 'padding', 'fontSize', 'color'] },
    { name: 'bk-health dot ok', sel: '.bk-hdot.ok', props: ['width', 'height', 'background'] },
    { name: 'bk-hwhen', sel: '.bk-hwhen', props: ['fontFamily', 'fontSize', 'color'] },
    { name: 'bk-row-disabled td', sel: '.bk-row-disabled td', props: ['color'] },
    { name: 'bk-table-hint', sel: '.bk-table-hint', props: ['fontSize', 'color', 'marginTop'] },
    { name: 'bk-sec-title h4', sel: '.bk-pane .bk-sec-title h4', props: ['fontSize', 'fontWeight', 'margin'] },
    { name: 'bk-form-grid', sel: '.bk-form-grid', props: ['gridTemplateColumns', 'gap'] },
    { name: 'bk-flabel', sel: '.bk-pane .bk-flabel', props: ['fontSize', 'fontWeight', 'color', 'letterSpacing'] },
    { name: 'bk-input num', sel: '.bk-input.num', props: ['height', 'width', 'fontSize'] },
    { name: 'bk-fhint', sel: '.bk-pane .bk-fhint', props: ['fontSize', 'color'] },
    { name: 'bk-policy-note', sel: '.bk-policy-note', props: ['padding', 'fontSize', 'background', 'border'] },
    { name: 'bk-chipbar', sel: '.bk-chipbar', props: ['gap', 'padding', 'borderBottom', 'marginBottom'] },
    { name: 'chiprow-label', sel: '.chiprow-label', props: ['fontSize', 'color'] },
    { name: 'f-chip active', sel: '.f-chip.active', props: ['padding', 'fontSize', 'borderRadius', 'background', 'color'] },
    { name: 'f-count', sel: '.f-count', props: ['fontSize', 'fontFamily', 'color'] },
    { name: 'bk-select', sel: '.bk-select', props: ['height', 'fontSize', 'width'] },
    { name: '清理历史', sel: '.bk-chipbar .btn', props: ['height'] },
    { name: 'pill-warn', sel: '.pill-warn', props: ['height', 'padding', 'fontSize', 'background', 'color'] },
    { name: 'bk-pkgname', sel: '.bk-pkgname', props: ['fontFamily', 'fontSize', 'color'] },
    { name: 'op-pub', sel: '.op-pub', props: ['height', 'padding', 'fontSize', 'fontWeight', 'background', 'color', 'border'] },
    { name: 'bk-blocked', sel: '.bk-blocked', props: ['fontSize', 'color'] },
    { name: '历史 l5-pager', sel: '.bk-pane .l5-pager', props: ['padding', 'borderTop', 'fontSize'] },
    { name: 'bk-exp pre', sel: '.bk-exp pre', props: ['fontFamily', 'fontSize', 'color', 'background'] },
    { name: 'bk-run-hint', sel: '.bk-run-hint', props: ['padding', 'fontSize', 'color', 'background', 'border'] },
    { name: 'bk-errbar', sel: '.bk-errbar', props: ['border', 'background', 'borderRadius'] },
    { name: 'bk-errhead', sel: '.bk-errhead', props: ['padding', 'fontSize', 'color'] },
    { name: 'bk-dirty', sel: '.bk-dirty', props: ['height', 'padding', 'borderRadius', 'border', 'background', 'color'] },
  ]
  report.design = await measure(page, specs)
  await page.screenshot({ path: `${OUT}/design-full.png`, fullPage: true })
  await ctx.close()
}

// ── 实现页 ──
{
  const ctx = await browser.newContext({ viewport: VIEW })
  const page = await ctx.newPage()
  await page.goto('http://localhost:12345/login')
  await page.fill('#username', 'admin')
  await page.fill('#password', 'panshi123')
  await page.click('button[type="submit"]')
  await page.waitForURL('**/overview**', { timeout: 15000 }).catch(() => {})
  await page.goto(IMPL)
  await page.waitForSelector('.db-backup-card', { timeout: 15000 })
  await page.waitForTimeout(1200)
  const specs = [
    { name: '页头 h1', sel: '.page-header h1', props: ['fontSize', 'fontWeight', 'color'] },
    { name: 'ph-lite 徽标', sel: '.ph-lite', props: ['fontSize', 'height', 'padding', 'borderRadius'] },
    { name: 'bk-tabs', sel: '.bk-tabs', props: ['padding', 'borderBottom', 'gap'] },
    { name: 'bk-tab', sel: '.bk-tab', props: ['height', 'padding', 'fontSize', 'color'] },
    { name: 'bk-tab.active', sel: '.bk-tab.active', props: ['color', 'fontWeight'] },
    { name: 'bk-tabn', sel: '.bk-tabn', props: ['fontSize', 'fontFamily', 'color'] },
    { name: 'bk-tabbar', sel: '.bk-tabbar', props: ['padding', 'gap', 'borderBottom'] },
    { name: 'bk-zone-hint', sel: '.bk-zone-hint', props: ['fontSize', 'color'] },
    { name: 'bk-danger-outline', sel: '.bk-danger-outline', props: ['height', 'padding', 'fontSize', 'color', 'border'] },
    { name: '立即备份 primary', sel: '.bk-tabbar .btn-primary', props: ['height', 'fontSize'] },
    { name: 'bk-stats', sel: '.bk-stats', props: ['gridTemplateColumns', 'border', 'borderRadius', 'marginBottom'] },
    { name: 'bk-stat', sel: '.bk-stat', props: ['padding'] },
    { name: 'bk-slabel', sel: '.bk-slabel', props: ['fontSize', 'fontWeight', 'color'] },
    { name: 'bk-svalue', sel: '.bk-svalue', props: ['fontSize'] },
    { name: 'bk-hint-warn', sel: '.bk-hint-warn', props: ['fontSize', 'color'] },
    { name: '位置表 # 表头', sel: '.dbb-target-table thead th >> nth=0', props: ['width'] },
    { name: 'op-btn', sel: '.dbb-target-table .op-btn', props: ['height', 'padding', 'fontSize', 'color'] },
    { name: 'bk-health dot ok', sel: '.dbb-target-table .bk-hdot.ok', props: ['width', 'height', 'background'] },
    { name: 'bk-hwhen', sel: '.dbb-target-table .bk-hwhen', props: ['fontFamily', 'fontSize', 'color'] },
    { name: 'bk-row-disabled td', sel: '.dbb-target-table tr.bk-row-disabled td', props: ['color'] },
    { name: 'bk-table-hint', sel: '.bk-table-hint', props: ['fontSize', 'color', 'marginTop'] },
    { name: 'bk-sec-title h4', sel: '.dbb-pane-targets .bk-sec-title h4', props: ['fontSize', 'fontWeight', 'margin'] },
    { name: 'bk-form-grid', sel: '.dbb-pane-policy .bk-form-grid', props: ['gridTemplateColumns', 'gap'] },
    { name: 'bk-flabel', sel: '.dbb-pane-policy .bk-flabel', props: ['fontSize', 'fontWeight', 'color', 'letterSpacing'] },
    { name: 'bk-input num', sel: '.dbb-pane-policy .bk-input.num', props: ['height', 'width', 'fontSize'] },
    { name: 'bk-fhint', sel: '.dbb-pane-policy .bk-fhint', props: ['fontSize', 'color'] },
    { name: 'bk-policy-note', sel: '.dbb-pane-policy .bk-policy-note', props: ['padding', 'fontSize', 'background', 'border'] },
    { name: 'bk-chipbar', sel: '.dbb-pane-history .bk-chipbar', props: ['gap', 'padding', 'borderBottom', 'marginBottom'] },
    { name: 'chiprow-label', sel: '.dbb-pane-history .chiprow-label', props: ['fontSize', 'color'] },
    { name: 'f-chip active', sel: '.dbb-pane-history .f-chip.active', props: ['padding', 'fontSize', 'borderRadius', 'background', 'color'] },
    { name: 'f-count', sel: '.dbb-pane-history .f-count', props: ['fontSize', 'fontFamily', 'color'] },
    { name: 'bk-select', sel: '.dbb-pane-history .bk-select', props: ['height', 'fontSize', 'width'] },
    { name: '清理历史', sel: '.dbb-pane-history .dbb-cleanup-btn', props: ['height'] },
    { name: 'pill-warn', sel: '.dbb-pane-history .pill-warn', props: ['height', 'padding', 'fontSize', 'background', 'color'] },
    { name: 'bk-pkgname', sel: '.dbb-pane-history .bk-pkgname', props: ['fontFamily', 'fontSize', 'color'] },
    { name: 'op-pub', sel: '.dbb-pane-history .op-pub', props: ['height', 'padding', 'fontSize', 'fontWeight', 'background', 'color', 'border'] },
    { name: 'bk-blocked', sel: '.dbb-pane-history .bk-blocked', props: ['fontSize', 'color'] },
    { name: '历史 l5-pager', sel: '.dbb-pane-history .l5-pager', props: ['padding', 'borderTop', 'fontSize'] },
    { name: 'bk-exp pre', sel: '.dbb-pane-history .hist-error-detail', props: ['fontFamily', 'fontSize', 'color', 'background'] },
    { name: 'bk-run-hint', sel: '.bk-run-hint', props: ['padding', 'fontSize', 'color', 'background', 'border'] },
    { name: 'bk-errbar', sel: '.bk-errbar', props: ['border', 'background', 'borderRadius'] },
    { name: 'bk-errhead', sel: '.bk-errhead', props: ['padding', 'fontSize', 'color'] },
    { name: 'bk-dirty', sel: '.bk-dirty', props: ['height', 'padding', 'borderRadius', 'border', 'background', 'color'] },
  ]
  report.impl = await measure(page, specs)

  // 分 pane 量测：v-show 隐藏态盒尺寸为 0，须在对应 tab 活动时量
  await page.click('.bk-tab >> nth=1')
  await page.waitForTimeout(250)
  report.implPolicy = await measure(page, [
    { name: 'bk-sec-title h4', sel: '.dbb-pane-policy .bk-sec-title h4', props: ['fontSize', 'fontWeight', 'margin'] },
    { name: 'bk-form-grid', sel: '.dbb-pane-policy .bk-form-grid', props: ['gridTemplateColumns', 'gap'] },
    { name: 'bk-flabel', sel: '.dbb-pane-policy .bk-flabel', props: ['fontSize', 'fontWeight', 'color', 'letterSpacing'] },
    { name: 'bk-input num', sel: '.dbb-pane-policy .bk-input.num', props: ['height', 'width', 'fontSize'] },
    { name: 'bk-fhint', sel: '.dbb-pane-policy .bk-fhint', props: ['fontSize', 'color'] },
    { name: 'bk-policy-note', sel: '.dbb-pane-policy .bk-policy-note', props: ['padding', 'fontSize', 'background', 'border'] },
  ])
  await page.click('.bk-tab >> nth=2')
  await page.waitForTimeout(250)
  report.implHistory = await measure(page, [
    { name: 'bk-chipbar', sel: '.dbb-pane-history .bk-chipbar', props: ['gap', 'padding', 'borderBottom', 'marginBottom'] },
    { name: 'chiprow-label', sel: '.dbb-pane-history .chiprow-label', props: ['fontSize', 'fontWeight', 'color'] },
    { name: 'f-chip active', sel: '.dbb-pane-history .f-chip.active', props: ['padding', 'fontSize', 'borderRadius', 'background', 'color'] },
    { name: 'f-count', sel: '.dbb-pane-history .f-count', props: ['fontSize', 'fontFamily', 'color'] },
    { name: 'bk-select', sel: '.dbb-pane-history .bk-select', props: ['height', 'fontSize', 'width'] },
    { name: '清理历史', sel: '.dbb-pane-history .dbb-cleanup-btn', props: ['height'] },
    { name: 'pill-warn', sel: '.dbb-pane-history .pill-warn, .dbb-pane-history .pill', props: ['height', 'padding', 'fontSize', 'background', 'color'] },
    { name: 'bk-pkgname', sel: '.dbb-pane-history .bk-pkgname', props: ['fontFamily', 'fontSize', 'color'] },
    { name: 'op-pub', sel: '.dbb-pane-history .op-pub', props: ['height', 'padding', 'fontSize', 'fontWeight', 'background', 'color', 'border'] },
    { name: 'bk-blocked', sel: '.dbb-pane-history .bk-blocked', props: ['fontSize', 'color'] },
    { name: '历史 l5-pager', sel: '.dbb-pane-history .l5-pager', props: ['padding', 'borderTop', 'fontSize'] },
    { name: '历史表头 th', sel: '.dbb-hist-table thead th >> nth=2', props: ['padding', 'fontSize', 'fontWeight', 'color', 'background', 'height'] },
  ])
  await page.click('.bk-tab >> nth=0')
  await page.waitForTimeout(250)

  // 三 pane 截图
  await page.screenshot({ path: `${OUT}/impl-targets.png`, fullPage: true })
  await page.click('.bk-tab >> nth=1')
  await page.waitForTimeout(300)
  await page.screenshot({ path: `${OUT}/impl-policy.png` })
  await page.click('.bk-tab >> nth=2')
  await page.waitForTimeout(300)
  await page.screenshot({ path: `${OUT}/impl-history.png`, fullPage: true })
  // 展开一行历史（若有可展开行）
  const chevronBtn = page.locator('.dbb-hist-table .ant-table-row-expand-icon').first()
  if (await chevronBtn.count()) {
    await chevronBtn.click().catch(() => {})
    await page.waitForTimeout(300)
    await page.screenshot({ path: `${OUT}/impl-history-expanded.png`, fullPage: true })
  }
  await ctx.close()
}

await browser.close()

// ── 对比表 ──
const lines = []
const dmap = Object.fromEntries(report.design.map((r) => [r.name, r]))
const imap = Object.fromEntries(
  [...report.impl, ...(report.implPolicy || []), ...(report.implHistory || [])].map((r) => [r.name, r]),
)
for (const name of Object.keys(dmap)) {
  const d = dmap[name]
  const i = imap[name]
  if (!d?.found || !i?.found) {
    lines.push(`[缺失] ${name}: 设计=${d?.found ? '有' : '无'} 实现=${i?.found ? '有' : '无'}`)
    continue
  }
  const diffs = []
  for (const k of new Set([...Object.keys(d.box ? d.box : {}), ...Object.keys(i.box ? i.box : {})])) {
    const dv = d.box?.[k]
    const iv = i.box?.[k]
    if (typeof dv === 'number' && typeof iv === 'number' && (k === 'h' || k === 'w') && Math.abs(dv - iv) > 2.5) diffs.push(`box.${k}: ${Math.round(dv)}→${Math.round(iv)}`)
  }
  for (const k of new Set([...(d.box ? [] : []), ...Object.keys(d).filter((x) => !['name', 'found', 'box'].includes(x)), ...Object.keys(i).filter((x) => !['name', 'found', 'box'].includes(x))])) {
    const dv = d[k]
    const iv = i[k]
    if (dv !== iv && !(k === 'width' && Math.abs(parseFloat(dv) - parseFloat(iv)) <= 2.5)) diffs.push(`${k}: "${dv}" → "${iv}"`)
  }
  lines.push(diffs.length ? `[差异] ${name}: ${diffs.join(' | ')}` : `[一致] ${name}`)
}
writeFileSync(`${OUT}/parity-report.txt`, lines.join('\n'))
console.log(lines.join('\n'))
