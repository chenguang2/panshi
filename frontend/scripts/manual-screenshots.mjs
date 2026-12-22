/**
 * 用户操作手册截图脚本（任务 2.1：登录态复用、统一视口、输出 docs/user-manual/images/）。
 *
 * 用法（在 frontend/ 下运行）：
 *   node scripts/manual-screenshots.mjs                    # 按 SHOTS 清单截图
 *   node scripts/manual-screenshots.mjs --only 00-01-login # 只截指定名称
 *   node scripts/manual-screenshots.mjs --out /tmp/shots   # 自定义输出目录（默认 docs/user-manual/images）
 *
 * 环境变量：MANUAL_BASE_URL（默认 http://localhost:12345）、MANUAL_USER / MANUAL_PASS（默认 admin/panshi123）。
 */
import { chromium } from 'playwright'
import { mkdirSync, existsSync, readFileSync, writeFileSync } from 'node:fs'
import { resolve, dirname } from 'node:path'
import { fileURLToPath } from 'node:url'

const __dirname = dirname(fileURLToPath(import.meta.url))
const FRONTEND_ROOT = resolve(__dirname, '..')
const args = process.argv.slice(2)
const argOf = (flag) => {
  const i = args.indexOf(flag)
  return i >= 0 ? args[i + 1] : undefined
}

// 轮询型页面（指标总览/查询等自动刷新）networkidle 永不满足 → goto 30s 必超时。
// 超时视为「页面已可用」继续截图（后续 waitMs 仍会等待渲染），不让单组失败拖垮整批。
async function gotoResilient(page, url) {
  try {
    await page.goto(url, { waitUntil: 'networkidle' })
  } catch (e) {
    if (e?.name === 'TimeoutError') console.warn(`[warn] networkidle 超时（继续截图）: ${url}`)
    else throw e
  }
}

const BASE_URL = process.env.MANUAL_BASE_URL || 'http://localhost:12345'
const OUT_DIR = resolve(argOf('--out') || resolve(FRONTEND_ROOT, '..', 'docs/user-manual/images'))
const ONLY = argOf('--only')
const STATE_FILE = resolve(FRONTEND_ROOT, 'node_modules/.manual-auth-state.json')
const VIEWPORT = { width: 1600, height: 900 } // 统一视口

/** 截图清单：name = 输出文件名（不含扩展名），path = 登录后访问的路由。
 *  可选字段：
 *   - actions: [{ click: '选择器' }] 登录进入页面后依次点击（切 Tab、开抽屉/弹窗等）
 *     支持 click / select({selector,value|index}) / type({selector,text}) / wait({text,timeout})
 *     / waitMs / blur(选择器) / checkFirstEnabled(选择器，点第一个未 disabled 的元素)
 *   - viewportShot: true 只截视口（弹窗/抽屉为 fixed 覆盖层，fullPage 会错位）
 */
