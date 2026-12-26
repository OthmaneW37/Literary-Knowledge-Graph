import { useEffect, useState } from 'react'
import { mainNav, navPage, routeHash, type Route } from './navigation'

/** One line: brand, pages, and the only primary action. The pages fold into a menu on phones. */
export function Header({ page, shopTools, onAdd }: { page: Route; shopTools: boolean; onAdd: () => void }) {
  const [open, setOpen] = useState(false)
  const current = navPage(page)
  useEffect(() => setOpen(false), [page.page])
  return (
    <header className="site-header" onKeyDown={e => { if (e.key === 'Escape') setOpen(false) }}>
      <div className="site-header-inner">
        <a className="brand" href="#/livres">
          <svg width="26" height="26" viewBox="0 0 36 36" fill="none" aria-hidden="true">
            <path d="M4 8.5C9.5 7 14.5 8 18 10.5C21.5 8 26.5 7 32 8.5V27.5C26.5 26 21.5 27 18 29.5C14.5 27 9.5 26 4 27.5V8.5Z" fill="#FAF6EC" stroke="#161412" strokeWidth="1.8" />
            <path d="M18 10.5V29.5" stroke="#161412" strokeWidth="1.6" />
            <path d="M24 8V20L26.2 18.2L28.4 20V8" fill="#9E2424" stroke="#161412" strokeWidth="1.1" />
          </svg>
          NarrativeLens
        </a>
        <nav id="menu-principal" className={`site-nav ${open ? 'is-open' : ''}`} aria-label="Menu principal">
          {mainNav(shopTools).map(item => (
            <a
              key={item.label}
              href={routeHash(item.route)}
              aria-current={item.route.page === current ? 'page' : undefined}
              onClick={() => setOpen(false)}
            >
              {item.label}
            </a>
          ))}
        </nav>
        <button className="primary-button add-book" onClick={onAdd}>Ajouter un livre</button>
        <button className="secondary-button menu-toggle" aria-expanded={open} aria-controls="menu-principal" onClick={() => setOpen(!open)}>Menu</button>
      </div>
    </header>
  )
}
