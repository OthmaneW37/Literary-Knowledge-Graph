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
          <div className="page-kicker">FONDS CLASSIQUE · DOMAINE PUBLIC</div>
          <h1>Catalogue universel des œuvres libres</h1>
          <p>
            Plus de 75 000 éditions issues de Wikisource et Project Gutenberg. Sélectionnez un titre : l’ouvrage est téléchargé, découpé en feuillets et posé sur votre pupitre en quelques secondes.
          </p>
        </div>
        <button className="secondary-button" onClick={onImportFile}>Déposer un fichier personnel</button>
      </div>

      <form className="explore-search" onSubmit={e => { e.preventDefault(); search() }}>
        <div className="search-input-wrap">
          <span>⌕</span>
          <input
            ref={input}
            value={query}
            onChange={e => setQuery(e.target.value)}
            placeholder="Titre, auteur… ex. Les Frères Karamazov, Dostoïevski"
            aria-label="Chercher un livre"
            maxLength={200}
          />
        </div>
        <select value={language} onChange={e => setLanguage(e.target.value)} aria-label="Langue">
          {languages.map(([label, value]) => <option key={value} value={value}>{label}</option>)}
        </select>
        <button className="primary-button" disabled={searching || query.trim().length < 2}>
          {searching ? 'Consultation…' : 'Consulter le fonds'}
        </button>
      </form>

      {!result && !searching && (
        <div className="explore-suggestions">
          <span>Classiques suggérés :</span>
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
            <strong>Compulsation des catalogues bibliographiques…</strong>
            <small>Wikisource, Project Gutenberg et Open Library</small>
          </div>
        </div>
      )}

      {owned.length > 0 && (
        <>
          <h2 className="explore-heading">Déjà présents sur votre rayonnage</h2>
          <div className="explore-grid">
            {owned.map(book => (
              <article key={book.id} className="explore-card">
                <Cover url={book.cover_url} title={book.title} />
                <div>
                  <strong>{book.title}</strong>
                  <small>{book.author}</small>
                  <button className="primary-button" onClick={() => onRead(book.id)}>Ouvrir au pupitre</button>
                </div>
              </article>
            ))}
          </div>
        </>
      )}

      {result && !searching && (
        <>
          <h2 className="explore-heading">
            Éditions intégrales disponibles
            <small>{readable.length ? `${result.count.toLocaleString('fr-FR')} notices · « ${result.query} »` : ''}</small>
          </h2>
          {result.warnings.map(w => <p className="book-import-warning" key={w}>{w}</p>)}
          {!readable.length && (
            <p className="explore-empty">
              Aucun texte intégral libre de droits n’a été trouvé pour cette requête. Essayez le nom de l’auteur ou le titre original (ex. « Dostoyevsky », « Karamazov »).
            </p>
          )}
          {readable.some(book => book.provider === 'wikisource') && (
            <p className="explore-hint">
              Les éditions Wikisource sont servies en français ; les volumes Project Gutenberg souvent en anglais (le cahier répond en français et chaque extrait dispose d’une traduction à la volée).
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
                      <button className="primary-button" onClick={() => onRead(installed.id)}>Ouvrir au pupitre</button>
                    ) : job && job.state !== 'failed' ? (
                      <div className="explore-progress" role="status">
                        <div className="eval-bar"><span style={{ width: `${progress}%` }} /></div>
                        <small>{job.stage}</small>
                      </div>
                    ) : (
                      <button className="primary-button" onClick={() => onOpen(book)}>Relier &amp; ouvrir</button>
                    )}
                    {job?.state === 'failed' && <small className="eval-warning">{job.error}</small>}
                  </div>
                </article>
              )
            })}
          </div>

          {recordsOnly.length > 0 && (
            <details className="explore-records">
              <summary>{recordsOnly.length} notices bibliographiques sous droits (Open Library)</summary>
              <p>Ces éditions demeurent protégées par le droit d’auteur et ne sont pas téléchargeables ici. Si vous disposez d’une épreuve numérique, déposez votre fichier.</p>
              <ul>
                {recordsOnly.map(book => (
                  <li key={book.provider_id}>
                    <a href={book.source_url} target="_blank" rel="noreferrer">{book.title}</a> — <em>{book.author}</em>
                    {book.first_publish_year ? ` (${book.first_publish_year})` : ''}
                  </li>
                ))}
              </ul>
              <button className="secondary-button" onClick={onImportFile}>Déposer un fichier personnel</button>
            </details>
          )}

          <div className="catalog-pager">
            <button className="text-button" disabled={searching || result.page <= 1} onClick={() => search(result.query, result.page - 1)}>
              ← Page précédente
            </button>
            <span>Folio {result.page}</span>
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
