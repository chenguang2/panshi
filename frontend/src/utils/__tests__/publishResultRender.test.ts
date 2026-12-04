// proxy-publish-result-render 行为锁（design D3 五形态）：
// 断言从 StreamProxyList/DnsUdpProxyList 逐字迁出的发布结果渲染体——文案含全角字符、
// icon、═══ 长度、块间空行、stdout 空行剔除均须精确一致（改动即行为回归）。
import { describe, it, expect } from 'vitest'
import { renderProxyPublishResult } from '../publishResultRender'
import type { PublishResultData } from '@/composables/useClusterUtils'

function collector() {
  const logs: string[] = []
  const addLog = (text: string) => logs.push(text)
  const progress: { percent: number; status: 'active' | 'success' | 'exception' } = {
    percent: 0,
    status: 'active',
  }
  return { logs, addLog, progress }
}

describe('renderProxyPublishResult（四层/DNS 代理发布结果渲染 · 行为锁）', () => {
  it('头行：状态/消息/版本（缺省占位 -，version 缺失不渲染版本行）', () => {
    const { logs, addLog, progress } = collector()
    renderProxyPublishResult({ status: 'ok', message: '同步完成', version: 3 }, addLog, progress)
    expect(logs[0]).toBe('状态: ok')
    expect(logs[1]).toBe('消息: 同步完成')
    expect(logs).toContain('版本: v3')

    const c2 = collector()
    renderProxyPublishResult({}, c2.addLog, c2.progress)
    expect(c2.logs[0]).toBe('状态: -')
    expect(c2.logs[1]).toBe('消息: -')
    expect(c2.logs.filter((l) => l.startsWith('版本:'))).toHaveLength(0)
  })

  it('节点块：icon / 节点·scope 回退 / 路由标注（经中继·直连）/ 消息·错误 / stdout 多行剔除空行 / 块间空行', () => {
    const { logs, addLog, progress } = collector()
    const data: PublishResultData = {
      status: 'partial',
      results: [
        {
          node: '192.168.0.13',
          status: 'success',
          route: 'relay',
          message: '已同步',
          error: '无',
          stdout: 'line1\n\nline2',
        },
        { scope: 'dns-udp', status: 'skipped' },
        { node: '192.168.0.14', status: 'failed', route: 'direct' },
      ],
    }
    renderProxyPublishResult(data, addLog, progress)
    expect(logs).toContain('══════ 节点同步结果 ══════')
    expect(logs).toContain('✅ 节点: 192.168.0.13（经中继）')
    expect(logs).toContain('   状态: success')
    expect(logs).toContain('   消息: 已同步')
    expect(logs).toContain('   错误: 无')
    expect(logs).toContain('   line1')
    expect(logs).toContain('   line2')
    // stdout 中的空行被剔除：不产生纯空白日志行
    expect(logs).not.toContain('   ')
    expect(logs).toContain('⏭️ 节点: dns-udp')
    expect(logs).toContain('❌ 节点: 192.168.0.14（直连）')
    // 每个节点块后跟一个空行（块间分隔）
    expect(logs.filter((l) => l === '').length).toBeGreaterThanOrEqual(3)
  })

  it('终态 ok：progress 100/success + ✅ 发布成功', () => {
    const { logs, addLog, progress } = collector()
    renderProxyPublishResult({ status: 'ok', results: [] }, addLog, progress)
    expect(logs).toContain('⚠️ 无节点同步结果')
    expect(logs).toContain('✅ 发布成功')
    expect(progress.percent).toBe(100)
    expect(progress.status).toBe('success')
  })

  it('终态 partial：progress 100/exception + ⚠️ 部分节点发布失败', () => {
    const { logs, addLog, progress } = collector()
    renderProxyPublishResult({ status: 'partial' }, addLog, progress)
    expect(logs).toContain('⚠️ 无节点同步结果')
    expect(logs).toContain('⚠️ 部分节点发布失败')
    expect(progress.percent).toBe(100)
    expect(progress.status).toBe('exception')
  })

  it('终态其他（如 error/缺失）：progress 100/exception + ❌ 发布失败', () => {
    const { logs, addLog, progress } = collector()
    renderProxyPublishResult({ status: 'error' }, addLog, progress)
    expect(logs).toContain('❌ 发布失败')
    expect(progress.percent).toBe(100)
    expect(progress.status).toBe('exception')
  })
})
