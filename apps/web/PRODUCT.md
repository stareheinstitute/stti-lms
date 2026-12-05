# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Staff of the institute (admins, maintainers and instructors) working in the
dashboard, and learners using the course site, often on phones.

## Product Purpose

STTI Hub is the institute's learning platform: courses, assignments, learning
paths, a library, communities, podcasts, a public website and member
management. For staff, the dashboard home succeeds when they can see what is
waiting for them and clear it without hunting.

## Operating Context

- Staff return to the dashboard repeatedly; the home page is a starting point
  for work, not a showcase.
- Waiting work includes submissions to grade, join requests, members to verify,
  draft courses and unpublished website changes.

## Capabilities and Constraints

- Next.js web app with a FastAPI backend, in 22 interface languages, with
  right-to-left layouts, a dark theme chosen by the user, and roles that decide
  what each person sees.
- Only real data is shown. A number or claim the system cannot back is left out.
- The app carries no billing or plan screens.

## Brand Commitments

- Name: STTI Hub. The institute's crest identifies the institute and is not
  used as decoration or as an icon.
- Cobalt #0056d2 for current page and main actions; Lexend and Plus Jakarta
  Sans.
- Icons come from the Doodle Icons set (`@doodle-icons/react`), the owner's
  choice for the whole app.

## Product Principles

- What needs the person comes first.
- Light and quiet: nothing on screen that does not help the next action.
- Easy to use before impressive.
- One list of anything per screen.

## Accessibility & Inclusion

- Keyboard use, visible focus and readable contrast in both themes.
- Phone use must be comfortable.
