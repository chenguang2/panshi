import { describe, expect, it } from 'vitest'
import {
  addListenEntry,
  addObjectListItem,
  addStringListItem,
  addPluginEntry,
  collectUnknownEdgeEnvPaths,
  removeEdgeEnvKey,
  removeObjectListItem,
  removeStringListItem,
  setEdgeEnvValue,
  setObjectListItemField,
  setStringListItem,
  addLogRotateLog,
  addTrustedAddr,
  ensureLogRotate,
  removeLogRotateLog,
  removeTrustedAddr,
  renameLogRotateLog,
  setLogRotateField,
  setLogRotateLogField,
  setTrustedAddr,
  alignAdminBodyLimit,
  parseEdgeEnvStructure,
  removeListenEntry,
  removePluginEntry,
  renamePluginEntry,
  setAdminBodyLimit,
  setListenAddr,
  setListenFlag,
  setPluginEnabled,
  getEdgeEnvModuleState,
  setEdgeEnvModuleEnabled,
} from '../edgeEnvStructure'

const SAMPLE = `# 顶部注释：保持原样
deploy:
  prefix: edge
  path: /work/jboss/uapm/uap-edge
  http:
    edge:
      listen:
        - addr: 0.0.0.0:16610
        - addr: 0.0.0.0:50000
          ssl: true   # HTTPS 端口
    admin:
      listen:
        - addr: 0.0.0.0:16620
      client_max_body_size: 16m   # 管理面上限
  stream:
    edge:
      listen:
        - addr: 0.0.0.0:53
          udp: true
        - addr: 0.0.0.0:8880
ex_plugins:
  plugin_demo: false
  gmssl: true  # 国密
ex_stream_plugins:
  plugin_demo: false
  dns_upstream: true
  dns_upstream-ww: true
unknown_section:
  keep: me
# 尾部注释
`

describe('parseEdgeEnvStructure', () => {
  it('解析出 HTTP/管理面/四层监听、上限与插件顺序', () => {
    const s = parseEdgeEnvStructure(SAMPLE)
    expect(s).not.toBeNull()
    expect(s!.httpEdge.map((x) => x.addr)).toEqual(['0.0.0.0:16610', '0.0.0.0:50000'])
    expect(s!.httpEdge[1].ssl).toBe(true)
    expect(s!.httpEdge[0].ssl).toBe(false)
    expect(s!.httpAdmin.map((x) => x.addr)).toEqual(['0.0.0.0:16620'])
    expect(s!.streamEdge.map((x) => x.addr)).toEqual(['0.0.0.0:53', '0.0.0.0:8880'])
    expect(s!.streamEdge[0].udp).toBe(true)
    expect(s!.streamEdge[1].udp).toBe(false)
    expect(s!.adminLimit).toBe('16m')
    expect(s!.httpPlugins).toEqual([
      { name: 'plugin_demo', enabled: false, rawKind: 'boolean' },
      { name: 'gmssl', enabled: true, rawKind: 'boolean' },
    ])
    expect(s!.streamPlugins.map((p) => p.name)).toEqual(['plugin_demo', 'dns_upstream', 'dns_upstream-ww'])
    expect(s!.streamPlugins.every((p, i) => p.enabled === i > 0)).toBe(true)
  })

  it('解析 deploy.stream.admin.listen（对象数组 / 字符串 / 缺省）为 streamAdmin 监听列表', () => {
    const base =
      'deploy:\n  http:\n    edge:\n      listen:\n        - addr: 0.0.0.0:16610\n    admin:\n      listen:\n        - addr: 0.0.0.0:16620\n  stream:\n    edge:\n      listen:\n        - addr: 0.0.0.0:8880\n'
    // 对象数组形态（真实节点形态：监控 unix socket）
    const withObj = parseEdgeEnvStructure(
      base + '    admin:\n      listen:\n        - addr: unix:conf/edge_stream_monitor.sock\n',
    )
    expect(withObj).not.toBeNull()
    expect(withObj!.streamAdmin.map((x) => x.addr)).toEqual(['unix:conf/edge_stream_monitor.sock'])
    // 字符串形态（Edge 默认写法）按单条监听兼容
    const withStr = parseEdgeEnvStructure(base + '    admin:\n      listen: unix:logs/edge_stream_monitor.sock\n')
    expect(withStr).not.toBeNull()
    expect(withStr!.streamAdmin.map((x) => x.addr)).toEqual(['unix:logs/edge_stream_monitor.sock'])
    // 缺省为空
    expect(parseEdgeEnvStructure(base)!.streamAdmin).toEqual([])
  })

  it('接受字符串型监听项，缺失 stream/插件时返回空列表', () => {
    const content =
      'deploy:\n  http:\n    edge:\n      listen:\n        - 0.0.0.0:16610\n    admin:\n      listen:\n        - addr: 0.0.0.0:16620\n'
    const s = parseEdgeEnvStructure(content)
    expect(s).not.toBeNull()
    expect(s!.httpEdge[0]).toEqual({ addr: '0.0.0.0:16610', ssl: false, udp: false })
    expect(s!.streamEdge).toEqual([])
    expect(s!.adminLimit).toBeNull()
    expect(s!.httpPlugins).toEqual([])
  })

  it('坏 YAML 或缺必需结构返回 null', () => {
    expect(parseEdgeEnvStructure('deploy: [unclosed')).toBeNull()
    expect(parseEdgeEnvStructure('foo: 1')).toBeNull()
    expect(parseEdgeEnvStructure('deploy:\n  http:\n    edge:\n      listen:\n        - addr: 1\n')).toBeNull()
    expect(parseEdgeEnvStructure('')).toBeNull()
  })
})

