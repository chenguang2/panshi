// edge-env-yaml-converge 行为锁（design D1/D2）：validateFields 自 EdgeEnv.vue 逐字迁出后的
// 全分支文案断言——含「YAML 格式解析失败」固定 catch（换库透明的行为锚点）与
// 空内容前置分支（parity 预检 ⑤：空串在解析前被拦截，js-yaml/yaml@2 的空串分歧不可达）。
import { describe, it, expect } from 'vitest'
import { validateEdgeEnvConfig } from '../edgeEnvValidate'

/** 真实 edge.env 结构（backend/tests/test_cluster_edge_env.py:81 同款） */
const valid =
  'deploy:\n  prefix: edge\n  http:\n    edge:\n      listen:\n        - addr: 0.0.0.0:9980\n    admin:\n      listen:\n        - addr: 0.0.0.0:9990\n'

describe('validateEdgeEnvConfig（edge.env 发布前校验 · 行为锁）', () => {
  it('真实结构样本 → null', () => {
    expect(validateEdgeEnvConfig(valid)).toBeNull()
  })

  it('空内容/纯空白 → 空内容提示（先于解析，空串分歧不可达）', () => {
    expect(validateEdgeEnvConfig('')).toBe('编辑器内容为空，请先读取节点配置或输入内容')
    expect(validateEdgeEnvConfig('   \n  ')).toBe('编辑器内容为空，请先读取节点配置或输入内容')
  })

  it('缺 deploy → 提示', () => {
    expect(validateEdgeEnvConfig('foo: 1')).toBe('缺少必填字段: deploy')
  })

  it('缺 deploy.http → 提示', () => {
    expect(validateEdgeEnvConfig('deploy:\n  prefix: edge')).toBe('缺少必填字段: deploy → http')
  })

  it('缺 edge.listen（无 edge 节点）→ 提示', () => {
    expect(validateEdgeEnvConfig('deploy:\n  http:\n    admin:\n      listen:\n        - addr: 0.0.0.0:9990')).toBe(
      '缺少必填字段或为空: deploy → http → edge → listen',
    )
  })

  it('edge.listen 为空数组 → 提示', () => {
    expect(
      validateEdgeEnvConfig(
        'deploy:\n  http:\n    edge:\n      listen: []\n    admin:\n      listen:\n        - addr: 0.0.0.0:9990',
      ),
    ).toBe('缺少必填字段或为空: deploy → http → edge → listen')
  })

  it('缺 admin.listen → 提示', () => {
    expect(validateEdgeEnvConfig('deploy:\n  http:\n    edge:\n      listen:\n        - addr: 0.0.0.0:9980')).toBe(
      '缺少必填字段或为空: deploy → http → admin → listen',
    )
  })

  it('端口非法（99999，backend 测试同款）→ 第 N 项文案', () => {
    const bad =
      'deploy:\n  prefix: edge\n  http:\n    edge:\n      listen:\n        - addr: 0.0.0.0:99999\n    admin:\n      listen:\n        - addr: 0.0.0.0:9990\n'
    expect(validateEdgeEnvConfig(bad)).toBe(
      'deploy → http → edge → listen 第 1 项端口非法: 0.0.0.0:99999（端口须为 1-65535 的整数）',
    )
  })

  it('unix: 前缀跳过端口校验', () => {
    const unix =
      'deploy:\n  http:\n    edge:\n      listen:\n        - addr: unix:/tmp/edge.sock\n    admin:\n      listen:\n        - addr: 0.0.0.0:9990\n'
    expect(validateEdgeEnvConfig(unix)).toBeNull()
  })

  it('纯字符串 listen 项：合法端口 → null；非法端口 → 第 N 项文案', () => {
    const strOk =
      'deploy:\n  http:\n    edge:\n      listen:\n        - 0.0.0.0:9980\n    admin:\n      listen:\n        - 0.0.0.0:9990\n'
    expect(validateEdgeEnvConfig(strOk)).toBeNull()
    const strBad =
      'deploy:\n  http:\n    edge:\n      listen:\n        - 0.0.0.0:abc\n    admin:\n      listen:\n        - 0.0.0.0:9990\n'
    expect(validateEdgeEnvConfig(strBad)).toBe(
      'deploy → http → edge → listen 第 1 项端口非法: 0.0.0.0:abc（端口须为 1-65535 的整数）',
    )
  })

  it('根非对象：纯量/注释-only null → 配置内容格式错误；列表根走 deploy 分支（既有怪癖）', () => {
    // 列表根：typeof [] === 'object' 通过守卫 → 落「缺少必填字段: deploy」（原函数既有行为，行为锁如实钉住）
    expect(validateEdgeEnvConfig('- a\n- b')).toBe('缺少必填字段: deploy')
    expect(validateEdgeEnvConfig('just a scalar')).toBe('配置内容格式错误')
    expect(validateEdgeEnvConfig('# only comment')).toBe('配置内容格式错误')
  })

  it('坏 YAML / 多文档 → 固定文案「YAML 格式解析失败」（换库透明的行为锚点）', () => {
    expect(validateEdgeEnvConfig('deploy: [')).toBe('YAML 格式解析失败')
    expect(validateEdgeEnvConfig('a: 1\n---\nb: 2')).toBe('YAML 格式解析失败')
  })
})

describe('validateEdgeEnvConfig 模块级禁用（NO 前缀）', () => {
  it('NOhttp：HTTP 模块禁用时视为合法', () => {
    const c = 'deploy:\n  prefix: edge\n  NOhttp:\n    edge:\n      listen:\n        - addr: 0.0.0.0:16610\n'
    expect(validateEdgeEnvConfig(c)).toBeNull()
  })
  it('NOedge / NOadmin：对应子模块禁用时跳过其监听必填', () => {
    const base =
      'deploy:\n  http:\n    edge:\n      listen:\n        - addr: 0.0.0.0:16610\n    admin:\n      listen:\n        - addr: 0.0.0.0:16620\n'
    const noEdge =
      'deploy:\n  http:\n    NOedge:\n      listen:\n        - addr: 0.0.0.0:16610\n    admin:\n      listen:\n        - addr: 0.0.0.0:16620\n'
    expect(validateEdgeEnvConfig(noEdge)).toBeNull()
    const noAdmin =
      'deploy:\n  http:\n    edge:\n      listen:\n        - addr: 0.0.0.0:16610\n    NOadmin:\n      listen:\n        - addr: 0.0.0.0:16620\n'
    expect(validateEdgeEnvConfig(noAdmin)).toBeNull()
    expect(validateEdgeEnvConfig(base)).toBeNull()
  })
  it('无 NO 标记时缺 edge/admin 仍然报错（不误放行）', () => {
    expect(validateEdgeEnvConfig('deploy:\n  http:\n    admin:\n      listen:\n        - addr: 0.0.0.0:16620\n')).toBe(
      '缺少必填字段或为空: deploy → http → edge → listen',
    )
  })
})
