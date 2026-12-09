/** 数字与盘面格式化工具。 */

export function clamp(value: number, min: number, max: number) {
  return Math.min(max, Math.max(min, value))
}

export function fmtPrice(value: number, digits = 2): string {
  if (!Number.isFinite(value) || value === 0) return '—'
  return value.toFixed(digits)
}

export function fmtPct(value: number, digits = 2): string {
  if (!Number.isFinite(value)) return '—'
  const sign = value > 0 ? '+' : ''
  return `${sign}${value.toFixed(digits)}%`
}

/** 不带正号的百分比（比率类指标用，如炸板率 / 晋级率） */
export function fmtPercent(value: number | null | undefined, digits = 2): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return '—'
  return `${value.toFixed(digits)}%`
}

export function fmtSigned(value: number, digits = 2): string {
  if (!Number.isFinite(value)) return '—'
  const sign = value > 0 ? '+' : ''
  return `${sign}${value.toFixed(digits)}`
}

/** 元 → 亿 / 万 / 元 */
export function fmtAmount(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value) || value === 0) return '—'
  const abs = Math.abs(value)
  if (abs >= 1e8) return `${(value / 1e8).toFixed(2)}亿`
  if (abs >= 1e4) return `${(value / 1e4).toFixed(0)}万`
  return value.toFixed(0)
}

/** 股 → 手 / 万手 */
export function fmtShares(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return '—'
  const hands = value / 100
  if (hands >= 1e8) return `${(hands / 1e8).toFixed(2)}亿手`
  if (hands >= 1e4) return `${(hands / 1e4).toFixed(1)}万手`
  return `${hands.toFixed(0)}手`
}

/** 手 → 手 / 万手 */
export function fmtHands(hands: number | null | undefined): string {
  if (hands === null || hands === undefined || !Number.isFinite(hands)) return '—'
  if (hands >= 1e4) return `${(hands / 1e4).toFixed(2)}万手`
  return `${hands.toFixed(0)}手`
}

export type Tone = 'up' | 'down' | 'flat'

export function tone(value: number): Tone {
  if (value > 0) return 'up'
  if (value < 0) return 'down'
  return 'flat'
}

export function pctBarWidth(value: number, maxAbs = 10): number {
  return clamp((Math.abs(value) / maxAbs) * 100, 0, 100)
}

/** 东财封板 / 涨跌停对比 */
export function fmtLimitDistance(pct: number, isLimitUp: boolean, limitUp: number): string {
  if (limitUp <= 0) return '—'
  if (isLimitUp) return '封板'
  return `${pct.toFixed(2)}%`
}

/** "20261209115600" → "11:56:00" */
export function fmtQuoteTime(raw: string): string {
  if (raw && raw.length >= 14) {
    return `${raw.slice(8, 10)}:${raw.slice(10, 12)}:${raw.slice(12, 14)}`
  }
  return ''
}

/** "20261209" → "2026-12-09" */
export function fmtCompactDate(raw: string): string {
  if (raw && raw.length === 8) return `${raw.slice(0, 4)}-${raw.slice(4, 6)}-${raw.slice(6)}`
  return raw
}

export function fmtClock(date: Date): string {
  return new Intl.DateTimeFormat('zh-CN', {
    timeZone: 'Asia/Shanghai',
    hour12: false,
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  }).format(date)
}

export function fmtDateTime(date: Date): string {
  return new Intl.DateTimeFormat('zh-CN', {
    timeZone: 'Asia/Shanghai',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false,
  }).format(date)
}

/** 北京时间下的 YYYY-MM-DD（用于 K 线补齐今日蜡烛的兜底日期） */
export function chinaDateString(date = new Date()): string {
  try {
    const parts = new Intl.DateTimeFormat('en-US', {
      timeZone: 'Asia/Shanghai',
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
    }).formatToParts(date)
    const get = (type: string) => parts.find((p) => p.type === type)?.value ?? ''
    return `${get('year')}-${get('month')}-${get('day')}`
  } catch {
    return date.toISOString().slice(0, 10)
  }
}

/** 图表 x 轴标签压缩 */
export function axisLabel(time: string, period: 'day' | 'min1' | 'min5'): string {
  if (period === 'day') return time.length >= 10 ? time.slice(5) : time
  if (time.includes(' ')) {
    const [, clock] = time.split(' ')
    return clock
  }
  return time
}

export function downloadCsv(filename: string, rows: (string | number)[][]) {
  const escape = (cell: string | number) => {
    const text = String(cell ?? '')
    return /[",\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text
  }
  const content = '﻿' + rows.map((row) => row.map(escape).join(',')).join('\n')
  const blob = new Blob([content], { type: 'text/csv;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  a.click()
  URL.revokeObjectURL(url)
}
