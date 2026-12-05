'use client'
/**
 * The glyphs the Doodle set does not have and the app cannot do without:
 * plus and minus, the spinner, menu dots, people, open book, text formatting
 * and a few more. Drawn with slightly uneven lines so they sit with the set.
 */
import React from 'react'
import { drawn } from './adapt'

const dot = (x: number, y: number, r = 1.4) => <circle key={`${x}-${y}`} cx={x} cy={y} r={r} fill="currentColor" stroke="none" />

export const Plus = drawn(<path d="M12.2 4.2 C12 9 11.9 15 12 19.8 M4.2 12.1 C9 11.8 15 12.2 19.8 11.9" />)
export const Minus = drawn(<path d="M4.2 12.2 C9 11.8 15 12.2 19.8 11.9" />)
export const Spinner = drawn(<path d="M12.1 3.2 C17 3.1 20.9 7.2 20.8 12.1 C20.7 17 16.8 20.9 11.9 20.8 C7.1 20.7 3.2 16.8 3.2 12" />)
export const PlusCircle = drawn(<path d="M12 3 C17 2.9 21.1 7 21 12.1 C20.9 17 17 21.1 11.9 21 C7 20.9 2.9 17 3 11.9 C3.1 7 7 3.1 12 3 Z M12 8.2 V15.8 M8.2 12.1 H15.8" />)
export const MinusCircle = drawn(<path d="M12 3 C17 2.9 21.1 7 21 12.1 C20.9 17 17 21.1 11.9 21 C7 20.9 2.9 17 3 11.9 C3.1 7 7 3.1 12 3 Z M8.2 12.1 H15.8" />)
export const XCircle = drawn(<path d="M12 3 C17 2.9 21.1 7 21 12.1 C20.9 17 17 21.1 11.9 21 C7 20.9 2.9 17 3 11.9 C3.1 7 7 3.1 12 3 Z M9 9.1 L15.1 15 M15 9 L9.1 15.1" />)
export const WarningCircle = drawn(<><path d="M12 3 C17 2.9 21.1 7 21 12.1 C20.9 17 17 21.1 11.9 21 C7 20.9 2.9 17 3 11.9 C3.1 7 7 3.1 12 3 Z M12 7.6 L12.1 13" />{dot(12, 16.4, 1.1)}</>)
export const CircleDashed = drawn(<path d="M12 3 C17 2.9 21.1 7 21 12.1 C20.9 17 17 21.1 11.9 21 C7 20.9 2.9 17 3 11.9 C3.1 7 7 3.1 12 3 Z" strokeDasharray="3.4 3.6" />)
export const CircleHalf = drawn(<><path d="M12 3 C17 2.9 21.1 7 21 12.1 C20.9 17 17 21.1 11.9 21 C7 20.9 2.9 17 3 11.9 C3.1 7 7 3.1 12 3 Z" /><path d="M12 3 C17 2.9 21.1 7 21 12.1 C20.9 17 17 21.1 12 21 Z" fill="currentColor" /></>)
export const CircleFilled = drawn(<path d="M12 3 C17 2.9 21.1 7 21 12.1 C20.9 17 17 21.1 11.9 21 C7 20.9 2.9 17 3 11.9 C3.1 7 7 3.1 12 3 Z" />, { solid: true })
export const Dot = drawn(dot(12, 12, 4.6))
export const Prohibit = drawn(<path d="M12 3 C17 2.9 21.1 7 21 12.1 C20.9 17 17 21.1 11.9 21 C7 20.9 2.9 17 3 11.9 C3.1 7 7 3.1 12 3 Z M5.8 5.7 L18.2 18.3" />)
export const StarFilled = drawn(<path d="M12 3 L14.7 8.8 L21 9.5 L16.3 13.8 L17.6 20.1 L12 16.9 L6.3 20.2 L7.7 13.8 L3 9.6 L9.3 8.8 Z" />, { solid: true })
export const HeartFilled = drawn(<path d="M12 20.4 C6.5 16.6 2.9 13.2 3 8.9 C3.1 6 5.2 4 7.8 4.1 C9.7 4.2 11.2 5.3 12 6.8 C12.8 5.3 14.4 4.1 16.3 4.1 C19 4.1 21 6.2 21 9 C21 13.3 17.4 16.7 12 20.4 Z" />, { solid: true })

