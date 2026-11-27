// 弹窗样张态取证：恢复向导（三步条/来源卡/底部 hint）与位置抽屉（认证方式/密钥路径）
import { createRequire } from 'node:module'
import { mkdirSync } from 'node:fs'
const require = createRequire('/home/qcg/panshi/frontend/package.json')
const { chromium } = require('playwright')

const OUT = '/home/qcg/panshi/openspec/changes/backup-dr-page-restyle/verification'
mkdirSync(OUT, { recursive: true })
const VIEW = { width: 1600, height: 1000 }

const browser = await chromium.launch({ headless: true })
const ctx = await browser.newContext({ viewport: VIEW })
const page = await ctx.newPage()
await page.goto('http://localhost:12345/login')
await page.fill('#username', 'admin')
await page.fill('#password', 'panshi123')
await page.click('button[type="submit"]')
await page.waitForURL('**/overview**', { timeout: 15000 }).catch(() => {})
await page.goto('http://localhost:12345/backup-management')
await page.waitForSelector('.db-backup-card', { timeout: 15000 })
await page.waitForTimeout(800)

// 恢复向导（bk-wsteps + 来源单选卡 + bk-whint）
await page.getByRole('button', { name: '恢复数据…' }).click()
await page.waitForSelector('.dbw-modal', { timeout: 10000 })
await page.waitForTimeout(600)
await page.screenshot({ path: `${OUT}/impl-wizard-step1.png` })
// 步骤 2：手动输入路径驱动
await page.fill('input[placeholder="备份机地址"]', '127.0.0.1')
await page.fill('input[placeholder="root"]', 'root')
await page.fill('input[placeholder="/srv/panshi-dr"]', '/tmp/nowhere')
await page.getByRole('button', { name: '连接并列出备份包' }).click().catch(() => {})
await page.waitForTimeout(1500)
await page.screenshot({ path: `${OUT}/impl-wizard-step2.png` })

// 关闭向导（× → 二次确认「关闭向导」）
await page.locator('.dbw-close').click()
await page.waitForTimeout(400)
const confirmOk = page.getByRole('button', { name: '关闭向导' })
if (await confirmOk.count().catch(() => 0)) await confirmOk.click()
await page.waitForTimeout(400)

// 位置抽屉（bk-field 解剖 + 认证方式/密钥路径呈现）
await page.goto('http://localhost:12345/backup-management')
await page.waitForSelector('.db-backup-card', { timeout: 15000 })
await page.waitForTimeout(600)
await page.getByRole('button', { name: '新增位置' }).click()
await page.waitForSelector('.dbb-drawer', { timeout: 10000 })
await page.waitForTimeout(400)
await page.screenshot({ path: `${OUT}/impl-drawer.png` })

await browser.close()
console.log('done')
