# Navigation redesign and logo clean-up

Status: approved and built on 2026-12-04, not yet committed. Section 10 records
what differs from the plan and how it was checked.

All paths are relative to `apps/web/`.

## 1. Brief

**Who and why.** Learners move between courses, progress and the calendar, often
on phones. Staff work in the dashboard for long stretches. Both need to see
where they are and reach the next place without decoding icons.

**Decisions already made.**

| Question | Answer |
| --- | --- |
| Where may the crest appear? | Brand moments only: one identity spot per screen, sign-in, emails, certificates, favicon and app icons |
| Look | Light and quiet: white surfaces, hairline borders, labelled links, cobalt only for the current page and main actions |
| Scope | Admin sidebar, learner header, both phone tab bars and "More" sheets, breadcrumbs, page tabs, account menu, footer |
| Priority | Very easy to use and uncluttered; new navigation components are welcome where they help |

**Ease rules.** Every later choice is checked against these.

1. Any main destination is at most two clicks away.
2. Every control has a visible label, except search, calendar, inbox and the
   avatar, which have tooltips and accessible names.
3. Nothing depends on hover. Whatever hover shows, a click shows too.
4. A list of pages appears in one place on a screen, never two.
5. The current page is always marked, and there is always an obvious way back.
6. Only the section you are in is expanded.

**Out of scope.** Lesson player bar, course editor header (apart from its logo),
community and podcast sidebars, multi-organisation hub pages (apart from their
logos), routes, permissions, feature switches, backend.

**Must keep working.** Every destination, role and plan gate, custom menu links
and their order, keyboard shortcuts, search palettes, unread badges, language
and theme switching, sidebar resize and collapse (stored per browser), dark
mode, right-to-left layout, organisation theming, all 22 locales.

## 2. What is wrong today

Based on the code and the screenshots from 2026-12-02.

| Problem | Where |
| --- | --- |
| The crest is detailed heraldry and turns to a smudge between 14 and 40 px | everywhere it is used small |
| The AI logo files are the crest, so every AI button, tab and tile looks like branding | `components/Objects/AI/AIBrand.tsx` and its users |
| Below 1440 px the learner header is two rows of unlabelled icons | `OrgMenu.tsx`, `OrgMenuLinks.tsx` |
| "Progress" uses a house icon, which reads as Home | `OrgMenu.tsx`, `MobileNav.tsx` |
| The sidebar carries two dot grids, two glows, a neon progress line and an animated starfield | `DashLeftMenu.tsx` |
| Breadcrumbs repeat the page title in a raised box, even with a single crumb | `Breadcrumbs.tsx` |
| One sidebar file holds 1408 lines | `DashLeftMenu.tsx` |
| Dashboard destinations are listed three separate times | `lib/dashboard-menu-items.ts`, `DashLeftMenu.tsx`, `DashMobileMenu.tsx` |
| Help links, language list and sheet rows are copied across four menus, with `.example` placeholder addresses | `OrgMenu.tsx`, `DashLeftMenu.tsx`, `DashMobileMenu.tsx`, `MobileNav.tsx` |

## 3. Logo plan

**Rule.** The crest identifies the institute. It is not decoration, an icon, a
watermark or the AI symbol. At most one per screen. Never below 28 px.