export const DotsVertical = drawn(<>{dot(12, 5)}{dot(12.1, 12)}{dot(11.9, 19)}</>)
export const DotsSix = drawn(<>{[[5, 9], [12, 8.9], [19, 9.1], [5.1, 15], [12, 15.1], [18.9, 15]].map(([x, y]) => dot(x, y))}</>)
export const DotsSixVertical = drawn(<>{[[9, 5], [15, 5.1], [8.9, 12], [15.1, 12], [9, 19], [15, 18.9]].map(([x, y]) => dot(x, y))}</>)
export const DotsNine = drawn(<>{[5, 12, 19].flatMap((y) => [5, 12, 19].map((x) => dot(x, y)))}</>)

export const Users = drawn(<path d="M9 11.2 C7 11.3 5.5 9.7 5.6 7.8 C5.6 5.9 7.1 4.5 9 4.5 C11 4.5 12.5 6 12.4 7.9 C12.4 9.8 11 11.2 9 11.2 Z M2.6 19.4 C2.7 16 5.4 14.1 9 14.1 C12.7 14.1 15.4 16.1 15.4 19.4 C11.2 19.7 6.8 19.6 2.6 19.4 Z M15.4 4.9 C17 5 18.3 6.4 18.2 8 C18.2 9.5 17 10.8 15.6 10.9 M17.4 14.5 C19.8 15 21.4 16.7 21.4 19.1 L18.4 19.3" />)
export const BookOpen = drawn(<path d="M12 6.4 C9.6 4.5 6.4 4.1 3.1 4.7 C2.9 9.1 3 13.7 3.2 18.2 C6.4 17.7 9.5 18.2 12 20 C14.6 18.1 17.6 17.8 20.9 18.3 C21.1 13.8 21 9.2 20.8 4.8 C17.6 4.1 14.4 4.5 12 6.4 Z M12 6.4 C12.1 11 11.9 15.5 12 20" />)
export const GraduationCap = drawn(<path d="M2.6 9.2 L12 4.6 L21.4 9.1 L12.1 13.8 Z M6.4 11.4 C6.5 13.2 6.3 15 6.5 16.6 C9.7 19.5 14.4 19.4 17.5 16.5 C17.7 14.8 17.5 13.1 17.6 11.3 M21.3 9.4 C21.5 11.8 21.2 13.9 21.4 16" />)
export const Medal = drawn(<path d="M12 3.2 C15.6 3.1 18.4 6 18.3 9.4 C18.2 12.9 15.5 15.6 11.9 15.5 C8.4 15.4 5.7 12.8 5.8 9.3 C5.9 5.9 8.5 3.3 12 3.2 Z M8.4 14.4 L7.2 20.9 L12 18.6 L16.8 20.8 L15.6 14.4" />)
export const Sparkle = drawn(<path d="M12 3.1 C12.9 8.3 15.6 11.1 20.9 12 C15.6 13 13 15.7 12 20.9 C11 15.7 8.4 13 3.1 12.1 C8.3 11.1 11.1 8.4 12 3.1 Z" />)
export const LockOpen = drawn(<><path d="M5.2 10.6 C9.7 10.3 14.4 10.4 18.8 10.7 C19.1 13.9 19 17.2 18.7 20.5 C14.3 20.8 9.7 20.8 5.3 20.5 C5 17.2 4.9 13.9 5.2 10.6 Z M8 10.4 C7.9 8.5 7.8 6.4 9.1 4.9 C11 2.7 14.8 3 16 6" />{dot(12, 15.6, 1.2)}</>)
export const Palette = drawn(<><path d="M12 3.2 C6.9 3.1 3 7 3.1 12 C3.2 17 7.2 20.9 12.1 20.8 C14.1 20.7 14.4 19.2 13.6 18 C12.7 16.5 13.5 14.8 15.4 14.9 L18 15 C19.8 15 21 13.8 20.9 11.7 C20.7 6.9 16.8 3.3 12 3.2 Z" />{dot(7.6, 11.4, 1.1)}{dot(10.2, 7.4, 1.1)}{dot(15, 7.8, 1.1)}</>)
export const Path = drawn(<><path d="M7.6 18.1 C11 18 14.8 18.3 16.4 16.6 C18.2 14.6 16.6 12.2 14 12.1 L10 11.9 C7.4 11.8 5.8 9.4 7.6 7.4 C9.2 5.7 13 6 16.4 5.9" />{dot(5, 18, 2.2)}{dot(19, 6, 2.2)}</>)
export const Plug = drawn(<path d="M8.4 3.4 L8.5 8.2 M15.5 3.3 L15.4 8.1 M6 8.4 C10 8.1 14.1 8.2 18.1 8.4 C18.5 12.6 16.1 15.8 12.1 15.9 C8 16 5.5 12.7 6 8.4 Z M12 16 L12.1 20.8" />)
export const Hourglass = drawn(<path d="M6 3.4 C10 3.1 14 3.2 18 3.4 M6 20.7 C10 20.9 14 20.8 18.1 20.6 M7.4 3.6 C7.2 8.2 10.4 9.8 12 12 C13.8 9.8 16.8 8.1 16.6 3.5 M7.3 20.5 C7.4 16.1 10.2 14.3 12 12 C13.7 14.4 16.7 16 16.7 20.5" />)
export const Building = drawn(<path d="M5.2 20.8 C5 15 5 9.4 5.3 3.5 C9.6 3.1 14.4 3.2 18.7 3.5 C19 9.4 19 15 18.8 20.8 M3 20.9 C9 20.7 15 20.8 21 20.9 M9 7.6 H10.2 M13.8 7.6 H15 M9 11.8 H10.2 M13.8 11.8 H15 M10.2 20.6 V16.4 H13.8 V20.6" />)
export const Monitor = drawn(<path d="M3.3 4.4 C9 4.1 15.1 4.1 20.7 4.4 C21 8.3 21 12.2 20.7 16 C15 16.3 9 16.3 3.3 16 C3 12.2 3 8.3 3.3 4.4 Z M12 16.3 V20 M8 20.2 C10.7 20 13.4 20 16 20.2" />)
export const Laptop = drawn(<path d="M5 5.4 C9.6 5.1 14.4 5.1 19 5.4 C19.2 8.8 19.2 12.2 19 15.6 C14.4 15.8 9.6 15.8 5 15.6 C4.8 12.2 4.8 8.8 5 5.4 Z M2.6 18.7 C8.8 18.5 15.2 18.5 21.4 18.7" />)
export const Sidebar = drawn(<path d="M3.3 4.5 C9 4.1 15.1 4.2 20.7 4.5 C21 9.5 21 14.5 20.7 19.5 C15 19.8 9 19.8 3.3 19.5 C3 14.5 3 9.5 3.3 4.5 Z M9.2 4.6 L9.1 19.4" />)
export const PanelTop = drawn(<path d="M3.3 4.5 C9 4.1 15.1 4.2 20.7 4.5 C21 9.5 21 14.5 20.7 19.5 C15 19.8 9 19.8 3.3 19.5 C3 14.5 3 9.5 3.3 4.5 Z M3.4 9.4 C9 9.2 15 9.2 20.6 9.4" />)
export const Columns = drawn(<path d="M3.3 4.5 C9 4.1 15.1 4.2 20.7 4.5 C21 9.5 21 14.5 20.7 19.5 C15 19.8 9 19.8 3.3 19.5 C3 14.5 3 9.5 3.3 4.5 Z M12 4.4 L12.1 19.6" />)
export const Rows = drawn(<path d="M3.3 4.5 C9 4.1 15.1 4.2 20.7 4.5 C21 9.5 21 14.5 20.7 19.5 C15 19.8 9 19.8 3.3 19.5 C3 14.5 3 9.5 3.3 4.5 Z M3.4 12 C9 11.8 15 12.2 20.6 12" />)

