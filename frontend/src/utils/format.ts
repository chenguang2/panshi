/**
 * 日期/文件大小格式化工具。
 *
 * Phase 1 收敛：替代散落在 12+ 视图中的本地 formatDate 实现与
 * useClusterUtils 中的 formatDate / formatPublishDateTime 导出，
 * 以及 useClusterStaticResources 的 formatFileSize。
 * 各函数与迁移前的历史输出保持同语义（统一 2 位零填充）。
 */

/**
 * 后端时间解析：所有模型时间列均为 datetime.utcnow()（naive UTC），
 * isoformat() 输出无时区后缀（如 2026-09-14T08:00:00）。
 * 无后缀视为 UTC；带 Z / ±hh:mm 后缀的原样解析。
 */
export function parseBackendDate(s: string): Date {
  // 剥掉尾部人类可读括号注记（备份包 meta 历史格式 " (Asia/Shanghai)"——非合法
  // ISO，存量包已固化该格式），再做时区后缀判定
  const cleaned = s.replace(/\s*\([^()]*\)\s*$/, '')
  return /[Zz]|[+-]\d{2}:?\d{2}$/.test(cleaned) ? new Date(cleaned) : new Date(cleaned + 'Z')
}

/** dash 格式 `YYYY-MM-DD HH:mm`（分钟精度，Asia/Shanghai 时区）。历史 useClusterUtils.formatDate 同语义。 */
export function formatDate(dateStr: string | null | undefined): string {
  if (!dateStr) return '-'
  try {
    const d = parseBackendDate(dateStr)
    const parts = new Intl.DateTimeFormat('zh-CN', {
      timeZone: 'Asia/Shanghai',
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
      hour12: false,
    }).formatToParts(d)
    const get = (type: string) => parts.find((p) => p.type === type)?.value ?? '00'
    return `${get('year')}-${get('month')}-${get('day')} ${get('hour')}:${get('minute')}`
  } catch {
    return dateStr
  }
}

/** dash 格式 `YYYY-MM-DD HH:mm:ss`（含秒，Asia/Shanghai 时区）。审计日志等需要秒级 dash 时间戳的场景。 */
export function formatDateTimeDash(dateStr: string | null | undefined): string {
  if (!dateStr) return '-'
  try {
    const d = parseBackendDate(dateStr)
    // 显式指定 Asia/Shanghai 时区，避免浏览器/OS 时区差异
    const parts = new Intl.DateTimeFormat('zh-CN', {
      timeZone: 'Asia/Shanghai',
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
      hour12: false,
    }).formatToParts(d)
    const get = (type: string) => parts.find((p) => p.type === type)?.value ?? '00'
    return `${get('year')}-${get('month')}-${get('day')} ${get('hour')}:${get('minute')}:${get('second')}`
  } catch {
    return dateStr
  }
}

/** dash 格式 `YYYY-MM-DD HH:mm:ss`（含秒，Asia/Shanghai 时区；time-format-dash-unification 后 slash 形态退役）。 */
export function formatDateTime(dateStr: string | null | undefined): string {
  if (!dateStr) return '-'
  try {
    const d = parseBackendDate(dateStr)
    if (isNaN(d.getTime())) return 'Invalid Date'
    const parts = new Intl.DateTimeFormat('zh-CN', {
      timeZone: 'Asia/Shanghai',
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
      hour12: false,
    }).formatToParts(d)
    const get = (type: string) => parts.find((p) => p.type === type)?.value ?? '00'
    return `${get('year')}-${get('month')}-${get('day')} ${get('hour')}:${get('minute')}:${get('second')}`
  } catch {
    return dateStr
  }
}

export function formatMonthDayTime(dateStr: string | null | undefined): string {
  if (!dateStr) return '-'
  try {
    return parseBackendDate(dateStr).toLocaleString('zh-CN', {
      timeZone: 'Asia/Shanghai',
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
    })
  } catch {
    return dateStr
  }
}

/** dash 格式 `YYYY-MM-DD`（纯日期，Asia/Shanghai 时区；time-format-dash-unification 统一后 slash 形态退役）。 */
export function formatDateOnly(dateStr: string | null | undefined): string {
  if (!dateStr) return '-'
  try {
    const d = parseBackendDate(dateStr)
    if (isNaN(d.getTime())) return 'Invalid Date'
    const parts = new Intl.DateTimeFormat('zh-CN', {
      timeZone: 'Asia/Shanghai',
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
    }).formatToParts(d)
    const get = (type: string) => parts.find((p) => p.type === type)?.value ?? ''
    return `${get('year')}-${get('month')}-${get('day')}`
  } catch {
    return dateStr
  }
}

