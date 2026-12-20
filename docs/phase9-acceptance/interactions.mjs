import fs from 'node:fs'
import path from 'node:path'
import { execFileSync } from 'node:child_process'
import { createRequire } from 'node:module'
import { fileURLToPath } from 'node:url'

const require = createRequire(
  path.resolve(
    path.dirname(fileURLToPath(import.meta.url)),
    '../../frontend/node_modules/noop.js',
  ),
)
const { chromium } = require('playwright')

const root = path.resolve('..')
const outDir = path.resolve(root, 'docs/screenshots/phase9')
fs.mkdirSync(outDir, { recursive: true })
const tempDir = 'C:\\Users\\sreet\\AppData\\Local\\Temp\\kilo'
fs.mkdirSync(tempDir, { recursive: true })

const issues = []
const notes = []

function check(condition, label) {
  if (condition) {
    notes.push(`PASS ${label}`)
  } else {
    issues.push(`FAIL ${label}`)
    console.log(`FAIL ${label}`)
  }
}

async function nav(page, label) {
  const item = page.locator('button.nav-item', { hasText: label })
  if (!(await item.first().isVisible().catch(() => false))) {
    await page.locator('button.menu-button').click()
    await page.waitForTimeout(200)
  }
  await item.first().click()
  await page.waitForTimeout(1800)
}

const browser = await chromium.launch({ headless: true })

const desktop = await browser.newContext({ viewport: { width: 1440, height: 900 } })
await desktop.addInitScript(() => localStorage.setItem('codeforge-theme', 'dark'))
const page = await desktop.newPage()
page.on('pageerror', (error) => issues.push(`pageerror: ${error.message}`))

await page.goto('http://127.0.0.1:4173/', { waitUntil: 'networkidle' })
await page.waitForTimeout(1200)

const themeBefore = await page.evaluate(() => document.documentElement.dataset.theme)
await page.locator('button.theme-toggle').click()
await page.waitForTimeout(400)
const themeAfter = await page.evaluate(() => document.documentElement.dataset.theme)
check(themeBefore === 'dark' && themeAfter === 'light', 'theme toggle switches to light')
await page.screenshot({ path: path.join(outDir, 'interaction-theme-light.png') })
await page.locator('button.theme-toggle').click()
await page.waitForTimeout(300)
check((await page.evaluate(() => document.documentElement.dataset.theme)) === 'dark', 'theme toggle switches back to dark')

await nav(page, 'Intelligence map')
await page.waitForSelector('.graph-container canvas', { timeout: 30000 })
check((await page.locator('.graph-controls button').count()) === 3, 'graph has three controls')
await page.getByRole('button', { name: 'Zoom in' }).click()
await page.getByRole('button', { name: 'Zoom out' }).click()
await page.getByRole('button', { name: 'Fit graph to screen' }).click()
await page.waitForTimeout(500)
await page.fill('#graph-search', 'sha256')
await page.waitForTimeout(1200)
const filteredNodes = await page.locator('.graph-perf').innerText()
check(filteredNodes.length > 0, 'graph search updates performance overlay')
await page.fill('#graph-search', '')
await page.waitForTimeout(500)
const edgeButton = page.getByRole('button', { name: /Resolved edges only|Show all edges/ })
if (await edgeButton.isVisible()) {
  await edgeButton.click()
  await page.waitForTimeout(500)
}
check((await page.locator('.graph-container canvas').count()) === 1, 'graph remains rendered after controls/search')
await page.screenshot({ path: path.join(outDir, 'interaction-graph-controls.png') })

await nav(page, 'MCP configuration')
check((await page.locator('text=Disabled by default').first().isVisible().catch(() => false)) || (await page.locator('text=Enabled').first().isVisible().catch(() => false)), 'MCP page shows enabled/disabled status')
check((await page.locator('table tbody tr').count()) >= 5, 'MCP page lists tools')
await page.screenshot({ path: path.join(outDir, 'interaction-mcp-status.png') })

await nav(page, 'Research validation')
await page.waitForSelector('table.research-questions-table', { timeout: 30000 })
const queueText = await page.locator('#main-content').innerText()
check(/900/.test(queueText), 'validation queue shows 900 rows')
await page.locator('input[placeholder="Your name"]').fill('Phase 9 Acceptance')
const firstRow = page.locator('table.research-questions-table tbody tr').first()
const rowRubric = firstRow.locator('select').first()
await rowRubric.selectOption({ index: 1 })
const saveButton = firstRow.getByRole('button', { name: 'Save human review' })
await saveButton.click()
await page.waitForFunction(() => /1 reviewed \/ 900/.test(document.querySelector('#main-content')?.innerText ?? ''), null, { timeout: 30000 })
check(true, 'validation decision saves and increments reviewed count')
const downloadPromise = page.waitForEvent('download')
await page.getByRole('button', { name: 'Export review CSV' }).click()
const download = await downloadPromise
await download.saveAs(path.join(tempDir, 'validation-export.csv'))
check(fs.existsSync(path.join(tempDir, 'validation-export.csv')), 'validation CSV exports')

