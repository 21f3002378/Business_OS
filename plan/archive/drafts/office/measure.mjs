/**
 * How smoothly the three drafts move, how much memory the browser needs and how much is loaded.
 *
 *   node measure.mjs <folder that holds node_modules/playwright-core> [laptop|phone]
 *
 * It opens real Edge windows one after the other (with a window, so that the graphics chip draws)
 * and moves the office with the mouse for five seconds. Do not touch the mouse meanwhile.
 * Good means: 95 of 100 pictures take at most 33 ms, and none takes more than 100 ms.
 */
import { execFileSync } from 'node:child_process'
import { readFileSync } from 'node:fs'
import { createRequire } from 'node:module'
import { join, resolve } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { gzipSync } from 'node:zlib'

const here = fileURLToPath(new URL('.', import.meta.url))
const tools = createRequire(join(resolve(process.argv[2] ?? '.'), 'package.json'))
const { chromium } = tools('playwright-core')
const url = pathToFileURL(join(here, 'index.html')).href

const args = ['--disable-background-timer-throttling', '--disable-renderer-backgrounding', '--disable-backgrounding-occluded-windows']
const SCREENS = {
  laptop: { viewport: { width: 1366, height: 700 }, slower: 1 },
  // A cheap phone: a small screen and a processor four times slower. The graphics chip stays the laptop's.
  phone: { viewport: { width: 390, height: 844 }, slower: 4 },
}

async function memoryOf(browser) {
  const session = await browser.newBrowserCDPSession()
  const { processInfo } = await session.send('SystemInfo.getProcessInfo')
  const ids = processInfo.map((each) => each.id).join(',')
  const bytes = execFileSync('powershell', ['-NoProfile', '-Command', `(Get-Process -Id ${ids} -ErrorAction SilentlyContinue | Measure-Object WorkingSet64 -Sum).Sum`])
  return Math.round(Number(bytes.toString().trim()) / 1048576)
}

async function measure(draft, people, screen) {
  const { viewport, slower } = SCREENS[screen]
  const browser = await chromium.launch({ channel: 'msedge', headless: false, args })
  try {
    const page = await browser.newPage({ viewport })
    const errors = []
    page.on('pageerror', (error) => errors.push(error.message))
    await page.goto(url)
    const cdp = await page.context().newCDPSession(page)
    await cdp.send('Emulation.setCPUThrottlingRate', { rate: slower })
    const began = Date.now()
    await page.evaluate(async ([draft, people]) => {
      window.draft.state.playing = false
      window.draft.state.view = 'rooms'
      await window.draft.setDraft(draft)
      if (people) await window.draft.crowd(people)
      await new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)))
    }, [draft, people])
    const drawn = Date.now() - began
    await page.waitForTimeout(1200)
    const box = await page.locator('.stage').boundingBox()
    const middle = { x: box.x + box.width / 2, y: box.y + box.height / 2 }

    await page.evaluate(() => {
      window.frames_ = []
      let last = performance.now()
      const tick = (now) => {
        window.frames_.push(now - last)
        last = now
        window.ticking = requestAnimationFrame(tick)
      }
      window.ticking = requestAnimationFrame(tick)
    })
    const until = Date.now() + 5000
    for (let turn = 0; Date.now() < until; turn += 1) {
      await page.mouse.move(middle.x, middle.y)
      for (let i = 0; i < 6; i += 1) await page.mouse.wheel(0, turn % 2 ? 120 : -120)
      await page.mouse.down()
      for (let i = 0; i <= 30; i += 1) {
        await page.mouse.move(middle.x + Math.sin(i / 5) * box.width * 0.3, middle.y + Math.cos(i / 5) * box.height * 0.2)
      }
      await page.mouse.up()
    }
    const frames = await page.evaluate(() => {
      cancelAnimationFrame(window.ticking)
      return window.frames_.slice(2).sort((a, b) => a - b)
    })
    const chip = await page.evaluate(() => {
      const gl = document.createElement('canvas').getContext('webgl')
      const info = gl?.getExtension('WEBGL_debug_renderer_info')
      return info ? gl.getParameter(info.UNMASKED_RENDERER_WEBGL) : 'unknown'
    })
    const at = (share) => Math.round(frames[Math.floor((frames.length - 1) * share)])
    return { draft, people: people || 6, screen, ms95: at(0.95), middle: at(0.5), worst: at(1), perSecond: Math.round(frames.length / 5), drawn, memory: await memoryOf(browser), errors: errors.length, chip }
  } finally {
    await browser.close()
  }
}

const rows = []
const only = process.argv[3]
for (const [screen, people] of [['laptop', 0], ['laptop', 12], ['laptop', 40], ['phone', 0], ['phone', 12]].filter(([screen]) => !only || screen === only)) {
  for (const draft of ['a', 'b', 'c']) rows.push(await measure(draft, people, screen))
}
console.log('Graphics:', rows[0].chip)
console.table(rows.map(({ chip, ...row }) => row))
for (const name of ['index.html', 'office-3d.js']) {
  const file = readFileSync(join(here, name))
  console.log(name, Math.round(file.length / 1024), 'KB,', Math.round(gzipSync(file).length / 1024), 'KB packed')
}
