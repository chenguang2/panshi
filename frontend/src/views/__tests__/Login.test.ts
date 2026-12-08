import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { mount } from '@vue/test-utils'
import { nextTick } from 'vue'
import { createPinia, setActivePinia } from 'pinia'
import Login from '../Login.vue'
import { useFeaturesStore } from '@/stores/features'

// 模块级 spy：组件内 useRouter() 与测试断言共享同一实例
const routerPush = vi.fn()

vi.mock('vue-router', async (importOriginal) => {
  const actual = await importOriginal<typeof import('vue-router')>()
  return {
    ...actual,
    useRouter: () => ({ push: routerPush, replace: vi.fn(), currentRoute: { value: { query: {} } } }),
    useRoute: () => ({ query: {} }),
  }
})

// api mock：真实 auth store 走 api.post（登录流程在 api 层驱动）
vi.mock('@/api', () => ({
  default: { post: vi.fn() },
}))

import api from '@/api'

const loginStubs = {
  'a-form': { template: '<form><slot /></form>' },
  'a-form-item': { template: '<div><slot /></div>' },
  'a-input': { template: '<input v-bind="$attrs" />' },
  'a-input-password': { template: '<input type="password" v-bind="$attrs" />' },
  'a-button': { template: '<button v-bind="$attrs"><slot /></button>' },
  'a-checkbox': { template: '<label><input type="checkbox" /><slot /></label>' },
}

const mockStorage: Record<string, string> = {}

describe('Login.vue', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.stubGlobal('localStorage', {
      getItem: (key: string) => mockStorage[key] ?? null,
      setItem: (key: string, value: string) => {
        mockStorage[key] = value
      },
      removeItem: (key: string) => {
        delete mockStorage[key]
      },
      clear: () => {
        Object.keys(mockStorage).forEach((k) => delete mockStorage[k])
      },
      get length() {
        return Object.keys(mockStorage).length
      },
      key: (i: number) => Object.keys(mockStorage)[i] ?? null,
    })
  })

  it('renders brand section', () => {
    const wrapper = mount(Login, {
      global: { stubs: loginStubs },
    })
    expect(wrapper.text()).toContain('磐')
    expect(wrapper.text()).toContain('磐石 Gateway')
  })

  it('renders username and password inputs', () => {
    const wrapper = mount(Login, {
      global: { stubs: loginStubs },
    })
    expect(wrapper.find('#username').exists()).toBe(true)
    expect(wrapper.find('#password').exists()).toBe(true)
  })

  it('renders login button', () => {
    const wrapper = mount(Login, {
      global: { stubs: loginStubs },
    })
    expect(wrapper.find('button[type=submit]').exists()).toBe(true)
    expect(wrapper.text()).toMatch(/登\s*录/)
  })
})

describe('Login.vue 忘记密码链接（L 批次遗留缺陷：死锚点无响应）', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  afterEach(() => {
    // showOverlayModal 渲染进 document.body，用例间清场
    document.body.innerHTML = ''
  })

  it('点击「忘记密码？」弹出管理员重置提示，不跳页不加 #', async () => {
    const wrapper = mount(Login, {
      global: { stubs: loginStubs },
      attachTo: document.body,
    })
    const link = wrapper.find('.forgot-link')
    expect(link.exists()).toBe(true)
    expect(link.attributes('href')).toBe('#') // 链接形态保留

    await link.trigger('click')

    // 弹窗渲染在 body 上的 modal-overlay 中
    const overlay = document.querySelector('.modal-overlay')
    expect(overlay, '点击后应出现 modal-overlay 弹窗').toBeTruthy()
    const modalText = overlay!.textContent || ''
    expect(modalText).toContain('忘记密码')
    expect(modalText).toContain('请联系系统管理员')
    expect(modalText).toContain('系统管理 → 用户管理')

    // preventDefault：可取消 click 事件被阻止默认行为（真实浏览器中即不会因 href="#" 跳#锚）
    const evt = new Event('click', { bubbles: true, cancelable: true })
    link.element.dispatchEvent(evt)
    await nextTick()
    expect(evt.defaultPrevented).toBe(true)

    wrapper.unmount()
  })
})

