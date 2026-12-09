/** ECharts 配置构建器：分时 / K 线 / 情绪周期。 */

import type { EChartsOption } from 'echarts'
import type { KlineBar, MinutePoint, TrendPoint } from '@/api/types'
import { fmtHands, fmtPrice } from './format'

const UP = '#ff4d5e'
const DOWN = '#18c98a'
const GOLD = '#f4c96b'
const ORANGE = '#ff9638'
const BLUE = '#56a2ff'
const PURPLE = '#a78bfa'
const TEXT = '#a4b1c5'
const MUTED = '#6c7a90'
const GRID = 'rgba(132,152,184,0.09)'
const AXIS = 'rgba(132,152,184,0.22)'

const TOOLTIP = {
  backgroundColor: 'rgba(15,22,34,0.96)',
  borderColor: 'rgba(132,152,184,0.3)',
  borderWidth: 1,
  padding: [8, 11],
  textStyle: { color: '#e9eff9', fontSize: 12, fontFamily: 'Consolas, monospace' },
  extraCssText: 'border-radius:8px;box-shadow:0 10px 30px rgba(0,0,0,.4);',
}

function emptyOption(text: string): EChartsOption {
  return {
    backgroundColor: 'transparent',
    graphic: [
      {
        type: 'text',
        left: 'center',
        top: 'middle',
        style: { text, fill: MUTED, fontSize: 14, fontFamily: 'Microsoft YaHei' },
      },
    ],
  }
}

function rgba(hex: string, alpha: number): string {
  const value = hex.replace('#', '')
  const r = parseInt(value.slice(0, 2), 16)
  const g = parseInt(value.slice(2, 4), 16)
  const b = parseInt(value.slice(4, 6), 16)
  return `rgba(${r},${g},${b},${alpha})`
}

function areaGradient(hex: string, top = 0.14): Record<string, unknown> {
  return {
    type: 'linear',
    x: 0,
    y: 0,
    x2: 0,
    y2: 1,
    colorStops: [
      { offset: 0, color: rgba(hex, top) },
      { offset: 0.6, color: rgba(hex, 0.025) },
      { offset: 1, color: rgba(hex, 0) },
    ],
  }
}

function axisCommon() {
  return {
    axisLine: { lineStyle: { color: AXIS } },
    axisTick: { show: false },
    splitLine: { show: true, lineStyle: { color: GRID } },
    axisLabel: { color: MUTED, fontSize: 10, fontFamily: 'Consolas, monospace' },
  }
}

// ───────────────────────── 分时图 ─────────────────────────

