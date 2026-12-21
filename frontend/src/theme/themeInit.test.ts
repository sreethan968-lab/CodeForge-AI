import { beforeEach, describe, expect, it, vi } from 'vitest'

import indexHtml from '../../index.html?raw'
import themeInitScript from '../../public/theme-init.js?raw'

describe('CSP-compatible theme bootstrap', () => {
  beforeEach(() => {
    window.localStorage.clear()
    document.documentElement.removeAttribute('data-theme')
    document.documentElement.style.colorScheme = ''
  })

  it('loads the theme bootstrap from an external self-hosted script without inline scripts', () => {
    expect(indexHtml).toContain('<script src="/theme-init.js"></script>')
    // CSP script-src 'self' forbids inline scripts.
    expect(indexHtml).not.toMatch(/<script(?![^>]*\bsrc=)[^>]*>/i)
    expect(themeInitScript).toContain("localStorage.getItem('codeforge-theme')")
  })

  it('applies the stored or system theme before the app bundle loads', () => {
    const matchMedia = vi.fn().mockReturnValue({ matches: true })

    window.localStorage.setItem('codeforge-theme', 'light')
    Object.defineProperty(window, 'matchMedia', {
      configurable: true,
      writable: true,
      value: matchMedia,
    })
    new Function(themeInitScript)()
    expect(document.documentElement.dataset.theme).toBe('light')
    expect(document.documentElement.style.colorScheme).toBe('light')

    window.localStorage.removeItem('codeforge-theme')
    new Function(themeInitScript)()
    expect(document.documentElement.dataset.theme).toBe('light')
    expect(matchMedia).toHaveBeenCalledWith('(prefers-color-scheme: light)')

    window.localStorage.setItem('codeforge-theme', 'dark')
    new Function(themeInitScript)()
    expect(document.documentElement.dataset.theme).toBe('dark')
    expect(document.documentElement.style.colorScheme).toBe('dark')
  })
})
