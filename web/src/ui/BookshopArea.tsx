import type { Book } from '../api'
import { BookshopPage } from './Bookshop'
import { ShelfTracking } from './ShelfTracking'
import { routeHash, type Route, type ShopSection } from './navigation'

const SECTIONS: [ShopSection, string][] = [['conseil', 'Conseil et cartons'], ['suivi', 'Suivi des livres']]

export function BookshopArea({ route, works, books, go, onChanged, onNotice, onError }: {
  route: Extract<Route, { page: 'librairie' }>
  works: Book[]
  books: Book[]
  go: (route: Route) => void
  onChanged: () => Promise<void>
  onNotice: (message: string) => void
  onError: (message: string) => void
}) {
  if (!books.length) {
    return (
      <section className="empty-page">
        <h1>Ajoutez d’abord un livre</h1>
        <p>Les conseils aux clients et les cartons « Coup de cœur » s’appuient sur vos livres.</p>
        <a className="secondary-button" href="#/trouver">Choisir un livre gratuit</a>
      </section>
    )
  }
  return (
    <div className="shop-area">
      <nav className="book-tabs" aria-label="Outils libraire">
        {SECTIONS.map(([section, label]) => (
          <a key={section} href={routeHash({ page: 'librairie', section })} aria-current={(route.section === 'suivi') === (section === 'suivi') ? 'page' : undefined}>{label}</a>
        ))}
      </nav>
      {route.section === 'suivi' ? (
        <ShelfTracking books={books} go={go} onChanged={onChanged} onNotice={onNotice} onError={onError} />
      ) : (
        <BookshopPage
          key={`${route.section}:${route.id ?? ''}`}
          books={works.filter(book => book.archived || book.passage_count > 0)}
          initialBookId={route.id ?? books[0].id}
          initialTab={route.section === 'carton' ? 'card' : 'counter'}
          onOpenCahier={id => go({ page: 'livre', id, tab: 'questions' })}
          onLibraryChanged={onChanged}
        />
      )}
    </div>
  )
}