describe('文本级上限编辑', () => {
  it('替换 admin 上限仅改值，保留注释、缩进与其余行', () => {
    const out = setAdminBodyLimit(SAMPLE, '132m')
    expect(out).toContain('      client_max_body_size: 132m   # 管理面上限')
    expect(out).toContain('        - addr: 0.0.0.0:50000\n          ssl: true   # HTTPS 端口')
    expect(out).toContain('# 顶部注释：保持原样')
    expect(out).toContain('unknown_section:\n  keep: me\n# 尾部注释\n')
    expect(out.replace('132m', '16m')).toBe(SAMPLE)
  })

  it('admin 段缺失该键时按 admin 块子缩进补写，其余逐字不变', () => {
    const noLimit = SAMPLE.replace('      client_max_body_size: 16m   # 管理面上限\n', '')
    const out = setAdminBodyLimit(noLimit, '32m')
    expect(out).toContain('    admin:\n      client_max_body_size: 32m\n      listen:')
    expect(out.replace('      client_max_body_size: 32m\n', '')).toBe(noLimit)
  })

  it('alignAdminBodyLimit 写入平台值并以 m 为单位', () => {
    expect(alignAdminBodyLimit(SAMPLE, 132)).toContain('client_max_body_size: 132m   # 管理面上限')
  })

  it('无法定位 admin 块时原样返回', () => {
    const c = 'foo: bar\n'
    expect(setAdminBodyLimit(c, '32m')).toBe(c)
    expect(alignAdminBodyLimit(c, 32)).toBe(c)
  })
})

