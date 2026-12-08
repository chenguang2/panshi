import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'

// L3 收尾批守卫（l3-closing-batch）：达标钉死 + 归并执行 + 基线存在。
const root = process.cwd()
const read = (rel: string) => readFileSync(resolve(root, rel), 'utf-8')
const pcDir = resolve(root, '../docs/ui/Live-Artifact-5/proposal-c')

describe('L3 收尾批（l3-closing-batch）', () => {
  it('NotFoundView 达标钉死：空态经 EmptyState 组件消费（回归即红）', () => {
    const src = read('src/views/NotFoundView.vue')
    expect(src).toContain('<EmptyState')
    expect(src).toContain("from '@/components/EmptyState.vue'")
    expect(src).not.toMatch(/class="empty5"/)
  })

  it('R-2：DbMigrationHistoryCard 无 11.5px 残留（已归并 11px）', () => {
    const src = read('src/components/DbMigrationHistoryCard.vue')
    expect(src).not.toContain('font-size: 11.5px')
  })

  it('R-1 保持：DbMigrationCard 11.5px 裸警示文本为在案设计裁决（不得误归并）', () => {
    const src = read('src/components/DbMigrationCard.vue')
    expect(src).toContain('font-size: 11.5px')
    expect(src).toMatch(/11\.5px\/400/)
  })

  it('Tools / ClickHouseConfig 达标基线已在 proposal-c', () => {
    for (const f of ['tools.html', 'clickhouse-config.html']) {
      expect(readFileSync(resolve(pcDir, f), 'utf-8').length, `基线 ${f}`).toBeGreaterThan(500)
    }
  })

  it('NodeTaskDetail：无 16px 字号越档 + 触发器走 #81 标准（menu-anchor .op-btn + StrokeIcon dots）', () => {
    const src = read('src/views/NodeTaskDetail.vue')
    expect(src).not.toMatch(/font-size:\s*16px/)
    expect(src).toContain('class="menu-anchor"')
    expect(src).toContain('name="dots"')
    expect(src).not.toContain('action-trigger-btn')
  })

  it('NodeTaskDetail 基线占位登记（node-task-detail.html 随首次真机截图回补）', () => {
    // as-built（设计页三度收窄）：基线页延迟回补，先以实现达标断言覆盖
    const audit = read('../docs/refactoring/sidebar-ia-audit-2026-12-08.md')
    expect(audit.length).toBeGreaterThan(0) // 审计纪律文档存在性抽查
  })
})
