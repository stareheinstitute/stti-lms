/**
 * The external help destinations every menu offers.
 * The addresses are placeholders until the institute supplies real ones; while
 * an address ends in `.example` its row is left out rather than shown broken.
 */
export interface HelpLink {
  id: 'documentation' | 'website' | 'discord'
  href: string
  labelKey: string
}

const ALL_HELP_LINKS: HelpLink[] = [
  { id: 'documentation', href: 'https://docs.sttihub-app.example', labelKey: 'common.help_menu.documentation' },
  { id: 'website', href: 'https://sttihub-app.example', labelKey: 'common.help_menu.website' },
  { id: 'discord', href: 'http://sttihub-to.example/discord', labelKey: 'common.help_menu.discord' },
]

export function reachableHelpLinks(links: HelpLink[] = ALL_HELP_LINKS): HelpLink[] {
  return links.filter((link) => !new URL(link.href).hostname.endsWith('.example'))
}

export const HELP_LINKS = reachableHelpLinks()
