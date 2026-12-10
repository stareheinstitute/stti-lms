/*
 Builds the page an HTML exercise previews. The learner's code is the page; the
 exercise's extra files are pulled in only where the page links to them, the
 way a real browser would: <link href="styles.css"> and <script src="app.js">.
*/
import type { AdditionalFile } from '../playground/runner'

const escapeRegExp = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')

export function buildWebDocument(html: string, files: AdditionalFile[]): string {
  return files.reduce((page, { name, content }) => {
    if (!name) return page
    const ref = `(?:\\./)?${escapeRegExp(name)}`
    if (/\.css$/i.test(name)) {
      const link = new RegExp(`<link\\b[^>]*href\\s*=\\s*["']${ref}["'][^>]*>`, 'gi')
      return page.replace(link, () => `<style>\n${content}\n</style>`)
    }
    if (/\.js$/i.test(name)) {
      const script = new RegExp(`<script\\b[^>]*src\\s*=\\s*["']${ref}["'][^>]*>\\s*</script>`, 'gi')
      // A literal "</script" inside the file would end the tag early.
      return page.replace(script, () => `<script>\n${content.replace(/<\/script/gi, '<\\/script')}\n</script>`)
    }
    return page
  }, html)
}
