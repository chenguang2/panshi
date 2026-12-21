/**
 * edge.env 发布前结构校验 —— 单一实现（edge-env-yaml-converge，2026-12-04）。
 * 自 EdgeEnv.vue 的 validateFields 逐字迁出（含全部固定文案）；解析器由 js-yaml 换为仓库
 * 标准 yaml 库（v2.9）。换库透明的行为依据（双库 parity 预检，见变更 tasks 1.1 证据）：
 * ① 真实结构样本 / 锚点别名 / 1.1 标量（yes/0777/日期）双库解析结果逐字一致；
 * ② 坏 YAML / 多文档两库均抛错，catch 返回固定「YAML 格式解析失败」（解析器错误文本不透出）；
 * ③ 唯一分歧点「空串」（js-yaml 抛错 vs yaml@2 返回 null）不可达——空/纯空白在解析前
 *    已被本函数的前置分支拦截为「编辑器内容为空」提示。
 * 行为锁：__tests__/edgeEnvValidate.test.ts 全分支文案断言。
 */
import { parse } from 'yaml'

export function validateEdgeEnvConfig(content: string): string | null {
  if (!content || !content.trim()) {
    return '编辑器内容为空，请先读取节点配置或输入内容'
  }
  try {
    const parsed = parse(content) as Record<string, any> | null
    if (!parsed || typeof parsed !== 'object') return '配置内容格式错误'
    if (!parsed.deploy) return '缺少必填字段: deploy'
    const deploy = parsed.deploy as Record<string, any>
    const http = deploy.http
    if (!http) {
      // 模块级禁用（NOhttp）：HTTP 模块整体关闭时无需 edge/admin 监听
      if (Object.prototype.hasOwnProperty.call(deploy, 'NOhttp')) return null
      return '缺少必填字段: deploy → http'
    }
    const httpObj = http as Record<string, any>
    const edgeDisabled = !httpObj.edge && Object.prototype.hasOwnProperty.call(httpObj, 'NOedge')
    const adminDisabled = !httpObj.admin && Object.prototype.hasOwnProperty.call(httpObj, 'NOadmin')
    const edgeListen = httpObj.edge?.listen
    if (!edgeDisabled && (!Array.isArray(edgeListen) || edgeListen.length === 0))
      return '缺少必填字段或为空: deploy → http → edge → listen'
    const adminListen = httpObj.admin?.listen
    if (!adminDisabled && (!Array.isArray(adminListen) || adminListen.length === 0))
      return '缺少必填字段或为空: deploy → http → admin → listen'
    const checks: Array<['edge' | 'admin', unknown]> = []
    if (!edgeDisabled) checks.push(['edge', edgeListen])
    if (!adminDisabled) checks.push(['admin', adminListen])
    for (const [side, listValue] of checks) {
      if (!Array.isArray(listValue)) continue
      const list = listValue
      for (let i = 0; i < list.length; i++) {
        const entry = list[i] as { addr?: unknown } | string
        const addr = typeof entry === 'string' ? entry : entry?.addr
        if (typeof addr !== 'string' || addr.startsWith('unix:')) continue
        const idx = addr.lastIndexOf(':')
        const port = idx >= 0 ? addr.slice(idx + 1) : ''
        if (!/^\d+$/.test(port) || Number(port) < 1 || Number(port) > 65535)
          return `deploy → http → ${side} → listen 第 ${i + 1} 项端口非法: ${addr}（端口须为 1-65535 的整数）`
      }
    }
  } catch {
    return 'YAML 格式解析失败'
  }
  return null
}
