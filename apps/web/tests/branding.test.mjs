// The product is STTI Hub. Upstream is named in one place only, the credits page,
// which must keep crediting the authors and offering the source (AGPL-3.0).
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
  test('no file other than the credits page uses the old product name', () => {
    const oldName = new RegExp(['learn', 'house'].join('[ _-]?'), 'i')

    const offenders = files(app)
      .filter((file) => !file.endsWith(path.join('public', 'credits.html')) && file !== import.meta.path)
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

  test('the credits page credits the upstream authors, names the licence and offers the source', () => {
    const page = readFileSync(path.join(web, 'public/credits.html'), 'utf8')

    expect(page).toContain('modified version of LearnHouse')
    expect(page).toContain('swve')
    expect(page).toContain('https://www.gnu.org/licenses/agpl-3.0.html')
    expect(page).toContain('source code')
  })

  test('the sign-in footers and the product badge link to the credits page', () => {
    const footers = readFileSync(path.join(web, 'components/Footers/LegalFooters.tsx'), 'utf8')
    const badge = readFileSync(path.join(web, 'components/Objects/Watermark.tsx'), 'utf8')

    expect(footers).toContain('href="/credits.html"')
    expect(badge).toContain('href="/credits.html"')
  })
})
