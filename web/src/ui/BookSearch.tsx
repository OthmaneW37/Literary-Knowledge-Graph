import { useEffect, useRef, useState, type ReactNode } from 'react'
import { api, type Book, type Passage } from '../api'
import { TranslateButton } from './AnswerView'
import { routeHash } from './navigation'

/** Search field above the text; its results replace the text until they are closed. */
export function BookSearch({ book, workIds, limit, children }: { book: Book; workIds: string[]; limit: number | null; children: ReactNode }) {
  const run = useRef(0)
  const [query, setQuery] = useState('')
  const [results, setResults] = useState<{ query: string; passages: Passage[] } | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const clear = () => { run.current++; setResults(null); setBusy(false); setError('') }
  useEffect(clear, [`${workIds.join('|')}:${limit}`])

  const search = async () => {
    const text = query.trim()
    if (text.length < 2) return
    const current = ++run.current
    setBusy(true); setError('')
    try {
      const request = { query: text, work_ids: workIds, top_k: 8, max_chapter: limit }
      let { passages } = await api.search({ ...request, method: 'Hybrid' })
      // The combined search refuses some names ("château d'If") that a plain word search finds.
      if (!passages.length && current === run.current) passages = (await api.search({ ...request, method: 'BM25' })).passages
      if (current === run.current) setResults({ query: text, passages })
    } catch (e) {
      if (current === run.current) setError((e as Error).message)
    } finally {
      if (current === run.current) setBusy(false)
    }
  }
  const close = () => { setQuery(''); clear() }

  return (
    <>
      <form className="book-search" role="search" onSubmit={e => { e.preventDefault(); search() }}>
        <label className="visually-hidden" htmlFor="book-search">Rechercher dans le livre</label>
        <input id="book-search" type="search" maxLength={1000} value={query} placeholder="Rechercher dans le livre" onChange={e => { setQuery(e.target.value); if (!e.target.value) clear() }} />
        <button className="secondary-button" disabled={busy || query.trim().length < 2}>{busy ? 'Recherche…' : 'Rechercher'}</button>
      </form>
      {error && <div className="notice notice--error" role="alert"><p>{error}</p></div>}
      {results ? (
        <div className="search-results">
          <div className="search-results-head">
            <h2 role="status">{results.passages.length ? `Extraits proches de « ${results.query} »` : `Aucun extrait trouvé pour « ${results.query} »`}</h2>
            <button className="text-button" onClick={close}>Revenir au texte</button>
          </div>
          {results.passages.map(passage => (
            <article key={passage.chunk_id} className="search-result">
              <p>
                <strong>{passage.work_id !== book.id && `${passage.work_title}, `}Chapitre {passage.chapter}{passage.page ? `, page ${passage.page}` : ''}</strong>
                {Number(passage.chapter) > 0 && <a href={routeHash({ page: 'livre', id: passage.work_id, tab: 'lire', detail: String(passage.chapter) })} onClick={close}>Lire ce chapitre</a>}
              </p>
              <blockquote>{passage.text}</blockquote>
              <TranslateButton text={passage.text} />
            </article>
          ))}
        </div>
      ) : children}
    </>
  )
}
