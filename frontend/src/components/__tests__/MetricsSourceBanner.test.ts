import { describe, it, expect, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import MetricsSourceBanner from '../MetricsSourceBanner.vue'

vi.mock('vue-router', async (importOriginal) => {
  const actual = await importOriginal<typeof import('vue-router')>()
  return { ...actual, RouterLink: { template: '<a><slot /></a>', props: ['to'] } }
})

describe('MetricsSourceBanner.vue', () => {
  it('hidden when sourceOk is null (summary itself failed)', () => {
    const wrapper = mount(MetricsSourceBanner, { props: { sourceOk: null } })
    expect(wrapper.find('.ck-source-banner').exists()).toBe(false)
  })

  it('hidden when sourceOk is true', () => {
    const wrapper = mount(MetricsSourceBanner, { props: { sourceOk: true } })
    expect(wrapper.find('.ck-source-banner').exists()).toBe(false)
  })

  it('visible with target and config link when sourceOk is false', () => {
    const wrapper = mount(MetricsSourceBanner, { props: { sourceOk: false, target: '192.168.100.42:9000' } })
    const banner = wrapper.find('.ck-source-banner')
    expect(banner.exists()).toBe(true)
    expect(banner.text()).toContain('指标数据源不可用')
    expect(banner.text()).toContain('192.168.100.42:9000')
    expect(banner.text()).toContain('查看 ClickHouse 配置')
  })

  it('visible without target segment when target empty', () => {
    const wrapper = mount(MetricsSourceBanner, { props: { sourceOk: false } })
    expect(wrapper.find('.ck-source-banner').text()).not.toContain('（')
  })
})

describe('MetricsSourceBanner.vue 错误文案区分（clickhouse-test-diagnostics）', () => {
  it('sourceErrorKind=query 时显示指标查询失败与原因，不显示无法连接', () => {
    const wrapper = mount(MetricsSourceBanner, {
      props: {
        sourceOk: false,
        target: '192.168.61.22:9000',
        sourceError: "Code: 60. DB::Exception: Unknown table expression identifier 'otel_metrics_sum'",
        sourceErrorKind: 'query',
      },
    })
    const text = wrapper.find('.ck-source-banner').text()
    expect(text).toContain('指标查询失败')
    expect(text).toContain('Code: 60')
    expect(text).toContain('192.168.61.22:9000')
    expect(text).not.toContain('无法连接 ClickHouse')
    expect(text).toContain('查看 ClickHouse 配置')
  })

  it('sourceErrorKind=connect 时沿用无法连接文案', () => {
    const wrapper = mount(MetricsSourceBanner, {
      props: {
        sourceOk: false,
        target: '192.168.61.22:9000',
        sourceError: 'Connection refused',
        sourceErrorKind: 'connect',
      },
    })
    const text = wrapper.find('.ck-source-banner').text()
    expect(text).toContain('无法连接 ClickHouse')
    expect(text).not.toContain('指标查询失败')
  })

  it('sourceErrorKind=query 且 error 为空时使用兜底文案', () => {
    const wrapper = mount(MetricsSourceBanner, {
      props: { sourceOk: false, sourceErrorKind: 'query', sourceError: null },
    })
    expect(wrapper.find('.ck-source-banner').text()).toContain('ClickHouse 查询报错')
  })
})
