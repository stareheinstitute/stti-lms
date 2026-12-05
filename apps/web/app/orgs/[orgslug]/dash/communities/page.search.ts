import { Garage } from '@/lib/icons'
import type { SearchMeta } from '@/lib/dashboard-search/types'

export const searchMeta: SearchMeta = {
  id: 'dash.communities',
  titleKey: 'communities.title',
  descriptionKey: 'dashboard.search.entries.communities.description',
  keywordsKey: 'dashboard.search.entries.communities.keywords',
  icon: Garage,
  href: '/dash/communities',
  group: 'navigation',
  featureKey: 'communities',
}
