import type { Book } from '../api'
import { ProtectedImage } from './ProtectedMedia'

/** The title on plain paper, covered by the picture as soon as it loads. */
export function BookCover({ book }: { book: Pick<Book, 'title' | 'cover_url'> }) {
  return (
    <span className="book-cover" aria-hidden="true">
      <span className="book-cover-title">{book.title}</span>
      {book.cover_url && <ProtectedImage className="book-cover-image" src={book.cover_url} alt="" onError={e => { e.currentTarget.style.display = 'none' }} />}
    </span>
  )
}
