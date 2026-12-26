import { useEffect, useMemo, useState } from 'react'
import { api, type Book, type Passage } from '../api'
import { TranslateButton } from './AnswerView'
import { BookSearch } from './BookSearch'
import type { Route } from './navigation'
import { chapterBlocks, finishedPosition, type ReadingState } from './reading'

export function ReadTab({ book, workIds, limit, state, detail, go, onMove }: {
  book: Book
  workIds: string[]
  limit: number | null
  state: ReadingState
  detail?: string
  go: (route: Route) => void
  onMove: (position: number) => void
}) {
  const chapters = [...book.chapters].sort((a, b) => a - b)
  const stop = state.kind === 'chapter' ? state.chapter : null
  // A book without numbered chapters is read in one piece (chapter undefined).
  const chapter: number | undefined = chapters.find(item => String(item) === detail) ?? stop ?? chapters[0]
  const hidden = stop !== null && chapter !== undefined && chapter > stop
  const [passages, setPassages] = useState<Passage[] | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    setPassages(null); setError('')
    if (hidden) return
    let active = true
    api.passages(book.id, chapter)
      .then(data => { if (active) setPassages(data.passages) })
      .catch(e => { if (active) setError((e as Error).message) })
    return () => { active = false }
  }, [book.id, chapter, hidden])

  const blocks = useMemo(() => chapterBlocks(passages || [], chapter), [passages])
  const opening = blocks.flat().find(paragraph => paragraph.length > 80)
  const open = (next: number) => go({ page: 'livre', id: book.id, tab: 'lire', detail: String(next) })
  const index = chapter === undefined ? -1 : chapters.indexOf(chapter)
  const previous = chapters[index - 1]
  const next = chapters[index + 1]

  return (
    <section className="reader" aria-label="Lire">
      <BookSearch book={book} workIds={workIds} limit={limit}>
        {chapters.length > 1 && (
          <div className="chapter-choice">
            <label htmlFor="chapter-choice">Aller au</label>
            <select id="chapter-choice" value={chapter} onChange={e => open(Number(e.target.value))}>
              {chapters.filter(item => stop === null || item <= stop || item === chapter).map(item => <option key={item} value={item}>chapitre {item}</option>)}
            </select>
          </div>
        )}
        {hidden ? (
          <div className="spoiler-gate">
            <h2>Le chapitre {chapter} est caché</h2>
            <p>Vous avez indiqué en être au chapitre {stop}.</p>
            <button className="secondary-button" onClick={() => onMove(chapter)}>J’en suis au chapitre {chapter}</button>
          </div>
        ) : error ? (
          <div className="notice notice--error" role="alert"><p>{error}</p></div>
        ) : passages === null ? (
          <p className="loading-line" role="status"><span className="loader" /> Ouverture du texte…</p>
        ) : (
          <>
            <div className="chapter-text" lang={book.language || undefined}>
              {chapter !== undefined && <h2 lang="fr">Chapitre {chapter}</h2>}
              {blocks.map((paragraphs, block) => (
                <div key={block}>
                  {paragraphs.map((paragraph, line) => <p key={line} className={paragraph === opening ? 'opening' : undefined}>{paragraph}</p>)}
                  <div lang="fr"><TranslateButton text={paragraphs.join('\n\n')} /></div>
                </div>
              ))}
            </div>
            <div className="chapter-pager">
              {previous !== undefined && <button className="secondary-button" onClick={() => open(previous)}>Chapitre {previous}</button>}
              {next !== undefined && (stop !== null && next > stop
                ? <button className="primary-button" onClick={() => { onMove(next); open(next) }}>J’ai lu ce chapitre, passer au {next}</button>
                : <button className="secondary-button" onClick={() => open(next)}>Chapitre {next}</button>)}
              {next === undefined && stop !== null && <button className="primary-button" onClick={() => onMove(finishedPosition(book))}>J’ai fini le livre</button>}
            </div>
          </>
        )}
      </BookSearch>
    </section>
  )
}
