import { parse } from 'yaml'

/**
 * edge.env 结构化编辑纯函数（edge-env-workbench-redesign）。
 *
 * - parseEdgeEnvStructure：读取用（yaml parse），失败/缺关键结构返回 null 供 UI 回落 YAML 原文；
 * - 文本级编辑：按块/行替换或插入，保持注释、顺序、未知字段、换行风格与末尾换行。
 */

export interface EdgeEnvListenItem {
  addr: string
  ssl: boolean
  udp: boolean
}

export interface EdgeEnvPluginSwitch {
  name: string
  enabled: boolean
  /** 原值形态（普通页只对 boolean 渲染开关；数字/对象为高级写法） */
  rawKind: 'boolean' | 'number' | 'object' | 'other'
  /** 数字优先级或对象 priority 的展示值 */
  priority?: string
  /** 原值摘要（用于「高级写法」提示） */
  rawDisplay?: string
}

export interface EdgeEnvLogRotateLog {
  path: string
  enable: boolean
  interval: string
  rotate: string
  compress: boolean
  compressDelay: boolean
}

export interface EdgeEnvLogRotate {
  enable: boolean
  interval: string
  rotate: string
  compress: boolean
  compressDelay: boolean
  logs: EdgeEnvLogRotateLog[]
}

export interface EdgeEnvStructure {
  httpEdge: EdgeEnvListenItem[]
  httpAdmin: EdgeEnvListenItem[]
  streamEdge: EdgeEnvListenItem[]
  /** deploy.stream.admin.listen（四层管理 socket，对象数组/字符串形态兼容） */
  streamAdmin: EdgeEnvListenItem[]
  adminLimit: string | null
  httpPlugins: EdgeEnvPluginSwitch[]
  streamPlugins: EdgeEnvPluginSwitch[]
  logRotate: EdgeEnvLogRotate | null
  trustedAddrs: string[]
  /** deploy.http.custom.include 文件列表（普通页与专家页共享解析） */
  httpCustomInclude: string[]
}

export type ListenTarget = 'httpEdge' | 'httpAdmin' | 'streamEdge' | 'streamAdmin'
export type PluginGroup = 'ex_plugins' | 'ex_stream_plugins'

export const PLUGIN_NAME_RE = /^[A-Za-z0-9][A-Za-z0-9_.-]*$/

/** 校验插件名：非空、字符集、同组重名（ignoreName 用于改名忽略旧名）。 */
export function validatePluginName(raw: string, existingNames: string[], ignoreName?: string): string {
  const name = raw.trim()
  if (!name) return '请输入插件名'
  if (!PLUGIN_NAME_RE.test(name)) return '插件名仅支持字母、数字、下划线、中划线和点，且需以字母或数字开头'
  if (existingNames.some((n) => n === name && n !== ignoreName)) return `插件「${name}」已存在`
  return ''
}

const LISTEN_PATH: Record<ListenTarget, string[]> = {
  httpEdge: ['deploy', 'http', 'edge', 'listen'],
  httpAdmin: ['deploy', 'http', 'admin', 'listen'],
  streamEdge: ['deploy', 'stream', 'edge', 'listen'],
  streamAdmin: ['deploy', 'stream', 'admin', 'listen'],
}

interface NodeLoc {
  line: number
  indent: number
  end: number
  value: string
}

function isRecord(v: unknown): v is Record<string, unknown> {
  return typeof v === 'object' && v !== null && !Array.isArray(v)
}

function toBool(v: unknown): boolean {
  return v === true
}

function normalizeListenList(list: unknown): EdgeEnvListenItem[] | null {
  if (list === undefined || list === null) return []
  if (!Array.isArray(list)) return null
  const out: EdgeEnvListenItem[] = []
  for (const entry of list) {
    if (typeof entry === 'string') {
      out.push({ addr: entry, ssl: false, udp: false })
    } else if (isRecord(entry) && typeof entry.addr === 'string') {
      out.push({ addr: entry.addr, ssl: toBool(entry.ssl), udp: toBool(entry.udp) })
    } else {
      return null
    }
  }
  return out
}

function normalizePlugins(map: unknown): EdgeEnvPluginSwitch[] | null {
  if (map === undefined || map === null) return []
  if (!isRecord(map)) return null
  const out: EdgeEnvPluginSwitch[] = []
  for (const [name, v] of Object.entries(map)) {
    if (typeof v === 'boolean') {
      out.push({ name, enabled: v, rawKind: 'boolean' })
    } else if (typeof v === 'number') {
      out.push({ name, enabled: true, rawKind: 'number', priority: String(v), rawDisplay: String(v) })
    } else if (isRecord(v)) {
      const enabled = v.enable === undefined ? true : toBool(v.enable)
      const priority = v.priority === undefined || v.priority === null ? undefined : String(v.priority)
      out.push({ name, enabled, rawKind: 'object', priority, rawDisplay: JSON.stringify(v) })
    } else {
      out.push({ name, enabled: toBool(v), rawKind: 'other', rawDisplay: String(v) })
    }
  }
  return out
}

/** 解析可结构化视图；YAML 非法或缺少 deploy.http.edge/admin.listen 时返回 null。 */
export interface ParseEdgeEnvOptions {
  /** 专家页：允许模块被禁用（键名 NOxxx）导致必需结构缺失 */
  tolerantModules?: boolean
}

