import { chromium } from 'playwright-core'

const BASE = process.env.E2E_BASE || 'http://127.0.0.1:8001'
const executablePath =
  process.env.CHROME_PATH ||
  (process.platform === 'win32'
    ? 'C:/Program Files/Google/Chrome/Application/chrome.exe'
    : process.platform === 'darwin'
      ? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
      : '/usr/bin/google-chrome')

const browser = await chromium.launch({ headless: true, executablePath })
const errors = []

async function newPage() {
  const context = await browser.newContext({ viewport: { width: 1440, height: 950 } })
  const page = await context.newPage()
  page.on('pageerror', (err) => errors.push(`pageerror: ${err.message}`))
  page.on('console', (msg) => {
    if (msg.type() === 'error' && !msg.text().includes('Failed to load resource')) {
      errors.push(`console: ${msg.text()}`)
    }
  })
  return { context, page }
}

async function login(page, username, password) {
  await page.goto(`${BASE}/#/watchlist`, { waitUntil: 'domcontentloaded' })
  await page.waitForSelector('.auth-page', { timeout: 15000 })
  const inputs = page.locator('.auth-form input')
  await inputs.nth(0).fill(username)
  await inputs.nth(1).fill(password)
  await page.locator('.auth-submit').click()
}

async function forceChange(page, currentPassword, newPassword) {
  await page.waitForSelector('.auth-page', { timeout: 15000 })
  await page.waitForTimeout(800)
  const inputs = page.locator('.auth-form input')
  await inputs.nth(0).fill(currentPassword)
  await inputs.nth(1).fill(newPassword)
  await inputs.nth(2).fill(newPassword)
  await page.locator('.auth-submit').click()
}

async function configOf(page) {
  return page.evaluate(async () => {
    const res = await fetch('/api/config')
    return res.json()
  })
}

async function waitWatchlist(page) {
  await page.waitForURL('**/#/watchlist', { timeout: 15000 })
  await page.waitForSelector('.quote-table tbody tr', { timeout: 20000 })
}

try {
  // ── 管理员首次登录 + 强制改密 + 创建用户 ──
  const admin = await newPage()
  await login(admin.page, 'admin', 'admin')
  await admin.page.waitForURL('**/#/change-password**', { timeout: 15000 })
  await forceChange(admin.page, 'admin', 'admin12345')
  await waitWatchlist(admin.page)
  const adminConfig = await configOf(admin.page)
  console.log('admin watchlist', adminConfig.stock_list.length)

  await admin.page.goto(`${BASE}/#/admin/users`, { waitUntil: 'domcontentloaded' })
  await admin.page.waitForSelector('.users-table', { timeout: 15000 })
  await admin.page.getByRole('button', { name: '新增用户' }).click()
  await admin.page.waitForSelector('.dialog', { timeout: 5000 })
  const createInputs = admin.page.locator('.dialog .form-field input')
  await createInputs.nth(0).fill('user1')
  await createInputs.nth(1).fill('用户一')
  await createInputs.nth(2).fill('user12345')
  await admin.page.locator('.dialog-actions .btn-primary').click()
  await admin.page.waitForSelector('.users-table >> text=user1', { timeout: 10000 })
  console.log('admin created user1')

  // ── 普通用户首次登录 + 强制改密 + 自选隔离 ──
  const user = await newPage()
  await login(user.page, 'user1', 'user12345')
  await user.page.waitForURL('**/#/change-password**', { timeout: 15000 })
  await forceChange(user.page, 'user12345', 'user123456')
  await waitWatchlist(user.page)
  const userConfigBefore = await configOf(user.page)
  console.log('user watchlist', userConfigBefore.stock_list.length)

  await user.page.evaluate(async () => {
    await fetch('/api/config/add', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ code: 'sh600519' }),
    })
  })
  await user.page.waitForTimeout(1200)
  const userConfigAfter = await configOf(user.page)
  console.log('user has 600519', userConfigAfter.stock_list.includes('sh600519'))

  const adminConfigAfter = await configOf(admin.page)
  console.log(
    'admin isolated',
    !adminConfigAfter.stock_list.includes('sh600519'),
    'admin count',
    adminConfigAfter.stock_list.length,
  )

  // ── 普通用户不能访问管理员页 ──
  await user.page.goto(`${BASE}/#/admin/users`, { waitUntil: 'domcontentloaded' })
  await user.page.waitForTimeout(1000)
  console.log('user redirected from admin', user.page.url().includes('/watchlist'))

  // ── 退出登录 / 401 守卫 ──
  await user.page.goto(`${BASE}/#/watchlist`, { waitUntil: 'domcontentloaded' })
  await user.page.waitForTimeout(800)
  await user.page.locator('.user-trigger').click()
  await user.page.getByRole('button', { name: '退出登录' }).click()
  await user.page.waitForSelector('.auth-page', { timeout: 10000 })
  console.log('logout to login page', true)

  // 未登录访问业务页 → 登录
  await user.page.goto(`${BASE}/#/ladder`, { waitUntil: 'domcontentloaded' })
  await user.page.waitForSelector('.auth-page', { timeout: 10000 })
  console.log('unauth redirect to login', true)

  console.log('ERRORS', errors.length ? errors : 'none')
  await admin.context.close()
  await user.context.close()
} finally {
  await browser.close()
}
