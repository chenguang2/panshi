/**
 * edge.env 字段目录（edge-env-expert-mode）
 *
 * 单一事实源：专家页按本目录分组渲染全部已知字段；普通页仍使用现有 6 类模板。
 * 字段仅描述元数据，实际读写统一经 `utils/edgeEnvStructure.ts` 的文本级编辑函数。
 */

export type EdgeEnvFieldType = 'text' | 'number' | 'boolean' | 'select' | 'string-list' | 'password' | 'custom'

export interface EdgeEnvFieldDef {
  path: string[]
  label: string
  type: EdgeEnvFieldType
  /** 默认值占位（不写入 YAML，仅展示） */
  default?: string
  options?: string[]
  group: string
  normalVisible?: boolean
  sensitive?: boolean
  description?: string
  placeholder?: string
  /** custom 类型渲染的专用子表单标识 */
  customKey?: string
  validate?: (value: string) => string | null
}

export interface EdgeEnvGroupDef {
  id: string
  title: string
  code: string
  description: string
  fields: EdgeEnvFieldDef[]
}

const isInt = (v: string): boolean => /^-?\d+$/.test(v.trim())
const isNonNegInt = (v: string): boolean => /^\d+$/.test(v.trim())
const validateInt = (v: string): string | null => (isInt(v) ? null : '必须为整数')
const validateNonNegInt = (v: string): string | null => (isNonNegInt(v) ? null : '必须为非负整数')
const validatePositiveNumber = (v: string): string | null => {
  const n = Number(v)
  return v.trim() !== '' && Number.isFinite(n) && n > 0 ? null : '必须为大于 0 的数字'
}
const validateEnum =
  (options: string[]) =>
  (v: string): string | null =>
    options.includes(v.trim()) ? null : `可选值：${options.join(' / ')}`
const onOff = ['on', 'off']