export function parseEdgeEnvStructure(content: string, opts: ParseEdgeEnvOptions = {}): EdgeEnvStructure | null {
  if (!content || !content.trim()) return null
  let root: unknown
  try {
    root = parse(content)
  } catch {
    return null
  }
  if (!isRecord(root)) return null
  const deploy = root.deploy
  if (!isRecord(deploy)) return null
  const tolerant = !!opts.tolerantModules
  let httpEdge: EdgeEnvListenItem[] = []
  let httpAdmin: EdgeEnvListenItem[] = []
  let adminLimit: string | null = null
  const http = deploy.http
  if (http === undefined) {
    if (!tolerant) return null
  } else {
    if (!isRecord(http)) return null
    const edge = http.edge
    const admin = http.admin
    if (edge === undefined) {
      if (!tolerant) return null
    } else {
      if (!isRecord(edge)) return null
      const normalized = normalizeListenList(edge.listen)
      if (normalized === null) return null
      httpEdge = normalized
    }
    if (admin === undefined) {
      if (!tolerant) return null
    } else {
      if (!isRecord(admin)) return null
      const normalized = normalizeListenList(admin.listen)
      if (normalized === null) return null
      httpAdmin = normalized
      const rawLimit = admin.client_max_body_size
      adminLimit = rawLimit === undefined || rawLimit === null ? null : String(rawLimit)
    }
  }

  let streamEdge: EdgeEnvListenItem[] = []
  let streamAdmin: EdgeEnvListenItem[] = []
  if (deploy.stream !== undefined) {
    if (!isRecord(deploy.stream)) return null
    const streamEdgeObj = deploy.stream.edge
    if (streamEdgeObj !== undefined) {
      if (!isRecord(streamEdgeObj)) return null
      const normalized = normalizeListenList(streamEdgeObj.listen)
      if (normalized === null) return null
      streamEdge = normalized
    }
    // 四层管理 socket：真实节点为对象数组（- addr: unix:…），Edge 默认写法为裸字符串，两者兼容
    const streamAdminObj = deploy.stream.admin
    if (streamAdminObj !== undefined) {
      if (!isRecord(streamAdminObj)) return null
      let rawListen: unknown = streamAdminObj.listen
      if (typeof rawListen === 'string') rawListen = [rawListen]
      const normalized = normalizeListenList(rawListen)
      if (normalized === null) return null
      streamAdmin = normalized
    }
  }

  const httpPlugins = normalizePlugins(root.ex_plugins)
  const streamPlugins = normalizePlugins(root.ex_stream_plugins)
  if (httpPlugins === null || streamPlugins === null) return null

  let logRotate: EdgeEnvLogRotate | null = null
  const pluginAttr = root.plugin_attr
  if (isRecord(pluginAttr) && isRecord(pluginAttr.log_rotate)) {
    const lr = pluginAttr.log_rotate
    const logs: EdgeEnvLogRotateLog[] = []
    if (isRecord(lr.logs)) {
      for (const [path, v] of Object.entries(lr.logs)) {
        if (!isRecord(v)) continue
        logs.push({
          path,
          enable: v.enable === undefined ? true : toBool(v.enable),
          interval: v.interval == null ? '' : String(v.interval),
          rotate: v.rotate == null ? '' : String(v.rotate),
          compress: v.compress === undefined ? toBool(lr.compress) : toBool(v.compress),
          compressDelay: v.compress_delay === undefined ? toBool(lr.compress_delay) : toBool(v.compress_delay),
        })
      }
    }
    logRotate = {
      enable: lr.enable === undefined ? true : toBool(lr.enable),
      interval: lr.interval == null ? '' : String(lr.interval),
      rotate: lr.rotate == null ? '' : String(lr.rotate),
      compress: toBool(lr.compress),
      compressDelay: toBool(lr.compress_delay),
      logs,
    }
  }

  let trustedAddrs: string[] = []
  const topEdge = root.edge
  if (isRecord(topEdge) && isRecord(topEdge.trusted)) {
    const addrs = topEdge.trusted.addrs
    if (Array.isArray(addrs)) {
      trustedAddrs = addrs.filter((x): x is string => typeof x === 'string')
    }
  }

  let httpCustomInclude: string[] = []
  if (isRecord(http) && isRecord(http.custom)) {
    const include = http.custom.include
    if (Array.isArray(include)) {
      httpCustomInclude = include.filter((x): x is string => typeof x === 'string')
    }
  }

  return {
    httpEdge,
    httpAdmin,
    streamEdge,
    streamAdmin,
    adminLimit,
    httpPlugins,
    streamPlugins,
    logRotate,
    trustedAddrs,
    httpCustomInclude,
  }
}

// ── 文本级编辑基础设施 ────────────────────────────────────────────────────

interface SplitContent {
  lines: string[]
  eol: string
  trailing: boolean
}

function splitContent(content: string): SplitContent {
  const eol = content.includes('\r\n') ? '\r\n' : '\n'
  const trailing = content.endsWith('\n')
  const lines = content.split(/\r?\n/)
  if (trailing && lines.length > 0 && lines[lines.length - 1] === '') lines.pop()
  return { lines, eol, trailing }
}

function joinContent(split: SplitContent): string {
  return split.lines.join(split.eol) + (split.trailing ? split.eol : '')
}

function isSkippable(line: string): boolean {
  return !line.trim() || line.trimStart().startsWith('#')
}

function indentOf(line: string): number {
  return line.length - line.trimStart().length
}

function escapeRegExp(s: string): string {
  return s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
}

function blockEnd(lines: string[], lineIdx: number, indent: number): number {
  for (let i = lineIdx + 1; i < lines.length; i++) {
    if (isSkippable(lines[i])) continue
    if (indentOf(lines[i]) <= indent) return i
  }
  return lines.length
}

function directChildIndent(lines: string[], start: number, end: number): number | null {
  let min = Infinity
  for (let i = start; i < end; i++) {
    if (isSkippable(lines[i])) continue
    min = Math.min(min, indentOf(lines[i]))
  }
  return Number.isFinite(min) ? min : null
}