const SHOTS = [
  { name: '00-01-login', path: '/login', preLogin: true },

  { name: '00-02-dashboard-empty', path: '/' },
  { name: '00-03-db-management', path: '/database-management' },
  // ── 第 24 章 指标总览（metrics-dashboard-ux-optimization 四分区版式，等数据上屏再截） ──
  { name: '16-01-dashboard', path: '/metrics/dashboard', steps: [{ waitMs: 9000 }] },
  // 指标查询页（metrics-query-ux-optimization：默认指标+分组下拉+筛选+刷新编排，等数据上屏再截）
  { name: '16-02-query', path: '/metrics', steps: [{ waitMs: 6000 }] },
  // 集群/节点筛选态（metrics-cluster-node-filter：选 app 集群 + 唯一上报节点，等 reload 再截）
  {
    name: '16-02-dashboard-filter',
    path: '/metrics/dashboard',
    steps: [
      { waitMs: 9000 },
      { click: '.cluster-filter' },
      { waitMs: 500 },
      { click: '.ant-select-item-option[title="app"]' },
      { waitMs: 7000 },
      { click: '.node-filter' },
      { waitMs: 500 },
      { click: '.ant-select-item-option[title="192.168.100.42"]' },
      { waitMs: 7000 },
    ],
  },
  // ── 第 10 章 证书管理（ssl-cert-management：证书管理分组两页） ──
  { name: '09-01-ssl-ca-tab-empty', path: '/ssl/ca' },
  { name: '09-10-server-page-warn', path: '/ssl/server' },
  // ── 第 18 章 数据库管理（含顶部迁移/备份摘要入口卡） ──
  { name: '18-new-01', path: '/database-management' },
  // ── 第 19 章 数据迁移（独立页） ──
  { name: '19-migration-01', path: '/db-migration' },
  // ── 第 20 章 备份与容灾（独立页，三个 Tab + 抽屉 + 恢复向导） ──
  { name: '20-backup-01', path: '/backup-management' },
  {
    name: '20-backup-02',
    path: '/backup-management',
    actions: [{ click: '.ant-tabs-tab:has-text("策略与保留")' }],
  },
  {
    name: '20-backup-03',
    path: '/backup-management',
    actions: [{ click: '.ant-tabs-tab:has-text("备份历史")' }],
  },
  {
    name: '20-backup-04',
    path: '/backup-management',
    viewportShot: true,
    actions: [{ click: 'button:has-text("新增位置")' }],
  },
  {
    name: '20-backup-05',
    path: '/backup-management',
    viewportShot: true,
    actions: [{ click: 'button:has-text("恢复数据")' }],
  },
  // ── 第 3A 章 待发布聚合（pending-changes） ──
  { name: '03A-01-pending-changes', path: '/pending-changes', actions: [{ waitMs: 2500 }] },
  // ── 第 15 / 15A 章 edge.env 工作台与高级配置（三栏 workbench：选中节点卡片内【读取配置】） ──
  { name: '03-01-edgeenv-initial', path: '/edge-env' },
  {
    name: '03-02-edgeenv-selected',
    path: '/edge-env?cluster_id=4',
    actions: [{ click: '.ee-node-card:has-text("192.168.0.14") .ee-node-select' }],
  },
  {
    name: '03-03-edgeenv-read-done',
    path: '/edge-env?cluster_id=4',
    viewportShot: true,
    actions: [
      { click: '.ee-node-card:has-text("192.168.0.14") .ee-node-select' },
      { click: '.ee-node-read' },
      { wait: { text: 'ok: [192.168.0.14]', timeout: 120_000 } },
      { waitMs: 300 },
    ],
  },
  {
    name: '03-04-edgeenv-editor',
    path: '/edge-env?cluster_id=4',
    actions: [
      { click: '.ee-node-card:has-text("192.168.0.14") .ee-node-select' },
      { click: '.ee-node-read' },
      { wait: { text: '内容来自 192.168.0.14', timeout: 120_000 } },
      { waitMs: 500 },
    ],
  },
  {
    name: '03-05-edgeenv-modified',
    path: '/edge-env?cluster_id=4',
    actions: [
      { click: '.ee-node-card:has-text("192.168.0.14") .ee-node-select' },
      { click: '.ee-node-read' },
      { wait: { text: '内容来自 192.168.0.14', timeout: 120_000 } },
      { click: 'button.ee-add-btn:has-text("添加对外监听")' },
      { type: { selector: '.ee-listen-row .ee-addr-input >> nth=-1', text: '0.0.0.0:50009' } },
      { waitMs: 300 },
    ],
  },
  {
    name: '03-07-publish-nodes',
    path: '/edge-env?cluster_id=4',
    actions: [
      { click: '.ee-node-card:has-text("192.168.0.14") .ee-node-select' },
      { click: '.ee-node-read' },
      { wait: { text: '内容来自 192.168.0.14', timeout: 120_000 } },
      { click: '.ee-tab:has-text("YAML 原文")' },
      { waitMs: 800 },
      { type: { selector: '.monaco-editor', text: '\n# manual-demo-change' } },
      { click: '.page-header-actions button:has-text("发布")' },
      { wait: { text: '确认变更', timeout: 10_000 } },
      { click: 'button:has-text("继续选择节点")' },
      { wait: { text: '选择发布节点', timeout: 10_000 } },
      { waitMs: 300 },
    ],
    viewportShot: true,
  },
  {
    name: '03-08-publish-node-checked',
    path: '/edge-env?cluster_id=4',
    actions: [
      { click: '.ee-node-card:has-text("192.168.0.14") .ee-node-select' },
      { click: '.ee-node-read' },
      { wait: { text: '内容来自 192.168.0.14', timeout: 120_000 } },
      { click: '.ee-tab:has-text("YAML 原文")' },
      { waitMs: 800 },
      { type: { selector: '.monaco-editor', text: '\n# manual-demo-change' } },
      { click: '.page-header-actions button:has-text("发布")' },
      { wait: { text: '确认变更', timeout: 10_000 } },
      { click: 'button:has-text("继续选择节点")' },
      { wait: { text: '选择发布节点', timeout: 10_000 } },
      { click: 'a:has-text("取消全选")' },
      { click: '.publish-node-item:has-text("192.168.0.14")' },
      { waitMs: 300 },
    ],
    viewportShot: true,
  },
  {
    name: '15A-01-edge-env-advanced',
    path: '/edge-env/advanced?cluster_id=4',
    actions: [
      { click: '.ee-node-card:has-text("192.168.0.14") .ee-node-select' },
      { click: '.ee-node-read' },
      { wait: { text: '内容来自 192.168.0.14', timeout: 120_000 } },
      { waitMs: 500 },
    ],
  },
  {
    name: '15A-02-expert-search',
    path: '/edge-env/advanced?cluster_id=4',
    actions: [
      { click: '.ee-node-card:has-text("192.168.0.14") .ee-node-select' },
      { click: '.ee-node-read' },
      { wait: { text: '内容来自 192.168.0.14', timeout: 120_000 } },
      { click: 'input[aria-label="搜索配置项"]' },
      { type: { selector: 'input[aria-label="搜索配置项"]', text: 'http2' } },
      { waitMs: 500 },
    ],
  },

// ── 第 30 章 节点任务（2026-11 信息架构改版：6 列表格/详情独立页/表单必填） ──
  { name: '30-01-task-list', path: '/node-tasks' },
  {
    name: '30-02-create-empty',
    path: '/node-tasks',
    viewportShot: true,
    actions: [
      { click: '[data-test="create-task-entry"]' },
      { click: '[data-test="create-cluster"]' }, // 打开下拉
      { blur: '[data-test="create-cluster"]' }, // 失焦触发「请选择集群」
      { waitMs: 300 },
    ],
  },
  {
    name: '30-03-create-cmd',
    path: '/node-tasks',
    viewportShot: true,
    actions: [
      { click: '[data-test="create-task-entry"]' },
      { select: { selector: '[data-test="create-cluster"]', index: 1 } },
      { waitMs: 500 },
      { select: { selector: '[data-test="task-type"]', value: 'cmd_exec' } },
      { waitMs: 400 },
      { checkFirstEnabled: '[data-test^="node-check-"]' },
      { type: { selector: '[data-test="cmd-command"]', text: 'uptime' } },
      { waitMs: 300 },
    ],
  },
  {
    // 手册示例取「失败任务」：先按状态过滤，教学价值高于随手取第一行
    name: '30-04-detail',
    path: '/node-tasks',
    actions: [
      { select: { selector: '[data-test="filter-status"]', value: 'failed' } },
      { waitMs: 600 },
      { click: 'tbody tr >> nth=0' },
      { waitMs: 800 },
    ],
  },
  {
    name: '30-05-detail-log',
    path: '/node-tasks',
    viewportShot: true,
    actions: [
      { select: { selector: '[data-test="filter-status"]', value: 'failed' } },
      { waitMs: 600 },
      { click: 'tbody tr >> nth=0' },
      { waitMs: 800 },
      { click: '.link-action' },
      { waitMs: 800 },
    ],
  },
  {
    name: '30-06-staged-files',
    path: '/node-tasks',
    viewportShot: true,
    actions: [{ click: '[data-test="staged-files-entry"]' }, { waitMs: 500 }],
  },
  {
    name: '30-07-task-files',
    path: '/node-tasks',
    viewportShot: true,
    actions: [{ click: '[data-test="task-files-entry"]' }, { waitMs: 500 }],
  },
  // ── 第 32 章 中继区域管理（relay-region-ux-optimization：体检/健康列/操作收纳；含空名单危险确认） ──
  { name: '32-01-relay-list', path: '/relay-gateways' },
  {
    name: '32-02-relay-more-menu',
    path: '/relay-gateways',
    viewportShot: true,
    actions: [{ click: 'tr.ant-table-row >> nth=0 >> button:has-text("更多")' }, { waitMs: 400 }],
  },
  {
    // 体检为真实网络 IO，等结果组上屏（全区域探测可达数十秒）
    name: '32-03-relay-health-modal',
    path: '/relay-gateways',
    viewportShot: true,
    actions: [
      { click: 'button:has-text("全量体检")' },
      { wait: { text: '可达', timeout: 180_000 } },
      { waitMs: 500 },
    ],
  },
  {
    name: '32-04-relay-form',
    path: '/relay-gateways',
    viewportShot: true,
    actions: [
      { click: 'tr.ant-table-row >> nth=0 >> button:has-text("更多")' },
      { waitMs: 400 },
      { click: 'li[role=menuitem]:has-text("编辑")' },
      { waitMs: 400 },
    ],
  },
  {
    // 空名单防护（relay-push-empty-whitelist-guard）：0 启用节点区域（上海局）的危险确认；截图不点确认，无下发
    name: '32-05-relay-push-danger',
    path: '/relay-gateways',
    viewportShot: true,
    actions: [
      { click: 'tbody tr:has-text("上海局") button:has-text("下发配置")' },
      { wait: { text: '仍要下发', timeout: 10_000 } },
      { waitMs: 300 },
    ],
  },
]