export const EDGE_ENV_GROUPS: EdgeEnvGroupDef[] = [
  {
    id: 'deploy-base',
    title: '部署基础',
    code: 'deploy',
    description: '进程、日志、运行身份与业务名；修改 prefix / worksite / edge-pack 后需重新导入路由或初始化',
    fields: [
      {
        path: ['deploy', 'prefix'],
        label: '配置名',
        type: 'text',
        default: 'edge',
        group: 'deploy-base',
        description: '配置存储名称；修改后需重新导入路由',
      },
      {
        path: ['deploy', 'worksite'],
        label: '业务名',
        type: 'text',
        default: 'edge_app',
        group: 'deploy-base',
        description: '预处理时自动调用同名 lua 模块',
      },
      { path: ['deploy', 'edge-pack'], label: 'Edge 包版本', type: 'text', default: '未指定', group: 'deploy-base' },
      { path: ['deploy', 'user'], label: '运行用户', type: 'text', default: '未指定', group: 'deploy-base' },
      {
        path: ['deploy', 'master_process'],
        label: 'master/worker 模型',
        type: 'select',
        options: onOff,
        default: 'on',
        group: 'deploy-base',
        validate: validateEnum(onOff),
      },
      { path: ['deploy', 'pid'], label: 'PID 文件', type: 'text', default: 'logs/nginx.pid', group: 'deploy-base' },
      {
        path: ['deploy', 'error_log'],
        label: '错误日志',
        type: 'text',
        default: 'logs/error.log',
        group: 'deploy-base',
      },
      {
        path: ['deploy', 'error_log_level'],
        label: '错误日志级别',
        type: 'select',
        options: ['debug', 'info', 'notice', 'warn', 'error', 'crit'],
        default: 'warn',
        group: 'deploy-base',
        validate: validateEnum(['debug', 'info', 'notice', 'warn', 'error', 'crit']),
      },
    ],
  },
  {
    id: 'deploy-process',
    title: '进程与事件',
    code: 'deploy.events',
    description: 'worker 进程与连接模型',
    fields: [
      {
        path: ['deploy', 'worker_processes'],
        label: 'worker 进程数',
        type: 'text',
        default: 'auto',
        group: 'deploy-process',
      },
      {
        path: ['deploy', 'worker_cpu_affinity'],
        label: 'CPU 绑定',
        type: 'text',
        default: 'auto',
        group: 'deploy-process',
      },
      {
        path: ['deploy', 'worker_rlimit_nofile'],
        label: '最大打开文件数',
        type: 'number',
        default: '65535',
        group: 'deploy-process',
        validate: validateNonNegInt,
      },
      {
        path: ['deploy', 'events', 'use'],
        label: 'I/O 多路复用',
        type: 'select',
        options: ['epoll', 'select', 'poll'],
        default: 'epoll',
        group: 'deploy-process',
        validate: validateEnum(['epoll', 'select', 'poll']),
      },
      {
        path: ['deploy', 'events', 'worker_connections'],
        label: '单 worker 连接数',
        type: 'number',
        default: '65535',
        group: 'deploy-process',
        validate: validateNonNegInt,
      },
      {
        path: ['deploy', 'events', 'multi_accept'],
        label: 'multi_accept',
        type: 'select',
        options: onOff,
        default: 'off',
        group: 'deploy-process',
        validate: validateEnum(onOff),
      },
      {
        path: ['deploy', 'events', 'accept_mutex'],
        label: 'accept_mutex',
        type: 'select',
        options: onOff,
        default: 'off',
        group: 'deploy-process',
        validate: validateEnum(onOff),
      },
      {
        path: ['deploy', 'events', 'accept_mutex_delay'],
        label: 'accept_mutex_delay',
        type: 'text',
        default: '500ms',
        group: 'deploy-process',
      },
    ],
  },
  {
    id: 'http-global',
    title: 'HTTP 全局调优',
    code: 'deploy.http',
    description: '超时、缓冲区、gzip、访问日志与日志格式',
    fields: [
      {
        path: ['deploy', 'http', 'sendfile'],
        label: 'sendfile',
        type: 'select',
        options: onOff,
        default: 'on',
        group: 'http-global',
        validate: validateEnum(onOff),
      },
      {
        path: ['deploy', 'http', 'tcp_nopush'],
        label: 'tcp_nopush',
        type: 'select',
        options: onOff,
        default: 'on',
        group: 'http-global',
        validate: validateEnum(onOff),
      },
      {
        path: ['deploy', 'http', 'tcp_nodelay'],
        label: 'tcp_nodelay',
        type: 'select',
        options: onOff,
        default: 'on',
        group: 'http-global',
        validate: validateEnum(onOff),
      },
      {
        path: ['deploy', 'http', 'server_tokens'],
        label: 'server_tokens',
        type: 'select',
        options: onOff,
        default: 'off',
        group: 'http-global',
        validate: validateEnum(onOff),
      },
      {
        path: ['deploy', 'http', 'keepalive_timeout'],
        label: 'keepalive_timeout',
        type: 'text',
        default: '60s',
        group: 'http-global',
      },
      {
        path: ['deploy', 'http', 'keepalive_requests'],
        label: 'keepalive_requests',
        type: 'number',
        default: '100000',
        group: 'http-global',
        validate: validateNonNegInt,
      },
      {
        path: ['deploy', 'http', 'client_header_timeout'],
        label: 'client_header_timeout',
        type: 'text',
        default: '30s',
        group: 'http-global',
      },
      {
        path: ['deploy', 'http', 'client_body_timeout'],
        label: 'client_body_timeout',
        type: 'text',
        default: '30s',
        group: 'http-global',
      },
      {
        path: ['deploy', 'http', 'send_timeout'],
        label: 'send_timeout',
        type: 'text',
        default: '10s',
        group: 'http-global',
      },
      {
        path: ['deploy', 'http', 'client_header_buffer_size'],
        label: 'client_header_buffer_size',
        type: 'text',
        default: '4k',
        group: 'http-global',
      },
      {
        path: ['deploy', 'http', 'large_client_header_buffers'],
        label: 'large_client_header_buffers',
        type: 'text',
        default: '4 128k',
        group: 'http-global',
      },
      {
        path: ['deploy', 'http', 'client_max_body_size'],
        label: 'client_max_body_size',
        type: 'text',
        default: '32m',
        group: 'http-global',
      },
      {
        path: ['deploy', 'http', 'client_body_buffer_size'],
        label: 'client_body_buffer_size',
        type: 'text',
        default: '8m',
        group: 'http-global',
      },
      {
        path: ['deploy', 'http', 'proxy_buffer_size'],
        label: 'proxy_buffer_size',
        type: 'text',
        default: '32k',
        group: 'http-global',
      },
      {
        path: ['deploy', 'http', 'proxy_buffers'],
        label: 'proxy_buffers',
        type: 'text',
        default: '16 64k',
        group: 'http-global',
      },
      {
        path: ['deploy', 'http', 'gzip'],
        label: 'gzip',
        type: 'select',
        options: onOff,
        default: 'on',
        group: 'http-global',
        validate: validateEnum(onOff),
      },
      {
        path: ['deploy', 'http', 'gzip_comp_level'],
        label: 'gzip_comp_level',
        type: 'select',
        options: ['1', '2', '3', '4', '5', '6', '7', '8', '9'],
        default: '4',
        group: 'http-global',
        validate: validateEnum(['1', '2', '3', '4', '5', '6', '7', '8', '9']),
      },
      {
        path: ['deploy', 'http', 'gzip_min_length'],
        label: 'gzip_min_length',
        type: 'number',
        default: '1024',
        group: 'http-global',
        validate: validateNonNegInt,
      },
      {
        path: ['deploy', 'http', 'gzip_proxied'],
        label: 'gzip_proxied',
        type: 'text',
        default: 'off',
        group: 'http-global',
      },
      {
        path: ['deploy', 'http', 'gzip_types'],
        label: 'gzip_types',
        type: 'text',
        default: 'text/plain text/css …',
        group: 'http-global',
      },
      {
        path: ['deploy', 'http', 'gzip_vary'],
        label: 'gzip_vary',
        type: 'select',
        options: onOff,
        default: 'off',
        group: 'http-global',
        validate: validateEnum(onOff),
      },
      {
        path: ['deploy', 'http', 'access_log'],
        label: 'access_log',
        type: 'text',
        default: 'off',
        group: 'http-global',
      },
      {
        path: ['deploy', 'http', 'log_format', 'main'],
        label: 'log_format main',
        type: 'text',
        default: 'escape=default …',
        group: 'http-global',
      },
    ],
  },
  {
    id: 'http-edge',
    title: 'HTTP 对外（edge）',
    code: 'deploy.http.edge',
    description: '对外监听、HTTP/2、缓冲/限制、SSL 协议、静态 include 与 lua 路径',
    fields: [
      {
        path: ['deploy', 'http', 'edge', 'listen'],
        label: '对外监听',
        type: 'custom',
        customKey: 'httpEdgeListen',
        group: 'http-edge',
        normalVisible: true,
      },
      {
        path: ['deploy', 'http', 'edge', 'http2'],
        label: 'HTTP/2',
        type: 'select',
        options: onOff,
        default: 'off',
        group: 'http-edge',
        validate: validateEnum(onOff),
        description: 'DNS over HTTPS 等场景需开启',
      },
      {
        path: ['deploy', 'http', 'edge', 'server_name'],
        label: 'server_name',
        type: 'text',
        default: '_',
        group: 'http-edge',
      },
      {
        path: ['deploy', 'http', 'edge', 'client_header_buffer_size'],
        label: 'client_header_buffer_size',
        type: 'text',
        default: '4k',
        group: 'http-edge',
      },
      {
        path: ['deploy', 'http', 'edge', 'large_client_header_buffers'],
        label: 'large_client_header_buffers',
        type: 'text',
        default: '4 128k',
        group: 'http-edge',
      },
      {
        path: ['deploy', 'http', 'edge', 'client_max_body_size'],
        label: 'client_max_body_size',
        type: 'text',
        default: '32m',
        group: 'http-edge',
      },
      {
        path: ['deploy', 'http', 'edge', 'client_body_buffer_size'],
        label: 'client_body_buffer_size',
        type: 'text',
        default: '8m',
        group: 'http-edge',
      },
      {
        path: ['deploy', 'http', 'edge', 'underscores_in_headers'],
        label: 'underscores_in_headers',
        type: 'select',
        options: onOff,
        default: 'off',
        group: 'http-edge',
        validate: validateEnum(onOff),
      },
      {
        path: ['deploy', 'http', 'edge', 'proxy_buffer_size'],
        label: 'proxy_buffer_size',
        type: 'text',
        default: '32k',
        group: 'http-edge',
      },
      {
        path: ['deploy', 'http', 'edge', 'proxy_buffers'],
        label: 'proxy_buffers',
        type: 'text',
        default: '16 64k',
        group: 'http-edge',
      },
      {
        path: ['deploy', 'http', 'edge', 'ssl_certificate'],
        label: 'ssl_certificate',
        type: 'text',
        default: 'cert/server.crt',
        group: 'http-edge',
      },
      {
        path: ['deploy', 'http', 'edge', 'ssl_certificate_key'],
        label: 'ssl_certificate_key',
        type: 'text',
        default: 'cert/server.key',
        group: 'http-edge',
      },
      {
        path: ['deploy', 'http', 'edge', 'ssl_session_cache'],
        label: 'ssl_session_cache',
        type: 'text',
        default: 'shared:SSL:20m',
        group: 'http-edge',
      },
      {
        path: ['deploy', 'http', 'edge', 'ssl_session_timeout'],
        label: 'ssl_session_timeout',
        type: 'text',
        default: '10m',
        group: 'http-edge',
      },
      {
        path: ['deploy', 'http', 'edge', 'ssl_protocols'],
        label: 'ssl_protocols',
        type: 'text',
        default: 'TLSv1.2 TLSv1.3',
        group: 'http-edge',
      },
      {
        path: ['deploy', 'http', 'edge', 'ssl_ciphers'],
        label: 'ssl_ciphers',
        type: 'text',
        default: 'HIGH:!aNULL:!MD5',
        group: 'http-edge',
      },
      {
        path: ['deploy', 'http', 'edge', 'ssl_prefer_server_ciphers'],
        label: 'ssl_prefer_server_ciphers',
        type: 'select',
        options: onOff,
        default: 'on',
        group: 'http-edge',
        validate: validateEnum(onOff),
      },
      {
        path: ['deploy', 'http', 'edge', 'static', 'include'],
        label: 'static.include',
        type: 'string-list',
        default: '未配置',
        group: 'http-edge',
      },
      {
        path: ['deploy', 'http', 'lua', 'package', 'lpath'],
        label: 'lua.package.lpath',
        type: 'string-list',
        default: 'site/lua',
        group: 'http-edge',
      },
      {
        path: ['deploy', 'http', 'lua', 'package', 'cpath'],
        label: 'lua.package.cpath',
        type: 'string-list',
        default: 'site/lualib',
        group: 'http-edge',
      },
      {
        path: ['deploy', 'http', 'lua', 'package', 'dpath'],
        label: 'lua.package.dpath',
        type: 'string-list',
        default: 'site/lualib/lib',
        group: 'http-edge',
      },
      {
        path: ['deploy', 'http', 'lua', 'shared_dicts', 'monitor_metrics'],
        label: 'shared_dicts.monitor_metrics',
        type: 'text',
        default: '100m',
        group: 'http-edge',
      },
      {
        path: ['deploy', 'http', 'lua', 'shared_dicts', 'plugin_traffic_limit_count'],
        label: 'shared_dicts.plugin_traffic_limit_count',
        type: 'text',
        default: '200m',
        group: 'http-edge',
      },
    ],
  },
  {
    id: 'http-admin',
    title: 'HTTP 管理面（admin）',
    code: 'deploy.http.admin',
    description: '管理 API 监听与上传上限',
    fields: [
      {
        path: ['deploy', 'http', 'admin', 'listen'],
        label: '管理面监听',
        type: 'custom',
        customKey: 'httpAdminListen',
        group: 'http-admin',
        normalVisible: true,
      },
      {
        path: ['deploy', 'http', 'admin', 'client_max_body_size'],
        label: '管理面上传上限',
        type: 'text',
        default: '32m',
        group: 'http-admin',
        normalVisible: true,
      },
    ],
  },
  {
    id: 'http-custom',
    title: 'HTTP 自定义 include',
    code: 'deploy.http.custom',
    description: '引入其它 HTTP 服务配置文件',
    fields: [
      {
        path: ['deploy', 'http', 'custom', 'include'],
        label: 'include 文件列表',
        type: 'string-list',
        default: '未配置',
        group: 'http-custom',
      },
    ],
  },
  {
    id: 'stream',
    title: '四层代理（stream）',
    code: 'deploy.stream',
    description: '四层监听、日志、管理 socket、custom include 与 lua 路径',
    fields: [
      {
        path: ['deploy', 'stream', 'edge', 'listen'],
        label: '四层监听',
        type: 'custom',
        customKey: 'streamEdgeListen',
        group: 'stream',
        normalVisible: true,
      },
      { path: ['deploy', 'stream', 'access_log'], label: 'access_log', type: 'text', default: 'off', group: 'stream' },
      {
        path: ['deploy', 'stream', 'log_format', 'main'],
        label: 'log_format main',
        type: 'text',
        default: 'escape=default …',
        group: 'stream',
      },
      {
        path: ['deploy', 'stream', 'admin', 'listen'],
        label: '管理面监听',
        type: 'custom',
        customKey: 'streamAdminListen',
        default: 'unix:logs/edge_stream_monitor.sock',
        group: 'stream',
      },
      {
        path: ['deploy', 'stream', 'custom', 'include'],
        label: 'custom.include',
        type: 'string-list',
        default: '未配置',
        group: 'stream',
      },
      {
        path: ['deploy', 'stream', 'lua', 'package', 'lpath'],
        label: 'lua.package.lpath',
        type: 'string-list',
        default: 'site/lua',
        group: 'stream',
      },
      {
        path: ['deploy', 'stream', 'lua', 'package', 'cpath'],
        label: 'lua.package.cpath',
        type: 'string-list',
        default: 'site/lualib',
        group: 'stream',
      },
      {
        path: ['deploy', 'stream', 'lua', 'package', 'dpath'],
        label: 'lua.package.dpath',
        type: 'string-list',
        default: 'site/lualib/lib',
        group: 'stream',
      },
      {
        path: ['deploy', 'stream', 'lua', 'shared_dicts', 'monitor_metrics'],
        label: 'shared_dicts.monitor_metrics',
        type: 'text',
        default: '100m',
        group: 'stream',
      },
      {
        path: ['deploy', 'stream', 'lua', 'shared_dicts', 'plugin_traffic_limit_count'],
        label: 'shared_dicts.plugin_traffic_limit_count',
        type: 'text',
        default: '200m',
        group: 'stream',
      },
    ],
  },
  {
    id: 'dns',
    title: 'DNS',
    code: 'deploy.dns',
    description: 'DNS 解析服务器与超时',
    fields: [
      { path: ['deploy', 'dns', 'resolver'], label: 'resolver', type: 'string-list', default: '未配置', group: 'dns' },
      {
        path: ['deploy', 'dns', 'resolver_timeout'],
        label: 'resolver_timeout',
        type: 'number',
        default: '5',
        group: 'dns',
        validate: validateNonNegInt,
      },
    ],
  },
  {
    id: 'plugins',
    title: '插件开关与 plugin_attr',
    code: 'ex_plugins / plugin_attr',
    description:
      '高级插件开关写法与插件静态属性（log_rotate / monitor / proxy_cache / security_corerule / traffic_limit_count）',
    fields: [
      {
        path: ['ex_plugins'],
        label: '七层插件开关',
        type: 'custom',
        customKey: 'exPlugins',
        group: 'plugins',
        normalVisible: true,
      },
      {
        path: ['ex_stream_plugins'],
        label: '四层插件开关',
        type: 'custom',
        customKey: 'exStreamPlugins',
        group: 'plugins',
        normalVisible: true,
      },
      {
        path: ['plugin_attr', 'log_rotate', 'enable'],
        label: 'log_rotate.enable',
        type: 'boolean',
        default: 'true',
        group: 'plugins',
        normalVisible: true,
      },
      {
        path: ['plugin_attr', 'log_rotate', 'interval'],
        label: 'log_rotate.interval',
        type: 'select',
        options: ['1mon', '1d', '1h'],
        default: '1h',
        group: 'plugins',
        normalVisible: true,
        validate: validateEnum(['1mon', '1d', '1h']),
      },
      {
        path: ['plugin_attr', 'log_rotate', 'rotate'],
        label: 'log_rotate.rotate',
        type: 'number',
        default: '48',
        group: 'plugins',
        normalVisible: true,
        validate: validateInt,
      },
      {
        path: ['plugin_attr', 'log_rotate', 'compress'],
        label: 'log_rotate.compress',
        type: 'boolean',
        default: 'true',
        group: 'plugins',
        normalVisible: true,
      },
      {
        path: ['plugin_attr', 'log_rotate', 'compress_delay'],
        label: 'log_rotate.compress_delay',
        type: 'boolean',
        default: 'false',
        group: 'plugins',
        normalVisible: true,
      },
      {
        path: ['plugin_attr', 'log_rotate', 'logs'],
        label: 'log_rotate.logs',
        type: 'custom',
        customKey: 'logRotateLogs',
        group: 'plugins',
        normalVisible: true,
      },
      {
        path: ['plugin_attr', 'monitor', 'metric_prefix'],
        label: 'monitor.metric_prefix',
        type: 'text',
        default: 'edge_',
        group: 'plugins',
      },
      {
        path: ['plugin_attr', 'monitor', 'metric_sync_interval'],
        label: 'monitor.metric_sync_interval',
        type: 'number',
        default: '1',
        group: 'plugins',
        validate: validateNonNegInt,
      },
      {
        path: ['plugin_attr', 'monitor', 'metric_buckets'],
        label: 'monitor.metric_buckets',
        type: 'string-list',
        default: '10, 20, 50, 100, 200, 500, 1000, 2000, 5000, 10000',
        group: 'plugins',
      },
      {
        path: ['plugin_attr', 'proxy_cache', 'valid'],
        label: 'proxy_cache.valid',
        type: 'text',
        default: '10s',
        group: 'plugins',
      },
      {
        path: ['plugin_attr', 'proxy_cache', 'zones'],
        label: 'proxy_cache.zones',
        type: 'custom',
        customKey: 'proxyCacheZones',
        group: 'plugins',
      },
      {
        path: ['plugin_attr', 'security_corerule', 'rules'],
        label: 'security_corerule.rules',
        type: 'text',
        default: 'conf/security/rules',
        group: 'plugins',
      },
      {
        path: ['plugin_attr', 'traffic_limit_count', 'local_ratio'],
        label: 'traffic_limit_count.local_ratio',
        type: 'number',
        default: '1',
        group: 'plugins',
        validate: validatePositiveNumber,
      },
    ],
  },
  {
    id: 'edge-top',
    title: '顶层 edge · 受信地址与安全',
    code: 'edge',
    description: '受信代理来源地址、管理 API-Key 与管理面加解密密钥（敏感，修改需确认）',
    fields: [
      {
        path: ['edge', 'trusted', 'addrs'],
        label: 'trusted.addrs',
        type: 'custom',
        customKey: 'trustedAddrs',
        group: 'edge-top',
        normalVisible: true,
      },
      {
        path: ['edge', 'admin_key'],
        label: 'admin_key',
        type: 'custom',
        customKey: 'adminKey',
        sensitive: true,
        group: 'edge-top',
      },
      {
        path: ['edge', 'admin_encrypt_salt'],
        label: 'admin_encrypt_salt',
        type: 'password',
        default: 'a16bc20453da220f',
        sensitive: true,
        group: 'edge-top',
        description: '管理接口通信加密密钥（SM4）；未配置时使用 Edge 默认密钥',
      },
      {
        path: ['edge', 'admin_decrypt_salt'],
        label: 'admin_decrypt_salt',
        type: 'password',
        default: 'a16bc20453da220f',
        sensitive: true,
        group: 'edge-top',
        description: '管理接口通信解密密钥（SM4）；未配置时使用 Edge 默认密钥',
      },
    ],
  },
]

