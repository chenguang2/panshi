/**
 * 全站弹窗纵向滚动调查（真实渲染测量，直连运行中的前端 12345）
 * 用法: node survey.mjs [width] [height]
 * 输出: /tmp/opencode/modal-survey/results-<w>x<h>.json + shots/<name>.png
 */
import { chromium } from '/home/qcg/panshi/frontend/node_modules/playwright/index.mjs'
import fs from 'node:fs'

const BASE = 'http://localhost:12345'
const W = Number(process.argv[2] ?? 1366)
const H = Number(process.argv[3] ?? 768)
const OUT = '/tmp/opencode/modal-survey'
fs.mkdirSync(`${OUT}/shots-${W}x${H}`, { recursive: true })

const browser = await chromium.launch()
const ctx = await browser.newContext({ viewport: { width: W, height: H } })
const page = await ctx.newPage()
page.setDefaultTimeout(6000)

// ── 登录（#username/#password 为关键契约） ──
await page.goto(BASE + '/login')
await page.fill('#username', 'admin')
await page.fill('#password', 'panshi123')
await page.click('button[type="submit"]')
await page.waitForURL(BASE + '/')
await page.waitForTimeout(600)

const entries = [
  { name: '01-node-add', url: '/nodes', click: ['button:has-text("添加节点")'] },
  { name: '02-node-import', url: '/nodes', click: ['button:has-text("批量导入")'] },
  { name: '03-upstream', url: '/upstreams', click: ['button:has-text("新建上游")'] },
  { name: '04-route', url: '/routes', click: ['button:has-text("新建路由")'] },
  { name: '05-cluster', url: '/clusters', click: ['button:has-text("新建集群")'] },
  { name: '06-plugin-config', url: '/plugin-configs', click: ['button.btn-primary >> visible=true'] },
  { name: '07-global-rule', url: '/global-rules', click: ['button.btn-primary >> visible=true'] },
  { name: '08-plugin-metadata', url: '/plugin-metadata', click: ['button.btn-primary >> visible=true'] },
  { name: '09-static-resource', url: '/static-resources', click: ['button.btn-primary >> visible=true'] },
  { name: '10-stream-proxy', url: '/stream-proxies', click: ['button.btn-primary >> visible=true'] },
  { name: '11-dns-udp', url: '/dns-proxies', click: ['button.btn-primary >> visible=true'] },
  { name: '12-dns-query', url: '/dns-queries', click: ['button.btn-primary >> visible=true'] },
  { name: '13-ssl-generate', url: '/ssl/server', click: ['button:has-text("生成证书")'] },
  { name: '14-ca-create', url: '/ssl/ca', click: ['button:has-text("创建 CA 根证书")'] },
  { name: '15-user', url: '/users', click: ['button.btn-primary >> visible=true'] },
  { name: '16-relay-region', url: '/relay-gateways', click: ['button:has-text("新建区域")'] },
  { name: '17-node-task', url: '/node-tasks', click: ['[data-test="create-task-entry"]'] },
  { name: '18-db-conn', url: '/database-management', click: ['button:has-text("新建连接")'] },
  { name: '19-clickhouse', url: '/clickhouse-config', click: ['button:has-text("新建连接")'] },
  { name: '20-ansible-bulk', url: '/ansible-inventory', click: ['button:has-text("批量导入")'] },
  { name: '21-db-restore-wizard', url: '/backup-management?wizard=1', click: [] },
  { name: '22-cluster-detail', url: '/clusters', click: ['button:has-text("详情")'] },
  {
    name: '23-node-detail',
    url: '/nodes',
    click: ['.action-trigger-btn >> nth=0', '.ant-dropdown-menu-item:has-text("详情")'],
  },
  {
    name: '24-upstream-version',
    url: '/upstreams',
    click: ['.action-trigger-btn >> nth=0', '.ant-dropdown-menu-item:has-text("版本管理")'],
  },
  {
    name: '25-upstream-publish',
    url: '/upstreams',
    click: ['.action-trigger-btn >> nth=0', '.ant-dropdown-menu-item:has-text("发布")'],
  },
  {
    name: '26-node-install-openresty',
    url: '/nodes',
    click: ['.action-trigger-btn >> nth=0', '.ant-dropdown-menu-item:has-text("安装 OpenResty")'],
  },
  {
    name: '27-edge-pack',
    url: '/nodes',
    click: ['.action-trigger-btn >> nth=0', '.ant-dropdown-menu-item:has-text("Edge")'],
  },
  { name: '28-edge-client', url: '/edge-client', click: ['button.btn-primary >> visible=true'] },
  {
    name: '29-ssl-edit',
    url: '/ssl/server',
    click: ['.sc-grid .menu-anchor .op-btn >> nth=0', '.l5-menu.open .mi:has-text("编辑") >> nth=0'],
  },
  { name: '30-cluster-backup', url: '/clusters', click: ['button:has-text("备份下载")'] },
  {
    name: '32-wizard-step2',
    url: '/stream-proxies',
    steps: [
      { click: 'button.btn-primary >> visible=true' },
      { click: '.modal .cluster-select input.ant-select-selection-search-input' },
      { press: 'ArrowDown' },
      { press: 'Enter' },
      { select: '.modal select.form-input', value: '1' },
      { click: '.modal input[type="checkbox"] >> nth=0' },
      { fill: '.modal input[type="number"] >> visible=true', value: '18080' },
      { click: 'button:has-text("下一步")' },
    ],
  },
  { name: '34-edge-env-publish', url: '/edge-env?cluster_id=1', click: ['button.btn-primary >> visible=true'] },
]

