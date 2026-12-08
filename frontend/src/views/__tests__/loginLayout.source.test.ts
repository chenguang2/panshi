import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'

// 登录双布局守卫（login-layout-variants）：配置键、后端白名单、前端分支三面接线。
const root = process.cwd()
const read = (rel: string) => readFileSync(resolve(root, rel), 'utf-8')

describe('login-layout-variants 接线守卫', () => {
  it('features.yaml：appearance 区 login_layout + login_features 在案（同居 appearance）', () => {
    const yaml = read('../backend/features.yaml')
    const ap = /appearance:[\s\S]*?(?=\n[a-z#]|$)/.exec(yaml)
    expect(ap, 'appearance 区存在').toBeTruthy()
    expect(ap![0]).toMatch(/login_layout/)
    expect(ap![0]).toContain('login_features')
  })

  it('后端 features.py：两键入 appearance 白名单 + login_layout 枚举 classic/split（login_features 不在 branding）', () => {
    const py = read('../backend/app/core/features.py')
    expect(py).toContain('"login_layout"')
    expect(py).toContain('"login_features"')
    expect(py).toMatch(/frozenset\(\{"classic", "split"\}\)/)
    const brandingKeys = /KNOWN_BRANDING_KEYS[^}]+\}/.exec(py)
    expect(brandingKeys![0]).not.toContain('login_features')
  })

  it('store：loginLayout 回落 classic + loginFeatures 走 appearance（normalize 单点）', () => {
    const store = read('src/stores/features.ts')
    expect(store).toContain("login_layout: 'classic'")
    expect(store).toMatch(/normalizeLoginFeatures\(a\.login_features\)/)
    expect(store).not.toMatch(/normalizeLoginFeatures\(b\.login_features\)/)
    const util = read('src/utils/loginFeatures.ts')
    expect(util).toContain('DEFAULT_LOGIN_FEATURES')
    expect(util).toContain('多集群统一纳管')
  })

  it('Login.vue：双分支标记在案（[classic-layout] / [split-layout]），认证契约成对', () => {
    const src = read('src/views/Login.vue')
    expect(src).toContain('[classic-layout]')
    expect(src).toContain('[split-layout]')
    expect(src.match(/id="username"/g)?.length).toBe(2)
    expect(src).toContain('ForceChangePasswordDialog')
  })
})