export const UpDown = drawn(<path d="M7.4 9.2 C9 7.6 10.6 6 12 4.4 C13.5 6.1 15 7.7 16.7 9.2 M7.3 14.8 C9 16.4 10.5 18 12.1 19.6 C13.5 17.9 15.1 16.4 16.6 14.7" />)
export const Undo = drawn(<path d="M4.4 4.6 L4.6 9.6 L9.6 9.5 M4.8 9.4 C6.2 6.2 9 4.3 12.4 4.4 C16.8 4.5 20.1 8 20 12.2 C19.9 16.5 16.4 19.8 12 19.7 C9 19.6 6.5 18 5.2 15.4" />)
export const Redo = drawn(<path d="M19.6 4.6 L19.4 9.6 L14.4 9.5 M19.2 9.4 C17.8 6.2 15 4.3 11.6 4.4 C7.2 4.5 3.9 8 4 12.2 C4.1 16.5 7.6 19.8 12 19.7 C15 19.6 17.5 18 18.8 15.4" />)
export const BendUpLeft = drawn(<path d="M9.2 5 C7.4 6.8 5.7 8.4 4.1 10 C5.8 11.6 7.5 13.3 9.2 15 M4.4 10 C9 9.9 14.8 9.5 17.6 11.8 C19.8 13.8 20 16.6 19.9 19.4" />)
export const BendDownRight = drawn(<path d="M5 4.6 C4.9 8.6 4.8 12 7 13.6 C9.4 15.4 14.6 15 19.6 15 M15 10.2 C16.6 11.8 18.2 13.4 19.8 15 C18.2 16.6 16.6 18.2 15 19.8" />)
export const SplitArrows = drawn(<path d="M12 20.6 C12.1 17 11.8 14 9.6 11.6 L5 7 M12 20.6 C11.9 17 12.2 14 14.4 11.6 L19 7 M4.6 11.2 V6.6 H9.4 M14.6 6.6 H19.4 V11.2" />)