function measure() {
  return page.evaluate(() => {
    const out = []
    const seen = new Set()
    const roots = []
    document.querySelectorAll('.modal-overlay').forEach((el) => {
      const cs = getComputedStyle(el)
      if (cs.display !== 'none' && el.getBoundingClientRect().width > 0) roots.push(el)
    })
    document.querySelectorAll('.ant-modal-wrap').forEach((el) => {
      if (getComputedStyle(el).display !== 'none' && el.getBoundingClientRect().width > 0) roots.push(el)
    })
    for (const root of roots) {
      if (seen.has(root)) continue
      seen.add(root)
      const modal = root.classList.contains('modal-overlay')
        ? root.querySelector('.modal')
        : root.querySelector('.ant-modal-content')
      if (!modal) continue
      const header = modal.querySelector('.modal-header, .ant-modal-header')
      const body = modal.querySelector('.modal-body, .ant-modal-body')
      const footer = modal.querySelector('.modal-footer, .ant-modal-footer')
      const r = modal.getBoundingClientRect()
      const bs = body ? getComputedStyle(body) : null
      out.push({
        modalCls: (modal.className || '').slice(0, 70),
        rectW: Math.round(r.width),
        rectH: Math.round(r.height),
        maxHeight: getComputedStyle(modal).maxHeight,
        headerH: header ? Math.round(header.getBoundingClientRect().height) : 0,
        footerH: footer ? Math.round(footer.getBoundingClientRect().height) : 0,
        bodyScrollH: body ? body.scrollHeight : 0,
        bodyClientH: body ? body.clientHeight : 0,
        bodyOverflow: body ? body.scrollHeight - body.clientHeight : 0,
        bodyOverflowY: bs ? bs.overflowY : '',
        formGroups: modal.querySelectorAll('.form-group').length,
        twoColBlocks: modal.querySelectorAll('.form-row, .form-grid, .bk-form-grid').length,
        vh: window.innerHeight,
      })
    }
    return out
  })
}

const results = []
for (const e of entries) {
  try {
    await page.goto(BASE + e.url, { waitUntil: 'domcontentloaded' })
    await page.waitForTimeout(700)
    for (const sel of e.click ?? []) {
      await page.locator(sel).first().click({ timeout: 4000 })
      await page.waitForTimeout(500)
    }
    for (const st of e.steps ?? []) {
      if (st.click) await page.locator(st.click).first().click({ timeout: 4000 })
      else if (st.press) await page.locator('.modal .cluster-select input.ant-select-selection-search-input').first().press(st.press, { timeout: 4000 })
      else if (st.fill) await page.locator(st.fill).first().fill(st.value, { timeout: 4000 })
      else if (st.select) await page.locator(st.select).first().selectOption({ index: Number(st.value) }, { timeout: 4000 })
      await page.waitForTimeout(500)
    }
    await page.waitForTimeout(300)
    const modals = await measure()
    if (!modals.length) {
      const diag = await page
        .evaluate(() => ({
          overlays: document.querySelectorAll('.modal-overlay').length,
          visible: [...document.querySelectorAll('.modal-overlay')].filter((el) => getComputedStyle(el).display !== 'none').length,
          antWraps: [...document.querySelectorAll('.ant-modal-wrap')].filter((el) => getComputedStyle(el).display !== 'none').length,
          url: location.pathname,
        }))
        .catch(() => ({}))
      results.push({ name: e.name, status: 'NO_MODAL', diag })
      continue
    }
    const scrolls = modals.some((m) => m.bodyOverflow > 0)
    results.push({ name: e.name, status: scrolls ? 'SCROLLS' : 'FITS', modals })
    await page.screenshot({ path: `${OUT}/shots-${W}x${H}/${e.name}.png` })
  } catch (err) {
    results.push({ name: e.name, status: 'ERROR', error: String(err).split('\n')[0].slice(0, 160) })
  }
}

fs.writeFileSync(`${OUT}/results-${W}x${H}.json`, JSON.stringify(results, null, 2))
// 摘要
for (const r of results) {
  if (r.status === 'SCROLLS') {
    const m = r.modals.find((x) => x.bodyOverflow > 0)
    console.log(`SCROLLS  ${r.name}  overflow=${m.bodyOverflow}px body=${m.bodyScrollH}/${m.bodyClientH} formGroups=${m.formGroups} twoCol=${m.twoColBlocks}`)
  } else if (r.status === 'FITS') {
    const m = r.modals[0]
    const margin = m.rectH + m.bodyOverflow > 0 ? 0 : 0
    console.log(`FITS     ${r.name}  modalH=${m.rectH} body=${m.bodyScrollH}/${m.bodyClientH} formGroups=${m.formGroups} twoCol=${m.twoColBlocks}`)
  } else {
    console.log(`${r.status}  ${r.name}  ${r.error ?? JSON.stringify(r.diag ?? '')}`)
  }
}
await browser.close()