describe('文本级监听列表编辑', () => {
  it('setListenAddr 修改指定监听项地址，保留注释与结尾换行', () => {
    const out = setListenAddr(SAMPLE, 'httpEdge', 1, '0.0.0.0:5443')
    expect(out).toContain('        - addr: 0.0.0.0:5443\n          ssl: true   # HTTPS 端口')
    expect(out.replace('0.0.0.0:5443', '0.0.0.0:50000')).toBe(SAMPLE)
    // 越界/无效 target 原样
    expect(setListenAddr(SAMPLE, 'httpEdge', 9, '1.1.1.1:1')).toBe(SAMPLE)
    expect(setListenAddr(SAMPLE, 'httpAdmin', 0, '0.0.0.0:16621')).toContain('        - addr: 0.0.0.0:16621')
  })

  it('setListenFlag 修改已有开关并保留行内注释', () => {
    const off = setListenFlag(SAMPLE, 'httpEdge', 1, 'ssl', false)
    expect(off).toContain('          ssl: false   # HTTPS 端口')
    const on = setListenFlag(off, 'httpEdge', 1, 'ssl', true)
    expect(on).toContain('          ssl: true   # HTTPS 端口')
    expect(on).toBe(SAMPLE)
  })

  it('setListenFlag 项内没有该键时按子缩进插入', () => {
    const withSsl = setListenFlag(SAMPLE, 'httpEdge', 0, 'ssl', true)
    expect(withSsl).toContain('        - addr: 0.0.0.0:16610\n          ssl: true\n        - addr: 0.0.0.0:50000')
    const withUdp = setListenFlag(SAMPLE, 'streamEdge', 1, 'udp', true)
    expect(withUdp).toContain('        - addr: 0.0.0.0:8880\n          udp: true')
    // 关闭且原本无该键：不变
    expect(setListenFlag(SAMPLE, 'httpEdge', 0, 'ssl', false)).toBe(SAMPLE)
  })

  it('addListenEntry 在 listen 块末尾插入新项，保持块外内容不变', () => {
    const out = addListenEntry(SAMPLE, 'httpEdge', '0.0.0.0:8443')
    expect(out).toContain('          ssl: true   # HTTPS 端口\n        - addr: 0.0.0.0:8443\n    admin:')
    expect(out.replace('        - addr: 0.0.0.0:8443\n', '')).toBe(SAMPLE)
    const outStream = addListenEntry(SAMPLE, 'streamEdge', '0.0.0.0:8881')
    expect(outStream).toContain('        - addr: 0.0.0.0:8880\n        - addr: 0.0.0.0:8881\nex_plugins:')
  })

  it('removeListenEntry 仅删除目标监听项', () => {
    const out = removeListenEntry(SAMPLE, 'httpEdge', 1)
    expect(out).not.toContain('0.0.0.0:50000')
    expect(out).not.toContain('ssl: true   # HTTPS 端口')
    expect(out).toContain('        - addr: 0.0.0.0:16610\n    admin:')
    expect(out).toContain('unknown_section:\n  keep: me\n# 尾部注释\n')
    expect(removeListenEntry(SAMPLE, 'httpEdge', 5)).toBe(SAMPLE)
  })

  it('保留 CRLF 与文件末尾有无换行', () => {
    const crlf = SAMPLE.replace(/\n/g, '\r\n')
    const out = setAdminBodyLimit(crlf, '32m')
    expect(out).toContain('client_max_body_size: 32m   # 管理面上限\r\n')
    expect(out.endsWith('unknown_section:\r\n  keep: me\r\n# 尾部注释\r\n')).toBe(true)
    const noTrailing = SAMPLE.replace(/\n$/, '')
    expect(setAdminBodyLimit(noTrailing, '32m').endsWith('# 尾部注释')).toBe(true)
  })
})

describe('文本级插件开关编辑', () => {
  it('更新 ex_plugins / ex_stream_plugins 开关，保留注释与其它行', () => {
    const out = setPluginEnabled(SAMPLE, 'ex_plugins', 'gmssl', false)
    expect(out).toContain('  gmssl: false  # 国密')
    const out2 = setPluginEnabled(SAMPLE, 'ex_stream_plugins', 'dns_upstream-ww', false)
    expect(out2).toContain('  dns_upstream-ww: false')
    expect(out2).toContain('  dns_upstream: true')
    expect(out2.replace('  dns_upstream-ww: false', '  dns_upstream-ww: true')).toBe(SAMPLE)
  })

  it('分组或插件不存在时原样返回', () => {
    expect(setPluginEnabled(SAMPLE, 'ex_plugins', 'missing', true)).toBe(SAMPLE)
    expect(setPluginEnabled('deploy: {}\n', 'ex_plugins', 'gmssl', true)).toBe('deploy: {}\n')
  })
})

const EXTRA_SAMPLE = `${SAMPLE}
plugin_attr:
  log_rotate:
    interval: 1h
    rotate: 6
    compress: true
    compress_delay: true
    logs:
      logs/process.log:
        interval: 1d
        rotate: 30
  other_plugin:
    keep: me

edge:
  trusted:
    addrs:
      - 0.0.0.0/0
      - 10.0.0.0/8
  other_edge_opt: keep
`

describe('plugin_attr.log_rotate 与 edge.trusted.addrs 解析', () => {
  it('解析日志轮转全局与按日志覆盖、受信地址', () => {
    const s = parseEdgeEnvStructure(EXTRA_SAMPLE)
    expect(s).not.toBeNull()
    expect(s!.logRotate).toEqual({
      enable: true,
      interval: '1h',
      rotate: '6',
      compress: true,
      compressDelay: true,
      logs: [
        {
          path: 'logs/process.log',
          enable: true,
          interval: '1d',
          rotate: '30',
          compress: true,
          compressDelay: true,
        },
      ],
    })
    expect(s!.trustedAddrs).toEqual(['0.0.0.0/0', '10.0.0.0/8'])
  })

  it('未配置时返回 null / 空数组', () => {
    const s = parseEdgeEnvStructure(SAMPLE)
    expect(s!.logRotate).toBeNull()
    expect(s!.trustedAddrs).toEqual([])
  })
})

