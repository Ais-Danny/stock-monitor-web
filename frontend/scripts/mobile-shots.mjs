import { chromium } from 'playwright-core'
import { ensureLogin } from './login-helper.mjs'

const BASE = process.env.BASE_URL || 'http://127.0.0.1:8000'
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
const context = await browser.newContext({
  viewport: { width: 390, height: 844 },
  deviceScaleFactor: 2,
  isMobile: true,
  hasTouch: true,
  userAgent:
    'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1',
})
const page = await context.newPage()
const errors = []
page.on('console', (m) => {
  if (m.type() === 'error' && !m.text().includes('Failed to load resource')) errors.push(m.text())
})
page.on('pageerror', (e) => errors.push(e.message))

await ensureLogin(page, BASE)

async function pageConfig(page) {
  return page.evaluate(async () => (await fetch('/api/config')).json())
}

async function pageReorder(page, codes) {
  await page.evaluate(async (codes) => {
    await fetch('/api/config/reorder', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ codes }),
    })
  }, codes)
}

async function go(route, wait = 5000) {
  await page.goto(`${BASE}/#/${route}`, { waitUntil: 'domcontentloaded' })
  await page.waitForTimeout(wait)
  const overflow = await page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth,
    clientWidth: document.documentElement.clientWidth,
  }))
  console.log(route, 'overflow', overflow)
  await page.screenshot({ path: `../shots/mobile-${route}.png` })
}

await go('watchlist', 6500)

const cfgBefore = await pageConfig(page)
const card = page.locator('.swipe-card').first()
await card.evaluate((el) => el.scrollIntoView({ block: 'center' }))
await page.waitForTimeout(500)
let box = await card.boundingBox()
if (box) {
  const x = box.x + box.width / 2
  const y = box.y + box.height / 2
  // 长按 650ms 后向下拖动
  await page.mouse.move(x, y)
  await page.mouse.down()
  await page.waitForTimeout(650)
  await page.mouse.move(x, y + 120, { steps: 12 })
  await page.waitForTimeout(300)
  await page.screenshot({ path: '../shots/mobile-watchlist-drag.png' })
  await page.mouse.up()
  await page.waitForTimeout(1500)
  const cfgAfterDrag = await pageConfig(page)
  console.log(
    'long-press reorder changed:',
    JSON.stringify(cfgBefore.stock_list) !== JSON.stringify(cfgAfterDrag.stock_list),
  )
}

// 还原顺序并重载页面
await pageReorder(page, cfgBefore.stock_list)
await page.reload({ waitUntil: 'domcontentloaded' })
await page.waitForTimeout(5500)

// 左滑显示删除
const swipeCard = page.locator('.swipe-card').first()
await swipeCard.scrollIntoViewIfNeeded()
await page.waitForTimeout(400)
box = await swipeCard.boundingBox()
if (box) {
  const x = box.x + box.width * 0.7
  const y = box.y + box.height / 2
  await page.mouse.move(x, y)
  await page.mouse.down()
  await page.mouse.move(x - 110, y, { steps: 10 })
  await page.mouse.up()
  await page.waitForTimeout(600)
  const transform = await swipeCard.evaluate((el) => getComputedStyle(el).transform)
  console.log('swipe transform:', transform)
  await page.screenshot({ path: '../shots/mobile-watchlist-swipe.png' })

  // 点击滑出的删除按钮（接受确认框）
  page.once('dialog', (dialog) => dialog.accept())
  await page.locator('.swipe-item').first().locator('.swipe-delete.right').click()
  await page.waitForTimeout(1500)
  const cfgAfterDelete = await pageConfig(page)
  console.log('swipe delete removed:', cfgAfterDelete.stock_list.length < cfgBefore.stock_list.length)
  await pageReorder(page, cfgBefore.stock_list)
}

await go('ladder', 6500)
await page.goto(`${BASE}/#/ladder`, { waitUntil: 'domcontentloaded' })
await page.waitForTimeout(6000)
const row = page.locator('.ladder-table tbody tr').first()
if (await row.count()) {
  await row.tap()
  await page.waitForTimeout(4000)
  console.log('detail visible', await page.locator('.detail-dialog').count())
  await page.screenshot({ path: '../shots/mobile-detail.png' })
  const sideBtn = page.locator('.tab-tools .mobile-only')
  if (await sideBtn.count()) {
    // 手机端默认展开盘口；若被收起则重新展开后再截图
    const open = await page
      .locator('.detail-dialog')
      .evaluate((el) => el.classList.contains('mobile-side-open'))
    if (!open) {
      await sideBtn.tap()
      await page.waitForTimeout(800)
    }
    await page.screenshot({ path: '../shots/mobile-detail-side.png' })
  }
  await page.locator('.tab-btn').nth(1).tap()
  await page.waitForTimeout(3000)
  await page.screenshot({ path: '../shots/mobile-detail-day.png' })
  await page.locator('.close-btn').tap()
}
await go('auction', 5000)
await go('history', 5000)
await go('emotion', 5000)
await go('ranking', 5000)

console.log('ERRORS', errors.length ? errors : 'none')
await browser.close()
