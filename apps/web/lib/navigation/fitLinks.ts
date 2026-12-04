/**
 * How many header links fit in the space they have; the rest go into "More".
 * Pure: all arguments are measured widths in pixels, links in display order.
 */
export function fitLinks(widths: number[], available: number, gap: number, moreWidth: number): number {
  const total = widths.reduce((sum, width) => sum + width, 0) + gap * Math.max(widths.length - 1, 0)
  if (total <= available) return widths.length
  // Something overflows, so "More" takes its own place first.
  let used = moreWidth
  let count = 0
  while (count < widths.length && used + widths[count] + gap <= available) {
    used += widths[count] + gap
    count += 1
  }
  return count
}