| Place | File | Action |
| --- | --- | --- |
| Learner header identity | `components/Objects/Menus/OrgMenu.tsx` | Keep (wordmark or uploaded organisation logo) |
| Dashboard sidebar identity | `components/Dashboard/Menus/DashLeftMenu.tsx` | Keep, 32 px |
| Phone dashboard sheet identity | `components/Dashboard/Menus/DashMobileMenu.tsx` | Keep |
| Sign-in: centre tile and phone header | `components/Auth/AuthBrandMark.tsx`, `AuthMobileHeader.tsx` | Keep |
| Sign-in: second crest in the panel corner | `components/Auth/AuthBrandingPanel.tsx` | Remove |
| Emails, certificates, favicon, app manifest | api email layout, `CertificateArtwork.tsx`, `app/api/seo/manifest` | Keep |
| Consent screens, 404, organisation hub pages | `app/oauth/*`, `app/not-found.tsx`, `app/home`, `app/(hub)/new` | Keep (the only identity on that screen) |
| Footer crest at 15 % opacity | `app/orgs/[orgslug]/(withmenu)/layout.tsx` | Remove |
| Floating "Made with STTI Hub" badge | `components/Objects/Watermark.tsx` | Delete |
| Video player corner mark | `components/Objects/Activities/Video/SttiHubPlayer.tsx` | Remove |
| Search palette corner | `components/Dashboard/CommandPalette/CommandPalette.tsx` | Remove |
| Welcome card | `components/Dashboard/Onboarding/WelcomeTourCard.tsx` | Remove |
| Embed badge and "not supported" card | `app/embed/.../EmbedActivityClient.tsx` | Remove both; keep the "open activity" link |
| Editor header animated crest | `components/Objects/Editor/Editor.tsx` | Replace with a back-to-home icon, same link |
| QR card repeating background | `components/Objects/Menus/MobileAppButton.tsx` | Remove the pattern; keep the centre mark |
| Sign-in preview in branding settings | `.../OrgEditBranding/BrandingVignettes.tsx` | Update to match the real panel |
| AI mark (all uses) | `AIBrand.tsx`, `AgentAvatar.tsx`, `AIActivityAsk.tsx`, `ToolbarButtons.tsx`, `LandingBuilder.tsx`, `dash/org/settings/layout.tsx` | Replace with a Phosphor `Sparkle` on the existing AI gradient; delete `sttihub_ai_*.png` and `sttihubai_icon.png` |

Organisation logos follow the same chain as today (square logo, wide logo,
fallback). White-label behaviour does not change.

**Follow-on removal.** With the badge, footer, player and embed marks gone, the
"watermark" switch in Settings → Other controls only the header fallback. The
plan removes the switch, `lib/branding.ts`, `useShowSttiHubBranding` and
`tests/branding-badge-opt-in.test.mjs`, and keeps `isWhiteLabelPlan`. The stored
setting stays in the database, unused. This is the one setting an admin loses.

## 4. Navigation design

### Admin sidebar

```
┌──────────────────────────┐
│ [crest] STTI Hub       « │  identity, collapse
│ [ + Create             ] │  new
│ [ Search          Ctrl K]│
│ Home                     │
│ TEACH                    │
│▌Courses                ⌄ │  current section, open
│    All courses           │
│    Recent: Web basics    │
│ Assignments            › │
│ Paths                    │
│ Library                  │
│ Communities              │
│ Podcasts                 │
│ MANAGE                   │
│ Users                  › │
│ Website                  │
│ Organization           › │
│ Developers             › │
├──────────────────────────┤
│ View site ↗              │  new
│ (a) admin    🔔   ?   🌐  │
└──────────────────────────┘
```

- White surface, one hairline end border, no textures, glows or gradients.
- 36 px rows, 14 px labels, Phosphor icons: `regular` at rest, `fill` when current.
- Four section headings become two: Teach and Manage.
- **Sections open in place instead of hover flyouts.** The current section is
  open; any other opens with its arrow. Clicking the row still goes to the page.
  The collapsed rail keeps flyouts, opened by hover, click or keyboard.
- Users, Organization and Developers list their pages here, so their top tab
  bar is hidden on desktop. Phones keep the tabs.
- "More features" leaves the sidebar. An "Add features" row inside Organization
  opens Settings → Features, which already lists what is off or locked.
- Setup progress: a plain 2 px cobalt bar.
- Free-plan upgrade box: a single quiet row with the same link and conditions.
- Version number and plan name move into the Help menu. A running trial stays
  visible under the organisation name.

### New navigation components

