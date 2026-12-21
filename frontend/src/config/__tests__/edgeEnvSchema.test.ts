import { describe, expect, it } from 'vitest'
import {
  ALL_EDGE_ENV_FIELDS,
  EDGE_ENV_GROUPS,
  EDGE_ENV_GROUPS_BY_ID,
  fieldPathString,
  validateEdgeEnvField,
} from '../edgeEnvSchema'

describe('edgeEnvSchema', () => {
  it('包含全部 10 个专家分组且 group id 唯一', () => {
    expect(EDGE_ENV_GROUPS.map((g) => g.id)).toEqual([
      'deploy-base',
      'deploy-process',
      'http-global',
      'http-edge',
      'http-admin',
      'http-custom',
      'stream',
      'dns',
      'plugins',
      'edge-top',
    ])
    expect(Object.keys(EDGE_ENV_GROUPS_BY_ID).length).toBe(10)
  })

  it('字段路径唯一，覆盖核心关键项', () => {
    const paths = ALL_EDGE_ENV_FIELDS.map((f) => fieldPathString(f.path))
    expect(new Set(paths).size).toBe(paths.length)
    for (const required of [
      'deploy.http.edge.http2',
      'deploy.dns.resolver',
      'deploy.dns.resolver_timeout',
      'deploy.events.worker_connections',
      'deploy.http.lua.package.lpath',
      'deploy.stream.admin.listen',
      'plugin_attr.log_rotate.enable',
      'plugin_attr.monitor.metric_buckets',
      'plugin_attr.proxy_cache.zones',
      'plugin_attr.security_corerule.rules',
      'plugin_attr.traffic_limit_count.local_ratio',
      'edge.trusted.addrs',
      'edge.admin_key',
      'edge.admin_encrypt_salt',
      'edge.admin_decrypt_salt',
    ]) {
      expect(paths, `缺少字段 ${required}`).toContain(required)
    }
  })

  it('每个字段带 label / type / group 且 group 归属正确', () => {
    for (const g of EDGE_ENV_GROUPS) {
      expect(g.fields.length).toBeGreaterThan(0)
      for (const f of g.fields) {
        expect(f.label).toBeTruthy()
        expect(f.type).toBeTruthy()
        expect(f.group).toBe(g.id)
      }
    }
  })

  it('敏感标记只落 edge 安全项', () => {
    const sensitive = ALL_EDGE_ENV_FIELDS.filter((f) => f.sensitive).map((f) => fieldPathString(f.path))
    expect(sensitive).toEqual(['edge.admin_key', 'edge.admin_encrypt_salt', 'edge.admin_decrypt_salt'])
  })

  it('校验函数：整数/非负整数/正数/枚举', () => {
    const get = (p: string) => ALL_EDGE_ENV_FIELDS.find((f) => fieldPathString(f.path) === p)!
    expect(validateEdgeEnvField(get('deploy.worker_rlimit_nofile'), '65535')).toBeNull()
    expect(validateEdgeEnvField(get('deploy.worker_rlimit_nofile'), 'abc')).toContain('非负整数')
    expect(validateEdgeEnvField(get('deploy.http.edge.http2'), 'on')).toBeNull()
    expect(validateEdgeEnvField(get('deploy.http.edge.http2'), 'yes')).toContain('on / off')
    expect(validateEdgeEnvField(get('deploy.error_log_level'), 'warn')).toBeNull()
    expect(validateEdgeEnvField(get('deploy.error_log_level'), 'verbose')).toContain('可选值')
    expect(validateEdgeEnvField(get('plugin_attr.traffic_limit_count.local_ratio'), '1.5')).toBeNull()
    expect(validateEdgeEnvField(get('plugin_attr.traffic_limit_count.local_ratio'), '0')).toContain('大于 0')
    expect(validateEdgeEnvField(get('plugin_attr.log_rotate.interval'), '1mon')).toBeNull()
    expect(validateEdgeEnvField(get('plugin_attr.log_rotate.interval'), '2h')).toContain('可选值')
  })
})
