import { useState } from 'react'
import type { Book, UnavailableBook } from '../api'
import { AboutBook } from './AboutBook'
import { BookCover } from './BookCover'
import { Menu } from './Menu'
import { ShareDialog } from './ShareDialog'
import { routeHash } from './navigation'
import { readingLabel } from './reading'

export function LibraryPage({ books, progress, onAdd, onComplete, onReindex, onArchive, onRestore, onShared }: {
  books: { active: Book[]; archived: Book[]; unavailable: UnavailableBook[] }
  progress: Record<string, number>
  onAdd: () => void
  onComplete: (book: Book) => void
  onReindex: (book: Book) => Promise<void>
  onArchive: (book: Book) => Promise<void>
  onRestore: (book: Book) => Promise<void>
  onShared: () => Promise<void>
}) {
  const { active, archived, unavailable } = books
  const [busy, setBusy] = useState('')
  const [dialog, setDialog] = useState<{ kind: 'about' | 'share'; id: string } | null>(null)
  const chosen = active.find(book => book.id === dialog?.id)
  const run = (book: Book, work: (book: Book) => Promise<void>) => { setBusy(book.id); work(book).finally(() => setBusy('')) }

  return (
    <section className="library-page">
      {active.length ? (
        <>
          <h1>Mes livres</h1>
          <ul className="cover-grid">
            {active.map(book => (
              <li key={book.id} className="cover-card" aria-busy={busy === book.id}>
                <a href={routeHash({ page: 'livre', id: book.id, tab: 'questions' })}>
                  <BookCover book={book} />
                  <strong>{book.title}</strong>
                  <span className="cover-author">{book.author}</span>
                  <span className="cover-progress">{busy === book.id ? 'Traitement en cours…' : readingLabel(book, progress[book.id])}</span>
                </a>
                <Menu label={`Plus d’actions pour ${book.title}`}>
                  <button onClick={() => setDialog({ kind: 'about', id: book.id })}>À propos du livre</button>
                  <button onClick={() => onComplete(book)}>Compléter les informations</button>
                  {book.confidential && <button onClick={() => setDialog({ kind: 'share', id: book.id })}>Partager ce livre</button>}
                  <button disabled={!!busy} onClick={() => run(book, onReindex)}>Refaire l’analyse du texte</button>
                  <button disabled={!!busy} onClick={() => run(book, onArchive)}>Archiver</button>
                </Menu>
              </li>
            ))}
          </ul>
        </>
      ) : (
        <div className="empty-page">
          <h1>Posez des questions sur vos livres</h1>
          <p>NarrativeLens répond en citant le texte, sans vous révéler ce que vous n’avez pas encore lu.</p>
          <div className="button-row">
            <button className="primary-button" onClick={onAdd}>Ajouter un fichier</button>
            <a className="secondary-button" href="#/trouver">Choisir un livre gratuit</a>
          </div>
        </div>
      )}

      {unavailable.length > 0 && (
        <details className="archived-books">
          <summary>Livres sans texte ({unavailable.length})</summary>
          <p>Leur fichier n’est pas sur cet ordinateur. Cherchez-les dans « Trouver un livre » ou ajoutez votre fichier.</p>
          <ul>{unavailable.map(book => <li key={book.id}><strong>{book.title}</strong>{book.author && `, ${book.author}`}</li>)}</ul>
        </details>
      )}

      {archived.length > 0 && (
        <details className="archived-books">
          <summary>Livres archivés ({archived.length})</summary>
          <ul>
            {archived.map(book => (
              <li key={book.id}>
                <span><strong>{book.title}</strong>{book.author && `, ${book.author}`}</span>
                <button className="text-button" disabled={!!busy} onClick={() => run(book, onRestore)}>{busy === book.id ? 'Un instant…' : 'Remettre dans mes livres'}</button>
              </li>
            ))}
          </ul>
        </details>
      )}

      {chosen && dialog?.kind === 'about' && <AboutBook book={chosen} onClose={() => setDialog(null)} />}
      {chosen && dialog?.kind === 'share' && <ShareDialog book={chosen} onShared={onShared} onClose={() => setDialog(null)} />}
    </section>
  )
}