| Component | What it does | Built on |
| --- | --- | --- |
| **Create** button (sidebar top, phone dashboard) | One menu: new course, and any other content type that already has a "new" flow. Shows only what the role and features allow | existing `?new=` links and creation dialogs |
| **View site** row | Goes from the dashboard to the learner side. Today only the logo does this, which is easy to miss | existing organisation home link |
| **Section list** in the sidebar | Replaces flyouts as the way to see a section's pages | `dashboardNav.ts` |
| **Continue** button (learner header, top of the phone sheet) | Opens the next unfinished lesson. Hidden when signed out or nothing is in progress | progress data the Progress page already reads |
| **Back bar** (phones, pages two or more levels deep) | Back arrow with the parent's name, replacing the breadcrumb trail | the breadcrumb items pages already pass |
| **Skip to content** link | First keyboard stop on every shell | new, small |

Not added, to avoid clutter: a second sidebar for learners, a favourites list,
a floating action button.

### Learner header

```
[STTI Hub]  Courses  Paths  Library  Progress  More ▾   [ Search ]  Continue  📅 🔔  Dashboard ▾  (a)
```

- White bar, 60 px, hairline bottom border. Text labels at every desktop width.
- Links that do not fit go into **More**. Nothing turns into a bare icon.
- Progress becomes a text link. Calendar and inbox stay as icons with tooltips.
- Dashboard stays a menu for staff, shown as a labelled button.
- Help and "Mobile app" move into the account menu (`HeaderProfileBox.tsx`).
- The default `header_style` changes from `brand` to `white`. Organisations can
  still choose brand, dark or glass in Branding. An organisation that already
  saved `brand` keeps it, so the STTI Hub organisation needs its setting
  changed once.

### Phones

- One shared tab bar and sheet-row component for learner and admin.
- Both white. Current tab: filled icon, cobalt, with a label.
- Same tabs as today. Progress gets a chart icon.
- Sheets keep every entry, ordered by use: Continue, pages, you, dashboard,
  then settings, language, help and sign out.

### Breadcrumbs, page tabs, account menu, footer

- Breadcrumbs: plain text trail, no box. Hidden when there is only one crumb.
- `DashTabBar`: keep the underline tabs; cobalt underline, 40 px targets.
- `SubTabs` and `AccountNav`: same current-page treatment as the sidebar.
- Footer: organisation name and footer text only, existing footer styles kept.

## 5. Structure

One description of the navigation, several ways of drawing it.

```
lib/navigation/dashboardNav.ts   destinations, sections, sub-pages, create actions,
                                 role and feature gates (pure)
lib/navigation/helpLinks.ts      documentation, website, community, feedback
components/Navigation/           NavRow, NavSection, MenuSheet, MobileTabs,
                                 LanguageList, BrandIdentity, CreateMenu,
                                 ContinueButton, BackBar, SkipLink
        used by → DashLeftMenu, DashMobileMenu, OrgMenu, MobileTabBar
```

- `BrandIdentity` is the only place that chooses between organisation logo,
  initial and crest.
- The sidebar's section lists and the settings tab bars read the same entries,
  so they cannot drift apart.
- `useOrgMenuItems` stays the single source for learner links.
- No component file above about 300 lines when finished.

## 6. Steps

One pull request each, in order. Steps 1 and 2 can run in either order.