export const Code = drawn(<path d="M8.4 7 C6.6 8.6 5 10.3 3.2 12 C5 13.7 6.7 15.4 8.4 17 M15.6 7 C17.4 8.7 19 10.3 20.8 12 C19 13.6 17.3 15.3 15.6 17 M13.6 5 L10.4 19" />)
export const Braces = drawn(<path d="M9 4 C6.6 4.1 6.7 5.6 6.8 8 C6.9 10.4 5.8 11.7 4 12 C5.8 12.3 6.9 13.6 6.8 16 C6.7 18.4 6.6 19.9 9 20 M15 4 C17.4 4.1 17.3 5.6 17.2 8 C17.1 10.4 18.2 11.7 20 12 C18.2 12.3 17.1 13.6 17.2 16 C17.3 18.4 17.4 19.9 15 20" />)
export const Brackets = drawn(<path d="M9.2 4 C8 4 6.4 3.9 5.2 4.1 C5 9.3 5 14.6 5.2 19.9 C6.5 20.1 7.9 20 9.2 20 M14.8 4 C16 4 17.6 3.9 18.8 4.1 C19 9.3 19 14.6 18.8 19.9 C17.5 20.1 16.1 20 14.8 20" />)
export const Hash = drawn(<path d="M10 4.2 L8 19.8 M16.2 4.2 L14.2 19.8 M5 9 C10 8.8 15 8.9 20 9 M4 15 C9 14.8 14 15 19 15" />)
export const Percent = drawn(<><path d="M18.4 5.6 L5.6 18.4" /><circle cx="7.4" cy="7.4" r="2.6" /><circle cx="16.6" cy="16.6" r="2.6" /></>)
export const Infinity = drawn(<path d="M12 12 C10.2 9.6 8.8 8.2 6.8 8.2 C4.6 8.2 3 9.9 3 12 C3 14.2 4.7 15.8 6.8 15.8 C8.9 15.8 10.4 14.2 12 12 C13.7 9.7 15.1 8.2 17.2 8.2 C19.4 8.2 21 9.9 21 12 C21 14.2 19.3 15.8 17.2 15.8 C15.2 15.8 13.8 14.4 12 12 Z" />)
export const Sigma = drawn(<path d="M17.4 7.4 L17.2 4.4 C13.8 4.1 10.2 4.2 6.8 4.4 L13 12 L6.8 19.6 C10.3 19.9 13.8 19.9 17.3 19.6 L17.5 16.4" />)
export const Bold = drawn(<path d="M7 4.6 C9.4 4.4 11.8 4.4 13.4 4.8 C17.2 5.6 17.2 11.2 13.2 11.8 L7.2 11.9 M7.2 11.9 L14 11.9 C18.6 12.4 18.6 19 14.2 19.4 C11.8 19.6 9.4 19.6 7 19.4 C6.9 14.5 6.9 9.5 7 4.6" strokeWidth={2.4} />)
export const Italic = drawn(<path d="M10.4 4.6 H17 M7 19.4 H13.6 M14 4.8 L10 19.2" />)
export const Underline = drawn(<path d="M7 4 C7.1 7 6.8 9.8 7 11.4 C7.4 18 16.6 18 17 11.4 C17.2 9 16.9 6.6 17 4 M5.4 20.4 C9.8 20.2 14.2 20.2 18.6 20.4" />)
export const Strikethrough = drawn(<path d="M16.4 6.8 C15 3.9 8 3.6 7.6 7.8 C7.4 10.2 9.6 11.2 12 12 M16.6 15 C17.4 20.6 8.4 21.2 7 17 M3.6 12.1 C9 11.8 15 12.2 20.4 12" />)
export const Subscript = drawn(<path d="M4 5 L13 16 M13 5 L4 16 M16.2 16.6 C17.2 15.2 20 15.4 19.8 17.2 C19.6 18.6 17 19.4 16.2 20.6 L20.2 20.5" />)
export const Superscript = drawn(<path d="M4 8 L13 19 M13 8 L4 19 M16.2 4.6 C17.2 3.2 20 3.4 19.8 5.2 C19.6 6.6 17 7.4 16.2 8.6 L20.2 8.5" />)
export const TextT = drawn(<path d="M5 7.4 L5.2 4.6 C9.6 4.3 14.4 4.3 18.8 4.6 L19 7.4 M12 4.5 L12.1 19.5 M9 19.7 H15" />)
export const TextAa = drawn(<path d="M2.8 18.6 L7.8 5.6 L12.8 18.6 M4.6 14.2 H11 M21 11 V18.6 M21 12.6 C19.4 10.4 14.8 10.8 14.8 14.8 C14.8 19 19.6 19.4 21 16.8" />)
export const Paragraph = drawn(<path d="M19 4.5 C16 4.4 13.4 4.4 10.6 4.5 C5.4 4.9 5.4 12.6 10.8 12.9 L12.4 13 M12.4 4.6 V19.6 M16.6 4.6 V19.6" />)
export const Quotes = drawn(<path d="M5 12.4 C3.6 8.8 6.4 6.2 9.6 7.4 C11.6 12 9.4 15.8 5.6 17.6 M5 12.4 C6.4 13.4 9 13.4 10 11 M14.4 12.4 C13 8.8 15.8 6.2 19 7.4 C21 12 18.8 15.8 15 17.6 M14.4 12.4 C15.8 13.4 18.4 13.4 19.4 11" />)
export const Indent = drawn(<path d="M4 5 H20 M11 10 H20 M11 14.4 H20 M4 19.2 H20 M4 9 C5.2 10.1 6.4 11 7.6 12.1 C6.4 13.2 5.2 14.2 4 15.2" />)
export const Justify = drawn(<path d="M4 5.2 C9.4 5 14.6 5.1 20 5.2 M4 9.8 C9.4 9.7 14.6 9.6 20 9.8 M4 14.4 C9.4 14.2 14.6 14.3 20 14.4 M4 19 C9.4 18.8 14.6 18.9 20 19" />)
export const ListNumbers = drawn(<path d="M10 6 H20.4 M10 12.1 H20.4 M10 18 H20.4 M3.6 4.8 L5.2 3.8 V8.4 M3.4 11 C4 9.8 6.2 10 6 11.4 C5.8 12.4 4 13.2 3.4 14.2 H6.2 M3.5 16.2 H5.9 L4.4 18 C6.8 17.8 6.8 21 3.4 20.4" />)
export const AlignTop = drawn(<path d="M4 4.2 C9.4 4 14.6 4.1 20 4.2 M12 20 V9 M7.8 12.8 L12 8.6 L16.2 12.8" />)
export const AlignBottom = drawn(<path d="M4 19.8 C9.4 20 14.6 19.9 20 19.8 M12 4 V15 M7.8 11.2 L12 15.4 L16.2 11.2" />)
export const AlignMiddle = drawn(<path d="M4 12 C9.4 11.8 14.6 12.1 20 12 M12 3.4 V8 M9 5.4 L12 8.4 L15 5.4 M12 20.6 V16 M9 18.6 L12 15.6 L15 18.6" />)

