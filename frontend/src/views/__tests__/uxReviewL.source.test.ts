// ux-review-2026-10-04 L 批次源码守卫（编号对齐报告 L 表）
// 实修：L1（登录标点/聚焦）、L2（列头排版）、L5（描述两行收敛）、L6（高频操作提频）、L7（卡片按钮主次）、L10（备份空态引导）、L11（明文密码说明）
// 勘误不修：L4（Tools.vue 工具按钮已有 a-tooltip 悬浮标签，OCR 看不到悬浮态）、
// L9（实况「TTL: 15s」技术记法四页一致，OCR 所见逗号形不存在）、L12（迁移已有风险文案 + 清空确认门）
// 暂缓：L3（指标自定义时间范围）、L8（概览环比）——功能级工作，待拍板后实施
import { describe, it, expect } from 'vitest'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'

function src(...parts: string[]): string {
  return readFileSync(resolve(process.cwd(), 'src', ...parts), 'utf-8')
}

describe('L1 登录页标点与聚焦', () => {
  it('忘记密码使用全角问号', () => {
    expect(src('views', 'Login.vue')).toContain('忘记密码？')
    expect(src('views', 'Login.vue')).not.toContain('忘记密码?')
  })
  it('用户名输入框自动聚焦（保留 id 选择器；批次④重建后为原生 input）', () => {
    const m = src('views', 'Login.vue').match(/(?:<a-input|<input)[^>]*id="username"[^>]*>/)
    expect(m, '需存在 #username 输入框').toBeTruthy()
    expect(m![0]).toContain('autofocus')
  })
})

describe('L2 节点页中英文排版规范', () => {
  it('零「Edge安装/OpenResty安装」拼接形态', () => {
    const s = src('views', 'NodeList.vue')
    expect(s).not.toMatch(/Edge安装|OpenResty安装|EDGE安装|OPENRESTY安装/)
    expect(s).toContain('Edge 安装路径')
    expect(s).toContain('OpenResty 安装路径')
    // 合并列（list-pages-console-restyle）：列头为单一「安装路径」，两路径以 Edge/OR 小标签堆叠
    expect(s).toContain("title: '安装路径'")
    expect(s).toContain('path-stack')
    expect(s).toContain('path-k')
  })
})

describe('L5 卡片描述两行收敛', () => {
  it.each(['PluginConfigList.vue', 'GlobalRuleList.vue'])('%s 描述区两行截断', (f) => {
    expect(src('views', f)).toMatch(/line-clamp/)
  })
})

describe('L6 高频操作提频露出', () => {
  it('用户管理：编辑直接露出，⋯ 保留其余', () => {
    const s = src('views', 'UserList.vue')
    // 用户管理改版（user-list-console-restyle）：编辑改为行内 op-pub 按钮家族形态，
    // 不再用 a-button（白色描边会被读成与「新建」等价的次按钮）。
    // 守卫意图不变：编辑直出、不藏进 ⋯ 菜单。
    expect(s).toMatch(/<button[^>]*class="op-pub"[^>]*@click="editUser\(record\)"[^>]*>编辑<\/button>/)
    expect(s).not.toMatch(/<a-menu-item[^>]*@click="editUser\(record\)"/)
  })
  it('节点任务：详情直接露出，⋯ 保留其余', () => {
    const s = src('views', 'NodeTaskCenter.vue')
    // 6.1/6.2 列表重排后又随 node-task-list-console-restyle 改为 btn-ghost btn-sm
    // 行内按钮（与同行动作家族一致）。守卫意图不变：详情直出、不藏进 ⋯ 菜单。
    expect(s).toMatch(/<button[^>]*class="btn btn-ghost btn-sm"[^>]*@click="openDetail\(record\)"[^>]*>详情<\/button>/)
    expect(s).not.toMatch(/<a-menu-item[^>]*@click="openDetail\(record\)"/)
  })
})

describe('L7 集群卡片按钮主次', () => {
  // 2026-11-21 用户裁决：卡片页最下一排按钮统一带边框（原「仅详情 secondary、其余 ghost」反转）
  it('卡片脚动作按钮统一为次级描边按钮（btn-secondary）', () => {
    const s = src('views', 'ClusterList.vue')
    expect(s).toMatch(/<button class="btn btn-secondary btn-sm cl-action-btn" @click="viewCluster\(c\)">详情<\/button>/)
    expect(s).toMatch(/<button class="btn btn-secondary btn-sm cl-action-btn" @click="testCluster\(c\)">连接测试/)
    expect(s).not.toMatch(/btn-ghost btn-sm cl-action-btn/)
  })
})

describe('L10 备份空态引导', () => {
  it('从未备份时提示开启自动调度（D4 拆分：统计格只留状态，建议语并入 statusHint 行）', () => {
    const s = src('components', 'DbBackupCard.vue')
    expect(s).toContain("'从未备份'")
    expect(s).toContain('尚未成功备份过，建议在「策略与保留」中开启定时备份')
  })
})

describe('L11 明文密码教育说明', () => {
  it('清单页说明明文为有意设计（批 2 精简：仅保留口径说明，历史教训移出页面文案）', () => {
    const s = src('views', 'AnsibleInventory.vue')
    expect(s).toMatch(/明文存储与展示/)
    expect(s).toMatch(/不做掩码/)
  })
})