export function buildMinuteOption(
  points: MinutePoint[],
  prevClose: number,
  currentPrice: number,
  limitUp: number,
  limitDown: number,
): EChartsOption {
  if (!points.length) return emptyOption('暂无分时数据')

  const data = points.map((p) => ({ ...p }))
  if (currentPrice > 0) data[data.length - 1].price = currentPrice

  const xData = data.map((p) => p.time)
  const prices = data.map((p) => p.price)
  const last = prices[prices.length - 1]
  const base = prevClose > 0 ? prevClose : prices[0]
  const color = last >= base ? UP : DOWN

  let cumAmount = 0
  let cumVolume = 0
  const avg = data.map((p) => {
    if (p.volume > 0) {
      cumAmount += p.price * p.volume
      cumVolume += p.volume
    }
    return cumVolume > 0 ? cumAmount / cumVolume : p.price
  })

  const maxPrice = Math.max(...prices, base)
  const minPrice = Math.min(...prices, base)
  const deviation = Math.max(maxPrice - base, base - minPrice, base * 0.003)
  const yMax = base + deviation * 1.1
  const yMin = base - deviation * 1.1
  const maxVolume = Math.max(1, ...data.map((p) => p.volume))

  const volumeColors = data.map((p, i) => {
    const reference = i > 0 ? data[i - 1].price : base
    return p.price >= reference ? UP : DOWN
  })

  return {
    backgroundColor: 'transparent',
    animation: false,
    legend: {
      data: ['价格', '均价'],
      top: 2,
      left: 6,
      itemWidth: 12,
      itemHeight: 3,
      textStyle: { color: TEXT, fontSize: 10 },
    },
    tooltip: {
      ...TOOLTIP,
      trigger: 'axis',
      axisPointer: {
        type: 'cross',
        lineStyle: { color: 'rgba(132,152,184,0.4)' },
        crossStyle: { color: 'rgba(132,152,184,0.4)' },
        label: { backgroundColor: '#26344a', color: '#e9eff9', fontSize: 10 },
      },
      formatter: (params: any) => {
        const first = Array.isArray(params) ? params[0] : params
        const idx = first?.dataIndex ?? 0
        const point = data[idx]
        if (!point) return ''
        const pct = base ? ((point.price / base - 1) * 100).toFixed(2) : '0.00'
        const sign = Number(pct) >= 0 ? '+' : ''
        return [
          `<b>${point.time}</b>`,
          `价格  <span style="color:${color}">${fmtPrice(point.price)}</span>  (${sign}${pct}%)`,
          `均价  ${fmtPrice(avg[idx])}`,
          `成交量 ${fmtHands(point.volume)}`,
        ].join('<br/>')
      },
    },
    axisPointer: { link: [{ xAxisIndex: 'all' }] },
    grid: [
      { left: 58, right: 18, top: 30, height: '60%' },
      { left: 58, right: 18, top: '75%', height: '15%' },
    ],
    xAxis: [
      {
        type: 'category',
        data: xData,
        boundaryGap: false,
        gridIndex: 0,
        axisLabel: { show: false },
        axisLine: { lineStyle: { color: AXIS } },
        axisTick: { show: false },
        splitLine: { show: false },
      },
      {
        type: 'category',
        data: xData,
        boundaryGap: false,
        gridIndex: 1,
        axisLabel: {
          color: MUTED,
          fontSize: 9.5,
          fontFamily: 'Consolas, monospace',
          hideOverlap: true,
        },
        axisLine: { lineStyle: { color: AXIS } },
        axisTick: { show: false },
        splitLine: { show: false },
      },
    ],
    yAxis: [
      {
        type: 'value',
        gridIndex: 0,
        min: Number(yMin.toFixed(3)),
        max: Number(yMax.toFixed(3)),
        ...axisCommon(),
        axisLabel: {
          color: MUTED,
          fontSize: 9.5,
          fontFamily: 'Consolas, monospace',
          formatter: (value: number) => fmtPrice(value),
        },
      },
      {
        type: 'value',
        gridIndex: 1,
        min: 0,
        max: maxVolume,
        splitLine: { show: false },
        axisLabel: { show: false },
        axisLine: { show: false },
        axisTick: { show: false },
      },
    ],
    series: [
      {
        name: '价格',
        type: 'line',
        data: prices,
        xAxisIndex: 0,
        yAxisIndex: 0,
        symbol: 'none',
        lineStyle: { color, width: 1.5 },
        areaStyle: { color: areaGradient(color) },
        z: 3,
        markLine: {
          silent: true,
          symbol: 'none',
          lineStyle: { color: 'rgba(154,167,186,0.5)', type: 'dashed', width: 1 },
          label: {
            color: MUTED,
            fontSize: 9,
            position: 'insideEndTop',
            formatter: (item: any) => item.name,
          },
          data: [
            { yAxis: base, name: '昨收' },
            ...(limitUp > 0 ? [{ yAxis: limitUp, name: '涨停', lineStyle: { color: rgba(UP, 0.55), type: 'dashed' } }] : []),
            ...(limitDown > 0 ? [{ yAxis: limitDown, name: '跌停', lineStyle: { color: rgba(DOWN, 0.55), type: 'dashed' } }] : []),
          ],
        },
      },
      {
        name: '均价',
        type: 'line',
        data: avg,
        xAxisIndex: 0,
        yAxisIndex: 0,
        symbol: 'none',
        lineStyle: { color: GOLD, width: 1.1, type: 'solid' },
        z: 2,
      },
      {
        name: '成交量',
        type: 'bar',
        data: data.map((point, index) => ({
          value: point.volume,
          itemStyle: { color: volumeColors[index], opacity: 0.55 },
        })),
        xAxisIndex: 1,
        yAxisIndex: 1,
        barWidth: '58%',
      },
    ] as any,
  }
}

// ───────────────────────── K 线图 ─────────────────────────

function maSeries(closes: number[], period: number): (number | null)[] {
  const out: (number | null)[] = []
  let sum = 0
  for (let i = 0; i < closes.length; i += 1) {
    sum += closes[i]
    if (i >= period) sum -= closes[i - period]
    out.push(i >= period - 1 ? sum / period : null)
  }
  return out
}

