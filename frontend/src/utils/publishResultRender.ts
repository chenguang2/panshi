/**
 * 代理类（四层代理 / DNS 代理）发布结果渲染器 —— 单一实现（proxy-publish-result-render，2026-12-04）。
 * 从 StreamProxyList / DnsUdpProxyList 两页逐字迁出（迁移前两份 45 行渲染体 diff 为空）；
 * 消费方经 executePublish 的 handleResult 扩展点接入（PublishOptions.handleResult 签名同源）。
 * 文案是行为锁：__tests__/publishResultRender.test.ts 精确断言（含全角字符与 ═══ 长度），
 * 改渲染文案须同步单测并做真机目检；══════ 节点同步结果 ══════ 标记受
 * views/__tests__/publishResultRender.source.test.ts 垄断保护（只允许出现在本文件）。
 */
import { routeLabel } from '@/composables/useClusterUtils'
import type { PublishResultData } from '@/composables/useClusterUtils'

export function renderProxyPublishResult(
  data: PublishResultData,
  addLog: (text: string) => void,
  progress: { percent: number; status: 'active' | 'success' | 'exception' },
): void {
  addLog(`状态: ${data.status || '-'}`)
  addLog(`消息: ${data.message || '-'}`)
  if (data.version !== undefined) addLog(`版本: v${data.version}`)

  if (data.results && data.results.length > 0) {
    addLog('')
    addLog('══════ 节点同步结果 ══════')
    for (const r of data.results) {
      const icon = r.status === 'success' ? '✅' : r.status === 'skipped' ? '⏭️' : '❌'
      const rl = routeLabel(r.route, r)
      addLog(`${icon} 节点: ${r.node || r.scope || '-'}${rl ? `（${rl}）` : ''}`)
      addLog(`   状态: ${r.status}`)
      if (r.message) addLog(`   消息: ${r.message}`)
      if (r.error) addLog(`   错误: ${r.error}`)
      if (r.stdout) {
        for (const line of r.stdout.split('\n')) {
          if (line.trim()) addLog(`   ${line}`)
        }
      }
      addLog('')
    }
  } else {
    addLog('⚠️ 无节点同步结果')
  }

  progress.percent = 100
  if (data.status === 'ok') {
    progress.status = 'success'
    addLog('✅ 发布成功')
  } else if (data.status === 'partial') {
    progress.status = 'exception'
    addLog('⚠️ 部分节点发布失败')
  } else {
    progress.status = 'exception'
    addLog('❌ 发布失败')
  }
}
