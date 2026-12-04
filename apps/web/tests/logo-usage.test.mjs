// The crest identifies the institute. It is never decoration, an icon, a
// watermark or the AI symbol.
import { describe, expect, test } from 'bun:test'
import { existsSync, readdirSync, readFileSync } from 'node:fs'
import path from 'node:path'

const web = path.resolve(import.meta.dir, '..')

function sources(directory) {
  return readdirSync(path.join(web, directory), { withFileTypes: true }).flatMap((entry) => {
    const relative = `${directory}/${entry.name}`
    if (entry.isDirectory()) return sources(relative)
    return /\.(tsx?|css)$/.test(entry.name) ? [relative] : []
  })
}

const read = (file) => readFileSync(path.join(web, file), 'utf8')

describe('AI mark', () => {
  test('the AI brand kit draws a spark and loads no picture', () => {
    const brand = read('components/Objects/AI/AIBrand.tsx')

    expect(brand).toContain('<Sparkle')
    expect(brand).not.toMatch(/\.png/)
  })

  test('no screen points at the old AI pictures, which were copies of the crest', () => {
    const offenders = [...sources('app'), ...sources('components')].filter((file) =>
      /sttihub_ai|sttihubai_|ai_avatar\.png/.test(read(file))
    )

    expect(offenders).toEqual([])
    expect(existsSync(path.join(web, 'public/ai-mark.png'))).toBe(true)
  }, 60_000)
})

describe('the crest', () => {
  test('only brand moments may draw it', () => {
    const allowed = [
      // The one identity spot of the dashboard shells.
      'components/Navigation/BrandTile.tsx',
      // Sign-in and consent screens: the only identity there.
      'components/Auth/AuthBrandMark.tsx',
      'components/Auth/AuthMobileHeader.tsx',
      'app/oauth/consent/consent.tsx',
      'app/oauth/approve/approve.tsx',
      // Organization hub screens, where it is the only identity.
      'app/home/home.tsx',
      'app/(hub)/new/page.tsx',
      // The mobile app card: the middle of its QR code.
      'components/Objects/Menus/MobileAppDialog.tsx',
    ]
    const users = [...sources('app'), ...sources('components')].filter((file) => read(file).includes('sttihub-crest.png'))

    expect(users.filter((file) => !allowed.includes(file))).toEqual([])
  }, 60_000)
})

describe('the "no cover yet" image', () => {
  test('is neutral grey, so it carries no crest onto every course card', async () => {
    const { default: sharp } = await import('sharp')
    const data = await sharp('public/empty_thumbnail.png').removeAlpha().raw().toBuffer()
    let widestSpread = 0
    for (let i = 0; i < data.length; i += 3) {
      widestSpread = Math.max(widestSpread, Math.max(data[i], data[i + 1], data[i + 2]) - Math.min(data[i], data[i + 1], data[i + 2]))
    }

    expect(widestSpread).toBeLessThan(20)
  })
})
