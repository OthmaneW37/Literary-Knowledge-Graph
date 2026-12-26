import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { api, ApiError, getModelBackend, setModelBackend, type Book, type Library, type ModelBackend } from '../api'
import { BookImport } from './BookImport'
import { BookPage } from './BookPage'
import { BookshopArea } from './BookshopArea'
import { ExplorePage } from './Explore'
import { Header } from './Header'
import { LibraryPage } from './LibraryPage'
import { LoginPage } from './LoginPage'
import { Notice, ServiceBanner } from './Notices'
import { SettingsPage } from './SettingsPage'
import { allowedRoute, getStoredWorkspace, setStoredWorkspace, type WorkspaceProfile } from './navigation'
import { shelves } from './reading'
import { useHealth, useOpenJobs, useRoute } from './useAppData'

const TOKEN_KEY = 'narrativelens:token'
const EMPTY_LIBRARY: Library = { works: [], model: '', embedding_model: '', stats: {}, progress: {}, max_upload_bytes: 0 }

export type Account = { username: string; role: 'admin' | 'user' }

export function App() {
  const { route, go } = useRoute()
  const { health, checked, refresh: refreshHealth } = useHealth()
  const [library, setLibrary] = useState<Library | null>(null)
  const [authenticated, setAuthenticated] = useState(!!localStorage.getItem(TOKEN_KEY))
  const [loginRequired, setLoginRequired] = useState(false)
  const [account, setAccount] = useState<Account | null>(null)
  const [workspace, setWorkspace] = useState<WorkspaceProfile>(getStoredWorkspace)
  const [backend, setBackend] = useState<ModelBackend>(getModelBackend)
  const [importing, setImporting] = useState<{ target: Book | null } | null>(null)
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')
  const main = useRef<HTMLElement>(null)

  const authEnabled = loginRequired || !!health?.auth_enabled
  const shopTools = workspace === 'librairie'
  const apiHost = backend === 'api' && health?.api ? health.api.host : null
  const page = allowedRoute(route, { shopTools, admin: authEnabled && account?.role === 'admin' })

  const refreshLibrary = useCallback(async () => {
    const next = await api.library()
    setLibrary(next)
    refreshHealth().catch(() => {})
  }, [refreshHealth])

  const loadLibrary = useCallback(() => {
    setError('')
    refreshLibrary().catch(e => {
      if (e instanceof ApiError && e.status === 401) {
        localStorage.removeItem(TOKEN_KEY)
        setAuthenticated(false)
        setLoginRequired(true)
      } else {
        setError((e as Error).message)
      }
    })
  }, [refreshLibrary])
  useEffect(loadLibrary, [loadLibrary])

  useEffect(() => {
    if (authEnabled && !authenticated) { setAccount(null); return }
    let active = true
    api.me().then(({ username, role }) => { if (active) setAccount({ username, role }) }).catch(() => { if (active) setAccount(null) })
    return () => { active = false }
  }, [authEnabled, authenticated])

  useEffect(() => {
    if (!notice) return
    const timer = window.setTimeout(() => setNotice(''), 7000)
    return () => window.clearTimeout(timer)
  }, [notice])

  const { jobs, open } = useOpenJobs(job => {
    refreshLibrary().then(() => {
      setNotice(`« ${job.title} » est prêt.`)
      if (page.page === 'trouver' && job.work_id) go({ page: 'livre', id: job.work_id, tab: 'questions' })
    }).catch(e => setError((e as Error).message))
  }, setError)

  const books = useMemo(() => shelves(library ?? EMPTY_LIBRARY), [library])
  const book = page.page === 'livre' ? books.active.find(item => item.id === page.id) : undefined

  const place = page.page === 'livre' ? `livre/${page.id}/${page.tab}/${page.detail ?? ''}` : page.page + ('section' in page ? page.section : '')
  const lastPlace = useRef(place)
  useEffect(() => {
    if (lastPlace.current === place) return
    lastPlace.current = place
    setError('')
    window.scrollTo(0, 0)
    main.current?.focus({ preventScroll: true })
  }, [place])
  useEffect(() => {
    const title = { livres: 'Mes livres', trouver: 'Trouver un livre', livre: book?.title ?? 'Livre', reglages: 'Réglages', librairie: 'Librairie' }[page.page]
    document.title = `${title} · NarrativeLens`
  }, [page.page, book?.title])

  /** Remembers the position at once; the server copy follows. */
  const saveProgress = (id: string, position: number) => {
    setLibrary(current => current && { ...current, progress: { ...current.progress, [id]: position } })
    api.progress([id], position).catch(e => setError(`Votre avancement n’a pas été enregistré : ${(e as Error).message}`))
  }
  const act = async (work: () => Promise<unknown>, done: string) => {
    setError('')
    try { await work(); await refreshLibrary(); setNotice(done) } catch (e) { setError((e as Error).message) }
  }
  const openBook = (id: string) => go({ page: 'livre', id, tab: 'questions' })
  const logout = () => {
    localStorage.removeItem(TOKEN_KEY)
    sessionStorage.clear()
    setAuthenticated(false); setLoginRequired(true); setLibrary(null); setAccount(null)
    go({ page: 'livres' })
  }

  if (authEnabled && !authenticated) {
    return <LoginPage registrationOpen={!!health?.registration_open} onLogin={token => {
      localStorage.setItem(TOKEN_KEY, token)
      setAuthenticated(true)
      loadLibrary()
    }} />
  }

  const blocked = health?.model_available === false && !apiHost
  return (
    <div className="app-shell">
      <a className="skip-link" href="#contenu" onClick={e => { e.preventDefault(); main.current?.focus() }}>Aller au contenu</a>
      <Header page={page} shopTools={shopTools} onAdd={() => setImporting({ target: null })} />
      <main id="contenu" className="app-main" ref={main} tabIndex={-1}>
        <ServiceBanner health={health} checked={checked} blocked={blocked} onRetry={() => { refreshHealth().catch(() => {}); if (!library) loadLibrary() }} />
        {error && <Notice kind="error" onClose={() => setError('')}>{error}</Notice>}
        {notice && <Notice kind="done" onClose={() => setNotice('')}>{notice}</Notice>}

        {!library ? (
          page.page !== 'reglages' && !error && <p className="loading-line" role="status"><span className="loader" /> Ouverture de vos livres…</p>
        ) : page.page === 'livres' ? (
          <LibraryPage
            books={books}
            progress={library.progress}
            onAdd={() => setImporting({ target: null })}
            onComplete={target => setImporting({ target })}
            onReindex={target => act(() => api.reindexBook(target.id), `« ${target.title} » a été analysé à nouveau.`)}
            onArchive={target => act(() => api.archiveBook(target.id), `« ${target.title} » est archivé. Vous le retrouverez en bas de la page.`)}
            onRestore={target => act(() => api.restoreBook(target.id), `« ${target.title} » est de retour dans vos livres.`)}
            onShared={refreshLibrary}
          />
        ) : page.page === 'trouver' ? (
          <ExplorePage library={library.works} jobs={jobs} onOpen={open} onRead={openBook} onImportFile={() => setImporting({ target: null })} />
        ) : page.page === 'livre' ? (
          book ? (
            <BookPage
              key={book.id}
              book={book}
              books={books.active}
              progress={library.progress}
              tab={page.tab}
              detail={page.detail}
              go={go}
              health={health}
              apiHost={apiHost}
              blocked={blocked}
              workspace={workspace}
              onProgress={saveProgress}
              onModelFailure={() => { refreshHealth().catch(() => {}) }}
              onNotice={setNotice}
            />
          ) : (
            <section className="empty-page">
              <h1>Ce livre n’est pas disponible</h1>
              <p>Il a peut-être été archivé, ou son texte n’a pas pu être lu.</p>
              <a className="primary-button" href="#/livres">Voir mes livres</a>
            </section>
          )
        ) : page.page === 'librairie' ? (
          <BookshopArea route={page} works={library.works} books={books.active} go={go} onChanged={refreshLibrary} onNotice={setNotice} onError={setError} />
        ) : null}

        {page.page === 'reglages' && (
          <SettingsPage
            section={page.section}
            library={library ?? EMPTY_LIBRARY}
            books={books.active}
            health={health}
            account={authEnabled ? account : null}
            backend={backend}
            shopTools={shopTools}
            onBackend={value => { setModelBackend(value); setBackend(value); refreshHealth().catch(() => {}) }}
            onShopTools={enabled => { const next = enabled ? 'librairie' : 'lecteur'; setStoredWorkspace(next); setWorkspace(next) }}
            onLogout={logout}
            onCheck={refreshHealth}
          />
        )}
      </main>

      {importing && (
        <BookImport
          target={importing.target}
          onClose={() => setImporting(null)}
          onDone={async (id, message) => {
            await refreshLibrary()
            const added = !importing.target
            setImporting(null)
            setNotice(message)
            if (added) openBook(id)
          }}
        />
      )}
    </div>
  )
}