describe('Login.vue 品牌配置化（branding-configuration）', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  it('未加载/未配置时展示内置默认值（页脚 = product_name + 空格 + version）', () => {
    const wrapper = mount(Login, { global: { stubs: loginStubs } })
    expect(wrapper.find('.login-brand-name').text()).toBe('磐石 Gateway')
    expect(wrapper.find('.login-footer-version').text()).toBe('Panshi Gateway Admin v1.0')
  })

  it('branding 配置值驱动主品牌与页脚（features.yaml 命名空间透出）', async () => {
    useFeaturesStore().$patch({
      branding: {
        system_name: '星门',
        brand_name: '星门 Gateway',
        product_name: 'Xingmen Gateway Admin',
        version: 'v2.1',
      },
    })
    const wrapper = mount(Login, { global: { stubs: loginStubs } })
    expect(wrapper.find('.login-brand-name').text()).toBe('星门 Gateway')
    expect(wrapper.find('.login-footer-version').text()).toBe('Xingmen Gateway Admin v2.1')
  })
})

describe('Login.vue 默认口令守卫：强制改密分支（default-password-guard-switch）', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.mocked(api.post).mockReset()
    localStorage.clear()
  })

  afterEach(() => {
    document.body.innerHTML = ''
  })

  // 与 loginStubs 同款原子件，但补 v-model 接线（setValue 依赖 update:modelValue 回流）
  const wiredStubs = {
    ...loginStubs,
    'a-input': {
      props: ['value'],
      emits: ['update:value'],
      template: '<input :value="value" @input="$emit(\'update:value\', $event.target.value)" />',
    },
    'a-input-password': {
      props: ['value'],
      emits: ['update:value'],
      template: '<input type="password" :value="value" @input="$emit(\'update:value\', $event.target.value)" />',
    },
    ForceChangePasswordDialog: {
      name: 'ForceChangePasswordDialog',
      props: ['open', 'tip'],
      template: '<div v-if="open" class="force-dialog-stub">{{ tip }}</div>',
    },
  }

  const loginData = (extra: Record<string, unknown> = {}) => ({
    access_token: 'tok-old',
    token_type: 'Bearer',
    user: { id: 1, username: 'admin', role: 'admin', status: 1 },
    permissions: [],
    ...extra,
  })

  async function submitLogin(extra: Record<string, unknown> = {}) {
    vi.mocked(api.post).mockResolvedValue({ data: loginData(extra) })
    const wrapper = mount(Login, { global: { stubs: wiredStubs } })
    await wrapper.find('#username').setValue('admin')
    await wrapper.find('#password').setValue('panshi123')
    await wrapper.find('form').trigger('submit')
    await nextTick()
    await nextTick()
    return wrapper
  }

  it('must_change_password=true：不跳转，挂出不可跳过的强制改密弹窗', async () => {
    const wrapper = await submitLogin({ must_change_password: true })
    expect(routerPush).not.toHaveBeenCalled()
    expect(wrapper.find('.force-dialog-stub').exists()).toBe(true)
    expect(wrapper.find('.force-dialog-stub').text()).toContain('默认口令')
    wrapper.unmount()
  })

  it('must_change_password 缺省（false）：直接跳转首页', async () => {
    const wrapper = await submitLogin()
    expect(routerPush).toHaveBeenCalledWith('/')
    expect(wrapper.find('.force-dialog-stub').exists()).toBe(false)
    wrapper.unmount()
  })

  it('改密成功回调：applySession 换发 token 后跳转首页', async () => {
    const wrapper = await submitLogin({ must_change_password: true })
    const stub = wrapper.findComponent({ name: 'ForceChangePasswordDialog' })
    expect(stub.exists()).toBe(true)
    stub.vm.$emit('success', {
      access_token: 'tok-new',
      token_type: 'Bearer',
      user: { id: 1, username: 'admin', role: 'admin', status: 1 },
      permissions: [],
    })
    await nextTick()
    expect(localStorage.getItem('token')).toBe('tok-new')
    expect(routerPush).toHaveBeenCalledWith('/')
    wrapper.unmount()
  })
})

