import { describe, expect, test } from 'bun:test'
import { readFileSync, readdirSync } from 'node:fs'
import { join } from 'node:path'
import React from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { BellSlash, CircleNotch, GithubLogo, Plus, Star, Trash } from '../lib/icons'

const root = join(import.meta.dir, '..')
const draw = (Icon, props = {}) => renderToStaticMarkup(React.createElement(Icon, props))

function sources(dir) {
  return readdirSync(join(root, dir), { withFileTypes: true }).flatMap((entry) => {
    const path = `${dir}/${entry.name}`
    if (entry.isDirectory()) return entry.name === 'node_modules' ? [] : sources(path)
    return /\.(ts|tsx)$/.test(entry.name) ? [path] : []
  })
}

describe('one icon set', () => {
  test('only lib/icons imports an icon library', () => {
    const offenders = ['app', 'components', 'lib', 'services', 'design', 'hooks']
      .flatMap((dir) => { try { return sources(dir) } catch { return [] } })
      .filter((path) => !path.startsWith('lib/icons/'))
      .filter((path) => /from ['"](@phosphor-icons\/react|lucide-react|@radix-ui\/react-icons|@doodle-icons\/react)/.test(readFileSync(join(root, path), 'utf8')))
    expect(offenders).toEqual([])
    // Reads every source file, which is slow on a busy Windows disk.
  }, 180_000)

  test('an icon takes its colour from the text around it unless one is given', () => {
    const quiet = draw(Trash, { size: 16, className: 'text-rose-500' })
    expect(quiet).toContain('class="text-rose-500"')
    expect(quiet).toContain('width="16"')
    expect(quiet).toContain('aria-hidden="true"')
    expect(quiet).not.toMatch(/style="[^"]*color:/)
    expect(draw(Trash, { color: '#0056d2' })).toContain('color:#0056d2')
  })

  test('defaults to the size of the text', () => {
    expect(draw(Trash)).toContain('width="1em"')
    expect(draw(Plus)).toContain('width="1em"')
  })

  test('a labelled icon is announced', () => {
    for (const Icon of [Trash, Plus, GithubLogo]) {
      const markup = draw(Icon, { 'aria-label': 'Remove' })
      expect(markup).toContain('role="img"')
      expect(markup).not.toContain('aria-hidden="true"')
    }
  })

  test('weight="fill" shows the filled form where there is one', () => {
    expect(draw(Star, { weight: 'fill' })).toContain('fill="currentColor"')
    expect(draw(Star, { weight: 'fill' })).not.toBe(draw(Star))
    expect(draw(Trash, { weight: 'fill' })).toBe(draw(Trash))
  })

  test('drawn, struck-through and brand icons render', () => {
    expect(draw(CircleNotch, { className: 'animate-spin' })).toContain('animate-spin')
    expect(draw(BellSlash, { size: 20 }).match(/<svg/g)).toHaveLength(2)
    expect(draw(GithubLogo, { size: 20 })).toContain('width="20"')
  })

  test('every name in the module is an icon that draws', async () => {
    const all = await import('../lib/icons')
    const names = Object.keys(all)
    expect(names.length).toBeGreaterThan(500)
    for (const name of names) expect(`${name} ${draw(all[name]).includes('<svg')}`).toBe(`${name} true`)
  })
})
