/* global process */
/**
 * Plays the app in a real Edge window (headless), on a laptop and on a phone width.
 *
 *   node scripts/browser-check.mjs <folder that holds node_modules/playwright-core> [smoke|hindi] [folder for screenshots]
 *
 * The app must run already (CHECK_URL, default http://127.0.0.1:5055) and hold the sample companies
 * of `flask demo-fresh`. The login comes from the environment (CHECK_EMAIL, CHECK_PASSWORD) and is
 * never written anywhere. "smoke" only reads: it opens every page of the owner and fails when a page
 * throws an error, shows nothing or is wider than the screen. "hindi" does the same with the login's
 * language set to Hindi, and puts the language back at the end.
 */
import { createRequire } from 'node:module'
import { join, resolve } from 'node:path'

const [folder = '.', mode = 'smoke', shots = ''] = process.argv.slice(2)
const tools = createRequire(join(resolve(folder), 'package.json'))
const { chromium } = tools('playwright-core')

const base = process.env.CHECK_URL ?? 'http://127.0.0.1:5055'
const edge =
  process.env.CHECK_BROWSER ?? 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'
const companyName = process.env.CHECK_COMPANY ?? 'Kumudini'

const SCREENS = {
  laptop: { width: 1366, height: 700 },
  phone: { width: 390, height: 844 },
}
const PAGES = [
  '/',
  '/office',
  '/office?view=list',
  '/office?view=chart',
  '/chat',
  '/money',
  '/stock',
  '/control',
  '/control/decisions',
  '/control/rules',
  '/control/team',
  '/control/use',
  '/control/this-company',
]

async function login(page) {
  await page.goto(base + '/login')
  await page.fill('input[type=email]', process.env.CHECK_EMAIL)
  await page.fill('input[type=password]', process.env.CHECK_PASSWORD)
  await page.click('button[type=submit]')
  await page.waitForTimeout(2500)
  if (page.url().includes('/login')) throw new Error('could not log in')
  // Choose the sample company that the check is about
  const found = await page.evaluate(async (name) => {
    const me = await (await fetch('/api/v1/me')).json()
    const company = me.memberships.find((each) => each.company_name.startsWith(name))
    return company ? { company: company.company_id, user: me.user.id } : null
  }, companyName)
  if (!found) throw new Error(`no company that starts with ${companyName}`)
  await page.evaluate((id) => {
    localStorage.setItem('businessos.companyId', id)
  }, found.company)
}

async function setLanguage(page, language) {
  const ok = await page.evaluate(async (value) => {
    const token = document.cookie
      .split('; ')
      .find((each) => each.startsWith('XSRF-TOKEN='))
      ?.split('=')[1]
    const response = await fetch('/api/v1/me/language', {
      method: 'PUT',
      headers: {
        'Content-Type': 'application/json',
        'X-XSRF-Token': decodeURIComponent(token ?? ''),
      },
      body: JSON.stringify({ language: value }),
    })
    return response.ok
  }, language)
  if (!ok) throw new Error(`could not set the language to ${language}`)
}

const problems = []
const browser = await chromium.launch({ executablePath: edge })
try {
  for (const [screen, viewport] of Object.entries(SCREENS)) {
    const page = await browser.newPage({ viewport })
    const errors = []
    page.on('pageerror', (error) => errors.push(error.message))
    await login(page)
    if (mode === 'hindi') await setLanguage(page, 'hi')
    for (const path of PAGES) {
      errors.length = 0
      await page.goto(base + path)
      await page.waitForTimeout(1800)
      const seen = await page.evaluate(() => ({
        words: (document.querySelector('main') ?? document.body).innerText.trim().length,
        wider: document.documentElement.scrollWidth - window.innerWidth,
      }))
      const bad = []
      if (errors.length) bad.push(`error: ${errors[0]}`)
      if (seen.words < 10) bad.push('the page is empty')
      if (seen.wider > 2) bad.push(`${seen.wider}px wider than the screen`)
      console.log(`${bad.length ? 'FAIL' : 'ok  '} ${screen.padEnd(6)} ${path} ${bad.join('; ')}`)
      problems.push(...bad.map((each) => `${screen} ${path}: ${each}`))
      if (shots) {
        const name = path.replace(/[^a-z]+/gi, '-').replace(/^-|-$/g, '') || 'home'
        await page.screenshot({ path: join(shots, `${mode}-${screen}-${name}.png`) })
      }
    }
    if (mode === 'hindi') await setLanguage(page, 'en')
    await page.close()
  }
} finally {
  await browser.close()
}
console.log(problems.length ? `\n${problems.length} problems` : '\nall pages ok')
process.exit(problems.length ? 1 : 0)