describe('文本级日志轮转编辑', () => {
  it('ensureLogRotate 在无 plugin_attr 时追加完整默认块并保留原有内容', () => {
    const out = ensureLogRotate(SAMPLE)
    expect(out).toContain(
      'plugin_attr:\n  log_rotate:\n    enable: true\n    interval: 1h\n    rotate: 6\n    compress: true\n    compress_delay: true\n',
    )
    expect(out.startsWith(SAMPLE.trimEnd())).toBe(true)
    // 再次 ensure 不重复
    expect(ensureLogRotate(out)).toBe(out)
  })

  it('已有 plugin_attr 其他属性时在其下补 log_rotate，不破坏 other_plugin', () => {
    const content = 'plugin_attr:\n  other_plugin:\n    keep: me\n'
    const out = ensureLogRotate(content)
    expect(out).toContain('  other_plugin:\n    keep: me\n  log_rotate:\n    enable: true\n    interval: 1h')
    expect(out.match(/plugin_attr:/g)?.length).toBe(1)
  })

  it('setLogRotateField 修改标量与开关并保留行内注释', () => {
    const withComment = EXTRA_SAMPLE.replace('    interval: 1h', '    interval: 1h   # 默认周期').replace(
      '    compress: true',
      '    compress: true  # 压缩',
    )
    const out = setLogRotateField(withComment, 'interval', '6h')
    expect(out).toContain('    interval: 6h   # 默认周期')
    expect(setLogRotateField(out, 'rotate', '12')).toContain('    rotate: 12')
    const off = setLogRotateField(withComment, 'compress', false)
    expect(off).toContain('    compress: false  # 压缩')
    expect(setLogRotateField(off, 'compressDelay', false)).toContain('    compress_delay: false')
    expect(off.replace('compress: false', 'compress: true')).toBe(withComment)
  })

  it('按日志覆盖增删改与路径改名，保留其他内容', () => {
    const added = addLogRotateLog(EXTRA_SAMPLE, 'logs/error.log', '2h', '10')
    expect(added).toContain('      logs/error.log:\n        interval: 2h\n        rotate: 10\n  other_plugin:')
    // duplicate path no-op
    expect(addLogRotateLog(added, 'logs/error.log', 'x', 'y')).toBe(added)
    const edited = setLogRotateLogField(added, 'logs/error.log', 'rotate', '7')
    expect(edited).toContain('      logs/error.log:\n        interval: 2h\n        rotate: 7')
    const renamed = renameLogRotateLog(edited, 'logs/error.log', 'logs/other.log')
    expect(renamed).toContain('      logs/other.log:\n        interval: 2h\n        rotate: 7')
    expect(renamed).not.toContain('logs/error.log')
    // 重命名到已存在路径无效
    expect(renameLogRotateLog(renamed, 'logs/other.log', 'logs/process.log')).toBe(renamed)
    const removed = removeLogRotateLog(renamed, 'logs/other.log')
    expect(removed).not.toContain('logs/other.log')
    expect(removed).toContain('      logs/process.log:\n        interval: 1d\n        rotate: 30')
    expect(removed).toContain('  other_plugin:\n    keep: me')
  })

  it('addLogRotateLog 在无 logs 块时创建 logs 块', () => {
    const base =
      'plugin_attr:\n  log_rotate:\n    interval: 1h\n    rotate: 6\n    compress: true\n    compress_delay: true\n'
    const out = addLogRotateLog(base, 'logs/a.log', '1d', '5')
    expect(out).toContain('    logs:\n      logs/a.log:\n        interval: 1d\n        rotate: 5\n')
  })
})

