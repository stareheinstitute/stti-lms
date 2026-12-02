import { mergeAttributes, Node } from '@tiptap/core'
import { lhNodeView } from '@components/Objects/Editor/core/nodeView'
import dynamic from 'next/dynamic'


const H5PBlockComponent = dynamic(() => import('./H5PBlockComponent'), {
  ssr: false,
})

export default Node.create({
  name: 'blockH5P',
  group: 'block',
  draggable: true,
  atom: true,

  addAttributes() {
    return {
      h5pUrl: {
        default: '',
      },
      // Kept in sync with the host's H5P.Resizer postMessage, so the frame
      // opens at roughly the right size next time instead of jumping.
      height: {
        default: 400,
      },
      // Used for the iframe title attribute (a11y) and as the text this block
      // contributes to search/RAG indexing.
      title: {
        default: '',
      },
      // How the height above is arrived at: 'auto' lets the activity report
      // it, anything else is the author overriding a frame the activity sizes
      // badly (see lib/media/h5pProtocol). Old documents have no value here
      // and read as 'auto', which is what they have always done.
      sizeMode: {
        default: 'auto',
      },
    }
  },

  parseHTML() {
    return [
      {
        tag: 'block-h5p',
      },
    ]
  },

  renderHTML({ HTMLAttributes }) {
    return ['block-h5p', mergeAttributes(HTMLAttributes)]
  },

  addNodeView() {
    return lhNodeView(H5PBlockComponent as any)
  },
})