function matchKeyLine(line: string, key: string): string | null {
  const m = new RegExp(`^\\s*${escapeRegExp(key)}\\s*:\\s*(.*)$`).exec(line)
  return m ? m[1] : null
}

function findRootKey(lines: string[], key: string): NodeLoc | null {
  const ci = directChildIndent(lines, 0, lines.length)
  if (ci === null) return null
  for (let i = 0; i < lines.length; i++) {
    if (isSkippable(lines[i]) || indentOf(lines[i]) !== ci) continue
    const value = matchKeyLine(lines[i], key)
    if (value !== null) {
      return { line: i, indent: ci, end: blockEnd(lines, i, ci), value }
    }
  }
  return null
}

function findDirectChild(lines: string[], parent: NodeLoc, key: string): NodeLoc | null {
  const ci = directChildIndent(lines, parent.line + 1, parent.end)
  if (ci === null) return null
  for (let i = parent.line + 1; i < parent.end; i++) {
    if (isSkippable(lines[i]) || indentOf(lines[i]) !== ci) continue
    const value = matchKeyLine(lines[i], key)
    if (value !== null) {
      return { line: i, indent: ci, end: blockEnd(lines, i, ci), value }
    }
  }
  return null
}

function locatePath(lines: string[], path: string[]): NodeLoc | null {
  let loc = findRootKey(lines, path[0])
  if (!loc) return null
  for (const key of path.slice(1)) {
    loc = findDirectChild(lines, loc, key)
    if (!loc) return null
  }
  return loc
}

interface ListenItemRange {
  start: number
  end: number
}

interface ListenBlock {
  items: ListenItemRange[]
  itemIndent: number | null
  end: number
}

function locateListenBlock(lines: string[], loc: NodeLoc): ListenBlock {
  const starts: number[] = []
  for (let i = loc.line + 1; i < loc.end; i++) {
    const trimmed = lines[i].trimStart()
    if (isSkippable(lines[i])) continue
    if (trimmed === '-' || trimmed.startsWith('- ')) starts.push(i)
  }
  if (starts.length === 0) return { items: [], itemIndent: null, end: loc.end }
  const itemIndent = Math.min(...starts.map((i) => indentOf(lines[i])))
  const itemStarts = starts.filter((i) => indentOf(lines[i]) === itemIndent)
  const items = itemStarts.map((start, idx) => ({
    start,
    end: idx + 1 < itemStarts.length ? itemStarts[idx + 1] : loc.end,
  }))
  return { items, itemIndent, end: loc.end }
}

function replaceValuePreserveComment(line: string, prefixRe: string, newValue: string): string | null {
  const re = new RegExp(`^(${prefixRe})(.*?)(\\s*(?:#.*)?)$`)
  const m = re.exec(line)
  if (!m) return null
  return `${m[1]}${newValue}${m[3]}`
}

function listenLocate(content: string, target: ListenTarget) {
  const split = splitContent(content)
  const loc = locatePath(split.lines, LISTEN_PATH[target])
  if (!loc) return null
  return { split, loc }
}

// ── 块路径创建与通用标量编辑（plugin_attr.log_rotate / edge.trusted.addrs） ──

function formatYamlKey(key: string): string {
  return /^[A-Za-z0-9_./-]+$/.test(key) ? key : JSON.stringify(key)
}