// ── 表现层契约（frontend-page-skeleton-modernization D2）──
describe('Login.vue 表现层（批次④重建）', () => {
  it('装饰元素按分支：classic 恢复 Bearer 点行（原版精修），split 分支无装饰（login-layout-variants D4）', () => {
    const src = readFileSync(resolve(process.cwd(), 'src/views/Login.vue'), 'utf-8')
    expect(src).toContain('login-token-hint')
    // split 布局段（[split-layout] 标记起、至 </template> 止——排除 style 块类名）不得出现 Bearer 装饰
    const start = src.indexOf('[split-layout]')
    expect(start, 'split 分支标记存在').toBeGreaterThan(-1)
    const seg = src.slice(start, src.indexOf('</template>', start))
    expect(seg).not.toContain('Bearer')
    expect(seg).not.toContain('token-dot')
  })

  it('聚焦光晕与 40px 输入形态存在（split 分支 sp-input-wrap：accent 边框 + 3px accent-bg 光晕）', () => {
    const src = readFileSync(resolve(process.cwd(), 'src/views/Login.vue'), 'utf-8')
    expect(src).toMatch(/\.sp-input-wrap:focus-within/)
    expect(src).toMatch(/box-shadow: 0 0 0 3px var\(--accent-bg\)/)
    expect(src).toMatch(/height: 40px/)
  })

  it('认证契约仍在：#username/#password id + 强制改密弹窗挂载点', () => {
    const src = readFileSync(resolve(process.cwd(), 'src/views/Login.vue'), 'utf-8')
    expect(src).toContain('id="username"')
    expect(src).toContain('id="password"')
    expect(src).toContain('ForceChangePasswordDialog')
  })
})

// ── 双布局渲染（login-layout-variants）──
describe('Login.vue 双布局（login-layout-variants）', () => {
  function mountLogin() {
    return mount(Login, { global: { stubs: loginStubs } })
  }

  it('默认 classic：原版精修单卡（Bearer 点行 + 品牌分隔线 + 渐变按钮）', () => {
    setActivePinia(createPinia())
    const wrapper = mountLogin()
    expect(wrapper.find('.login-classic').exists()).toBe(true)
    expect(wrapper.find('.login-token-hint').exists()).toBe(true)
    expect(wrapper.find('.login-divider').exists()).toBe(true)
    expect(wrapper.find('.login-split').exists()).toBe(false)
    wrapper.unmount()
  })

  it('split：分屏叙事（左品牌面消费 loginFeatures 内置三条 + 右表单），无 Bearer 装饰', () => {
    setActivePinia(createPinia())
    const store = useFeaturesStore()
    store.appearance.login_layout = 'split'
    const wrapper = mountLogin()
    expect(wrapper.find('.login-split').exists()).toBe(true)
    expect(wrapper.find('.split-left').exists()).toBe(true)
    expect(wrapper.findAll('.split-feat .f').length).toBe(3)
    expect(wrapper.find('.login-token-hint').exists()).toBe(false)
    expect(wrapper.find('#username').exists()).toBe(true)
    wrapper.unmount()
  })

  it('split：login_features 自定义透传（配置两条 → 渲染两条）', () => {
    setActivePinia(createPinia())
    const store = useFeaturesStore()
    store.appearance.login_layout = 'split'
    store.appearance.login_features = [{ icon: 'A', title: '能力一', desc: '描述一' }, { title: '能力二' }]
    const wrapper = mountLogin()
    const items = wrapper.findAll('.split-feat .f')
    expect(items.length).toBe(2)
    expect(items[0].text()).toContain('能力一')
    wrapper.unmount()
  })

  it('两布局共享认证契约：#username/#password id 与强制改密弹窗挂载点恒在', () => {
    const src = readFileSync(resolve(process.cwd(), 'src/views/Login.vue'), 'utf-8')
    expect(src.match(/id="username"/g)?.length).toBe(2)
    expect(src.match(/id="password"/g)?.length).toBe(2)
    expect(src).toContain('ForceChangePasswordDialog')
  })
})
