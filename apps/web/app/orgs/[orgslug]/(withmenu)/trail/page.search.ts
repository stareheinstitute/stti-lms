import { HouseSimple } from '@/lib/icons'
import type { SitePageMeta } from '@/lib/site-search/types'

export const sitePage: SitePageMeta = {
  id: 'site.trail',
  titleKey: 'courses.progress',
  descriptionKey: 'search.palette.entries.trail.description',
  keywordsKey: 'search.palette.entries.trail.keywords',
  icon: HouseSimple,
  href: '/trail',
  shortcut: 'g t',
  requiresAuth: true,
}