function isInlineEmptyValue(value: string): boolean {
  const raw = value.replace(/\s+#.*$/, '').trim()
  return raw === ''
}

function normalizeInlineEmpty(lines: string[], loc: NodeLoc, key: string): NodeLoc | null {
  const raw = loc.value.replace(/\s+#.*$/, '').trim()
  if (raw === '{}' || raw === '[]') {
    lines[loc.line] = `${' '.repeat(loc.indent)}${key}:`
    return locatePath(lines, [key])
  }
  return loc
}

/**
 * 确保 mapping 路径存在（缺失则追加块），返回最新定位。
 * 若中间层是带内容的行内映射/标量，放弃修改返回 null。
 */
function ensureMappingPath(split: SplitContent, path: string[]): NodeLoc | null {
  const { lines } = split
  const rootKey = path[0]
  let root = findRootKey(lines, rootKey)
  if (!root) {
    if (lines.length && lines[lines.length - 1].trim() !== '') {
      // 保持与常见 edge.env 一致：顶层块之间空一行
      if (!isSkippable(lines[lines.length - 1])) lines.push('')
    }
    lines.push(`${rootKey}:`)
    root = findRootKey(lines, rootKey)
    if (!root) return null
  } else {
    const normalized = normalizeInlineEmpty(lines, root, rootKey)
    if (!normalized) return null
    root = normalized
  }
  let current = root
  const walked = [rootKey]
  for (const key of path.slice(1)) {
    const child = findDirectChild(lines, current, key)
    if (!child) {
      if (!isInlineEmptyValue(current.value)) return null
      const ci = directChildIndent(lines, current.line + 1, current.end) ?? current.indent + 2
      lines.splice(current.end, 0, `${' '.repeat(ci)}${key}:`)
      walked.push(key)
      const fresh = locatePath(lines, walked)
      if (!fresh) return null
      current = fresh
      continue
    }
    const raw = child.value.replace(/\s+#.*$/, '').trim()
    if (raw === '{}') {
      lines[child.line] = `${' '.repeat(child.indent)}${key}:`
    } else if (raw !== '') {
      return null
    }
    walked.push(key)
    const fresh = locatePath(lines, walked)
    if (!fresh) return null
    current = fresh
  }
  return current
}

/** 在 mapping 路径下设置标量（缺失则插入）；返回是否成功。 */
function setScalarAtPath(split: SplitContent, path: string[], value: string, overwrite = true): boolean {
  const parentPath = path.slice(0, -1)
  const key = path[path.length - 1]
  const parent = ensureMappingPath(split, parentPath)
  if (!parent) return false
  const existing = findDirectChild(split.lines, parent, key)
  if (existing) {
    if (!overwrite) return true
    const replaced = replaceValuePreserveComment(split.lines[existing.line], `\\s*${escapeRegExp(key)}\\s*:\\s*`, value)
    if (replaced === null) return false
    split.lines[existing.line] = replaced
    return true
  }
  const ci = directChildIndent(split.lines, parent.line + 1, parent.end) ?? parent.indent + 2
  split.lines.splice(parent.end, 0, `${' '.repeat(ci)}${key}: ${value}`)
  return true
}

function boolLiteral(value: boolean): string {
  return value ? 'true' : 'false'
}

// ── plugin_attr.log_rotate ──────────────────────────────────────────────

const LOG_ROTATE_PATH = ['plugin_attr', 'log_rotate']
const LOG_ROTATE_DEFAULTS: Array<[string, string]> = [
  ['enable', 'true'],
  ['interval', '1h'],
  ['rotate', '6'],
  ['compress', 'true'],
  ['compress_delay', 'true'],
]

/** 确保 plugin_attr.log_rotate 块存在并补齐默认项；已存在则只补缺失字段。 */
export function ensureLogRotate(content: string): string {
  if (!content) return content
  const split = splitContent(content)
  const lr = ensureMappingPath(split, LOG_ROTATE_PATH)
  if (!lr) return content
  for (const [key, def] of LOG_ROTATE_DEFAULTS) {
    setScalarAtPath(split, [...LOG_ROTATE_PATH, key], def, false)
  }
  return joinContent(split)
}

/** 设置 log_rotate 顶层字段：interval / rotate 文本，compress / compressDelay 布尔。 */
export function setLogRotateField(
  content: string,
  field: 'enable' | 'interval' | 'rotate' | 'compress' | 'compressDelay',
  value: string | boolean,
): string {
  if (!content) return content
  let working = content
  const check = splitContent(working)
  if (!locatePath(check.lines, LOG_ROTATE_PATH)) {
    working = ensureLogRotate(working)
  }
  const split = splitContent(working)
  const key = field === 'compressDelay' ? 'compress_delay' : field
  const literal = typeof value === 'boolean' ? boolLiteral(value) : value.trim()
  if (!setScalarAtPath(split, [...LOG_ROTATE_PATH, key], literal)) return content
  return joinContent(split)
}

/** 添加按日志覆盖项（logs.<path>.interval/rotate）；同名已存在则原样返回。 */
export function addLogRotateLog(content: string, logPath: string, interval = '1d', rotate = '30'): string {
  if (!content || !logPath.trim()) return content
  let working = content
  const check = splitContent(working)
  if (!locatePath(check.lines, LOG_ROTATE_PATH)) working = ensureLogRotate(working)
  const split = splitContent(working)
  const logs = ensureMappingPath(split, [...LOG_ROTATE_PATH, 'logs'])
  if (!logs) return content
  if (findDirectChild(split.lines, logs, logPath)) return content
  const ci = directChildIndent(split.lines, logs.line + 1, logs.end) ?? logs.indent + 2
  split.lines.splice(logs.end, 0, `${' '.repeat(ci)}${formatYamlKey(logPath)}:`)
  const next = joinContent(split)
  const withInterval = setLogRotateLogField(next, logPath, 'interval', interval)
  return setLogRotateLogField(withInterval, logPath, 'rotate', rotate)
}

/** 设置某条按日志覆盖的 interval / rotate。 */
export function setLogRotateLogField(
  content: string,
  logPath: string,
  field: 'enable' | 'interval' | 'rotate' | 'compress' | 'compressDelay',
  value: string,
): string {
  if (!content) return content
  const split = splitContent(content)
  const logs = locatePath(split.lines, [...LOG_ROTATE_PATH, 'logs'])
  if (!logs) return content
  const entry = findDirectChild(split.lines, logs, logPath)
  if (!entry) return content
  const keyMap: Record<string, string> = {
    interval: 'interval',
    rotate: 'rotate',
    enable: 'enable',
    compress: 'compress',
    compressDelay: 'compress_delay',
  }
  if (!setScalarAtPath(split, [...LOG_ROTATE_PATH, 'logs', logPath, keyMap[field] ?? field], value.trim())) {
    return content
  }
  return joinContent(split)
}

/** 重命名按日志覆盖路径；新旧相同或新路径已存在时原样返回。 */
export function renameLogRotateLog(content: string, oldPath: string, newPath: string): string {
  if (!content || !newPath.trim() || oldPath === newPath) return content
  const split = splitContent(content)
  const logs = locatePath(split.lines, [...LOG_ROTATE_PATH, 'logs'])
  if (!logs) return content
  const entry = findDirectChild(split.lines, logs, oldPath)
  if (!entry) return content
  if (findDirectChild(split.lines, logs, newPath)) return content
  const line = split.lines[entry.line]
  const m = /^(\s*)(?:"[^"]*"|'[^']*'|[^:]+?)(\s*:.*)$/.exec(line)
  if (!m) return content
  split.lines[entry.line] = `${m[1]}${formatYamlKey(newPath)}${m[2]}`
  return joinContent(split)
}

/** 删除按日志覆盖项；删掉最后一项时同时移除 logs 块。 */
export function removeLogRotateLog(content: string, logPath: string): string {
  if (!content) return content
  const split = splitContent(content)
  const logs = locatePath(split.lines, [...LOG_ROTATE_PATH, 'logs'])
  if (!logs) return content
  const entry = findDirectChild(split.lines, logs, logPath)
  if (!entry) return content
  const childIndent = directChildIndent(split.lines, logs.line + 1, logs.end)
  let childCount = 0
  for (let i = logs.line + 1; i < logs.end; i++) {
    if (isSkippable(split.lines[i])) continue
    if (childIndent !== null && indentOf(split.lines[i]) === childIndent) childCount += 1
  }
  if (childCount <= 1) {
    split.lines.splice(logs.line, logs.end - logs.line)
  } else {
    split.lines.splice(entry.line, entry.end - entry.line)
  }
  return joinContent(split)
}

// ── edge.trusted.addrs ──────────────────────────────────────────────────

const TRUSTED_PATH = ['edge', 'trusted', 'addrs']

function locateTrustedList(split: SplitContent) {
  const loc = locatePath(split.lines, TRUSTED_PATH)
  if (!loc) return null
  return { loc, block: locateListenBlock(split.lines, loc) }
}

/** 追加受信地址；edge/trusted/addrs 缺失时创建块。 */
export function addTrustedAddr(content: string, addr: string): string {
  if (!content || !addr.trim()) return content
  const split = splitContent(content)
  let loc = locatePath(split.lines, TRUSTED_PATH)
  if (!loc) {
    loc = ensureMappingPath(split, TRUSTED_PATH)
    if (!loc) return content
  } else {
    loc = normalizeInlineEmpty(split.lines, loc, 'addrs') ?? loc
  }
  const raw = loc.value.replace(/\s+#.*$/, '').trim()
  if (raw && raw !== '[]') return content // flow 列表等不支持
  const block = locateListenBlock(split.lines, loc)
  const itemIndent = block.itemIndent ?? loc.indent + 2
  split.lines.splice(block.end, 0, `${' '.repeat(itemIndent)}- ${addr.trim()}`)
  return joinContent(split)
}

/** 修改第 index 条受信地址。 */
export function setTrustedAddr(content: string, index: number, addr: string): string {
  if (!content || !addr.trim()) return content
  const split = splitContent(content)
  const found = locateTrustedList(split)
  const item = found?.block.items[index]
  if (!found || !item) return content
  const replaced = replaceValuePreserveComment(split.lines[item.start], '\\s*-\\s*', addr.trim())
  if (replaced === null) return content
  split.lines[item.start] = replaced
  return joinContent(split)
}

/** 删除第 index 条受信地址；删除最后一项时移除 addrs 块。 */
export function removeTrustedAddr(content: string, index: number): string {
  if (!content) return content
  const split = splitContent(content)
  const found = locateTrustedList(split)
  if (!found || !found.block.items[index]) return content
  if (found.block.items.length <= 1) {
    split.lines.splice(found.loc.line, found.loc.end - found.loc.line)
  } else {
    const item = found.block.items[index]
    split.lines.splice(item.start, item.end - item.start)
  }
  return joinContent(split)
}

// ── 管理面上传上限 ──────────────────────────────────────────────────────

function adminLoc(split: SplitContent): NodeLoc | null {
  return locatePath(split.lines, ['deploy', 'http', 'admin'])
}

/** 文本级设置 deploy.http.admin.client_max_body_size；admin 块不存在或为流式写法时原样返回。 */
export function setAdminBodyLimit(content: string, value: string): string {
  if (!content) return content
  const split = splitContent(content)
  const admin = adminLoc(split)
  if (!admin) return content
  if (admin.value.trim() && !admin.value.trim().startsWith('#')) return content
  const { lines } = split
  for (let i = admin.line + 1; i < admin.end; i++) {
    if (isSkippable(lines[i])) continue
    const replaced = replaceValuePreserveComment(lines[i], '\\s*client_max_body_size\\s*:\\s*', value.trim())
    if (replaced !== null) {
      lines[i] = replaced
      return joinContent(split)
    }
  }
  const childIndent = directChildIndent(lines, admin.line + 1, admin.end) ?? admin.indent + 2
  lines.splice(admin.line + 1, 0, `${' '.repeat(childIndent)}client_max_body_size: ${value.trim()}`)
  return joinContent(split)
}

/** 按平台上限写成 `{platformMb}m`。 */
export function alignAdminBodyLimit(content: string, platformMb: number): string {
  return setAdminBodyLimit(content, `${platformMb}m`)
}

// ── 监听列表 ────────────────────────────────────────────────────────────

/** 修改指定监听项地址（对象 `- addr:` 或字符串 `- host:port`）。 */
export function setListenAddr(content: string, target: ListenTarget, index: number, addr: string): string {
  if (!content) return content
  const found = listenLocate(content, target)
  if (!found) return content
  const { split, loc } = found
  const block = locateListenBlock(split.lines, loc)
  const item = block.items[index]
  if (!item) return content
  const { lines } = split
  for (let i = item.start; i < item.end; i++) {
    const obj = replaceValuePreserveComment(lines[i], '\\s*(?:-\\s*)?addr\\s*:\\s*', addr)
    if (obj !== null) {
      lines[i] = obj
      return joinContent(split)
    }
    if (i === item.start && lines[i].trimStart().startsWith('- ')) {
      const str = replaceValuePreserveComment(lines[i], '\\s*-\\s*', addr)
      if (str !== null) {
        lines[i] = str
        return joinContent(split)
      }
    }
  }
  return content
}

/** 修改/插入监听项 ssl 或 udp 开关；保留行内注释。 */
export function setListenFlag(
  content: string,
  target: ListenTarget,
  index: number,
  flag: 'ssl' | 'udp',
  enabled: boolean,
): string {
  if (!content) return content
  const found = listenLocate(content, target)
  if (!found) return content
  const { split, loc } = found
  const block = locateListenBlock(split.lines, loc)
  const item = block.items[index]
  if (!item) return content
  const { lines } = split
  const flagRe = new RegExp(`^\\s*${flag}\\s*:\\s*`)
  for (let i = item.start; i < item.end; i++) {
    if (isSkippable(lines[i])) continue
    if (!flagRe.test(lines[i])) continue
    const replaced = replaceValuePreserveComment(lines[i], `\\s*${flag}\\s*:\\s*`, enabled ? 'true' : 'false')
    if (replaced !== null) {
      lines[i] = replaced
      return joinContent(split)
    }
  }
  if (!enabled) return content
  // 无该开关且需要开启：定位 addr 行；字符串条目先转对象写法
  const startLine = lines[item.start]
  let addrLine = item.start
  for (let i = item.start; i < item.end; i++) {
    if (/\baddr\s*:/.test(lines[i])) {
      addrLine = i
      break
    }
  }
  if (!/\baddr\s*:/.test(lines[addrLine]) && startLine.trimStart().startsWith('- ')) {
    const indent = indentOf(startLine)
    const addr = startLine
      .replace(/^\s*-\s*/, '')
      .replace(/\s+#.*$/, '')
      .trim()
    lines[addrLine] = `${' '.repeat(indent)}- addr: ${addr}`
  }
  const baseIndent = indentOf(lines[addrLine])
  lines.splice(addrLine + 1, 0, `${' '.repeat(baseIndent + 2)}${flag}: ${enabled ? 'true' : 'false'}`)
  return joinContent(split)
}

/** 向指定 listen 块末尾追加监听项。 */
export function addListenEntry(content: string, target: ListenTarget, addr: string): string {
  if (!content) return content
  const found = listenLocate(content, target)
  if (!found) return content
  const { split, loc } = found
  const { lines } = split
  const rawValue = loc.value.replace(/\s+#.*$/, '').trim()
  if (rawValue && rawValue !== '[]') return content
  if (rawValue === '[]') {
    lines[loc.line] = `${' '.repeat(loc.indent)}listen:`
  }
  const block = locateListenBlock(lines, loc)
  const itemIndent = block.itemIndent ?? loc.indent + 2
  lines.splice(block.end, 0, `${' '.repeat(itemIndent)}- addr: ${addr}`)
  return joinContent(split)
}

/** 删除指定监听项（调用方负责至少保留一条的业务约束）。 */
export function removeListenEntry(content: string, target: ListenTarget, index: number): string {
  if (!content) return content
  const found = listenLocate(content, target)
  if (!found) return content
  const { split, loc } = found
  const block = locateListenBlock(split.lines, loc)
  const item = block.items[index]
  if (!item) return content
  split.lines.splice(item.start, item.end - item.start)
  return joinContent(split)
}

// ── 插件开关 ────────────────────────────────────────────────────────────

/** 设置 ex_plugins / ex_stream_plugins 下已有插件布尔值，保留注释与其他键。 */
export function setPluginEnabled(content: string, group: PluginGroup, name: string, enabled: boolean): string {
  if (!content) return content
  const split = splitContent(content)
  const groupLoc = findRootKey(split.lines, group)
  if (!groupLoc) return content
  if (groupLoc.value.trim() && !groupLoc.value.trim().startsWith('#')) return content
  const ci = directChildIndent(split.lines, groupLoc.line + 1, groupLoc.end)
  if (ci === null) return content
  const re = new RegExp(`^(\\s*${escapeRegExp(name)}\\s*:\\s*)(true|false)(.*)$`, 'i')
  for (let i = groupLoc.line + 1; i < groupLoc.end; i++) {
    if (isSkippable(split.lines[i]) || indentOf(split.lines[i]) !== ci) continue
    const m = re.exec(split.lines[i])
    if (!m) continue
    split.lines[i] = `${m[1]}${enabled ? 'true' : 'false'}${m[3]}`
    return joinContent(split)
  }
  return content
}

// ── ex_plugins / ex_stream_plugins 增删改名 ──────────────────────────────

/** 追加插件开关条目（默认 true）；分组缺失时创建，同名已存在或分组为行内 map 时原样返回。 */
export function addPluginEntry(content: string, group: PluginGroup, name: string): string {
  if (!content || !name.trim()) return content
  const split = splitContent(content)
  const groupLoc = ensureMappingPath(split, [group])
  if (!groupLoc) return content
  if (findDirectChild(split.lines, groupLoc, name.trim())) return content
  const ci = directChildIndent(split.lines, groupLoc.line + 1, groupLoc.end) ?? groupLoc.indent + 2
  split.lines.splice(groupLoc.end, 0, `${' '.repeat(ci)}${formatYamlKey(name.trim())}: true`)
  return joinContent(split)
}

/** 改名插件键：保留原值形态（布尔/数字/对象子块）与行内注释；重复名或不存在时原样返回。 */
export function renamePluginEntry(content: string, group: PluginGroup, oldName: string, newName: string): string {
  if (!content || !oldName || !newName || oldName === newName) return content
  const split = splitContent(content)
  const groupLoc = findRootKey(split.lines, group)
  if (!groupLoc) return content
  const entry = findDirectChild(split.lines, groupLoc, oldName)
  if (!entry) return content
  if (findDirectChild(split.lines, groupLoc, newName)) return content
  const line = split.lines[entry.line]
  const m = /^(\s*)(?:"[^"]*"|'[^']*'|[^:]+?)(\s*:.*)$/.exec(line)
  if (!m) return content
  split.lines[entry.line] = `${m[1]}${formatYamlKey(newName)}${m[2]}`
  return joinContent(split)
}

/** 删除插件条目；删掉分组最后一项时移除整个分组块。 */
export function removePluginEntry(content: string, group: PluginGroup, name: string): string {
  if (!content) return content
  const split = splitContent(content)
  const groupLoc = findRootKey(split.lines, group)
  if (!groupLoc) return content
  const entry = findDirectChild(split.lines, groupLoc, name)
  if (!entry) return content
  const ci = directChildIndent(split.lines, groupLoc.line + 1, groupLoc.end)
  let hasOther = false
  if (ci !== null) {
    for (let i = groupLoc.line + 1; i < groupLoc.end; i++) {
      if (isSkippable(split.lines[i]) || indentOf(split.lines[i]) !== ci) continue
      if (i < entry.line || i >= entry.end) {
        hasOther = true
        break
      }
    }
  }
  const trimRange = (start: number, end: number, blockIndent: number): number => {
    let e = end
    while (e > start + 1 && isSkippable(split.lines[e - 1]) && indentOf(split.lines[e - 1]) <= blockIndent) e -= 1
    return e
  }
  if (!hasOther) {
    const end = trimRange(groupLoc.line, groupLoc.end, groupLoc.indent)
    split.lines.splice(groupLoc.line, end - groupLoc.line)
  } else {
    const end = trimRange(entry.line, entry.end, entry.indent)
    split.lines.splice(entry.line, end - entry.line)
  }
  return joinContent(split)
}

// ── 通用路径 / 列表编辑（专家页字段目录） ───────────────────────────────

function ensureListContainer(split: SplitContent, path: string[]): NodeLoc | null {
  let loc = locatePath(split.lines, path)
  if (!loc) {
    loc = ensureMappingPath(split, path)
    if (!loc) return null
  }
  const raw = loc.value.replace(/\s+#.*$/, '').trim()
  if (raw === '[]') {
    split.lines[loc.line] = `${' '.repeat(loc.indent)}${path[path.length - 1]}:`
    loc = locatePath(split.lines, path)
  } else if (raw !== '') {
    return null
  }
  return loc
}

/** 文本级设置任意 mapping 标量路径（缺失块时追加；保留注释/未知字段）；失败时返回原内容。 */
export function setEdgeEnvValue(content: string, path: string[], value: string): string {
  if (!content || path.length === 0) return content
  const split = splitContent(content)
  const trimmed = value.trim()
  if (!setScalarAtPath(split, path, trimmed)) return content
  return joinContent(split)
}

/** 文本级删除 mapping 路径（含其子块）；路径不存在时原样返回。 */
export function removeEdgeEnvKey(content: string, path: string[]): string {
  if (!content || path.length === 0) return content
  const split = splitContent(content)
  if (path.length === 1) {
    const loc = findRootKey(split.lines, path[0])
    if (!loc) return content
    split.lines.splice(loc.line, loc.end - loc.line)
    return joinContent(split)
  }
  const parent = locatePath(split.lines, path.slice(0, -1))
  if (!parent) return content
  const child = findDirectChild(split.lines, parent, path[path.length - 1])
  if (!child) return content
  split.lines.splice(child.line, child.end - child.line)
  return joinContent(split)
}

/** 字符串列表路径：追加一项（缺失/空 [] 时创建块）。 */
export function addStringListItem(content: string, path: string[], value: string): string {
  if (!content || !value.trim()) return content
  const split = splitContent(content)
  const loc = ensureListContainer(split, path)
  if (!loc) return content
  const block = locateListenBlock(split.lines, loc)
  const itemIndent = block.itemIndent ?? loc.indent + 2
  split.lines.splice(block.end, 0, `${' '.repeat(itemIndent)}- ${value.trim()}`)
  return joinContent(split)
}

/** 字符串列表路径：修改第 index 项（保留注释）。 */
export function setStringListItem(content: string, path: string[], index: number, value: string): string {
  if (!content || !value.trim()) return content
  const split = splitContent(content)
  const loc = locatePath(split.lines, path)
  if (!loc) return content
  const block = locateListenBlock(split.lines, loc)
  const item = block.items[index]
  if (!item) return content
  const replaced = replaceValuePreserveComment(split.lines[item.start], '\\s*-\\s*', value.trim())
  if (replaced === null) return content
  split.lines[item.start] = replaced
  return joinContent(split)
}

/** 字符串列表路径：删除第 index 项（删掉最后一项时移除整个列表键块）。 */
export function removeStringListItem(content: string, path: string[], index: number): string {
  if (!content) return content
  const split = splitContent(content)
  const loc = locatePath(split.lines, path)
  if (!loc) return content
  const block = locateListenBlock(split.lines, loc)
  const item = block.items[index]
  if (!item) return content
  if (block.items.length <= 1) {
    split.lines.splice(loc.line, loc.end - loc.line)
  } else {
    split.lines.splice(item.start, item.end - item.start)
  }
  return joinContent(split)
}

/** 对象数组列表（如 proxy_cache.zones / edge.admin_key）追加一项。 */
export function addObjectListItem(content: string, path: string[], entries: Array<[string, string]>): string {
  if (!content || entries.length === 0) return content
  const split = splitContent(content)
  const loc = ensureListContainer(split, path)
  if (!loc) return content
  const block = locateListenBlock(split.lines, loc)
  const itemIndent = block.itemIndent ?? loc.indent + 2
  const pad = ' '.repeat(itemIndent)
  const childPad = ' '.repeat(itemIndent + 2)
  const lines = entries.map(([k, v], i) =>
    i === 0 ? `${pad}- ${formatYamlKey(k)}: ${v}` : `${childPad}${formatYamlKey(k)}: ${v}`,
  )
  split.lines.splice(block.end, 0, ...lines)
  return joinContent(split)
}

/** 对象数组列表：修改第 index 项的字段（含首行 `- key: val`）。 */
export function setObjectListItemField(
  content: string,
  path: string[],
  index: number,
  field: string,
  value: string,
): string {
  if (!content) return content
  const split = splitContent(content)
  const loc = locatePath(split.lines, path)
  if (!loc) return content
  const block = locateListenBlock(split.lines, loc)
  const item = block.items[index]
  if (!item) return content
  const fieldRe = new RegExp(`^\\s*(?:-\\s*)?${escapeRegExp(field)}\\s*:`)
  for (let i = item.start; i < item.end; i++) {
    if (isSkippable(split.lines[i])) continue
    if (!fieldRe.test(split.lines[i])) continue
    const replaced = replaceValuePreserveComment(
      split.lines[i],
      `\\s*(?:-\\s*)?${escapeRegExp(field)}\\s*:\\s*`,
      value.trim(),
    )
    if (replaced === null) return content
    split.lines[i] = replaced
    return joinContent(split)
  }
  const itemIndent = indentOf(split.lines[item.start])
  split.lines.splice(item.end, 0, `${' '.repeat(itemIndent + 2)}${formatYamlKey(field)}: ${value.trim()}`)
  return joinContent(split)
}

/** 对象数组列表：删除第 index 项（删掉最后一项时移除整个列表键块）。 */
export function removeObjectListItem(content: string, path: string[], index: number): string {
  if (!content) return content
  const split = splitContent(content)
  const loc = locatePath(split.lines, path)
  if (!loc) return content
  const block = locateListenBlock(split.lines, loc)
  const item = block.items[index]
  if (!item) return content
  if (block.items.length <= 1) {
    split.lines.splice(loc.line, loc.end - loc.line)
  } else {
    split.lines.splice(item.start, item.end - item.start)
  }
  return joinContent(split)
}

const KNOWN_TOP_KEYS = new Set(['deploy', 'ex_plugins', 'ex_stream_plugins', 'plugin_attr', 'edge'])
const KNOWN_PLUGIN_ATTR_KEYS = new Set([
  'log_rotate',
  'monitor',
  'proxy_cache',
  'security_corerule',
  'traffic_limit_count',
  'server_info',
])

function collectLeafPaths(prefix: string, value: unknown, out: string[], depth = 0): void {
  if (isRecord(value) && depth < 3) {
    const entries = Object.entries(value)
    if (entries.length === 0) {
      out.push(prefix)
      return
    }
    for (const [k, v] of entries) collectLeafPaths(`${prefix}.${k}`, v, out, depth + 1)
    return
  }
  out.push(prefix)
}

/** 专家页「未识别配置」检测：至少覆盖顶层未知键与 plugin_attr 下未知插件（列出叶子路径摘要）。 */
export function collectUnknownEdgeEnvPaths(content: string): string[] {
  if (!content || !content.trim()) return []
  let root: unknown
  try {
    root = parse(content)
  } catch {
    return []
  }
  if (!isRecord(root)) return []
  const out: string[] = []
  for (const [key, value] of Object.entries(root)) {
    if (!KNOWN_TOP_KEYS.has(key)) collectLeafPaths(key, value, out)
  }
  if (isRecord(root.plugin_attr)) {
    for (const [key, value] of Object.entries(root.plugin_attr)) {
      if (!KNOWN_PLUGIN_ATTR_KEYS.has(key)) collectLeafPaths(`plugin_attr.${key}`, value, out)
    }
  }
  return Array.from(new Set(out))
}

// ── 模块级开关（NO 前缀重命名） ────────────────────────────────────────

export type EdgeEnvModuleState = 'enabled' | 'disabled' | 'absent'

function renameDirectChildKey(line: string, oldKey: string, newKey: string): string | null {
  const re = new RegExp(`^(\\s*)(["']?)${escapeRegExp(oldKey)}\\2(\\s*:.*)$`)
  const m = re.exec(line)
  if (!m) return null
  return `${m[1]}${formatYamlKey(newKey)}${m[3]}`
}

/** 读取模块启用态：有 `key` → enabled；有 `NOkey` → disabled；否则 absent。 */
export function getEdgeEnvModuleState(content: string, parentPath: string[], key: string): EdgeEnvModuleState {
  if (!content) return 'absent'
  const split = splitContent(content)
  const parent = locatePath(split.lines, parentPath)
  if (!parent) return 'absent'
  if (findDirectChild(split.lines, parent, key)) return 'enabled'
  if (findDirectChild(split.lines, parent, `NO${key}`)) return 'disabled'
  return 'absent'
}

/**
 * 切换模块开关（文本级）：
 * - 关闭：将 `key` 行改名为 `NOkey`（块内容/注释保留）；
 * - 开启：将 `NOkey` 改回 `key`；两者都不存在时补建空块 `key:`；
 * - 父级块不存在（如 HTTP 模块已禁用时的子模块）时原样返回。
 */
export function setEdgeEnvModuleEnabled(content: string, parentPath: string[], key: string, enabled: boolean): string {
  if (!content) return content
  const split = splitContent(content)
  const parent = locatePath(split.lines, parentPath)
  if (!parent) return content
  const enabledLoc = findDirectChild(split.lines, parent, key)
  const disabledKey = `NO${key}`
  const disabledLoc = findDirectChild(split.lines, parent, disabledKey)
  if (enabled) {
    if (enabledLoc) return content
    if (disabledLoc) {
      const replaced = renameDirectChildKey(split.lines[disabledLoc.line], disabledKey, key)
      if (replaced === null) return content
      split.lines[disabledLoc.line] = replaced
      return joinContent(split)
    }
    const created = ensureMappingPath(split, [...parentPath, key])
    if (!created) return content
    return joinContent(split)
  }
  if (disabledLoc) return content
  if (!enabledLoc) return content
  const replaced = renameDirectChildKey(split.lines[enabledLoc.line], key, disabledKey)
  if (replaced === null) return content
  split.lines[enabledLoc.line] = replaced
  return joinContent(split)
}
