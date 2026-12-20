import fs from 'node:fs'
import path from 'node:path'
import { createRequire } from 'node:module'
import { fileURLToPath } from 'node:url'

const require = createRequire(
  path.resolve(
    path.dirname(fileURLToPath(import.meta.url)),
    '../../frontend/node_modules/noop.js',
  ),
)
const { chromium } = require('playwright')

const outDir = path.resolve('..', 'docs', 'screenshots', 'phase9')
fs.mkdirSync(outDir, { recursive: true })

const pages = [
  ['overview', 'Overview'],
  ['demo', 'Public demo'],
  ['repositories', 'Repositories'],
  ['assistant', 'Assistant'],
  ['analysis', 'Search'],
  ['research', 'Research analytics'],
  ['research-validation', 'Research validation'],
  ['graph', 'Intelligence map'],
  ['tests', 'Workflows'],
  ['activity', 'Activity'],
  ['mcp', 'MCP configuration'],
  ['settings', 'Settings'],
]

const viewports = {
  desktop: { width: 1440, height: 900 },
  tablet: { width: 820, height: 1180 },
  mobile: { width: 390, height: 844 },
}

const browser = await chromium.launch({ headless: true })

async function makeContext(theme, viewportName) {
  const context = await browser.newContext({
    viewport: viewports[viewportName],
    colorScheme: theme,
  })
  await context.addInitScript((value) => {
    localStorage.setItem('codeforge-theme', value)
  }, theme)
  return context
}

const consoleIssues = []

async function openPage(page, label) {
  const nav = page.locator('button.nav-item', { hasText: label })
  if (!(await nav.first().isVisible().catch(() => false))) {
    const menu = page.locator('button.menu-button')
    if (await menu.isVisible().catch(() => false)) {
      await menu.click()
      await page.waitForTimeout(250)
    }
  }
  await nav.first().click()
  await page.waitForTimeout(2200)
}

for (const theme of ['dark', 'light']) {
  for (const viewportName of ['desktop', 'tablet', 'mobile']) {
    const context = await makeContext(theme, viewportName)
    const page = await context.newPage()
    page.on('pageerror', (error) => {
      consoleIssues.push(`${theme}/${viewportName}: pageerror ${error.message}`)
    })
    page.on('console', (message) => {
      if (message.type() === 'error') {
        consoleIssues.push(`${theme}/${viewportName}: console ${message.text()}`)
      }
    })

    await page.goto('http://127.0.0.1:4173/', { waitUntil: 'networkidle' })
    await page.waitForTimeout(1200)

    const selected = viewportName === 'desktop'
      ? pages
      : pages.filter(([id]) => ['overview', 'repositories', 'assistant', 'analysis', 'research', 'research-validation', 'graph', 'activity', 'mcp', 'settings'].includes(id))

    for (const [id, label] of selected) {
      await openPage(page, label)
      const name = `phase9-${viewportName}-${theme}-${id}`
      await page.screenshot({ path: path.join(outDir, `${name}.png`), fullPage: viewportName === 'desktop' })
      const overflow = await page.evaluate(() => ({
        scrollWidth: document.documentElement.scrollWidth,
        innerWidth: window.innerWidth,
        mainText: document.querySelector('#main-content')?.innerText?.slice(0, 160) ?? '',
      }))
      if (overflow.scrollWidth > overflow.innerWidth + 1) {
        consoleIssues.push(`${theme}/${viewportName}/${id}: horizontal overflow ${overflow.scrollWidth}>${overflow.innerWidth}`)
      }
      if (!overflow.mainText.trim()) {
        consoleIssues.push(`${theme}/${viewportName}/${id}: empty main content`)
      }
      console.log(`${theme} ${viewportName} ${id} ok main=${overflow.mainText.slice(0, 70).replace(/\n/g, ' ')}`)
    }

    await context.close()
  }
}

await browser.close()
if (consoleIssues.length) {
  fs.writeFileSync(path.join(outDir, 'console-issues.txt'), consoleIssues.join('\n'))
  console.log(`ISSUES ${consoleIssues.length}`)
} else {
  fs.writeFileSync(path.join(outDir, 'console-issues.txt'), 'none\n')
  console.log('no console issues')
}