describe('文本级受信地址编辑', () => {
  it('addTrustedAddr 在不存在 edge/trusted 时创建块并保留其他配置', () => {
    const out = addTrustedAddr(SAMPLE, '0.0.0.0/0')
    expect(out.startsWith(SAMPLE.trimEnd())).toBe(true)
    expect(out).toContain('edge:\n  trusted:\n    addrs:\n      - 0.0.0.0/0\n')
  })

  it('已有 top-level edge 其他字段时补 trusted.addrs', () => {
    const content = SAMPLE + '\nedge:\n  other_edge_opt: keep\n'
    const out = addTrustedAddr(content, '127.0.0.1/32')
    expect(out).toContain('edge:\n  other_edge_opt: keep\n  trusted:\n    addrs:\n      - 127.0.0.1/32')
  })

  it('setTrustedAddr / removeTrustedAddr 编辑列表条目', () => {
    const edited = setTrustedAddr(EXTRA_SAMPLE, 1, '192.168.0.0/16')
    expect(edited).toContain('      - 0.0.0.0/0\n      - 192.168.0.0/16\n  other_edge_opt: keep')
    expect(setTrustedAddr(EXTRA_SAMPLE, 9, 'x')).toBe(EXTRA_SAMPLE)
    const removed = removeTrustedAddr(EXTRA_SAMPLE, 1)
    expect(removed).toContain('    addrs:\n      - 0.0.0.0/0\n  other_edge_opt: keep')
    expect(removed).not.toContain('10.0.0.0/8')
    // 删除最后一项：移除 addrs 块，不留 `addrs:` 空块
    const last = removeTrustedAddr(edited, 0)
    expect(last).not.toContain('10.0.0.0/8')
    const one = removeTrustedAddr(EXTRA_SAMPLE, 1)
    const none = removeTrustedAddr(one, 0)
    expect(none).not.toMatch(/^\s*addrs:/m)
    expect(none).toContain('  other_edge_opt: keep')
    expect(removeTrustedAddr(EXTRA_SAMPLE, 5)).toBe(EXTRA_SAMPLE)
  })

  it('受信地址增删保留 CRLF 与末尾换行', () => {
    const crlf = EXTRA_SAMPLE.replace(/\n/g, '\r\n')
    const out = addTrustedAddr(crlf, '172.16.0.0/12')
    expect(out).toContain('      - 172.16.0.0/12\r\n  other_edge_opt: keep\r\n')
  })
})

