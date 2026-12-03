/**
 * 弹窗满高收纳守卫（modal-scroll-redesign 首批 ①②③⑤）
 *
 * 背景：全站弹窗纵向滚动普查（docs/ui/tmp/modal-survey.mjs）发现节点/集群/SSL 生成/集群详情
 * 四弹窗在 1366×768 出现纵向滚动条、字段被截断。openspec/changes/modal-scroll-redesign
 * 的验收口径 = 四弹窗在该视口 `.modal-body` 零纵向滚动（scrollHeight <= clientHeight）。
 *
 * 本 spec 是回归守卫：任何让这些弹窗内容重新超高的改动都应使这里变红。
 * 注意：仅覆盖折叠态默认形态；高级选项展开态（国密 mTLS）为允许滚动的例外，不在断言范围。
 */
import { test, expect, type Page } from '@playwright/test'
import { login } from './helpers/navigation'

test.use({ viewport: { width: 1366, height: 768 } })

/** 可见 modal-overlay 的 .modal-body 必须无纵向滚动 */
async function assertModalFits(page: Page, name: string): Promise<void> {
  // 等布局/字体稳定后再量
  await page.waitForTimeout(400)
  const fit = await page.evaluate(() => {
    const overlay = [...document.querySelectorAll('.modal-overlay')].find(
      (el) => getComputedStyle(el).display !== 'none',
    )
    if (!overlay) return { found: false as const }
    const body = overlay.querySelector('.modal .modal-body')
    if (!body) return { found: false as const }
    return { found: true as const, scroll: body.scrollHeight, client: body.clientHeight }
  })
  expect(fit.found, `${name}: 可见弹窗与 .modal-body 存在`).toBeTruthy()
  const overflow = (fit.scroll ?? 0) - (fit.client ?? 0)
  expect(
    overflow,
    `${name}: modal-body 纵向溢出 ${overflow}px（scrollHeight=${fit.scroll} clientHeight=${fit.client}）`,
  ).toBeLessThanOrEqual(0)
}

test.describe('弹窗满高收纳守卫（1366×768）', () => {
  test('① 添加节点弹窗零纵向滚动', async ({ page }) => {
    await login(page)
    await page.goto('/nodes')
    await page.locator('button:has-text("添加节点")').first().click()
    await expect(page.locator('.modal-overlay:visible').filter({ hasText: '添加节点' })).toBeVisible()
    await assertModalFits(page, '添加节点')
  })

  test('② 新建集群弹窗零纵向滚动', async ({ page }) => {
    await login(page)
    await page.goto('/clusters')
    await page.locator('button:has-text("新建集群")').first().click()
    await expect(page.locator('.modal-overlay:visible').filter({ hasText: '添加集群' })).toBeVisible()
    await assertModalFits(page, '新建集群（添加集群）')
  })

  test('③ SSL 生成证书弹窗（高级选项折叠态）零纵向滚动', async ({ page }) => {
    await login(page)
    await page.goto('/ssl/server')
    await page.locator('button:has-text("生成证书")').first().click()
    await expect(page.locator('.modal-overlay:visible').filter({ hasText: '生成证书' })).toBeVisible()
    await assertModalFits(page, '生成证书')
  })

  test('⑤ 集群详情弹窗零纵向滚动', async ({ page }) => {
    await login(page)
    await page.goto('/clusters')
    await page.locator('.cl-action-btn:has-text("详情")').first().click()
    await expect(page.locator('.modal-overlay:visible').filter({ hasText: '集群详情' })).toBeVisible()
    await assertModalFits(page, '集群详情')
  })

  test('④ 用户弹窗零纵向滚动（含管理员态复测）', async ({ page }) => {
    await login(page)
    await page.goto('/users')
    await page.locator('button:has-text("新建用户")').first().click()
    const modal = page.locator('.modal-overlay:visible').filter({ hasText: '新建用户' })
    await expect(modal).toBeVisible()
    await assertModalFits(page, '新建用户')
    // 管理员态（④-F v2）：双栏保持、控件零错位；右栏=说明面板，权限两节隐藏，仍零滚动
    await modal.locator('.modal-body select').first().selectOption('admin')
    await expect(modal.locator('.permissions-section')).toHaveCount(0)
    await expect(modal.locator('.um-admin-note')).toBeVisible()
    await expect(modal.locator('.um-admin-note')).toContainText('管理员 = 全部资源与全部集群')
    await expect(modal.locator('.um-left .form-row')).toHaveCount(2)
    await assertModalFits(page, '新建用户（管理员态）')
  })
})