const H = 'M3.4 5 V19 M11.4 5 V19 M3.4 12.1 C6 11.9 8.8 12.2 11.4 12'
export const Heading1 = drawn(<path d={`${H} M15.6 12.6 L18.4 10.6 V19`} />)
export const Heading2 = drawn(<path d={`${H} M15 12.4 C15.8 9.8 20.4 10.2 20 13 C19.8 15 16.4 16.6 15 19 H20.4`} />)
export const Heading3 = drawn(<path d={`${H} M15.2 11.2 C17.4 9.4 20.6 10.6 19.8 12.8 C19.4 14 18.2 14.4 17 14.5 C21.6 14.6 21 20 15 18.4`} />)
export const Heading4 = drawn(<path d={`${H} M18.8 19 V10.4 L14.8 16.4 H21`} />)
export const Heading5 = drawn(<path d={`${H} M20 10.6 H15.8 L15.4 14.4 C21.8 12.8 21.8 20.6 15 18.6`} />)
export const Heading6 = drawn(<path d={`${H} M19.8 11 C16.6 9.4 14.8 12.4 15 15.4 C15.2 20.4 20.6 19.8 20.4 16.2 C20.2 13.2 16 13.2 15.1 15.8`} />)

export const PlayCircle = drawn(<path d="M12 3 C17 2.9 21.1 7 21 12.1 C20.9 17 17 21.1 11.9 21 C7 20.9 2.9 17 3 11.9 C3.1 7 7 3.1 12 3 Z M10 8.4 L15.8 12.1 L10.1 15.6 Z" />)
export const Power = drawn(<path d="M12 3.4 V11.4 M7.4 6.4 C4.8 8 3.4 10.4 3.5 13 C3.6 17.4 7.4 20.8 12.1 20.7 C16.8 20.6 20.5 17.2 20.5 12.8 C20.5 10.2 19.1 7.9 16.6 6.4" />)
export const Share = drawn(<><path d="M8.2 10.8 L15.6 6.8 M8.2 13.2 L15.7 17.3" /><circle cx="5.8" cy="12" r="2.6" /><circle cx="18" cy="5.6" r="2.6" /><circle cx="18.1" cy="18.4" r="2.6" /></>)
export const Slash = drawn(<path d="M15.4 4.4 C13.2 9.6 10.9 14.6 8.6 19.6" />)
export const Divider = drawn(<path d="M12 4 C12.1 9.4 11.9 14.6 12 20" />)
