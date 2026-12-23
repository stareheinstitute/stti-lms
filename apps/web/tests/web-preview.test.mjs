import { describe, expect, test } from 'bun:test'
import { buildWebDocument } from '../components/Objects/Editor/Extensions/CodePlayground/workspace/webDocument'

describe('buildWebDocument', () => {
  test('puts a linked stylesheet into the page', () => {
    const page = buildWebDocument('<head><link rel="stylesheet" href="styles.css"></head>', [
      { name: 'styles.css', content: 'h1 { color: red }' },
    ])
    expect(page).toBe('<head><style>\nh1 { color: red }\n</style></head>')
  })

  test('puts a linked script into the page without letting it close its own tag', () => {
    const page = buildWebDocument('<script src="./app.js"></script>', [
      { name: 'app.js', content: 'document.write("</script>$&")' },
    ])
    expect(page).toBe('<script>\ndocument.write("<\\/script>$&")\n</script>')
  })

  test('leaves out files the page does not link to', () => {
    const page = buildWebDocument('<h1>Hi</h1>', [{ name: 'styles.css', content: 'h1 { color: red }' }])
    expect(page).toBe('<h1>Hi</h1>')
  })
})