describe('专家模式通用编辑与补全字段', () => {
  it('log_rotate enable 与按日志 enable/compress/compress_delay 可编辑', () => {
    const off = setLogRotateField(EXTRA_SAMPLE, 'enable', false)
    expect(off).toContain('    enable: false\n')
    const offLog = setLogRotateLogField(EXTRA_SAMPLE, 'logs/process.log', 'enable', 'false')
    expect(offLog).toContain('        enable: false\n')
    expect(setLogRotateLogField(EXTRA_SAMPLE, 'logs/process.log', 'compress', 'false')).toContain(
      '        compress: false',
    )
    expect(setLogRotateLogField(EXTRA_SAMPLE, 'logs/process.log', 'compressDelay', 'false')).toContain(
      '        compress_delay: false',
    )
  })

  it('ex_plugins 数字优先级与对象形态解析为高级写法且 enabled 不误判', () => {
    const c = SAMPLE + '\nex_plugins_note: 1\n'
    const content = c.replace(
      'ex_plugins:\n  plugin_demo: false\n  gmssl: true  # 国密',
      'ex_plugins:\n  plugin_demo: 1234\n  gmssl:\n    enable: true\n    priority: 2000',
    )
    const s = parseEdgeEnvStructure(content)
    expect(s!.httpPlugins).toEqual([
      { name: 'plugin_demo', enabled: true, rawKind: 'number', priority: '1234', rawDisplay: '1234' },
      {
        name: 'gmssl',
        enabled: true,
        rawKind: 'object',
        priority: '2000',
        rawDisplay: '{"enable":true,"priority":2000}',
      },
    ])
  })

  it('setEdgeEnvValue 按路径插入/替换并保留注释，removeEdgeEnvKey 删除键块', () => {
    const updated = setEdgeEnvValue(EXTRA_SAMPLE, ['deploy', 'http', 'edge', 'http2'], 'on')
    expect(updated).toContain('http2: on')
    expect(updated).toContain('        - addr: 0.0.0.0:16610')
    const replaced = setEdgeEnvValue(EXTRA_SAMPLE, ['deploy', 'http', 'admin', 'client_max_body_size'], '64m')
    expect(replaced).toContain('      client_max_body_size: 64m   # 管理面上限')
    expect(replaced.replace('64m', '16m')).toBe(EXTRA_SAMPLE)
    const removed = removeEdgeEnvKey(EXTRA_SAMPLE, ['deploy', 'http', 'edge', 'listen'])
    expect(removed).not.toContain('0.0.0.0:50000')
    expect(removed).toContain('0.0.0.0:16620')
    expect(setEdgeEnvValue('deploy:\n  http:\n    edge: {}\n', ['deploy', 'http', 'edge', 'http2'], 'on')).toContain(
      'http2: on',
    )
  })

  it('string list 路径增删改（含缺失路径创建）', () => {
    const added = addStringListItem(SAMPLE, ['deploy', 'dns', 'resolver'], '114.114.114.114')
    expect(added).toContain('  dns:\n    resolver:\n      - 114.114.114.114')
    const added2 = addStringListItem(added, ['deploy', 'dns', 'resolver'], '8.8.8.8')
    expect(added2).toContain('      - 114.114.114.114\n      - 8.8.8.8')
    const edited = setStringListItem(added2, ['deploy', 'dns', 'resolver'], 1, '1.1.1.1')
    expect(edited).toContain('      - 114.114.114.114\n      - 1.1.1.1')
    const removed = removeStringListItem(edited, ['deploy', 'dns', 'resolver'], 0)
    expect(removed).toContain('      - 1.1.1.1')
    const removedLast = removeStringListItem(removed, ['deploy', 'dns', 'resolver'], 0)
    expect(removedLast).not.toContain('resolver')
    expect(removedLast).not.toContain('1.1.1.1')
  })

  it('object list 路径（proxy_cache.zones / admin_key）增删改', () => {
    const added = addObjectListItem(
      SAMPLE,
      ['plugin_attr', 'proxy_cache', 'zones'],
      [
        ['name', 'cache1'],
        ['disk_path', '/tmp/cache'],
        ['disk_size', '1G'],
      ],
    )
    expect(added).toContain(
      '  proxy_cache:\n    zones:\n      - name: cache1\n        disk_path: /tmp/cache\n        disk_size: 1G',
    )
    const edited = setObjectListItemField(added, ['plugin_attr', 'proxy_cache', 'zones'], 0, 'disk_size', '2G')
    expect(edited).toContain('        disk_size: 2G')
    const added2 = addObjectListItem(
      edited,
      ['plugin_attr', 'proxy_cache', 'zones'],
      [
        ['name', 'cache2'],
        ['memory_size', '50m'],
      ],
    )
    expect(added2).toContain('      - name: cache2\n        memory_size: 50m')
    const removed = removeObjectListItem(added2, ['plugin_attr', 'proxy_cache', 'zones'], 1)
    expect(removed).not.toContain('cache2')
    expect(removed).toContain('cache1')
    const removedLast = removeObjectListItem(removed, ['plugin_attr', 'proxy_cache', 'zones'], 0)
    expect(removedLast).not.toContain('cache1')
    expect(removedLast).not.toContain('zones')
  })

  it('collectUnknownEdgeEnvPaths 列出顶层未知键与未知 plugin_attr 属性', () => {
    const c = EXTRA_SAMPLE.replace(
      '  other_plugin:\n    keep: me\n',
      '  other_plugin:\n    keep: me\n  unknown_plugin:\n    foo: bar\n',
    )
    expect(collectUnknownEdgeEnvPaths(c)).toEqual([
      'unknown_section.keep',
      'plugin_attr.other_plugin.keep',
      'plugin_attr.unknown_plugin.foo',
    ])
    expect(collectUnknownEdgeEnvPaths('deploy: [bad')).toEqual([])
  })
})