await execFileSync(path.join(root, '.venv/Scripts/python.exe'), [
  '-c',
  "import sqlite3; p='evaluation/reviews/reviews.db'; c=sqlite3.connect(p); c.execute(\"DELETE FROM reviews WHERE reviewer='Phase 9 Acceptance'\"); c.commit(); c.close()",
], { cwd: root })
await page.getByRole('button', { name: 'Refresh' }).click()
await page.waitForTimeout(1500)
const resetText = await page.locator('#main-content').innerText()
check(!/1 reviewed \/ 900/.test(resetText), 'validation test decision cleaned up')
check(/900/.test(resetText), 'validation queue returns to 900 rows')
await page.screenshot({ path: path.join(outDir, 'interaction-validation-clean.png') })

await nav(page, 'Search')
await page.waitForSelector('#search-repository', { timeout: 30000 })
const options = page.locator('#search-repository option')
let codeforgeOption = ''
for (let i = 0; i < await options.count(); i += 1) {
  const text = await options.nth(i).innerText()
  if (text.includes('CodeForge-AI')) {
    codeforgeOption = await options.nth(i).getAttribute('value')
    break
  }
}
check(Boolean(codeforgeOption), 'search repository includes CodeForge-AI')
if (codeforgeOption) {
  await page.selectOption('#search-repository', codeforgeOption)
  await page.fill('#code-query', 'sha256')
  await page.locator('#main-content form.toolbar button[type="submit"]').click()
  await page.waitForSelector('.search-result', { timeout: 30000 }).catch(() => {})
  const resultCount = await page.locator('.search-result').count()
  check(resultCount > 0, `keyword search returns results (${resultCount})`)
  await page.screenshot({ path: path.join(outDir, 'interaction-search-results.png') })
}

await nav(page, 'Assistant')
await page.waitForSelector('#assistant-message', { timeout: 30000 })
const assistantOptions = page.locator('#assistant-repository option')
let assistantRepo = ''
for (let i = 0; i < await assistantOptions.count(); i += 1) {
  const text = await assistantOptions.nth(i).innerText()
  if (text.includes('CodeForge-AI')) {
    assistantRepo = await assistantOptions.nth(i).getAttribute('value')
    break
  }
}
check(Boolean(assistantRepo), 'assistant repository includes CodeForge-AI')
if (assistantRepo) {
  await page.selectOption('#assistant-repository', assistantRepo)
  await page.fill('#assistant-message', 'What does the graph cache invalidation do?')
  await page.getByRole('button', { name: 'Send' }).click()
  await page.waitForSelector('.assistant-answer', { timeout: 180000 }).catch(() => {})
  const answerText = await page.locator('.assistant-answer').innerText().catch(() => '')
  check(answerText.length > 40, 'assistant returns a grounded answer')
  check(/citation|source|\.py|\.ts|\.js/i.test(answerText), 'assistant includes source evidence')
  await page.screenshot({ path: path.join(outDir, 'interaction-assistant-answer.png') })
}

await nav(page, 'Activity')
check((await page.locator('#main-content').innerText()).length > 40, 'activity page loads')
await nav(page, 'Settings')
check((await page.locator('#main-content').innerText()).length > 40, 'settings page loads')

await desktop.close()

const mobile = await browser.newContext({ viewport: { width: 390, height: 844 } })
await mobile.addInitScript(() => localStorage.setItem('codeforge-theme', 'dark'))
const mobilePage = await mobile.newPage()
mobilePage.on('pageerror', (error) => issues.push(`mobile pageerror: ${error.message}`))
await mobilePage.goto('http://127.0.0.1:4173/', { waitUntil: 'networkidle' })
await mobilePage.locator('button.menu-button').click()
await mobilePage.waitForTimeout(400)
check(await mobilePage.locator('#sidebar.is-open').isVisible().catch(() => false), 'mobile menu opens')
await mobilePage.screenshot({ path: path.join(outDir, 'interaction-mobile-menu.png') })
await mobilePage.keyboard.press('Escape')
await mobilePage.waitForTimeout(300)
check(!(await mobilePage.locator('#sidebar.is-open').isVisible().catch(() => false)), 'mobile menu closes with Escape')
await mobilePage.locator('button.menu-button').click()
await mobilePage.waitForTimeout(300)
await mobilePage.locator('button.nav-item', { hasText: 'Repositories' }).first().click()
await mobilePage.waitForTimeout(1800)
check((await mobilePage.locator('#main-content').innerText()).includes('Repositories'), 'mobile navigation opens a view')
check(!(await mobilePage.locator('#sidebar.is-open').isVisible().catch(() => false)), 'mobile menu closes after selection')
const overflow = await mobilePage.evaluate(() => ({
  scrollWidth: document.documentElement.scrollWidth,
  innerWidth: window.innerWidth,
}))
check(overflow.scrollWidth <= overflow.innerWidth + 1, 'mobile repositories has no horizontal overflow')

await mobilePage.goto('http://127.0.0.1:4173/', { waitUntil: 'networkidle' })
await mobilePage.keyboard.press('Tab')
await mobilePage.keyboard.press('Enter')
await mobilePage.waitForTimeout(300)
check((await mobilePage.evaluate(() => document.activeElement?.id)) === 'main-content', 'skip link focuses main content')

await mobile.close()
await browser.close()

if (issues.length) {
  fs.writeFileSync(path.join(outDir, 'interaction-issues.txt'), issues.join('\n'))
} else {
  fs.writeFileSync(path.join(outDir, 'interaction-issues.txt'), 'none\n')
}
console.log(`notes=${notes.length} issues=${issues.length}`)
for (const note of notes) console.log(note)
for (const issue of issues) console.log(issue)