export interface EdgeEnvModuleDef {
  id: string
  label: string
  /** 模块键所在父 mapping 路径 */
  parentPath: string[]
  /** 启用键名（禁用写为 NO<key>） */
  key: string
}

/**
 * 模块级开关（edge.env 约定：键名加 NO 前缀禁用对应模块，块内容保留）。
 * 覆盖文档列出的 HTTP / Stream 主模块与 edge / admin / static 子模块。
 */
export const EDGE_ENV_MODULES: EdgeEnvModuleDef[] = [
  { id: 'http', label: 'HTTP 模块', parentPath: ['deploy'], key: 'http' },
  { id: 'stream', label: '四层 Stream 模块', parentPath: ['deploy'], key: 'stream' },
  { id: 'httpEdge', label: 'HTTP · edge 子模块', parentPath: ['deploy', 'http'], key: 'edge' },
  { id: 'httpAdmin', label: 'HTTP · admin 子模块', parentPath: ['deploy', 'http'], key: 'admin' },
  { id: 'httpStatic', label: 'HTTP · static 子模块', parentPath: ['deploy', 'http', 'edge'], key: 'static' },
  { id: 'streamEdge', label: '四层 · edge 子模块', parentPath: ['deploy', 'stream'], key: 'edge' },
  { id: 'streamAdmin', label: '四层 · admin 子模块', parentPath: ['deploy', 'stream'], key: 'admin' },
]

export const EDGE_ENV_GROUPS_BY_ID: Record<string, EdgeEnvGroupDef> = Object.fromEntries(
  EDGE_ENV_GROUPS.map((g) => [g.id, g]),
)

export const ALL_EDGE_ENV_FIELDS: EdgeEnvFieldDef[] = EDGE_ENV_GROUPS.flatMap((g) => g.fields)

/** 校验字段输入值（undefined/空串视为未配置，不报错） */
export function validateEdgeEnvField(field: EdgeEnvFieldDef, value: string): string | null {
  if (!field.validate) return null
  return field.validate(value)
}

/** 路径 -> 点分字符串（展示/搜索） */
export function fieldPathString(path: Array<string | number>): string {
  return path.join('.')
}
