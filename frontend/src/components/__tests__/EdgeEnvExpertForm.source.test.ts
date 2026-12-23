import { describe, it, expect } from 'vitest'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'

/**
 * EdgeEnvExpertForm 大类卡形态源码守卫（edge-env-expert-v3 定稿）
 *
 * 钉住三件实现事实，防回潮：
 * 1. 分组卡必须 flex-shrink: 0——.ee-expert 是高度受限的纵向 flex 容器（overflow-y: auto），
 *    overflow:hidden 的 flex 子项会失去「内容最小高度」自动保护而被压缩裁切
 *    （2026-12 设计页实测：点收起后卡片缩成 14px 细条）；
 * 2. 分组描述在卡片头内（头条第二行），不在卡体；
 * 3. string-list 字段容器（.expert-list）是表格盒（边框 + 圆角 + overflow）。
 */
const SRC = readFileSync(resolve(process.cwd(), 'src/components/EdgeEnvExpertForm.vue'), 'utf-8')

describe('EdgeEnvExpertForm 大类卡形态源码守卫', () => {
  it('分组卡 flex-shrink: 0 + overflow: hidden（flexbox 最小高度陷阱）', () => {
    const m = SRC.match(/\.expert-group\s*{[^}]*}/)
    expect(m).toBeTruthy()
    expect(m![0]).toContain('flex-shrink: 0')
    expect(m![0]).toContain('overflow: hidden')
    expect(m![0]).toContain('border-radius')
  })

  it('分组描述在卡片头内（头条第二行）而非卡体', () => {
    const headBlock = SRC.match(/class="expert-group-head"[^>]*>[\s\S]*?<\/button>/)
    expect(headBlock).toBeTruthy()
    expect(headBlock![0]).toContain('expert-group-headrow')
    expect(headBlock![0]).toContain('class="expert-group-desc"')
    // 模板中描述节点全仓唯一、且只出现在卡片头内（回移卡体即出现第二处而红）
    expect(SRC.match(/class="expert-group-desc"/g)?.length).toBe(1)
  })

  it('string-list 字段容器为表格盒（边框 + 圆角 + overflow）', () => {
    const m = SRC.match(/\.expert-list\s*{[^}]*}/)
    expect(m).toBeTruthy()
    expect(m![0]).toContain('border: 1px solid var(--border)')
    expect(m![0]).toContain('border-radius')
    expect(m![0]).toContain('overflow: hidden')
  })
})