export function buildKlineOption(
  fullBars: KlineBar[],
  windowSize: number,
  prevClose: number,
  currentPrice: number,
  period: 'day' | 'min1' | 'min5',
): EChartsOption {
  if (!fullBars.length) return emptyOption('暂无K线数据')

  const closes = fullBars.map((bar) => bar.close)
  const ma5 = maSeries(closes, 5)
  const ma10 = maSeries(closes, 10)
  const ma20 = maSeries(closes, 20)

  const start = Math.max(0, fullBars.length - windowSize)
  const visibleBars = fullBars.slice(start)

  // 分钟 K 跨交易日时插入空槽，避免把隔夜跳空画成连续蜡烛
  const items: (KlineBar | null)[] = []
  const itemBarIndex: number[] = []
  for (let i = 0; i < visibleBars.length; i += 1) {
    if (
      i > 0 &&
      period !== 'day' &&
      visibleBars[i].time.slice(0, 10) !== visibleBars[i - 1].time.slice(0, 10)
    ) {
      items.push(null)
      itemBarIndex.push(-1)
    }
    items.push(visibleBars[i])
    itemBarIndex.push(i)
  }

  const xData = items.map((bar) => (bar ? bar.time : ''))
  const candles = items.map((bar) =>
    bar ? [bar.open, bar.close, bar.low, bar.high] : '-',
  )
  const volumes = items.map((bar) =>
    bar
      ? {
          value: bar.volume,
          itemStyle: {
            color: bar.close >= bar.open ? rgba(UP, 0.55) : rgba(DOWN, 0.55),
          },
        }
      : '-',
  )

  const visibleMa = (series: (number | null)[]) => {
    const sliced = series.slice(start)
    return itemBarIndex.map((index) => (index >= 0 ? sliced[index] : '-'))
  }

  const multiDay =
    period !== 'day' &&
    new Set(fullBars.map((bar) => bar.time.slice(0, 10))).size > 1

  const axisFormatter = (value: string) => {
    if (period === 'day') return value.length >= 10 ? value.slice(5) : value
    if (multiDay && value.includes(' ')) {
      const [date, clock] = value.split(' ')
      return `${date.slice(5)} ${clock}`
    }
    const parts = value.split(' ')
    return parts[1] ?? value
  }

  return {
    backgroundColor: 'transparent',
    animation: false,
    legend: {
      data: ['MA5', 'MA10', 'MA20'],
      top: 2,
      left: 6,
      itemWidth: 12,
      itemHeight: 3,
      textStyle: { color: TEXT, fontSize: 10 },
    },
    tooltip: {
      ...TOOLTIP,
      trigger: 'axis',
      axisPointer: {
        type: 'cross',
        lineStyle: { color: 'rgba(132,152,184,0.4)' },
        crossStyle: { color: 'rgba(132,152,184,0.4)' },
        label: { backgroundColor: '#26344a', color: '#e9eff9', fontSize: 10 },
      },
      formatter: (params: any) => {
        const first = Array.isArray(params) ? params[0] : params
        const idx = first?.dataIndex ?? 0
        const bar = items[idx]
        if (!bar) return ''
        let j = idx - 1
        while (j >= 0 && !items[j]) j -= 1
        const prevBar = j >= 0 ? items[j] : null
        const ref = prevBar ? prevBar.close : prevClose || bar.open
        const change = bar.close - ref
        const pct = ref ? (change / ref) * 100 : 0
        const sign = change >= 0 ? '+' : ''
        return [
          `<b>${bar.time}</b>`,
          `开 ${fmtPrice(bar.open)}　高 ${fmtPrice(bar.high)}`,
          `低 ${fmtPrice(bar.low)}　收 ${fmtPrice(bar.close)}`,
          `涨跌 <span style="color:${change >= 0 ? UP : DOWN}">${sign}${fmtPrice(change)} (${sign}${pct.toFixed(2)}%)</span>`,
          `成交量 ${fmtHands(bar.volume)}`,
        ].join('<br/>')
      },
    },
    axisPointer: { link: [{ xAxisIndex: 'all' }] },
    grid: [
      { left: 58, right: 18, top: 26, height: '60%' },
      { left: 58, right: 18, top: '74%', height: '14%' },
    ],
    xAxis: [
      {
        type: 'category',
        data: xData,
        gridIndex: 0,
        axisLabel: { show: false },
        axisLine: { lineStyle: { color: AXIS } },
        axisTick: { show: false },
        splitLine: { show: false },
      },
      {
        type: 'category',
        data: xData,
        gridIndex: 1,
        axisLabel: {
          color: MUTED,
          fontSize: 9.5,
          fontFamily: 'Consolas, monospace',
          hideOverlap: true,
          formatter: axisFormatter,
        },
        axisLine: { lineStyle: { color: AXIS } },
        axisTick: { show: false },
        splitLine: { show: false },
      },
    ],
    yAxis: [
      {
        type: 'value',
        gridIndex: 0,
        scale: true,
        ...axisCommon(),
        axisLabel: {
          color: MUTED,
          fontSize: 9.5,
          fontFamily: 'Consolas, monospace',
          formatter: (value: number) => fmtPrice(value),
        },
      },
      {
        type: 'value',
        gridIndex: 1,
        splitLine: { show: false },
        axisLabel: { show: false },
        axisLine: { show: false },
        axisTick: { show: false },
      },
    ],
    dataZoom: [
      { type: 'inside', xAxisIndex: [0, 1], start: 0, end: 100 },
      {
        type: 'slider',
        xAxisIndex: [0, 1],
        bottom: 4,
        height: 14,
        borderColor: 'transparent',
        backgroundColor: 'rgba(255,255,255,0.03)',
        fillerColor: 'rgba(86,162,255,0.14)',
        handleStyle: { color: '#56a2ff', borderColor: '#56a2ff' },
        moveHandleStyle: { color: 'rgba(86,162,255,0.5)' },
        textStyle: { color: MUTED, fontSize: 9 },
        dataBackground: {
          lineStyle: { color: 'rgba(132,152,184,0.3)' },
          areaStyle: { color: 'rgba(132,152,184,0.12)' },
        },
        selectedDataBackground: {
          lineStyle: { color: 'rgba(86,162,255,0.6)' },
          areaStyle: { color: 'rgba(86,162,255,0.14)' },
        },
      },
    ],
    series: [
      {
        name: 'K线',
        type: 'candlestick',
        data: candles,
        xAxisIndex: 0,
        yAxisIndex: 0,
        itemStyle: {
          color: UP,
          color0: DOWN,
          borderColor: UP,
          borderColor0: DOWN,
        },
        markLine: currentPrice > 0
          ? {
              silent: true,
              symbol: 'none',
              lineStyle: { color: 'rgba(154,167,186,0.55)', type: 'dashed', width: 1 },
              label: {
                position: 'insideEndTop',
                color: MUTED,
                fontSize: 9,
                formatter: () => fmtPrice(currentPrice),
              },
              data: [{ yAxis: currentPrice }],
            }
          : undefined,
      },
      {
        name: 'MA5',
        type: 'line',
        data: visibleMa(ma5),
        xAxisIndex: 0,
        yAxisIndex: 0,
        symbol: 'none',
        lineStyle: { color: '#ffffff', width: 1, opacity: 0.85 },
        emphasis: { disabled: true },
      },
      {
        name: 'MA10',
        type: 'line',
        data: visibleMa(ma10),
        xAxisIndex: 0,
        yAxisIndex: 0,
        symbol: 'none',
        lineStyle: { color: GOLD, width: 1, opacity: 0.9 },
        emphasis: { disabled: true },
      },
      {
        name: 'MA20',
        type: 'line',
        data: visibleMa(ma20),
        xAxisIndex: 0,
        yAxisIndex: 0,
        symbol: 'none',
        lineStyle: { color: '#ff6bb5', width: 1, opacity: 0.9 },
        emphasis: { disabled: true },
      },
      {
        name: '成交量',
        type: 'bar',
        data: volumes,
        xAxisIndex: 1,
        yAxisIndex: 1,
        barWidth: '60%',
      },
    ] as any,
  }
}

