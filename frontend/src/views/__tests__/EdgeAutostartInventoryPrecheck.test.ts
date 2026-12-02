/**
 * refactor-hygiene-two · XL-10：自启动页「操作预检」的未知语义
 *
 * 预检（design D4）会按 `in_inventory` 就地禁用启用/禁用/查询三操作：
 * - 后端明确 `in_inventory === false`（真不在 ansible 清单）→ **必须禁用**（提示准确原因）；
 * - 节点缺失自启动记录（响应竞态 / 被裁）→ 现状 `?? false` 把「未知」当「不在清单」，
 *   按钮灰掉 + 误导提示；应改为**放行**（真不在清单时后端 POST 返回中文 400）。
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { setActivePinia, createPinia } from 'pinia'
import Antd from 'ant-design-vue'
import { createRouter, createMemoryHistory } from 'vue-router'

const stubs = {
  ATable: {
    name: 'ATable',
    props: ['dataSource', 'columns', 'pagination', 'rowKey', 'loading', 'rowSelection'],
    emits: ['change'],
    template: `
      <div class="table-stub">
        <table>
          <tbody>
            <tr v-for="(r, i) in dataSource" :key="r.id" class="ant-table-row" :data-row-id="r.id">
              <td v-for="col in columns" :key="col.key" :data-col="col.key" class="cell-{{col.key}}">
                <slot name="bodyCell" :column="col" :record="r" :index="i" />
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    `,
  },
}

const state = vi.hoisted(() => ({
  records: [] as Array<Record<string, unknown>>,
  nodes: [] as Array<Record<string, unknown>>,
}))

vi.mock('@/api/edgeAutostart', async () => {
  const actual = await vi.importActual<typeof import('@/api/edgeAutostart')>('@/api/edgeAutostart')
  return {
    ...actual,
    listAutostartRecords: vi.fn(() => Promise.resolve({ data: { items: state.records } })),
    listAutostartDefaults: vi.fn(() => Promise.resolve({ data: {} })),
    getNodeAutostartDefaults: vi.fn(() => Promise.resolve({ data: {} })),
  }
})
vi.mock('@/api/clusters', () => ({
  listClusters: vi.fn(() => Promise.resolve({ data: { items: [] } })),
}))
vi.mock('@/api/nodes', () => ({
  listNodes: vi.fn(() => Promise.resolve({ data: { items: state.nodes } })),
}))

async function mountView() {
  const EdgeAutostart = (await import('@/views/EdgeAutostart.vue')).default
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/:pathMatch(.*)*', component: { template: '<div/>' } }],
  })
  void router.push('/')
  return mount(EdgeAutostart, { global: { plugins: [Antd, router], components: stubs } })
}

function actionButtons(wrapper: ReturnType<typeof mount>, rowId: number) {
  const row = wrapper.find(`.ant-table-row[data-row-id="${rowId}"]`)
  expect(row.exists(), `row ${rowId} 应存在`).toBe(true)
  return row.findAll('td[data-col="actions"] button')
}

describe('EdgeAutostart 操作预检 · in_inventory 未知语义（XL-10）', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
    state.nodes = [
      { id: 1, cluster_id: 1, ip: '192.168.0.13', edge_path: '/opt/edge' },
      { id: 2, cluster_id: 1, ip: '192.168.0.14', edge_path: '/opt/edge' },
    ]
    state.records = []
  })

  it('后端明确 in_inventory=false → 三操作禁用且提示「不在清单」', async () => {
    state.records = [{ node_id: 1, status: 'enabled', in_inventory: false }]
    const wrapper = await mountView()
    await flushPromises()

    const buttons = actionButtons(wrapper, 1)
    expect(buttons.length).toBe(3)
    for (const b of buttons) expect(b.attributes('disabled')).toBeDefined()
    expect(buttons[0].attributes('title')).toContain('不在 ansible 主机清单')
  })

  it('节点缺失自启动记录（未知）→ 不得禁用（放行，由后端 400 给准确原因）', async () => {
    // 只有 node 1 有记录；node 2 缺记录（响应竞态/被裁）
    state.records = [{ node_id: 1, status: 'enabled', in_inventory: true }]
    const wrapper = await mountView()
    await flushPromises()

    const recorded = actionButtons(wrapper, 1)
    for (const b of recorded) expect(b.attributes('disabled')).toBeUndefined()

    const unknown = actionButtons(wrapper, 2)
    expect(unknown.length).toBe(3)
    for (const b of unknown) {
      expect(b.attributes('disabled'), '缺记录时不应把「未知」当「不在清单」').toBeUndefined()
    }
  })
})
