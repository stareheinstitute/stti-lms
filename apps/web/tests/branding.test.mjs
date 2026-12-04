// The product is STTI Hub.
import { describe, expect, test } from 'bun:test'
import { existsSync, readdirSync, readFileSync } from 'node:fs'
import path from 'node:path'

const web = path.resolve(import.meta.dir, '..')
const app = path.resolve(web, '../..')
const skipped = new Set(['node_modules', '.next', '.venv', '.remember', '__pycache__', 'dist'])

function files(directory) {
  return readdirSync(directory, { withFileTypes: true }).flatMap((entry) => {
    if (skipped.has(entry.name)) return []
    const full = path.join(directory, entry.name)
    return entry.isDirectory() ? files(full) : [full]
  })
}

// Reading every file is slow on a cold Windows disk.
const wholeTreeTimeoutInMilliseconds = 180_000

describe('branding', () => {
  test('no file uses the old product name', () => {
    const oldName = new RegExp(['learn', 'house'].join('[ _-]?'), 'i')

    const offenders = files(app)
      .filter((file) => file !== import.meta.path)
      .filter((file) => oldName.test(file.slice(app.length)) || oldName.test(readFileSync(file, 'utf8')))
      .map((file) => path.relative(app, file))

    expect(offenders).toEqual([])
  }, wholeTreeTimeoutInMilliseconds)

  test('every STTI Hub image the code points at exists', () => {
    const reference = /["'(]\/((?:emails\/)?sttihub[\w@-]*\.(?:png|svg))/g

    const missing = files(path.join(app, 'apps'))
      .filter((file) => /\.(tsx?|css|py|mjs)$/.test(file) && !file.includes(`${path.sep}tests${path.sep}`))
      .flatMap((file) => [...readFileSync(file, 'utf8').matchAll(reference)].map((match) => match[1]))
      .filter((image) => !existsSync(path.join(web, 'public', image)))

    expect(missing).toEqual([])
  }, wholeTreeTimeoutInMilliseconds)

  test('there is no credits page and no credits.html links in the app', () => {
    const footers = readFileSync(path.join(web, 'components/Footers/LegalFooters.tsx'), 'utf8')
    const badge = readFileSync(path.join(web, 'components/Objects/Watermark.tsx'), 'utf8')

    expect(existsSync(path.join(web, 'public/credits.html'))).toBe(false)
    expect(footers).not.toContain('credits.html')
    expect(badge).not.toContain('credits.html')
  })
})
