import { useEffect, useRef, useState } from 'react'
import { api, type Book, type DiscoveredBook, type DiscoveryResult, type OpenJob } from '../api'
import { jobKey, localMatches, openProgress } from './exploreSearch'

const suggestions = [
  'Les Frères Karamazov',
  'Les Misérables',
  'Orgueil et préjugés',
  'Le Comte de Monte-Cristo',
  'Frankenstein',
  'Alice au pays des merveilles',
]

const languages = [
  ['Toutes les langues', ''],
  ['Français', 'fr'],
  ['Anglais', 'en'],
  ['Espagnol', 'es'],
  ['Allemand', 'de'],
  ['Italien', 'it'],
]

export function ExplorePage({
  library,
  jobs,
  onOpen,
  onRead,
  onImportFile,
}: {
  library: Book[]
  jobs: Record<string, OpenJob>
  onOpen: (book: DiscoveredBook) => void
  onRead: (workId: string) => void
  onImportFile: () => void
}) {
  const [query, setQuery] = useState('')
  const [language, setLanguage] = useState('')
  const [result, setResult] = useState<DiscoveryResult | null>(null)
  const [searching, setSearching] = useState(false)
  const [error, setError] = useState('')
  const run = useRef(0)
  const input = useRef<HTMLInputElement>(null)

  useEffect(() => { input.current?.focus() }, [])

  const search = async (text = query, page = 1) => {
    const value = text.trim()
    if (value.length < 2) return
    const current = ++run.current
    setQuery(value); setSearching(true); setError('')
    try {
      const data = await api.discoverBooks({ query: value, language, page, source: 'all', use_model: true })
      if (current === run.current) setResult(data)
    } catch (e) {
      if (current === run.current) setError((e as Error).message)
    } finally {
      if (current === run.current) setSearching(false)
    }
  }

  const owned = localMatches(library, query)
  const readable = (result?.books || []).filter(book => book.can_download)
  const recordsOnly = (result?.books || []).filter(book => !book.can_download)

  return (
    <section className="explore-page">
      <div className="page-title">
        <div>
          <h1>Livres gratuits</h1>
          <p>
            Trouvez un livre du domaine public sur Wikisource ou Project Gutenberg. Il est téléchargé et préparé pour votre lecture et vos questions.
          </p>
        </div>
        <button className="secondary-button" onClick={onImportFile}>Importer un fichier</button>
      </div>

      <form className="explore-search" onSubmit={e => { e.preventDefault(); search() }}>
        <div className="search-input-wrap">
          <span>⌕</span>
          <input
            ref={input}
            value={query}
            onChange={e => setQuery(e.target.value)}
            placeholder="Titre ou auteur, par exemple : Les Frères Karamazov, Dostoïevski"
            aria-label="Rechercher un livre gratuit"
            maxLength={200}
          />
        </div>
        <select value={language} onChange={e => setLanguage(e.target.value)} aria-label="Langue">
          {languages.map(([label, value]) => <option key={value} value={value}>{label}</option>)}
        </select>
        <button className="primary-button" disabled={searching || query.trim().length < 2}>
          {searching ? 'Recherche…' : 'Rechercher'}
        </button>
      </form>

      {!result && !searching && (
        <div className="explore-suggestions">
          <span>Suggestions :</span>
          {suggestions.map(item => (
            <button key={item} className="explore-chip" onClick={() => search(item)}>{item}</button>
          ))}
        </div>
      )}

      {error && (
        <div className="notice notice--error" role="alert">
          <span>!</span>
          <p>{error}</p>
          <button onClick={() => setError('')} aria-label="Fermer">×</button>
        </div>
      )}

      {searching && (
        <div className="thinking">
          <span className="loader" />
          <div>
            <strong>Recherche dans les catalogues…</strong>
            <small>Wikisource, Project Gutenberg et Open Library</small>
          </div>
        </div>
      )}

      {owned.length > 0 && (
        <>
          <h2 className="explore-heading">Déjà dans votre bibliothèque</h2>
          <div className="explore-grid">
            {owned.map(book => (
              <article key={book.id} className="explore-card">
                <Cover url={book.cover_url} title={book.title} />
                <div>
                  <strong>{book.title}</strong>
                  <small>{book.author}</small>
                  <button className="primary-button" onClick={() => onRead(book.id)}>Ouvrir</button>
                </div>
              </article>
            ))}
          </div>
        </>
      )}

      {result && !searching && (
        <>
          <h2 className="explore-heading">
            Livres disponibles
            <small>{readable.length ? `${result.count.toLocaleString('fr-FR')} résultats pour « ${result.query} »` : ''}</small>
          </h2>
          {result.warnings.map(w => <p className="book-import-warning" key={w}>{w}</p>)}
          {!readable.length && (
            <p className="explore-empty">
              Aucun livre gratuit trouvé pour cette recherche. Essayez le nom de l’auteur ou le titre d’origine (par exemple « Dostoyevsky » ou « Karamazov »).
            </p>
          )}
          {readable.some(book => book.provider === 'wikisource') && (
            <p className="explore-hint">
              Les livres Wikisource sont en français ; ceux de Project Gutenberg sont souvent en anglais. Vous pouvez poser vos questions en français et traduire chaque extrait.
            </p>
          )}
          <div className="explore-grid">
            {readable.map(book => {
              const installed = library.find(item => item.id === (book.work_id || `gutenberg_${book.provider_id}`) && !item.archived)
              const job = jobs[jobKey(book)]
              const progress = openProgress(job)
              return (
                <article key={`${book.provider}:${book.provider_id}`} className="explore-card">
                  <Cover url={book.cover_url} title={book.title} />
                  <div>
                    <strong>{book.title}</strong>
                    <small>{book.author}</small>
                    <span className="explore-meta">
                      <b className={`explore-lang explore-lang--${book.languages[0] || 'x'}`}>
                        {book.languages.map(l => l.toUpperCase()).join(' · ') || '—'}
                      </b>{' '}
                      {book.source_name} · {book.format}
                    </span>
                    {installed ? (
                      <button className="primary-button" onClick={() => onRead(installed.id)}>Ouvrir</button>
                    ) : job && job.state !== 'failed' ? (
                      <div className="explore-progress" role="status">
                        <div className="eval-bar"><span style={{ width: `${progress}%` }} /></div>
                        <small>{job.stage}</small>
                      </div>
                    ) : (
                      <button className="primary-button" onClick={() => onOpen(book)}>Ajouter et ouvrir</button>
                    )}
                    {job?.state === 'failed' && <small className="eval-warning">{job.error}</small>}
                  </div>
                </article>
              )
            })}
          </div>

          {recordsOnly.length > 0 && (
            <details className="explore-records">
              <summary>{recordsOnly.length} livres protégés par le droit d’auteur (Open Library)</summary>
              <p>Ces livres ne peuvent pas être téléchargés ici. Si vous possédez le fichier, importez-le depuis votre ordinateur.</p>
              <ul>
                {recordsOnly.map(book => (
                  <li key={book.provider_id}>
                    <a href={book.source_url} target="_blank" rel="noreferrer">{book.title}</a> — <em>{book.author}</em>
                    {book.first_publish_year ? ` (${book.first_publish_year})` : ''}
                  </li>
                ))}
              </ul>
              <button className="secondary-button" onClick={onImportFile}>Importer un fichier</button>
            </details>
          )}

          <div className="catalog-pager">
            <button className="text-button" disabled={searching || result.page <= 1} onClick={() => search(result.query, result.page - 1)}>
              ← Page précédente
            </button>
            <span>Page {result.page}</span>
            <button className="text-button" disabled={searching || !result.has_next} onClick={() => search(result.query, result.page + 1)}>
              Page suivante →
            </button>
          </div>
        </>
      )}
    </section>
  )
}

function Cover({ url, title }: { url: string; title: string }) {
  const [failed, setFailed] = useState(!url)
  return failed ? (
    <div className="explore-cover cover-blanche"><span>{title.slice(0, 1)}</span></div>
  ) : (
    <img className="explore-cover" src={url} alt="" loading="lazy" onError={() => setFailed(true)} />
  )
}
