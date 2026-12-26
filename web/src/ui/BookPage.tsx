import { useState } from 'react'
import type { Book, Health } from '../api'
import { CharactersTab } from './CharactersTab'
import { QuestionsTab } from './QuestionsTab'
import { ReadTab } from './ReadTab'
import { ReadingPosition } from './ReadingPosition'
import { ReportPage } from './Report'
import { BOOK_TABS, routeHash, type BookTab, type Route, type WorkspaceProfile } from './navigation'
import { analysisPercent, chapterLimit, commonLimit, readableChapters, readingState } from './reading'
import { useCharacterGraph } from './useCharacterGraph'
import { useConversation } from './useConversation'

export function BookPage({ book, books, progress, tab, detail, go, health, apiHost, blocked, workspace, onProgress, onModelFailure, onNotice }: {
  book: Book
  books: Book[]
  progress: Record<string, number>
  tab: BookTab
  detail?: string
  go: (route: Route) => void
  health: Health | null
  apiHost: string | null
  blocked: boolean
  workspace: WorkspaceProfile
  onProgress: (id: string, position: number) => void
  onModelFailure: () => void
  onNotice: (message: string) => void
}) {
  const [comparedIds, setComparedIds] = useState<string[]>([])
  const [reportAccepted, setReportAccepted] = useState(false)
  const compared = books.filter(item => item.id !== book.id && comparedIds.includes(item.id))
  const scopeBooks = [book, ...compared]
  const workIds = scopeBooks.map(item => item.id)
  const state = readingState(book, progress[book.id])
  const limit = commonLimit(scopeBooks, progress)
  const conversation = useConversation(workIds, limit, onModelFailure)
  const characters = useCharacterGraph(workIds, limit, tab === 'personnages')

  const move = (position: number) => {
    if (conversation.messages.length) onNotice('Avancement enregistré. Une nouvelle conversation commence ; la précédente reste rangée à votre ancien chapitre.')
    onProgress(book.id, position)
  }
  const analysis = health?.semantic === false ? null : analysisPercent(health?.semantic_progress)
  const reportHidden = state.kind !== 'finished' && readableChapters(book).length > 0 && !reportAccepted

  return (
    <article className="book-page">
      <header className="book-head">
        <a className="back-link" href="#/livres" aria-label="Retour à mes livres"><span aria-hidden="true">←</span><span className="back-text"> Mes livres</span></a>
        <div>
          <h1>{book.title}</h1>
          <p>{book.author}</p>
        </div>
      </header>

      <ReadingPosition book={book} state={state} onChange={move} />

      {compared.length > 0 && (
        <p className="compare-line">
          <span>
            Avec : {compared.map(item => item.title).join(', ')}.
            {limit !== chapterLimit(state) && ` Pour ne rien révéler, tous les livres s’arrêtent au chapitre ${limit}.`}
            {compared.some(item => readingState(item, progress[item.id]).kind === 'unset') && ' Avancement non indiqué pour au moins un de ces livres.'}
          </span>
          <button className="text-button" onClick={() => setComparedIds([])}>Revenir à un seul livre</button>
        </p>
      )}

      <nav className="book-tabs" aria-label="Parties du livre">
        {BOOK_TABS.map(item => (
          <a key={item.id} href={routeHash({ page: 'livre', id: book.id, tab: item.id })} aria-current={tab === item.id ? 'page' : undefined}>{item.label}</a>
        ))}
      </nav>

      {analysis !== null && (
        <p className="analysis-line" role="status">
          <progress max={100} value={analysis} aria-label="Analyse du livre" />
          <span>Analyse du livre : {analysis} %. Vous pouvez déjà poser des questions.</span>
        </p>
      )}

      {tab === 'questions' && (
        <QuestionsTab
          book={book}
          others={books.filter(item => item.id !== book.id)}
          comparedIds={comparedIds}
          onCompare={setComparedIds}
          conversation={conversation}
          limit={limit}
          apiHost={apiHost}
          blocked={blocked}
          keywordOnly={health?.ok === true && health.semantic === false && !health.model_message}
          onCharacters={() => go({ page: 'livre', id: book.id, tab: 'personnages' })}
          onNotice={onNotice}
        />
      )}
      {tab === 'lire' && <ReadTab book={book} workIds={workIds} limit={limit} state={state} detail={detail} go={go} onMove={move} />}
      {tab === 'personnages' && (
        <CharactersTab
          characters={characters}
          limit={limit}
          blocked={blocked}
          view={detail}
          onView={view => go({ page: 'livre', id: book.id, tab: 'personnages', detail: view })}
        />
      )}
      {tab === 'fiche' && (reportHidden ? (
        <section className="spoiler-gate">
          <h2>Cette fiche raconte tout le livre</h2>
          <p>Elle résume l’histoire jusqu’à la fin, même au-delà du chapitre où vous en êtes.</p>
          <button className="secondary-button" onClick={() => setReportAccepted(true)}>Afficher la fiche quand même</button>
        </section>
      ) : <ReportPage books={[book]} mode={workspace} />)}
    </article>
  )
}