// ───────────────────────── 情绪周期 ─────────────────────────

export function buildEmotionOption(trend: TrendPoint[]): EChartsOption {
  if (!trend.length) {
    return emptyOption('暂无历史快照，先打开几次连板梯队')
  }

  const xData = trend.map((item) => item.qdate_display.slice(5))
  const maxUp = Math.max(1, ...trend.map((item) => item.up))
  const maxHighest = Math.max(4, ...trend.map((item) => item.highest))

  return {
    backgroundColor: 'transparent',
    animation: false,
    legend: {
      data: ['涨停家数', '炸板率', '最高板', '晋级率'],
      top: 4,
      left: 'center',
      itemWidth: 14,
      itemHeight: 8,
      textStyle: { color: TEXT, fontSize: 11 },
    },
    tooltip: {
      ...TOOLTIP,
      trigger: 'axis',
      axisPointer: {
        type: 'cross',
        lineStyle: { color: 'rgba(132,152,184,0.35)' },
        crossStyle: { color: 'rgba(132,152,184,0.35)' },
        label: { backgroundColor: '#26344a', color: '#e9eff9', fontSize: 10 },
      },
      formatter: (params: any) => {
        const list = Array.isArray(params) ? params : [params]
        const idx = list[0]?.dataIndex ?? 0
        const row = trend[idx]
        if (!row) return ''
        return [
          `<b>${row.qdate_display}</b>`,
          `涨停家数　<span style="color:${UP}">${row.up}</span> 只`,
          `炸板家数　${row.broken} 只（${row.rate.toFixed(1)}%）`,
          `最高板　　<span style="color:${GOLD}">${row.highest} 板</span>`,
          `晋级率　　${row.promo === null ? '—' : `<span style="color:${BLUE}">${row.promo.toFixed(1)}%</span> (${row.promo_hit}/${row.promo_total})`}`,
        ].join('<br/>')
      },
    },
    grid: { left: 50, right: 108, top: 44, bottom: 56 },
    xAxis: {
      type: 'category',
      data: xData,
      axisLine: { lineStyle: { color: AXIS } },
      axisTick: { show: false },
      axisLabel: {
        color: MUTED,
        fontSize: 9.5,
        fontFamily: 'Consolas, monospace',
        hideOverlap: true,
      },
      splitLine: { show: false },
    },
    yAxis: [
      {
        type: 'value',
        name: '家数',
        nameTextStyle: { color: MUTED, fontSize: 10 },
        min: 0,
        max: Math.ceil(maxUp * 1.15),
        splitLine: { lineStyle: { color: GRID } },
        axisLabel: { color: MUTED, fontSize: 9.5 },
        axisLine: { show: false },
      },
      {
        type: 'value',
        name: '比例',
        nameTextStyle: { color: ORANGE, fontSize: 10 },
        min: 0,
        max: 100,
        position: 'right',
        splitLine: { show: false },
        axisLabel: { color: ORANGE, fontSize: 9.5, formatter: '{value}%' },
        axisLine: { show: false },
      },
      {
        type: 'value',
        name: '最高板',
        nameTextStyle: { color: GOLD, fontSize: 10 },
        min: 0,
        max: maxHighest + 2,
        position: 'right',
        offset: 52,
        splitLine: { show: false },
        axisLabel: { color: GOLD, fontSize: 9.5 },
        axisLine: { show: false },
      },
    ],
    dataZoom: [
      { type: 'inside', start: Math.max(0, 100 - (18 / Math.max(trend.length, 18)) * 100), end: 100 },
      {
        type: 'slider',
        bottom: 6,
        height: 14,
        borderColor: 'transparent',
        backgroundColor: 'rgba(255,255,255,0.03)',
        fillerColor: 'rgba(86,162,255,0.14)',
        handleStyle: { color: BLUE, borderColor: BLUE },
        textStyle: { color: MUTED, fontSize: 9 },
        start: Math.max(0, 100 - (18 / Math.max(trend.length, 18)) * 100),
        end: 100,
      },
    ],
    series: [
      {
        name: '涨停家数',
        type: 'bar',
        data: trend.map((item) => item.up),
        barWidth: '48%',
        itemStyle: {
          borderRadius: [4, 4, 0, 0],
          color: {
            type: 'linear',
            x: 0, y: 0, x2: 0, y2: 1,
            colorStops: [
              { offset: 0, color: '#ff6b7a' },
              { offset: 1, color: 'rgba(255,77,94,0.25)' },
            ],
          },
        },
      },
      {
        name: '炸板率',
        type: 'line',
        yAxisIndex: 1,
        data: trend.map((item) => item.rate),
        symbol: 'circle',
        symbolSize: 5,
        lineStyle: { color: ORANGE, width: 1.6 },
        itemStyle: { color: ORANGE },
      },
      {
        name: '最高板',
        type: 'line',
        yAxisIndex: 2,
        data: trend.map((item) => item.highest),
        symbol: 'diamond',
        symbolSize: 7,
        lineStyle: { color: GOLD, width: 1.6 },
        itemStyle: { color: GOLD },
      },
      {
        name: '晋级率',
        type: 'line',
        yAxisIndex: 1,
        data: trend.map((item) => item.promo),
        symbol: 'circle',
        symbolSize: 5,
        connectNulls: false,
        lineStyle: { color: BLUE, width: 1.4, type: 'dashed' },
        itemStyle: { color: BLUE },
      },
    ],
    media: [
      {
        query: { maxWidth: 560 },
        option: {
          grid: { left: 34, right: 66, top: 48, bottom: 48 },
          legend: {
            top: 2,
            left: 'center',
            itemWidth: 9,
            itemHeight: 6,
            itemGap: 6,
            textStyle: { color: TEXT, fontSize: 9.5 },
          },
          yAxis: [
            { name: '' },
            {
              name: '',
              position: 'right',
              offset: 0,
              axisLabel: { color: ORANGE, fontSize: 8.5, formatter: '{value}%' },
            },
            {
              name: '',
              position: 'right',
              offset: 38,
              axisLabel: { color: GOLD, fontSize: 8.5 },
            },
          ],
        },
      },
    ],
  }
}