describe('模块级开关（NO 前缀重命名）', () => {
  const MODULE_SAMPLE = `deploy:
  prefix: edge
  http:
    edge:
      listen:
        - addr: 0.0.0.0:16610
      static:
        include:
          - site/a.conf
    admin:
      listen:
        - addr: 0.0.0.0:16620
  stream:
    edge:
      listen:
        - addr: 0.0.0.0:8880
    admin:
      listen:
        - addr: unix:conf/edge_stream_monitor.sock
unknown: keep
`

  it('读取模块启用/禁用/缺失状态', () => {
    expect(getEdgeEnvModuleState(MODULE_SAMPLE, ['deploy'], 'http')).toBe('enabled')
    expect(getEdgeEnvModuleState(MODULE_SAMPLE, ['deploy'], 'stream')).toBe('enabled')
    expect(getEdgeEnvModuleState(MODULE_SAMPLE, ['deploy', 'http'], 'edge')).toBe('enabled')
    expect(getEdgeEnvModuleState(MODULE_SAMPLE, ['deploy', 'http', 'edge'], 'static')).toBe('enabled')
    expect(getEdgeEnvModuleState(MODULE_SAMPLE, ['deploy'], 'dns')).toBe('absent')
    const noStream = MODULE_SAMPLE.replace('  stream:\n', '  NOstream:\n')
    expect(getEdgeEnvModuleState(noStream, ['deploy'], 'stream')).toBe('disabled')
    expect(setEdgeEnvModuleEnabled(MODULE_SAMPLE, ['deploy'], 'dns', false)).toBe(MODULE_SAMPLE)
  })

  it('关闭模块改名为 NO 前缀并保留块内容/注释；开启还原', () => {
    const off = setEdgeEnvModuleEnabled(MODULE_SAMPLE, ['deploy'], 'stream', false)
    expect(off).toContain('  NOstream:\n')
    expect(off).toContain('        - addr: 0.0.0.0:8880')
    expect(off).toContain('unknown: keep')
    expect(getEdgeEnvModuleState(off, ['deploy'], 'stream')).toBe('disabled')
    const on = setEdgeEnvModuleEnabled(off, ['deploy'], 'stream', true)
    expect(on).toBe(MODULE_SAMPLE)
    const edgeOff = setEdgeEnvModuleEnabled(MODULE_SAMPLE, ['deploy', 'http'], 'edge', false)
    expect(edgeOff).toContain('    NOedge:\n')
    expect(edgeOff).toContain('        - addr: 0.0.0.0:16610')
    expect(getEdgeEnvModuleState(edgeOff, ['deploy', 'http'], 'edge')).toBe('disabled')
    const staticOff = setEdgeEnvModuleEnabled(MODULE_SAMPLE, ['deploy', 'http', 'edge'], 'static', false)
    expect(staticOff).toContain('      NOstatic:')
    expect(staticOff).toContain('site/a.conf')
  })

  it('保留行内注释；缺失模块开启时补建空块；父级禁用时子模块切换不生效', () => {
    const withComment = MODULE_SAMPLE.replace('  stream:\n', '  stream:  # 四层入口\n')
    const off = setEdgeEnvModuleEnabled(withComment, ['deploy'], 'stream', false)
    expect(off).toContain('  NOstream:  # 四层入口\n')
    const on = setEdgeEnvModuleEnabled(off, ['deploy'], 'stream', true)
    expect(on).toBe(withComment)
    const created = setEdgeEnvModuleEnabled(MODULE_SAMPLE, ['deploy'], 'dns', true)
    expect(created).toContain('  dns:\n')
    const httpOff = setEdgeEnvModuleEnabled(MODULE_SAMPLE, ['deploy'], 'http', false)
    expect(setEdgeEnvModuleEnabled(httpOff, ['deploy', 'http'], 'edge', false)).toBe(httpOff)
  })

  it('tolerant 解析：模块禁用（NOhttp/NOedge）时仍可结构化渲染模块开关', () => {
    const noHttp = MODULE_SAMPLE.replace('  http:\n', '  NOhttp:\n')
    expect(parseEdgeEnvStructure(noHttp)).toBeNull()
    const s = parseEdgeEnvStructure(noHttp, { tolerantModules: true })
    expect(s).not.toBeNull()
    expect(s!.httpEdge).toEqual([])
    expect(s!.httpAdmin).toEqual([])
    expect(getEdgeEnvModuleState(noHttp, ['deploy'], 'http')).toBe('disabled')
  })
})

