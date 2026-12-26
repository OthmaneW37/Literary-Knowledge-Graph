import type { Book, Library, Passage, UnavailableBook } from '../api'

/** Where the reader stands. `unset` means nothing is hidden yet, and must be said so. */
export type ReadingState = { kind: 'unset' } | { kind: 'chapter'; chapter: number } | { kind: 'finished' }

type Chapters = Pick<Book, 'chapters'>

/** Chapters the reader can stop at (the server refuses positions below 1). */
export const readableChapters = (book: Chapters) => book.chapters.filter(chapter => chapter >= 1).sort((a, b) => a - b)

/** The server stores one number per book: one past the last chapter means "finished". */
export const finishedPosition = (book: Chapters) => (readableChapters(book).at(-1) ?? 0) + 1

export function readingState(book: Chapters, saved: number | undefined): ReadingState {
  if (!saved) return { kind: 'unset' }
  return saved >= finishedPosition(book) ? { kind: 'finished' } : { kind: 'chapter', chapter: saved }
}

export const chapterLimit = (state: ReadingState) => (state.kind === 'chapter' ? state.chapter : null)

/** Several books share one limit in the API: the strictest one protects them all. */
export function commonLimit(books: Book[], progress: Record<string, number>): number | null {
  const limits = books.map(book => chapterLimit(readingState(book, progress[book.id]))).filter(limit => limit !== null)
  return limits.length ? Math.min(...limits) : null
}

export function readingLabel(book: Chapters, saved: number | undefined): string {
  const state = readingState(book, saved)
  if (state.kind === 'finished') return 'Lecture terminée'
  if (state.kind === 'chapter') return `Chapitre ${state.chapter} sur ${readableChapters(book).at(-1)}`
  return 'Chapitre à indiquer'
}

/** Splits the library into readable books, archived ones, and books without any text. */
export function shelves(library: Pick<Library, 'works' | 'unavailable'>) {
  const active = library.works.filter(book => !book.archived && book.passage_count > 0)
  const archived = library.works.filter(book => book.archived)
  const empty: UnavailableBook[] = library.works.filter(book => !book.archived && !book.passage_count)
    .map(({ id, title, author }) => ({ id, title, author }))
  const seen = new Set((library.unavailable || []).map(book => book.id))
  return { active, archived, unavailable: [...(library.unavailable || []), ...empty.filter(book => !seen.has(book.id))] }
}

/** Percentage of the analysis by meaning, or null when there is nothing to show. */
export function analysisPercent(progress: { embedded: number; total: number } | null | undefined): number | null {
  if (!progress || progress.total <= 0 || progress.embedded >= progress.total) return null
  return Math.floor((100 * progress.embedded) / progress.total)
}

const MAX_OVERLAP = 600

/** Consecutive passages repeat a few lines for search purposes: reading must not. */
function withoutOverlap(previous: string, next: string): string {
  for (let size = Math.min(MAX_OVERLAP, previous.length, next.length); size >= 20; size--) {
    if (previous.endsWith(next.slice(0, size))) return next.slice(size)
  }
  return `\n\n${next}`
}

/** Continuous text of a chapter, as blocks of paragraphs short enough to be translated. */
export function chapterBlocks(passages: Pick<Passage, 'text'>[], chapter?: number, blockSize = 1800): string[][] {
  let text = ''
  passages.forEach((passage, index) => {
    text += index ? withoutOverlap(passages[index - 1].text, passage.text) : passage.text
  })
  const blocks: string[][] = []
  let size = Infinity
  for (const raw of text.split(/\n\s*\n/)) {
    const lines = raw.trim().split('\n')
    // Long lines were cut by the source file's layout; short ones are verse or dialogue.
    const wrapped = lines.length > 2 && raw.length / lines.length > 50
    const paragraph = lines.join(wrapped ? ' ' : '\n').trim()
    // Some sources repeat the chapter number as a first line; the page already shows it.
    if (!paragraph || (!blocks.length && paragraph.length < 60 && paragraph.startsWith(`Chapitre ${chapter} `))) continue
    if (size + paragraph.length > blockSize) { blocks.push([]); size = 0 }
    blocks[blocks.length - 1].push(paragraph)
    size += paragraph.length
  }
  return blocks
}
