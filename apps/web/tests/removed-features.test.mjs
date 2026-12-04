// Features whose code is not part of STTI Hub have no pages and no way in.
import { describe, expect, test } from 'bun:test'
import { existsSync, readdirSync, readFileSync } from 'node:fs'
import path from 'node:path'
import { OPTIONAL_FEATURES } from '../services/features/optionalFeatures.ts'

const web = path.resolve(import.meta.dir, '..')

describe('removed features', () => {
  test('their pages are gone', () => {
    const pages = [
      'app/backoffice', 'app/board', 'app/payments', 'app/orgs/[orgslug]/(withmenu)/live',
      'app/orgs/[orgslug]/(withmenu)/boards', 'app/orgs/[orgslug]/(withmenu)/store',
      'app/orgs/[orgslug]/(withmenu)/playgrounds', 'app/orgs/[orgslug]/dash/newsletter',
      'app/orgs/[orgslug]/dash/analytics', 'app/orgs/[orgslug]/lti', 'app/api/scorm',
    ]

    expect(pages.filter((page) => existsSync(path.join(web, page)))).toEqual([])
  })

  // Next.js refuses to build when a parallel slot has a page its siblings lack.
  test('every search-engine page still has the page it describes', () => {
    const org = path.join(web, 'app/orgs/[orgslug]')
    const orphans = readdirSync(path.join(org, '@seo'), { recursive: true })
      .map((file) => String(file).replaceAll('\\', '/'))
      .filter((file) => file.endsWith('page.tsx') && !file.startsWith('[...rest]'))
      .filter((file) => !existsSync(path.join(org, file)) && !existsSync(path.join(org, '(withmenu)', file)))

    expect(orphans).toEqual([])
  })

  test('no source file refers to placeholder modules, and none exist', () => {
    const skipped = new Set(['node_modules', '.next', 'tests', 'public', 'locales'])
    const sources = []
    const walk = (dir) => {
      for (const entry of readdirSync(dir, { withFileTypes: true })) {
        if (skipped.has(entry.name) || entry.name.startsWith('.')) continue
        const full = path.join(dir, entry.name)
        if (entry.isDirectory()) walk(full)
        else if (/\.(tsx?|js|mjs)$/.test(entry.name)) sources.push(full)
      }
    }
    walk(web)
    const referring = sources.filter((file) => /from '@ee\/|import\('@ee\//.test(readFileSync(file, 'utf8')))

    expect(existsSync(path.join(web, 'ee-stub'))).toBe(false)
    expect(referring).toEqual([])
  }, 60_000)

  test('only features with code can be switched on', () => {
    const offered = OPTIONAL_FEATURES.map((feature) => feature.key)

    expect(offered).toEqual(['paths', 'folders', 'communities', 'podcasts'])
  })

  test('no menu or search list links to them', () => {
    const lists = [
      'lib/navigation/dashboardNav.ts', 'components/Dashboard/Menus/SidebarNav.tsx', 'components/Dashboard/Menus/DashMoreSheet.tsx',
      'lib/dashboard-menu-items.ts', 'lib/dashboard-search/registry.ts', 'lib/site-search/registry.ts',
    ].map((file) => readFileSync(path.join(web, file), 'utf8')).join('\n')

    expect(lists).not.toMatch(/dash\/(boards|playgrounds|live-sessions|payments|newsletter|analytics|companies|training|atlas)/)
  })
})