describe('deploy.http.custom.include 解析与文本级编辑', () => {
  const CUSTOM_SAMPLE = `deploy:
  prefix: edge
  http:
    edge:
      listen:
        - addr: 0.0.0.0:16610
    admin:
      listen:
        - addr: 0.0.0.0:16620
    custom:  # 自定义配置
      include:
        - site/nginx_server_81XX.conf
        - site/nginx_server_81XX.conf-2  # 第二份
      other_custom: keep
unknown_top: keep
`
  it('解析 httpCustomInclude；缺省为空数组', () => {
    const s = parseEdgeEnvStructure(CUSTOM_SAMPLE)
    expect(s!.httpCustomInclude).toEqual(['site/nginx_server_81XX.conf', 'site/nginx_server_81XX.conf-2'])
    expect(parseEdgeEnvStructure(SAMPLE)!.httpCustomInclude).toEqual([])
  })

  it('修改/追加/删除 include 项并保留注释与其他 custom 字段', () => {
    const path = ['deploy', 'http', 'custom', 'include']
    const edited = setStringListItem(CUSTOM_SAMPLE, path, 0, 'site/a.conf')
    expect(edited).toContain('        - site/a.conf')
    expect(edited).toContain('site/nginx_server_81XX.conf-2  # 第二份')
    expect(edited).toContain('other_custom: keep')
    expect(edited).toContain('  custom:  # 自定义配置')
    const added = addStringListItem(edited, path, 'site/b.conf')
    expect(added).toContain('        - site/b.conf')
    expect(parseEdgeEnvStructure(added)!.httpCustomInclude).toEqual([
      'site/a.conf',
      'site/nginx_server_81XX.conf-2',
      'site/b.conf',
    ])
    const removed = removeStringListItem(added, path, 1)
    expect(parseEdgeEnvStructure(removed)!.httpCustomInclude).toEqual(['site/a.conf', 'site/b.conf'])
    expect(removed).toContain('other_custom: keep')
  })

  it('缺失 custom/include 时追加创建嵌套块并保留未知字段', () => {
    const base = `deploy:
  prefix: edge
  http:
    edge:
      listen:
        - addr: 0.0.0.0:16610
    admin:
      listen:
        - addr: 0.0.0.0:16620
unknown_top: keep
`
    const added = addStringListItem(base, ['deploy', 'http', 'custom', 'include'], 'site/custom.conf')
    expect(added).toContain('unknown_top: keep')
    expect(parseEdgeEnvStructure(added)!.httpCustomInclude).toEqual(['site/custom.conf'])
    // 删除最后一项后不再解析出 include
    const empty = removeStringListItem(added, ['deploy', 'http', 'custom', 'include'], 0)
    expect(parseEdgeEnvStructure(empty)!.httpCustomInclude).toEqual([])
  })
})

describe('ex_plugins / ex_stream_plugins 插件条目增删改名', () => {
  const PLUGIN_SAMPLE = `deploy:
  prefix: edge
ex_plugins:
  plugin_demo: false  # 骨架插件
  custom_obj:
    enable: true
    priority: 2000
  custom_num: 1999   # 数字优先级
ex_stream_plugins:
  log_process: true
# 尾部注释
`
  it('addPluginEntry 追加布尔插件、创建缺失分组并保留其他内容', () => {
    const out = addPluginEntry(PLUGIN_SAMPLE, 'ex_plugins', 'gmssl')
    expect(out).toContain('  gmssl: true')
    expect(out).toContain('  plugin_demo: false  # 骨架插件')
    expect(out).toContain('custom_obj:\n    enable: true')
    // 已存在同名不重复
    expect(addPluginEntry(out, 'ex_plugins', 'gmssl')).toBe(out)
    // 分组缺失时创建
    const base = 'deploy:\n  prefix: edge\n# tail\n'
    const created = addPluginEntry(base, 'ex_stream_plugins', 'dns_upstream')
    expect(created).toContain('ex_stream_plugins:')
    expect(created).toContain('  dns_upstream: true')
    expect(created).toContain('# tail')
  })

  it('renamePluginEntry 改名保留值形态、子块与行内注释，重复名不改', () => {
    const out = renamePluginEntry(PLUGIN_SAMPLE, 'ex_plugins', 'plugin_demo', 'plugin_demo-test1')
    expect(out).toContain('  plugin_demo-test1: false  # 骨架插件')
    expect(out).not.toMatch(/^ {2}plugin_demo:/m)
    const objRenamed = renamePluginEntry(PLUGIN_SAMPLE, 'ex_plugins', 'custom_obj', 'obj2')
    expect(objRenamed).toContain('  obj2:\n    enable: true\n    priority: 2000')
    expect(renamePluginEntry(PLUGIN_SAMPLE, 'ex_plugins', 'plugin_demo', 'custom_num')).toBe(PLUGIN_SAMPLE)
  })

  it('removePluginEntry 删除单项/多行对象/最后一项移除分组块并保留注释', () => {
    const removeBool = removePluginEntry(PLUGIN_SAMPLE, 'ex_plugins', 'plugin_demo')
    expect(removeBool).not.toContain('plugin_demo')
    expect(removeBool).toContain('custom_obj:\n    enable: true\n    priority: 2000')
    const removeObj = removePluginEntry(PLUGIN_SAMPLE, 'ex_plugins', 'custom_obj')
    expect(removeObj).not.toContain('custom_obj')
    expect(removeObj).toContain('custom_num: 1999   # 数字优先级')
    const removeLast = removePluginEntry(PLUGIN_SAMPLE, 'ex_stream_plugins', 'log_process')
    expect(removeLast).not.toContain('ex_stream_plugins:')
    expect(removeLast).toContain('# 尾部注释')
  })
})