/** 完整发布时间（Asia/Shanghai 时区，含秒）。历史 formatPublishDateTime 同语义。 */
export function formatPublishDateTime(isoStr: string | null): string {
  if (!isoStr) return ''
  try {
    const d = parseBackendDate(isoStr)
    if (isNaN(d.getTime())) return isoStr || ''
    const parts = new Intl.DateTimeFormat('zh-CN', {
      timeZone: 'Asia/Shanghai',
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
      hour12: false,
    }).formatToParts(d)
    const get = (type: string) => parts.find((p) => p.type === type)?.value ?? '00'
    // dash 含秒（time-format-dash-unification：与 formatDateTime 家族统一，slash 形态退役）
    return `${get('year')}-${get('month')}-${get('day')} ${get('hour')}:${get('minute')}:${get('second')}`
  } catch {
    return isoStr || ''
  }
}

/**
 * 紧凑耗时（表格/列表列用）：`45s` / `3m20s` / `1h05m`。
 * 负值钳为 0；null/NaN 返回「—」（渲染侧据此显示占位，不留空）。
 */
export function formatDurationCompact(seconds: number | null | undefined): string {
  if (seconds == null || !Number.isFinite(seconds)) return '—'
  const total = Math.max(0, Math.round(seconds))
  if (total < 60) return `${total}s`
  const minutes = Math.floor(total / 60)
  const restSec = total % 60
  if (minutes < 60) return restSec === 0 ? `${minutes}m` : `${minutes}m${String(restSec).padStart(2, '0')}s`
  const hours = Math.floor(minutes / 60)
  const restMin = minutes % 60
  return restMin === 0 ? `${hours}h` : `${hours}h${String(restMin).padStart(2, '0')}m`
}

/**
 * 两个后端时间戳之间的秒数（任一端缺失返回 null）。
 * 两端都走 parseBackendDate（naive UTC 按 UTC 解析，见 AGENTS #26），
 * 禁止视图里直接 `new Date(a) - new Date(b)` 读后端时间。
 */
export function durationSeconds(from: string | null | undefined, to: string | null | undefined): number | null {
  if (!from || !to) return null
  const start = parseBackendDate(from).getTime()
  const end = parseBackendDate(to).getTime()
  if (!Number.isFinite(start) || !Number.isFinite(end)) return null
  return Math.max(0, Math.round((end - start) / 1000))
}

/** 人类可读文件大小（B / KB / MB / GB）。历史 useClusterStaticResources.formatFileSize 同语义。 */
/**
 * 本地「当前时刻」时钟串（HH:mm:ss，固定 24 小时制）。
 *
 * 执行日志前缀统一走这里（R2-05）：`toLocaleTimeString()` 随浏览器 locale 变体
 * （en-US 为 `1:23:45 PM`），同一平台换台机器就是另一种格式；本函数不依赖 locale。
 */
export function formatClock(date: Date = new Date()): string {
  const p = (n: number) => String(n).padStart(2, '0')
  return `${p(date.getHours())}:${p(date.getMinutes())}:${p(date.getSeconds())}`
}

export function formatFileSize(bytes: number): string {
  if (bytes < 1024) return bytes + ' B'
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB'
  if (bytes < 1024 * 1024 * 1024) return (bytes / (1024 * 1024)).toFixed(1) + ' MB'
  return (bytes / (1024 * 1024 * 1024)).toFixed(2) + ' GB'
}

/**
 * epoch 秒 → `YYYY-MM-DD HH:mm:ss`（Asia/Shanghai，与 formatDateTime 同展示时区）。
 * 用于来自 ClickHouse 的 epoch 时间戳（如 node-health last_seen_ts）——其字符串
 * 形态是采集端服务器时区，不可套 parseBackendDate 的 naive-UTC 解析（#26）。
 */
export function formatEpochDateTime(epochSeconds: number | null | undefined): string {
  if (epochSeconds === null || epochSeconds === undefined || Number.isNaN(epochSeconds)) return '-'
  const parts = new Intl.DateTimeFormat('zh-CN', {
    timeZone: 'Asia/Shanghai',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false,
  }).formatToParts(new Date(epochSeconds * 1000))
  const get = (type: string) => parts.find((p) => p.type === type)?.value ?? ''
  return `${get('year')}-${get('month')}-${get('day')} ${get('hour')}:${get('minute')}:${get('second')}`
}

/**
 * 相对时间（node-management-ux-batch2 2.1 / design D3）：
 * <1min「刚刚」/ N 分钟前 / N 小时前 / N 天前（<7 天）/ 更早回落 formatDateOnly。
 * 差值为负（客户端时钟回拨 / 后端时钟漂移）钳为 0 →「刚刚」。
 * 解析走 parseBackendDate（naive UTC 按 UTC 解析，#26 语义）。空值返回空串（渲染侧据此不展示）。
 */
export function formatRelativeTime(dateStr: string | null | undefined): string {
  if (!dateStr) return ''
  try {
    const diffSec = Math.max(0, Math.floor((Date.now() - parseBackendDate(dateStr).getTime()) / 1000))
    if (diffSec < 60) return '刚刚'
    const minutes = Math.floor(diffSec / 60)
    if (minutes < 60) return `${minutes} 分钟前`
    const hours = Math.floor(minutes / 60)
    if (hours < 24) return `${hours} 小时前`
    const days = Math.floor(hours / 24)
    if (days < 7) return `${days} 天前`
    return formatDateOnly(dateStr)
  } catch {
    return ''
  }
}
