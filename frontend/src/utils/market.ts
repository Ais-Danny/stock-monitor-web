/** A 股交易时段判断。统一按北京时间，不随浏览器或服务器时区漂移。 */

export type SessionPhase = 'weekend' | 'preopen' | 'auction' | 'trading' | 'lunch' | 'closed'

export interface SessionInfo {
  phase: SessionPhase
  label: string
  trading: boolean
  tone: 'up' | 'gold' | 'blue' | 'muted'
}

const CN_TZ = 'Asia/Shanghai'
const WEEKDAY: Record<string, number> = {
  Sun: 0,
  Mon: 1,
  Tue: 2,
  Wed: 3,
  Thu: 4,
  Fri: 5,
  Sat: 6,
}

function chinaParts(date: Date): { weekday: number; minutes: number } {
  try {
    const parts = new Intl.DateTimeFormat('en-US', {
      timeZone: CN_TZ,
      hourCycle: 'h23',
      weekday: 'short',
      hour: '2-digit',
      minute: '2-digit',
    }).formatToParts(date)
    const get = (type: string) => parts.find((p) => p.type === type)?.value ?? ''
    const rawHour = Number(get('hour'))
    const hour = Number.isFinite(rawHour) && rawHour < 24 ? rawHour : 0
    const minute = Number(get('minute')) || 0
    return {
      weekday: WEEKDAY[get('weekday')] ?? date.getDay(),
      minutes: hour * 60 + minute,
    }
  } catch {
    return {
      weekday: date.getDay(),
      minutes: date.getHours() * 60 + date.getMinutes(),
    }
  }
}

export function isWeekend(date = new Date()): boolean {
  const { weekday } = chinaParts(date)
  return weekday === 0 || weekday === 6
}

export function isTradingTime(date = new Date()): boolean {
  const { weekday, minutes } = chinaParts(date)
  if (weekday === 0 || weekday === 6) return false
  return (
    (minutes >= 9 * 60 + 15 && minutes <= 11 * 60 + 30) ||
    (minutes >= 13 * 60 && minutes <= 15 * 60)
  )
}

export function getSession(date = new Date()): SessionInfo {
  const { weekday, minutes } = chinaParts(date)
  if (weekday === 0 || weekday === 6) {
    return { phase: 'weekend', label: '周末休市', trading: false, tone: 'muted' }
  }
  if (minutes < 9 * 60 + 15) {
    return { phase: 'preopen', label: '未开盘', trading: false, tone: 'muted' }
  }
  if (minutes < 9 * 60 + 30) {
    return { phase: 'auction', label: '集合竞价', trading: true, tone: 'gold' }
  }
  if (minutes <= 11 * 60 + 30) {
    return { phase: 'trading', label: '交易中', trading: true, tone: 'up' }
  }
  if (minutes < 13 * 60) {
    return { phase: 'lunch', label: '午间休市', trading: false, tone: 'blue' }
  }
  if (minutes <= 15 * 60) {
    return { phase: 'trading', label: '交易中', trading: true, tone: 'up' }
  }
  return { phase: 'closed', label: '已收盘', trading: false, tone: 'muted' }
}

/** 非交易时段把轮询降频到 30 秒以上，避免空转。 */
export function effectiveInterval(baseMs: number, date = new Date()): number {
  return isTradingTime(date) ? Math.max(500, baseMs) : Math.max(30000, baseMs)
}
