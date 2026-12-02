// STTI Hub's colours and fonts, and the absence of the enterprise license lock.
import { describe, expect, test } from 'bun:test'
import { existsSync, readFileSync } from 'node:fs'
import path from 'node:path'
import { CURATED_FONTS, DEFAULT_FONT } from '../lib/fonts.ts'

const read = (file) => readFileSync(path.resolve(import.meta.dir, '..', file), 'utf8')

describe('STTI brand', () => {
  test('Plus Jakarta Sans is the default font and Lexend heads the pages', () => {
    const layout = read('app/layout.tsx')

    expect(DEFAULT_FONT).toBe('Plus Jakarta Sans')
    expect(CURATED_FONTS).toContain(DEFAULT_FONT)
    expect(layout).toContain('Plus_Jakarta_Sans({')
    expect(layout).toContain('Lexend({')
    expect(layout).toContain('JetBrains_Mono({')
    expect(layout).not.toContain('Wix_Madefor_Text')
  })

  test('the brand stylesheet defines cobalt, crimson and slate ink', () => {
    const brand = read('styles/brand.css')

    expect(brand).toContain('--stti-cobalt: #0056d2;')
    expect(brand).toContain('--stti-crimson: #e63946;')
    expect(brand).toContain('--color-neutral-900: #0f172a;')
  })

  test('the brand stylesheet is imported after the dark palette so it wins', () => {
    const globals = read('styles/globals.css')

    expect(globals.indexOf('brand.css')).toBeGreaterThan(globals.indexOf('dark.css'))
  })
})

describe('enterprise lock', () => {
  test('there is no lock screen and the proxy never rewrites to one', () => {
    const proxy = read('proxy.ts')

    expect(existsSync(path.resolve(import.meta.dir, '../app/license-locked/page.tsx'))).toBe(false)
    expect(proxy).not.toContain('license_locked')
  })
})