| # | Step | Proof | Size |
| --- | --- | --- | --- |
| 0 | Record the web test baseline and take "before" screenshots (desktop and 390 px) with `sttihub-dev/screenshots.mjs`, extended with phone and learner pages | baseline noted in this file | S |
| 1a | AI mark becomes the spark icon | test: no AI component references a crest or old AI image | S |
| 1b | Remove the extra crests and the badge; add `BrandIdentity` | `tests/logo-usage.test.mjs`: only an allowed list of files may reference the crest; update `tests/branding.test.mjs` (it reads `Watermark.tsx`) | M |
| 1c | Remove the watermark switch and its code | existing suite, locale keys cleaned | S |
| 2a | Move destinations and gates into `dashboardNav.ts`; both dashboard menus read it. No visual change | unit tests for each role (admin, maintainer, instructor), feature on, off and locked | M |
| 2b | Split `DashLeftMenu` and share help links, language list and sheet rows. No visual change | before and after screenshots match | M |
| 3a | Restyle sidebar and flyouts; update dark mode rules (`styles/dark.css`, `lh-dash-sidebar`) | screenshots light, dark, collapsed, RTL; `sidebar-width` tests still pass | M |
| 3b | Section lists that open in place; two headings; hide the duplicate top tabs on desktop | tests: current section open; every old flyout and tab entry still listed | M |
| 3c | Create menu and View site row | tests: actions shown per role and feature | S |
| 4 | Rebuild the learner header with More overflow; move Help and Mobile app; change the default header style | unit test for the overflow split; theme test for the new default; `shortcuts` tests pass | L |
| 5 | Phone tab bars and sheets | 390 px screenshots, signed in and out | M |
| 5b | Continue button (header and phone sheet) | unit test for picking the next lesson: none, one course, several, finished | M |
| 6 | Breadcrumbs, phone Back bar, skip link, tabs, account menu, footer | tests: single-crumb trail renders nothing; Back goes to the parent; RTL guard passes | M |
| 7 | Update `design/DESIGN.md` (navigation, logo rule, AI mark, light sidebar) and run the final check | checklist below | S |

Pure moves in step 2 will pass the 200-line pull request limit; keep each one
free of behaviour or style changes so it can be reviewed as a move.

Tests use the existing `bun test --isolate ./tests`. No new dependencies.

## 7. Final check

- The six ease rules in section 1 hold on every shell.
- Every destination in section 1 reachable as admin, maintainer, instructor,
  learner and signed-out visitor.
- Keyboard only: visible focus, flyouts open and close, shortcuts work.
- Text contrast at least 4.5:1, including organisation colours.
- 390, 1024, 1280 and 1440 px; light and dark; one right-to-left language.
- No crest below 28 px and no more than one per screen outside sign-in on desktop
  (the centre tile only) and printed certificates.
- Web tests no worse than the step 0 baseline; type check passes; app starts and
  the smoke test passes.

## 8. Risks

| Risk | Handling |
| --- | --- |
| Open sections make the sidebar taller | Only the current section is open; the list scrolls |
| Losing the one-hover jump to a settings page | The arrow opens the list in one click; search (Ctrl K) still finds every page |
| People used to the icon buttons look for Help and Mobile app | Both sit in the account menu; shortcuts unchanged |
| Long translations fill the header | The More overflow measures real widths |
| Dark mode depends on the sidebar being dark | Step 3 removes those special rules and checks both themes |
| An organisation theme relies on the brand-colour header | Saved settings are untouched; only the default changes |
| This machine has 8 GB of memory | Run one server at a time while taking screenshots |

## 9. Open for you

- The help menu points at `.example` placeholder addresses. Give the real
  documentation, website and community links, or the plan hides those rows until
  they exist.
- Where this sits against the ten-phase plan: it is independent of phases 02 to
  07, and doing it first means new screens are built in the new navigation.

## 10. As built

**Differences from the plan.**

- Collapsed-rail menus open by click or keyboard, not hover.
- `Breadcrumbs` draws the phone back link itself; there is no separate back bar.
- `BrandTile` is the identity component (planned as `BrandIdentity`).
- Help and "Mobile app" sit in the account menu. Signed-out visitors get a
  mobile app icon button.
- The help links stay hidden while their addresses are `.example` placeholders.
- The Create menu offers a new course and inviting people.
- `SubTabs` and `AccountNav` are unchanged.
- The phone dashboard sheet no longer shows the plan label, and shows website,
  organization and developers to staff only.
- The "no cover yet" image (`public/empty_thumbnail.png`) was also a faded
  crest; it is now a neutral picture mark.

**Checks.** Type check passes. Web tests: no new failures against the baseline
(two slash menu tests timed out in the full run and pass alone). Smoke test 13 of
14; the miss is the credits page, removed by an earlier commit. Screenshots at
1440, 1024 and 390 px, light and dark, collapsed rail, and Arabic, with no page
errors. Not checked in the browser: signed-out and non-admin roles (covered by
the unit tests on `dashboardNav.ts` only), 1280 px, keyboard-only use, contrast
under organization colours.
