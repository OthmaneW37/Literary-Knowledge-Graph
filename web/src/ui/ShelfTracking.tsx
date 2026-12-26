import { useState } from 'react'
import { api, type Book, type BooksellerStatus } from '../api'
import { BookCover } from './BookCover'
import { BOOKSELLER_STATUS_LABELS } from './Bookshop'
import { routeHash, type Route } from './navigation'

const STATUSES = Object.keys(BOOKSELLER_STATUS_LABELS) as BooksellerStatus[]
const statusOf = (book: Book) => book.bookseller?.status || 'shelved'

export function ShelfTracking({ books, go, onChanged, onNotice, onError }: {
  books: Book[]
  go: (route: Route) => void
  onChanged: () => Promise<void>
  onNotice: (message: string) => void
  onError: (message: string) => void
}) {
  const [filter, setFilter] = useState<'all' | BooksellerStatus>('all')
  const [busy, setBusy] = useState('')
  const change = async (book: Book, status: BooksellerStatus) => {
    setBusy(book.id)
    try {
      await api.updateBookseller(book.id, { status })
      await onChanged()
      onNotice(`« ${book.title} » : ${BOOKSELLER_STATUS_LABELS[status].label}.`)
    } catch (e) {
      onError((e as Error).message)
    } finally {
      setBusy('')
    }
  }
  const shown = books.filter(book => filter === 'all' || statusOf(book) === filter)
  return (
    <section className="shelf-tracking">
      <h1>Suivi des livres</h1>
      <div className="filter-bar" role="group" aria-label="Filtrer par statut">
        <button aria-pressed={filter === 'all'} onClick={() => setFilter('all')}>Tous ({books.length})</button>
        {STATUSES.map(status => (
          <button key={status} aria-pressed={filter === status} onClick={() => setFilter(status)}>
            {BOOKSELLER_STATUS_LABELS[status].label} ({books.filter(book => statusOf(book) === status).length})
          </button>
        ))}
      </div>
      {!shown.length && <p className="empty-line">Aucun livre dans cette catégorie.</p>}
      <ul className="shelf-list">
        {shown.map(book => (
          <li key={book.id}>
            <BookCover book={book} />
            <div className="shelf-copy">
              <h2><a href={routeHash({ page: 'livre', id: book.id, tab: 'questions' })}>{book.title}</a></h2>
              <p>{[book.author, book.bookseller?.shelf].filter(Boolean).join(', ')}</p>
              {book.bookseller?.note && <p className="shelf-note">« {book.bookseller.note} »</p>}
              {!!book.bookseller?.tags?.length && <p className="hint">{book.bookseller.tags.join(', ')}</p>}
            </div>
            <div className="shelf-actions">
              <label className="visually-hidden" htmlFor={`status-${book.id}`}>Statut de {book.title}</label>
              <select id={`status-${book.id}`} value={statusOf(book)} disabled={busy === book.id} onChange={e => change(book, e.target.value as BooksellerStatus)}>
                {STATUSES.map(status => <option key={status} value={status}>{BOOKSELLER_STATUS_LABELS[status].label}</option>)}
              </select>
              <button className="secondary-button" onClick={() => go({ page: 'librairie', section: 'carton', id: book.id })}>Préparer le carton</button>
            </div>
          </li>
        ))}
      </ul>
    </section>
  )
}