mkdirSync(OUT_DIR, { recursive: true })
const browser = await chromium.launch()
// 登录态复用：Playwright 只支持在 newContext 时注入 storageState
const hasState = existsSync(STATE_FILE)
const context = await browser.newContext({
  viewport: VIEWPORT,
  ...(hasState ? { storageState: STATE_FILE } : {}),
})
if (hasState) console.log('已复用登录态:', STATE_FILE)

const page = await context.newPage()
const needLogin = async () => {
  await page.goto(`${BASE_URL}/login`, { waitUntil: 'networkidle' })
  return page.url().includes('/login')
}

const login = async () => {
  if (!(await needLogin())) return
  await page.fill('#username', process.env.MANUAL_USER || 'admin')
  await page.fill('#password', process.env.MANUAL_PASS || 'panshi123')
  await page.click('button[type="submit"], .login-btn, button:has-text("登录")')
  await page.waitForURL((u) => !u.pathname.includes('/login'), { timeout: 15_000 })
  await context.storageState({ path: STATE_FILE })
  console.log('登录成功，登录态已保存')
}

await login()

let count = 0
for (const shot of SHOTS) {
  if (ONLY && shot.name !== ONLY) continue
  if (shot.preLogin) {
    await gotoResilient(page, `${BASE_URL}/login`)
  } else {
    if (await needLogin()) await login()
    await gotoResilient(page, `${BASE_URL}${shot.path}`)
  }
  await page.waitForTimeout(500) // 等待渲染稳定
  for (const act of shot.actions || []) {
    if (act.click) {
      await page.locator(act.click).first().click()
      await page.waitForTimeout(500) // 等待 Tab/抽屉/弹窗切换完成
    } else if (act.select) {
      // 原生 <select>：按 value 或 index 选中（index 便于「跳过首项占位」）
      const arg = act.select.value !== undefined ? act.select.value : { index: act.select.index }
      await page.locator(act.select.selector).first().selectOption(arg)
      await page.waitForTimeout(500)
    } else if (act.blur) {
      // 触发失焦校验（表单行内错误提示）
      await page.locator(act.blur).first().blur()
      await page.waitForTimeout(300)
    } else if (act.checkFirstEnabled) {
      // 勾选第一个未 disabled 的复选框（跳过离线节点）
      const boxes = page.locator(act.checkFirstEnabled)
      const total = await boxes.count()
      for (let i = 0; i < total; i++) {
        const box = boxes.nth(i)
        if (await box.isEnabled()) {
          await box.click()
          break
        }
      }
      await page.waitForTimeout(300)
    } else if (act.type) {
      // 点击目标后键入（如 Monaco 编辑器制造 dirty）
      await page.locator(act.type.selector).first().click()
      await page.keyboard.type(act.type.text)
      await page.waitForTimeout(300)
    } else if (act.wait) {
      // 等待文本出现（如 SSE 读取完成后的状态条）
      await page.waitForSelector(`text=${act.wait.text}`, { timeout: act.wait.timeout || 15_000 })
      await page.waitForTimeout(300)
    } else if (act.waitMs) {
      await page.waitForTimeout(act.waitMs)
    }
  }
  const file = resolve(OUT_DIR, `${shot.name}.png`)
  await page.screenshot({ path: file, fullPage: !shot.viewportShot })
  console.log('已截图:', file)
  count++
}

await browser.close()
console.log(`完成，共 ${count} 张 → ${OUT_DIR}`)
