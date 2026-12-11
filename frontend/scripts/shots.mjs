import { chromium } from 'playwright-core'
import { mkdirSync } from 'node:fs'
import { ensureLogin } from './login-helper.mjs'

const BASE = process.env.BASE_URL || 'http://127.0.0.1:8000'
const OUT = '../shots'
mkdirSync(OUT, { recursive: true })

const executablePath =
  process.env.CHROME_PATH ||
  (process.platform === 'win32'
    ? 'C:/Program Files/Google/Chrome/Application/chrome.exe'
    : process.platform === 'darwin'
      ? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
      : '/usr/bin/google-chrome')

const browser = await chromium.launch({
  headless: true,
  executablePath,
})
const page = await browser.newPage({ viewport: { width: 1600, height: 1000 } })
const errors = []
page.on('console', (msg) => {
  if (msg.type() === 'error' && !msg.text().includes('Failed to load resource')) {
    errors.push(`console: ${msg.text()}`)
  }
})
page.on('pageerror', (err) => errors.push(`pageerror: ${err.message}`))

await ensureLogin(page, BASE)

async function wait(ms) {
  await page.waitForTimeout(ms)
}

async function gotoRoute(route, waitMs = 4000) {
  await page.goto(`${BASE}/#/${route}`, { waitUntil: 'domcontentloaded' })
  await wait(waitMs)
}

async function shot(name) {
  await page.screenshot({ path: `${OUT}/${name}.png` })
  console.log('shot', name)
}

// 1. 自选
await gotoRoute('watchlist', 6000)
console.log('watch rows:', await page.locator('.quote-table tbody tr').count())
console.log('quoted names:', (await page.locator('.stock-name').allTextContents()).slice(0, 5))
await shot('watchlist')

// 2. 连板梯队
await gotoRoute('ladder', 7000)
console.log('ladder rows:', await page.locator('.ladder-table tbody tr').count())
console.log('ladder title:', await page.locator('.date-badge').first().textContent().catch(() => 'none'))
await shot('ladder')

// 3. 个股详情（从梯队首行打开）
const row = page.locator('.ladder-table tbody tr').first()
if (await row.count()) {
  await row.click()
  await page.waitForTimeout(5000)
  console.log('detail visible:', await page.locator('.detail-dialog').count())
  console.log('detail canvases:', await page.locator('.detail-dialog canvas').count())
  await shot('detail-minute')
  // 切到日K
  await page.locator('.tab-btn').nth(1).click()
  await page.waitForTimeout(4000)
  await shot('detail-day')
  // 切到 5分
  await page.locator('.tab-btn').nth(3).click()
  await page.waitForTimeout(3000)
  await shot('detail-min5')
  await page.keyboard.press('Escape')
  await page.waitForTimeout(500)
} else {
  console.log('no ladder rows to open detail')
}

// 4. 竞价
await gotoRoute('auction', 6000)
console.log('auction rows:', await page.locator('.auction-table tbody tr').count())
await shot('auction')

// 5. 历史复盘
await gotoRoute('history', 6000)
console.log('history dates:', await page.locator('.date-row').count())
console.log('history rows:', await page.locator('.ladder-table tbody tr').count())
await shot('history')

// 6. 情绪周期
await gotoRoute('emotion', 5000)
console.log('emotion canvases:', await page.locator('canvas').count())
await shot('emotion')

// 7. 市场异动
await gotoRoute('ranking', 5000)
console.log('ranking rows:', await page.locator('.ranking-table tbody tr').count())
await shot('ranking')

// 8. 搜索弹窗
await page.locator('.search-btn').click()
await page.waitForTimeout(600)
await page.locator('.search-dialog input').fill('茅台')
await page.locator('.search-dialog input').press('Enter')
await page.waitForTimeout(2500)
console.log('search results:', await page.locator('.result-row').count())
await shot('search')
await page.keyboard.press('Escape')

console.log('ERRORS:', errors.length ? errors : 'none')
await browser.close()
