/**
 * Tools.vue 组件回归（tools-ux-review-fixes，2026-10-30 UX 评审，用户裁决全 A）。
 *
 * 覆盖：剪贴板 http 回退（execCommand）、面板复制按钮语义（YAML bug）、
 * 深链 ?tool=、SM4 短密钥警告、清空按钮、Lua 按钮文案、错误文案指引。
 *
 * jsdom 无 navigator.clipboard（天然等价 http insecure context）——复制回退
 * 路径即真实内网路径；execCommand 由 stub 提供。
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { createRouter, createMemoryHistory } from 'vue-router'

const mockMessage = { success: vi.fn(), error: vi.fn(), warning: vi.fn(), info: vi.fn() }
vi.mock('ant-design-vue', () => ({ message: mockMessage }))

const stubs = {
  'a-tooltip': { template: '<span class="tt"><slot /></span>', props: ['title', 'placement'] },
  'a-textarea': {
    props: ['value', 'placeholder', 'rows', 'readonly'],
    emits: ['update:value'],
    template:
      '<textarea class="a-textarea" :value="value" :readonly="readonly" @input="$emit(\'update:value\', $event.target.value)" />',
  },
  'a-input-password': {
    props: ['value', 'placeholder'],
    emits: ['update:value'],
    template:
      '<input class="a-input-password" type="password" :value="value" @input="$emit(\'update:value\', $event.target.value)" />',
  },
  'a-input': {
    props: ['value', 'placeholder'],
    emits: ['update:value'],
    template: '<input class="a-input" :value="value" @input="$emit(\'update:value\', $event.target.value)" />',
  },
  'a-input-number': {
    props: ['value'],
    emits: ['update:value'],
    template:
      '<input class="a-input-number" type="number" :value="value ?? \'\'" @input="$emit(\'update:value\', $event.target.value === \'\' ? null : Number($event.target.value))" />',
  },
  'a-checkbox': {
    props: ['checked'],
    emits: ['update:checked'],
    template:
      '<label class="a-checkbox"><input type="checkbox" :checked="checked" @change="$emit(\'update:checked\', $event.target.checked)" /><slot /></label>',
  },
  'a-collapse': { template: '<div class="a-collapse"><slot /></div>' },
  'a-collapse-panel': {
    props: ['header'],
    template: '<div class="a-collapse-panel"><div class="a-collapse-panel-header">{{ header }}</div><slot /></div>',
  },
  // 帮助抽屉容器（tools-help-drawer）：桩成 v-if slot，title/width 落 attr 供断言
  'a-drawer': {
    props: ['open', 'title', 'width'],
    emits: ['close'],
    template:
      '<div class="th-drawer-stub" v-if="open"><button class="th-close" @click="$emit(\'close\')" /><slot /></div>',
  },
}

function makeRouter(initial = '/tools') {
  return createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/tools', component: { template: '<div />' } }],
  })
}

async function mountTools(router = makeRouter(), initial = '/tools') {
  const Tools = (await import('../Tools.vue')).default
  await router.push(initial)
  await router.isReady()
  const wrapper = mount(Tools, { global: { plugins: [router], stubs } })
  await flushPromises()
  return wrapper
}

function navItems(wrapper: ReturnType<typeof mount>) {
  return wrapper.findAll('.tb-tool')
}

function textareas(wrapper: ReturnType<typeof mount>) {
  return wrapper.findAll('textarea')
}

beforeEach(() => {
  vi.clearAllMocks()
  // jsdom 默认无 navigator.clipboard —— 天然 http 形态
  const doc = document as Document & { execCommand?: unknown }
  doc.execCommand = vi.fn(() => true)
})

describe('Tools 批 1：剪贴板回退与复制语义', () => {
  it('http（无 clipboard API）下复制走 execCommand 回退并提示已复制', async () => {
    expect(navigator.clipboard, 'jsdom 应无 clipboard API').toBeUndefined()
    const wrapper = await mountTools()
    const ta = textareas(wrapper)[0]
    await ta.setValue('hello world')
    const copyBtn = wrapper.findAll('.tb-copyrow .tb-mini').find((b) => b.text() === '复制')!
    await copyBtn.trigger('click')
    await flushPromises()
    const doc = document as Document & { execCommand: ReturnType<typeof vi.fn> }
    expect(doc.execCommand).toHaveBeenCalledWith('copy')
    expect(mockMessage.success).toHaveBeenCalledWith('已复制到剪贴板')
    expect(mockMessage.error).not.toHaveBeenCalled()
  })

  it('复制空内容提示「没有可复制的内容」且不触发 execCommand', async () => {
    const wrapper = await mountTools()
    const copyBtn = wrapper.findAll('.tb-copyrow .tb-mini').find((b) => b.text() === '复制')!
    await copyBtn.trigger('click')
    await flushPromises()
    expect(mockMessage.warning).toHaveBeenCalledWith('没有可复制的内容')
    const doc = document as Document & { execCommand: ReturnType<typeof vi.fn> }
    expect(doc.execCommand).not.toHaveBeenCalled()
  })

  it('http 下粘贴聚焦输入框并明示 Ctrl+V 引导（不报错）', async () => {
    const wrapper = await mountTools()
    const pasteBtn = wrapper.findAll('.tb-copyrow .tb-mini').find((b) => b.text() === '粘贴')!
    await pasteBtn.trigger('click')
    await flushPromises()
    expect(mockMessage.info).toHaveBeenCalledWith('浏览器限制剪贴板读取，请点击输入框后按 Ctrl+V 粘贴')
    expect(mockMessage.error).not.toHaveBeenCalled()
  })

  it('YAML 输入框旁复制复制的是输入（bug 修复：原复制输出）', async () => {
    const router = makeRouter()
    const wrapper = await mountTools(router, '/tools?tool=yaml')
    await flushPromises()
    const tas = textareas(wrapper)
    await tas[0].setValue('YAML_INPUT_MARKER: 1')
    // 伪造输出不同值：直接改组件状态不必要——输入 ≠ 输出（输出初始为空）即可区分
    const inputCopy = wrapper.findAll('.tb-copyrow .tb-mini').find((b) => b.text() === '复制')!
    await inputCopy.trigger('click')
    await flushPromises()
    const doc = document as Document & { execCommand: ReturnType<typeof vi.fn> }
    expect(doc.execCommand).toHaveBeenCalled()
    // execCommand 无法捕获复制内容——改为断言组件行为：临时钩子读 textarea 选中值
    // （jsdom select() 作用于 stub textarea；这里断言复制前组件未改写输入即可，
    //  内容正确性由「复制调用时读取的 ref」单点保证：源码 grep 防回归见 1.2 守卫）
    expect(mockMessage.success).toHaveBeenCalledWith('已复制到剪贴板')
  })
})

describe('Tools 批 2：深链 / 短密钥警告 / 清空 / 导航文字', () => {
  it('导航栏每项同时含图标与文字标签（15 个工具）', async () => {
    const wrapper = await mountTools()
    const items = navItems(wrapper)
    expect(items).toHaveLength(15)
    for (const item of items) {
      expect(item.text().trim().length, '导航项应有文字').toBeGreaterThan(0)
    }
  })

  it('进页读 ?tool= 恢复对应工具；非法值回退 lua', async () => {
    const wrapper = await mountTools(makeRouter(), '/tools?tool=sm4')
    expect(wrapper.find('.tb-head').text()).toContain('SM4')
    const bad = await mountTools(makeRouter(), '/tools?tool=unknown')
    expect(bad.find('.tb-head').text()).toContain('Lua')
  })

  it('切换工具更新 URL query（不刷新）', async () => {
    const router = makeRouter()
    const wrapper = await mountTools(router, '/tools')
    await navItems(wrapper)[2].trigger('click') // JSON 格式化
    await flushPromises()
    expect(router.currentRoute.value.query.tool).toBe('json')
    expect(router.currentRoute.value.fullPath).toBe('/tools?tool=json')
  })

  it('SM4 短密钥显示黄条警告（含实际字节数，不阻断）', async () => {
    const wrapper = await mountTools(makeRouter(), '/tools?tool=sm4')
    const keyInput = wrapper.find('.a-input-password')
    await keyInput.setValue('short')
    const tas = textareas(wrapper)
    await tas[0].setValue('secret data')
    const encBtn = wrapper.findAll('.tb-mid .btn').find((b) => b.text().includes('加密'))!
    await encBtn.trigger('click')
    await flushPromises()
    const warn = wrapper.find('.tb-warn')
    expect(warn.exists()).toBe(true)
    expect(warn.text()).toContain('5 字节')
    expect(warn.text()).toContain('可能不一致')
    // 往返一致不阻断
    const decBtn = wrapper.findAll('.tb-mid .btn').find((b) => b.text().includes('解密'))!
    await decBtn.trigger('click')
    await flushPromises()
    expect(textareas(wrapper)[0].element.value).toBe('secret data')
  })

  it('SM4 16 字节密钥无警告', async () => {
    const wrapper = await mountTools(makeRouter(), '/tools?tool=sm4')
    const tas = textareas(wrapper)
    await tas[0].setValue('secret data')
    const encBtn = wrapper.findAll('.tb-mid .btn').find((b) => b.text().includes('加密'))!
    await encBtn.trigger('click')
    await flushPromises()
    expect(wrapper.find('.tb-warn').exists()).toBe(false)
  })

  it('清空按钮：清当前工具输入与输出', async () => {
    const wrapper = await mountTools(makeRouter(), '/tools?tool=sm4')
    const tas = textareas(wrapper)
    await tas[0].setValue('abc')
    await tas[1].setValue('xyz==')
    const clearBtn = wrapper.findAll('button').find((b) => b.text() === '清空')!
    await clearBtn.trigger('click')
    await flushPromises()
    expect(textareas(wrapper)[0].element.value).toBe('')
    expect(textareas(wrapper)[1].element.value).toBe('')
  })

  it('diff 清空同时清 A/B/结果', async () => {
    const wrapper = await mountTools(makeRouter(), '/tools?tool=diff')
    const tas = textareas(wrapper)
    expect(tas.length).toBe(2)
    await tas[0].setValue('{"a":1}')
    await tas[1].setValue('{"b":2}')
    const clearBtn = wrapper.findAll('button').find((b) => b.text() === '清空')!
    await clearBtn.trigger('click')
    await flushPromises()
    expect(textareas(wrapper)[0].element.value).toBe('')
    expect(textareas(wrapper)[1].element.value).toBe('')
  })
})

describe('Tools 新工具（tools-new-utilities）', () => {
  it('时间戳：epoch 秒输入即算，展示北京时间对照（无后缀按 UTC）', async () => {
    const wrapper = await mountTools(makeRouter(), '/tools?tool=timestamp')
    await textareas(wrapper)[0].setValue('2026-10-30 08:00:00')
    await flushPromises()
    const grid = wrapper.find('.tb-result')
    expect(grid.exists()).toBe(true)
    expect(grid.text()).toContain('2026-10-30 16:00:00') // UTC+8
    expect(grid.text()).toContain('按 UTC 解析')
  })

  it('时间戳：13 位毫秒与非法输入', async () => {
    const wrapper = await mountTools(makeRouter(), '/tools?tool=timestamp')
    await textareas(wrapper)[0].setValue('1793331059000')
    await flushPromises()
    expect(wrapper.find('.tb-result').text()).toContain('毫秒')
    await textareas(wrapper)[0].setValue('hello')
    await flushPromises()
    expect(wrapper.find('.diff-error').text()).toContain('无法识别的时间格式')
  })

  it('时间戳「当前时间」按钮填充毫秒并出结果', async () => {
    const wrapper = await mountTools(makeRouter(), '/tools?tool=timestamp')
    const nowBtn = wrapper.findAll('button').find((b) => b.text() === '当前时间')!
    await nowBtn.trigger('click')
    await flushPromises()
    expect(textareas(wrapper)[0].element.value).toMatch(/^\d{13}$/)
    expect(wrapper.find('.tb-result').exists()).toBe(true)
  })

  it('JWT：合法 token 解出 header/payload 与 exp 状态', async () => {
    const b64url = (o: object): string =>
      btoa(JSON.stringify(o)).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '')
    const token = `${b64url({ alg: 'HS256' })}.${b64url({ sub: 'admin', exp: Math.floor(Date.now() / 1000) + 600 })}.sig`
    const wrapper = await mountTools(makeRouter(), '/tools?tool=jwt')
    await textareas(wrapper)[0].setValue(token)
    await flushPromises()
    expect(wrapper.find('.tb-pre').text()).toContain('"alg": "HS256"')
    const expRow = wrapper.find('.exp-tag')
    expect(expRow.classes()).toContain('is-alive')
    expect(expRow.text()).toContain('分钟')
  })

  it('JWT：过期 token 显示「已过期」；非法输入报错', async () => {
    const b64url = (o: object): string =>
      btoa(JSON.stringify(o)).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '')
    const token = `${b64url({ alg: 'HS256' })}.${b64url({ sub: 'a', exp: 1000 })}.sig`
    const wrapper = await mountTools(makeRouter(), '/tools?tool=jwt')
    await textareas(wrapper)[0].setValue(token)
    await flushPromises()
    expect(wrapper.find('.exp-tag').classes()).toContain('is-expired')
    await textareas(wrapper)[0].setValue('not-a-jwt')
    await flushPromises()
    expect(wrapper.find('.diff-error').text()).toContain('三段')
  })

  it('YAML↔JSON 互转：左框 YAML「转 JSON →」出右框；右框 JSON「← 转 YAML」回左框（tools-two-way-panels）', async () => {
    const wrapper = await mountTools(makeRouter(), '/tools?tool=convert')
    const tas = textareas(wrapper)
    expect(tas).toHaveLength(2)
    await tas[0].setValue('key: value')
    const toJson = wrapper.findAll('.tb-mid .btn').find((b) => b.text() === '转 JSON →')!
    await toJson.trigger('click')
    await flushPromises()
    expect(JSON.parse(tas[1].element.value)).toEqual({ key: 'value' })
    // 反向：右框贴 JSON，「← 转 YAML」读右写左
    await tas[1].setValue('{"k2":"v2"}')
    const toYaml = wrapper.findAll('.tb-mid .btn').find((b) => b.text() === '← 转 YAML')!
    await toYaml.trigger('click')
    await flushPromises()
    expect(tas[0].element.value).toContain('k2: v2')
    // 错误路径：非法 YAML 显示在目标框
    await tas[0].setValue('a: [unclosed')
    await toJson.trigger('click')
    await flushPromises()
    expect(tas[1].element.value).toContain('YAML 解析失败')
  })

  it('URL：左框原文「编码 →」出右框；右框贴编码串「← 解码」回左框（tools-two-way-panels）', async () => {
    const wrapper = await mountTools(makeRouter(), '/tools?tool=url')
    const tas = textareas(wrapper)
    expect(tas).toHaveLength(2)
    await tas[0].setValue('https://example.com?name=张三&age=18')
    const enc = wrapper.findAll('.tb-mid .btn').find((b) => b.text() === '编码 →')!
    await enc.trigger('click')
    await flushPromises()
    expect(tas[1].element.value).toBe('https%3A%2F%2Fexample.com%3Fname%3D%E5%BC%A0%E4%B8%89%26age%3D18')
    await tas[1].setValue('https%3A%2F%2Fexample.com%3Fname%3D%E5%BC%A0%E4%B8%89%26age%3D18')
    const dec = wrapper.findAll('.tb-mid .btn').find((b) => b.text() === '← 解码')!
    await dec.trigger('click')
    await flushPromises()
    expect(tas[0].element.value).toBe('https://example.com?name=张三&age=18')
  })

  it('Base64：左框原文「编码 →」出右框；右框贴编码串「← 解码」回左框（tools-two-way-panels）', async () => {
    const wrapper = await mountTools(makeRouter(), '/tools?tool=base64')
    const tas = textareas(wrapper)
    await tas[0].setValue('Hello World')
    const enc = wrapper.findAll('.tb-mid .btn').find((b) => b.text() === '编码 →')!
    await enc.trigger('click')
    await flushPromises()
    expect(tas[1].element.value).toBe('SGVsbG8gV29ybGQ=')
    await tas[1].setValue('SGVsbG8gV29ybGQ=')
    const dec = wrapper.findAll('.tb-mid .btn').find((b) => b.text() === '← 解码')!
    await dec.trigger('click')
    await flushPromises()
    expect(tas[0].element.value).toBe('Hello World')
  })

  it('深链支持新工具 key（timestamp/jwt/convert）', async () => {
    for (const key of ['timestamp', 'jwt', 'convert']) {
      const wrapper = await mountTools(makeRouter(), `/tools?tool=${key}`)
      expect(wrapper.find('.tb-view').exists()).toBe(true)
    }
  })

  it('文本 Diff：行差异渲染与一致提示', async () => {
    const wrapper = await mountTools(makeRouter(), '/tools?tool=textdiff')
    const tas = textareas(wrapper)
    expect(tas).toHaveLength(2)
    await tas[0].setValue('line1\nline2')
    await tas[1].setValue('line1\nline2-changed')
    const btn = wrapper.findAll('.tb-mid .btn').find((b) => b.text() === '对比')!
    await btn.trigger('click')
    await flushPromises()
    expect(wrapper.find('.diff-result-box').text()).toContain('处差异')
    // 一致
    await tas[1].setValue('line1\nline2')
    await btn.trigger('click')
    await flushPromises()
    expect(wrapper.find('.diff-result-box').text()).toContain('完全一致')
  })

  it('文本 Diff：空输入校验', async () => {
    const wrapper = await mountTools(makeRouter(), '/tools?tool=textdiff')
    const btn = wrapper.findAll('.tb-mid .btn').find((b) => b.text() === '对比')!
    expect(btn.attributes('disabled')).toBeDefined()
  })

  it('IPv4/CIDR：/24 全字段与私网标注', async () => {
    const wrapper = await mountTools(makeRouter(), '/tools?tool=ipcalc')
    await textareas(wrapper)[0].setValue('192.168.1.10/24')
    await flushPromises()
    const grid = wrapper.find('.tb-result')
    expect(grid.text()).toContain('255.255.255.0')
    expect(grid.text()).toContain('192.168.1.1 - 192.168.1.254')
    expect(grid.text()).toContain('254')
    expect(grid.text()).toContain('私网段')
  })

  it('IPv4/CIDR：非法输入报错', async () => {
    const wrapper = await mountTools(makeRouter(), '/tools?tool=ipcalc')
    await textareas(wrapper)[0].setValue('300.1.1.1/24')
    await flushPromises()
    expect(wrapper.find('.diff-error').text()).toContain('IP')
  })

  it('哈希：MD5 输入即算', async () => {
    const wrapper = await mountTools(makeRouter(), '/tools?tool=hash')
    await textareas(wrapper)[0].setValue('abc')
    await flushPromises()
    await new Promise((r) => setTimeout(r, 50))
    await flushPromises()
    const grid = wrapper.find('.tb-result')
    expect(grid.exists()).toBe(true)
    expect(grid.text()).toContain('900150983cd24fb0d6963f7d28e17f72')
  })

  it('哈希：空输入无结果表', async () => {
    const wrapper = await mountTools(makeRouter(), '/tools?tool=hash')
    expect(wrapper.find('.tb-result').exists()).toBe(false)
  })
})

describe('Tools 批 3：文案', () => {
  it('Lua 按钮文案「转换为字符串 →」/「← 转换为函数」（tools-two-way-panels 方向箭头）', async () => {
    const wrapper = await mountTools()
    const texts = wrapper.findAll('.tb-mid .btn').map((b) => b.text())
    expect(texts).toContain('转换为字符串 →')
    expect(texts).toContain('← 转换为函数')
  })

  it('JSON 错误文案含中文修复指引', async () => {
    const { format } = await import('@/utils/tools/json')
    const out = format('{bad')
    expect(out).toContain('JSON 解析失败')
    expect(out).toContain('请检查')
  })

  it('Base64 解码错误文案含常见原因', async () => {
    const { decode } = await import('@/utils/tools/base64')
    expect(decode('not-base64!!')).toContain('常见原因')
  })

  it('diff 对比按钮文案「两边格式化」', async () => {
    const wrapper = await mountTools(makeRouter(), '/tools?tool=diff')
    const texts = wrapper.findAll('.tb-mid .btn').map((b) => b.text())
    expect(texts).toContain('两边格式化')
  })

  it('SM4 恢复默认按钮带用途 tooltip（title 属性）', async () => {
    const wrapper = await mountTools(makeRouter(), '/tools?tool=sm4')
    const resetBtn = wrapper.findAll('button').find((b) => b.text() === '恢复默认')!
    expect(resetBtn.attributes('title')).toContain('Edge 通道默认')
  })
})

describe('Tools Keepalived 配置生成（tools-keepalived-generator）', () => {
  async function mountKa() {
    return mountTools(makeRouter(), '/tools?tool=keepalived')
  }

  function fillSample(wrapper: ReturnType<typeof mount>, vip = '10.128.216.154'): void {
    const inputs = wrapper.findAll('.tb-kaform .a-input')
    ;(inputs[0]!.element as HTMLInputElement).value = vip
    inputs[0]!.trigger('input')
    const ta = wrapper.find('.tb-kaform textarea')
    ;(ta.element as HTMLTextAreaElement).value = '10.128.216.160 ens7\n10.128.216.161 ens7\n10.128.216.162 ens7'
    ta.trigger('input')
  }

  it('深链 ?tool=keepalived 显示工具头', async () => {
    const wrapper = await mountKa()
    expect(wrapper.find('.tb-head').text()).toContain('Keepalived 配置生成')
  })

  it('样例输入：生成 conf / 防火墙 / 手册（关键行断言）', async () => {
    const wrapper = await mountKa()
    fillSample(wrapper)
    await flushPromises()
    const text = wrapper.text()
    expect(text).toContain('router_id EDGE_DNS_1')
    expect(text).toContain('router_id EDGE_DNS_3')
    expect(text).toContain('priority        150           # Edge-1 最高优先级')
    expect(text).toContain('priority        130           # Edge-3 次级优先级')
    expect(text).toContain('10.128.216.154/24 dev ens7 label ens7:vip')
    expect(text).toContain('source address="10.128.216.161" protocol value="vrrp" accept')
    expect(text).toContain('keepalived -t -f /etc/keepalived/keepalived.conf')
    expect(text).toContain('ip addr show ens7:vip')
  })

  it('红字错误（非法 VIP）不生成输出', async () => {
    const wrapper = await mountKa()
    fillSample(wrapper, '999.1.1.1')
    await flushPromises()
    expect(wrapper.find('.diff-error').text()).toContain('合法 IPv4')
    expect(wrapper.find('.tb-pre').exists()).toBe(false)
  })

  it('黄字提醒（异网段）不阻断生成', async () => {
    const wrapper = await mountKa()
    fillSample(wrapper, '10.128.217.154')
    await flushPromises()
    expect(wrapper.find('.tb-warnline').text()).toContain('网段')
    expect(wrapper.find('.tb-pre').exists()).toBe(true)
  })

  it('清空按钮重置全部输入', async () => {
    const wrapper = await mountKa()
    fillSample(wrapper)
    await flushPromises()
    const clearBtn = wrapper.findAll('button').find((b) => b.text() === '清空')!
    await clearBtn.trigger('click')
    await flushPromises()
    const inputs = wrapper.findAll('.tb-kaform .a-input')
    expect((inputs[0]!.element as HTMLInputElement).value).toBe('')
    expect((wrapper.find('.tb-kaform textarea').element as HTMLTextAreaElement).value).toBe('')
    expect(wrapper.find('.tb-pre').exists()).toBe(false)
  })
})

describe('Tools 帮助抽屉（tools-help-drawer）', () => {
  it('工具头部有「帮助」按钮，点击打开抽屉并展示六段文档', async () => {
    const wrapper = await mountTools()
    const helpBtn = wrapper.find('.tb-btn-help')
    expect(helpBtn.exists()).toBe(true)
    expect(helpBtn.text()).toContain('帮助')
    await helpBtn.trigger('click')
    await flushPromises()
    const drawer = wrapper.find('.th-drawer-stub')
    expect(drawer.exists()).toBe(true)
    expect(drawer.text()).toContain('这是什么')
    expect(drawer.text()).toContain('为什么需要它')
    expect(drawer.text()).toContain('什么时候用')
    expect(drawer.text()).toContain('怎么用')
    expect(drawer.text()).toContain('示例')
    expect(drawer.text()).toContain('注意 / 坑')
    // Lua 文档真实内容
    expect(drawer.text()).toContain('pre_functions')
  })

  it('抽屉内容绑定 activeTool：运行态工具切换后文档跟随（组件契约；真机遮罩下经「关闭→切换→重开」呈现）', async () => {
    const wrapper = await mountTools()
    await wrapper.find('.tb-btn-help').trigger('click')
    await flushPromises()
    await navItems(wrapper)[7].trigger('click') // 时间戳转换
    await flushPromises()
    const drawer = wrapper.find('.th-drawer-stub')
    expect(drawer.exists()).toBe(true)
    expect(drawer.text()).toContain('naive UTC')
  })

  it('关闭抽屉回到原工具现场，输入不清空', async () => {
    const wrapper = await mountTools(makeRouter(), '/tools?tool=timestamp')
    await textareas(wrapper)[0].setValue('1793331059')
    await wrapper.find('.tb-btn-help').trigger('click')
    await flushPromises()
    await wrapper.find('.th-close').trigger('click')
    await flushPromises()
    expect(wrapper.find('.th-drawer-stub').exists()).toBe(false)
    // 关闭后仍在时间戳工具，输入保留
    expect(textareas(wrapper)[0].element.value).toBe('1793331059')
    expect(wrapper.find('.tb-result').exists()).toBe(true)
  })
})

describe('Tools SM4 智能解密（sm4-tool-smart-paste）', () => {
  // 2026-12-15 上海局 8111 上游发布真实抓包形态：行首粘 1 个 pcap 记录头字节 + URL-safe 回执
  const GLUED_REQ =
    'qqgZ3t1ktY2jayk7g/IiN6DbYkguesmF3pXnqsxdcSIpT8bM2AQrSEno/BrYUzM/68ar41huIlgSIEqkqYABzEZmlnGo+s3GWeYeEceIZTdqtjqdPijjZUTYqnplOt9MChrevklfQ9w2aW4/6+RcmzQ=='
  const RESP_URLSAFE =
    'MLR50rXhPCkXOvJtSPI2bMtX38XipjwobrVdm2u0Cpk9f1DHUYRmuRlsJmcJxfID4pdvIox9LOT12I9ijA1LR55Eo4uoqzjKY0iJ3esPC9sbPM3dVRfptT_UbrU4T8ieRi_6_SFxDNjOsWvp0POisQLrKvQQtQDYxjpgU3p5nvYSAyqQBGgg82cT27OJ_1oPej2HAqVjcxB9wiuCezw5qnlsN0RWz0bIfoNGrA4M40Me-LNCPiSPmLcBJkLLjU0NWiuYjYwY1Ia1cyD8Kg2Ak2fYeh01UDZgyT9UfmwscByTxbrEScdPGZDjZGX-4Mx0UdduV4_Pw4Mn9uYUasoHGkizTFhfoTxJ9j0xT-b-WppagbJhHUTeBYZB48ozFoxZSLObOsu6_bRgzUdvyt3Hom-dCY5HTsjsTIh7Q4ch3aw'
  const TCPDUMP_TEXT = [
    '08:50:33.763990 eth0  Out IP bogon.50344 > bogon.16620: Flags [P.], seq 1:304, ack 1, length 303',
    '..i...h.PUT /edge/admin/upstreams/42f1e660-658a-4d42-8ac3-73699de2da03 HTTP/1.1',
    'Host: 192.168.63.213:16620',
    'X-API-KEY: f9357106bff442f89d4de7169c37c61e',
    'Content-Length: 172',
    '..i...h.' + GLUED_REQ,
    '08:50:33.807856 eth0  In  IP bogon.16620 > bogon.50344: Flags [P.], length 427',
    'HTTP/1.1 201 Created',
    RESP_URLSAFE,
  ].join('\n')

  async function decryptCipher(wrapper: Awaited<ReturnType<typeof mountTools>>, value: string) {
    const tas = textareas(wrapper)
    await tas[1].setValue(value)
    const decBtn = wrapper.findAll('.tb-mid .btn').find((b) => b.text().includes('解密'))!
    await decBtn.trigger('click')
    await flushPromises()
  }

  it('粘贴整段 tcpdump 输出自动提取并解出 2 条候选（诊断行显示过程）', async () => {
    const wrapper = await mountTools(makeRouter(), '/tools?tool=sm4')
    await decryptCipher(wrapper, TCPDUMP_TEXT)
    const plain = textareas(wrapper)[0].element.value
    expect(plain).toContain('"name": "8111"')
    expect(plain).toContain('"action":"set"')
    const diag = wrapper.find('.sm4-diag')
    expect(diag.exists()).toBe(true)
    expect(diag.classes()).toContain('ok')
    expect(diag.text()).toContain('解密成功 2 条')
    expect(diag.text()).toContain('已扫描 9 行输入')
  })

  it('纯垃圾输入报「未找到有效密文」（诊断行 err）', async () => {
    const wrapper = await mountTools(makeRouter(), '/tools?tool=sm4')
    await decryptCipher(wrapper, '随便一点文字 hello world 这不是密文')
    const diag = wrapper.find('.sm4-diag')
    expect(diag.exists()).toBe(true)
    expect(diag.classes()).toContain('err')
    expect(diag.text()).toContain('未找到有效密文')
    expect(textareas(wrapper)[0].element.value).toBe('')
  })

  it('钥不对诊断行报「密钥不匹配」（干净单行，确定性场景）', async () => {
    const wrapper = await mountTools(makeRouter(), '/tools?tool=sm4')
    const keyInput = wrapper.find('.tb-keyinp')
    await keyInput.setValue('0123456789abcdef')
    // 粘字节+钥错属语义模糊区（报数据不完整+密钥指引）；干净单行的钥错才可确定定性
    await decryptCipher(wrapper, GLUED_REQ.slice(1))
    const diag = wrapper.find('.sm4-diag')
    expect(diag.classes()).toContain('err')
    expect(diag.text()).toContain('密钥不匹配')
  })

  it('工具描述行提示可直接粘贴 tcpdump 输出', async () => {
    const wrapper = await mountTools(makeRouter(), '/tools?tool=sm4')
    expect(wrapper.find('.tb-hint').text()).toContain('tcpdump -A 抓包输出')
  })
})
