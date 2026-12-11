/**
 * 视觉验收脚本的登录助手。
 * 优先使用 SM_USERNAME / SM_PASSWORD；首次强制改密时使用 SM_NEW_PASSWORD。
 */
export async function ensureLogin(page, base) {
  const username = process.env.SM_USERNAME || 'admin'
  const password = process.env.SM_PASSWORD || 'admin'
  const newPassword = process.env.SM_NEW_PASSWORD || 'admin12345'

  await page.goto(`${base}/#/login`, { waitUntil: 'domcontentloaded' })
  await page.waitForTimeout(1000)
  let authCount = await page.locator('.auth-page').count()
  if (!authCount) {
    // 已登录（会话 Cookie 仍有效），路由守卫已跳到业务页
    return
  }

  let inputs = page.locator('.auth-form input')
  let count = await inputs.count()
  if (count === 2) {
    await inputs.nth(0).fill(username)
    await inputs.nth(1).fill(password)
    await page.locator('.auth-submit').click()
    await page.waitForTimeout(1400)
    authCount = await page.locator('.auth-page').count()
    if (!authCount) return
    inputs = page.locator('.auth-form input')
    count = await inputs.count()
  }

  if (count === 3) {
    await inputs.nth(0).fill(password)
    await inputs.nth(1).fill(newPassword)
    await inputs.nth(2).fill(newPassword)
    await page.locator('.auth-submit').click()
    await page.waitForTimeout(1600)
    authCount = await page.locator('.auth-page').count()
    if (!authCount) return
  }

  const error = await page.locator('.auth-error').textContent().catch(() => '')
  throw new Error(`登录/首登改密失败：${error || '未知错误'}`)
}
