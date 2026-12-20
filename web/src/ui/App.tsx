import { ProtectedImage, ProtectedVisual } from './ProtectedMedia'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import {
  api,
  ApiError,
  getModelBackend,
  setModelBackend,
  type Health,
  type ModelBackend,
  type Book,
  type BooksellerStatus,
  type DiscoveredBook,
  type Graph,
  type Message,
  type OpenJob,
  type Passage,
} from '../api'
import { GraphCanvas } from './GraphCanvas'
import { BookImport } from './BookImport'
import { BookshopPage, BOOKSELLER_STATUS_LABELS } from './Bookshop'
import { EvaluationPage } from './Evaluation'
import { ExplorePage } from './Explore'
import { ReportPage } from './Report'
import { UsersPage } from './Users'
import { jobKey } from './exploreSearch'
import { AnswerText, SourceList, TranslateButton } from './AnswerView'
import {
  defaultSectionForProfile,
  getStoredWorkspace,
  groupForSection,
  resolveSectionForProfile,
  sectionLabel,
  setStoredWorkspace,
  visibleNavGroups,
  type Section,
  type WorkspaceProfile,
} from './navigation'

const answerBadges: Record<string, string> = {
  spoiler_guarded: 'Signet · suite protégée',
  premise_rejected: 'Erratum · prémisse corrigée',
  quoted: 'Extrait mot pour mot',
  fallback: 'Aucune preuve directe',
  abstained: 'Sans preuve textuelle',
}

const modes: Record<string, string> = {
  Question: 'Ask',
  Expliquer: 'Explain',
  Analyser: 'Analyze',
  Résumer: 'Summarize',
  Personnages: 'Characters',
  'Citations et recherche': 'Quotes / Search',
  Comparer: 'Compare',
}

function ExLibrisMark() {
  return (
    <div className="exlibris-mark" aria-hidden="true">
      <svg width="36" height="36" viewBox="0 0 36 36" fill="none">
        <path d="M4 8.5C9.5 7 14.5 8 18 10.5C21.5 8 26.5 7 32 8.5V27.5C26.5 26 21.5 27 18 29.5C14.5 27 9.5 26 4 27.5V8.5Z" fill="#FAF6EC" stroke="#161412" strokeWidth="1.8" />
        <path d="M18 10.5V29.5" stroke="#161412" strokeWidth="1.6" />
        <path d="M7.5 13.5H14.5M7.5 17.5H14.5M7.5 21.5H13" stroke="#161412" strokeWidth="1.3" />
        <path d="M21.5 13.5H28.5M21.5 17.5H28.5" stroke="#161412" strokeWidth="1.3" />
        <path d="M24 8V20L26.2 18.2L28.4 20V8" fill="#9E2424" stroke="#161412" strokeWidth="1.1" />
      </svg>
    </div>
  )
}

function App() {
  const [library, setLibrary] = useState<Book[]>([])
  const [libraryReady, setLibraryReady] = useState(false)
  const [model, setModel] = useState('')
  const [backend, setBackend] = useState<ModelBackend>(getModelBackend())
  const [embedding, setEmbedding] = useState('')
  const [progress, setProgress] = useState<Record<string, number>>({})
  const [selected, setSelected] = useState<string[]>([])
  const [workspace, setWorkspace] = useState<WorkspaceProfile>(() => getStoredWorkspace())
  const [section, setSection] = useState<Section>(() => defaultSectionForProfile(getStoredWorkspace()))
  const [bookshopTab, setBookshopTab] = useState<'counter' | 'card'>('counter')
  const [bookshopBookId, setBookshopBookId] = useState('')
  const [shelfStatusFilter, setShelfStatusFilter] = useState<'all' | BooksellerStatus>('all')
  const [messages, setMessages] = useState<Message[]>([])
  const [conversationId, setConversationId] = useState<string | null>(null)
  const [chapterMode, setChapterMode] = useState<'none' | 'chapter' | 'finished'>('none')
  const [chapter, setChapter] = useState<number | null>(null)
  const [topK, setTopK] = useState(4)
  const [mode, setMode] = useState('Question')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [mobileNav, setMobileNav] = useState(false)
  const [catalogOpen, setCatalogOpen] = useState(false)
  const [openJobs, setOpenJobs] = useState<Record<string, OpenJob>>({})
  const announced = useRef(new Set<string>())
  const [metadataTarget, setMetadataTarget] = useState<Book | null>(null)
  const [composer, setComposer] = useState('')
  const [questionImage, setQuestionImage] = useState<File | null>(null)
  const [questionImagePreview, setQuestionImagePreview] = useState('')
  const [searchQuery, setSearchQuery] = useState('')
  const [searchMethod, setSearchMethod] = useState('Hybrid')
  const [searchResults, setSearchResults] = useState<Passage[]>([])
  const [bookChapter, setBookChapter] = useState<number | null>(null)
  const [readingBookId, setReadingBookId] = useState('')
  const [chapterPassages, setChapterPassages] = useState<Passage[]>([])
  const [graph, setGraph] = useState<Graph>({ nodes: [], edges: [] })
  const [graphSearch, setGraphSearch] = useState('')
  const [graphDepth, setGraphDepth] = useState(1)
  const [graphBuilding, setGraphBuilding] = useState(false)
  const [graphLoading, setGraphLoading] = useState(false)
  const conversationEnd = useRef<HTMLDivElement>(null)
  const stopGraph = useRef(false)
  const graphRun = useRef(false)
  const scopeRef = useRef('')
  const conversationRun = useRef(0)
  const [health, setHealth] = useState<Health | null>(null)
  const [conversations, setConversations] = useState<{ id: string; title: string; updated_at: string }[]>([])
  const [conversationChoice, setConversationChoice] = useState('')
  const [authEnabled, setAuthEnabled] = useState(false)
  const [authReady, setAuthReady] = useState(false)
  const [authMode, setAuthMode] = useState<'login' | 'register'>('login')
  const [account, setAccount] = useState<{ username: string; role: 'admin' | 'user' } | null>(null)
  const [authUser, setAuthUser] = useState('')
  const [authPassword, setAuthPassword] = useState('')
  const [authenticated, setAuthenticated] = useState(!!localStorage.getItem('narrativelens:token'))
  const [annotationDraft, setAnnotationDraft] = useState<{ work_id: string; chapter: number; text: string; evidence_ids: string[] } | null>(null)
  const [preparedAnnotation, setPreparedAnnotation] = useState<{ approval_token: string } | null>(null)

  const refreshLibrary = useCallback(async (preferred?: string) => {
    const data = await api.library()
    setLibrary(data.works)
    setModel(data.model)
    setEmbedding(data.embedding_model)
    setProgress(data.progress)
    setSelected(current => {
      const available = data.works.filter(book => !book.archived).map(book => book.id)
      let saved: string[] = current
      if (!current.length) {
        try {
          const parsed = JSON.parse(localStorage.getItem('literary:selected') || '[]')
          saved = Array.isArray(parsed) ? parsed : []
        } catch {
          saved = []
        }
      }
      const kept = saved.filter((id: string) => available.includes(id))
      const next = preferred && available.includes(preferred) ? [preferred] : kept.length ? kept : available.slice(0, 1)
      return next
    })
    setLibraryReady(true)
  }, [])

  useEffect(() => {
    api.health().then(result => {
      setAuthEnabled(!!result.auth_enabled)
      setHealth(result)
      setAuthReady(true)
      if (!result.registration_open) setAuthMode('login')
    }).catch(() => setAuthReady(true))
    refreshLibrary().catch(e => {
      if (e instanceof ApiError && e.status === 401) {
        localStorage.removeItem('narrativelens:token')
        setAuthenticated(false)
        setAuthEnabled(true)
        setAuthReady(true)
      } else {
        setError(e.message)
      }
    })
  }, [refreshLibrary])

  useEffect(() => {
    if (authEnabled && !authenticated) { setAccount(null); return }
    api.me().then(result => setAccount({ username: result.username, role: result.role })).catch(() => setAccount(null))
  }, [authEnabled, authenticated])

  const isReaderMode = workspace === 'lecteur'
  const canManageUsers = authEnabled && account?.role === 'admin'
  const navGroups = useMemo(
    () => visibleNavGroups(canManageUsers, workspace),
    [canManageUsers, workspace],
  )
  const activeGroup = useMemo(() => groupForSection(navGroups, section), [navGroups, section])

  useEffect(() => {
    if (!navGroups.some(group => group.sections.some(item => item.id === section))) {
      setSection(navGroups[0]?.sections[0]?.id ?? defaultSectionForProfile(workspace))
    }
  }, [navGroups, section, workspace])

  const chooseWorkspace = (next: WorkspaceProfile) => {
    if (next === workspace) return
    setStoredWorkspace(next)
    setWorkspace(next)
    setSection(current => resolveSectionForProfile(current, workspace, next, canManageUsers))
    setMobileNav(false)
    setError('')
    setNotice('')
  }

  useEffect(() => {
    if (libraryReady) localStorage.setItem('literary:selected', JSON.stringify(selected))
  }, [selected, libraryReady])

  const activeLibrary = useMemo(() => library.filter(book => !book.archived), [library])
  const selectedBooks = useMemo(() => library.filter(book => selected.includes(book.id)), [library, selected])
  const activeChapters = useMemo(() => [...new Set(selectedBooks.flatMap(book => book.chapters))].sort((a, b) => a - b), [selectedBooks])
  const maxChapter = chapterMode === 'none' ? null : chapterMode === 'finished' ? (activeChapters.at(-1) ?? null) : (chapter ?? activeChapters[0] ?? 1)
  const scope = `${selected.join('|')}:${maxChapter}`
  scopeRef.current = scope
  const activeBook = selectedBooks.find(book => book.id === readingBookId) || selectedBooks[0]
  const archivedBooks = library.filter(book => book.archived)

  useEffect(() => {
    conversationRun.current++
    setMessages([])
    setConversationId(null)
    setBookChapter(null)
    setChapterPassages([])
    setSearchResults([])
    setGraph({ nodes: [], edges: [] })
    setGraphSearch('')
    stopGraph.current = true
  }, [selected.join('|'), maxChapter])

  useEffect(() => {
    if (section !== 'Graphe' && section !== 'Personnages') return
    if (!selected.length) { setGraph({ nodes: [], edges: [] }); return }
    let active = true
    setGraphLoading(true)
    api.graph(selected, maxChapter)
      .then(data => { if (active) setGraph(data) })
      .catch(e => { if (active) setError(e.message) })
      .finally(() => { if (active) setGraphLoading(false) })
    return () => { active = false }
  }, [section, selected.join('|'), maxChapter])

  useEffect(() => {
    if (section !== 'Chapitres' || !activeBook || !bookChapter) return
    let active = true
    setChapterPassages([])
    api.passages(activeBook.id, bookChapter)
      .then(data => { if (active) setChapterPassages(data.passages) })
      .catch(e => { if (active) setError(e.message) })
    return () => { active = false }
  }, [section, activeBook?.id, bookChapter])

  useEffect(() => {
    if (!selected.length) { setConversations([]); return }
    let active = true
    api.conversations(selected, maxChapter)
      .then(data => { if (active) setConversations(data.conversations) })
      .catch(() => { if (active) setConversations([]) })
    return () => { active = false }
  }, [selected.join('|'), maxChapter, conversationId])

  useEffect(() => {
    if (section !== 'Discussion' || (!messages.length && !loading)) return
    conversationEnd.current?.scrollIntoView({ behavior: 'smooth', block: loading ? 'end' : 'start' })
  }, [messages.length, loading, section])

  const report = (action: () => Promise<unknown>, done?: (value: any) => void, fallback = 'Action terminée.') => {
    setLoading(true); setError(''); setNotice('')
    action().then(async value => { setNotice(fallback); await done?.(value) }).catch(e => setError(e.message)).finally(() => setLoading(false))
  }

  const chooseSection = (next: Section) => { setSection(next); setMobileNav(false); setError(''); setNotice('') }
  const readBook = (workId: string) => { setSelected([workId]); setSection('Discussion'); setMobileNav(false) }
  const openTableCard = (workId: string) => {
    setSelected([workId])
    setBookshopBookId(workId)
    setBookshopTab('card')
    setSection('Comptoir')
    setMobileNav(false)
  }
  const quickUpdateStatus = async (workId: string, nextStatus: BooksellerStatus) => {
    try {
      await api.updateBookseller(workId, { status: nextStatus })
      await refreshLibrary()
      setNotice(`Statut libraire mis à jour (${BOOKSELLER_STATUS_LABELS[nextStatus].label}).`)
    } catch (e) {
      setError((e as Error).message)
    }
  }

  const openBook = (book: DiscoveredBook) => {
    setError('')
    api.openBook(book).then(job => setOpenJobs(current => ({ ...current, [jobKey(job)]: job }))).catch(e => setError(e.message))
  }

  const pendingJobs = Object.values(openJobs).filter(job => !['done', 'failed'].includes(job.state))
  const embeddingJob = pendingJobs.find(job => job.state === 'ready')

  useEffect(() => {
    if (!pendingJobs.length) return
    const timer = window.setInterval(() => {
      pendingJobs.forEach(job => api.openJob(job.job_id).then(next => {
        setOpenJobs(current => ({ ...current, [jobKey(next)]: next }))
        if (next.work_id && ['ready', 'done'].includes(next.state) && !announced.current.has(next.job_id)) {
          announced.current.add(next.job_id)
          refreshLibrary(next.work_id).then(() => {
            setSection('Discussion')
            setNotice(`« ${next.title} » est ouvert sur le pupitre. Pose ta première question ; l’indexation sémantique s’achève en arrière-plan.`)
          }).catch(e => setError(e.message))
        }
      }).catch(() => {}))
    }, 1500)
    return () => window.clearInterval(timer)
  }, [pendingJobs.map(job => `${job.job_id}:${job.state}`).join('|'), refreshLibrary])

  const submitQuestion = async (question = composer) => {
    const prompt = question.trim()
    if (!prompt || !selected.length || loading) return
    setComposer(''); setError(''); setLoading(true)
    const requestScope = scope
    const requestRun = ++conversationRun.current
    const history = messages.slice(-12).map(({ role, content }) => ({ role, content }))
    setMessages(current => [...current, { role: 'user', content: prompt }])
    try {
      const imageUrl = questionImagePreview || undefined
      setMessages(current => [...current.slice(0, -1), { role: 'user', content: prompt, image_url: imageUrl }])
      const answer = questionImage
        ? await api.multimodalChat({ question: prompt, work_ids: selected, top_k: topK, max_chapter: maxChapter, mode: modes[mode] || 'Ask', file: questionImage, history, conversation_id: conversationId })
        : await api.chat({ question: prompt, work_ids: selected, top_k: topK, max_chapter: maxChapter, mode: modes[mode] || 'Ask', history, conversation_id: conversationId })
      if (scopeRef.current !== requestScope || conversationRun.current !== requestRun) return
      setMessages(current => [...current, answer])
      setConversationId(answer.conversation_id)
      setQuestionImage(null)
      setQuestionImagePreview('')
      const saved = await api.conversations(selected, maxChapter)
      if (scopeRef.current === requestScope && conversationRun.current === requestRun) setConversations(saved.conversations)
    } catch (e) {
      if (scopeRef.current === requestScope && conversationRun.current === requestRun) {
        setError((e as Error).message)
        setComposer(prompt)
        setMessages(current => current.at(-1)?.role === 'user' ? current.slice(0, -1) : current)
      }
    } finally {
      setLoading(false)
    }
  }

  const newConversation = () => {
    conversationRun.current++
    setMessages([])
    setConversationChoice('')
    setConversationId(null)
    setNotice('Nouveau feuillet de lecture ouvert.')
  }

  const loadConversation = async (id: string) => {
    setConversationChoice(id)
    if (!id) return
    const requestScope = scope, requestRun = ++conversationRun.current
    try {
      const data = await api.loadConversation(id, selected, maxChapter)
      if (scopeRef.current !== requestScope || conversationRun.current !== requestRun) return
      setMessages(data.messages)
      setConversationId(data.id)
      setNotice('Cahier précédent rouvert.')
    } catch (e) {
      setError((e as Error).message)
    }
  }

  const exportConversation = () => {
    const text = [
      '# NarrativeLens — Cahier de lecture',
      ...messages.map(m => `## ${m.role === 'user' ? 'Question' : 'Note de lecture'}\n\n${m.content}\n${(m.citations || []).map(c => `\n### ${c.citation_label}\n\n> ${c.text.replaceAll('\n', '\n> ')}\n`).join('')}`),
    ].join('\n')
    const url = URL.createObjectURL(new Blob([text], { type: 'text/markdown' }))
    const link = document.createElement('a')
    link.href = url
    link.download = 'narrativelens-cahier.md'
    link.click()
    URL.revokeObjectURL(url)
  }

  const saveProgress = () => {
    if (chapter === null || !selected.length) return
    report(() => api.progress(selected, chapter), result => setProgress(result.progress), 'Signet de progression enregistré.')
  }

  const doSearch = () => {
    if (loading || searchQuery.trim().length < 2) return
    const requestScope = scope
    report(
      () => api.search({ query: searchQuery.trim(), work_ids: selected, method: searchMethod, top_k: 8, max_chapter: maxChapter }),
      result => { if (scopeRef.current === requestScope) setSearchResults(result.passages) },
      'Concordance établie.',
    )
  }

  const buildGraph = async () => {
    if (graphRun.current) return
    graphRun.current = true; stopGraph.current = false; setGraphBuilding(true); setError(''); setNotice('')
    const requestScope = scope
    try {
      while (!stopGraph.current && scopeRef.current === requestScope) {
        const result = await api.buildGraph({ work_ids: selected, limit: 1, max_chapter: maxChapter })
        if (scopeRef.current !== requestScope) break
        setGraph(result)
        if (result.remaining === 0 && !result.identities?.remaining) {
          setNotice('Passages dépouillés et identités des personnages regroupées.')
          break
        }
      }
    } catch (e) {
      if (scopeRef.current === requestScope) setError((e as Error).message)
    } finally {
      graphRun.current = false
      setGraphBuilding(false)
    }
  }

  const apiActive = backend === 'api' && !!health?.api
  const chooseBackend = (value: ModelBackend) => { setModelBackend(value); setBackend(value) }
  const checkServices = () => report(() => api.health(), result => setHealth(result), 'État de l’atelier local actualisé.')

  const authenticate = async () => {
    setError('')
    try {
      if (authMode === 'register') await api.register(authUser, authPassword)
      const result = await api.login(authUser, authPassword)
      localStorage.setItem('narrativelens:token', result.access_token)
      setAuthenticated(true)
      await refreshLibrary()
    } catch (e) {
      setError((e as Error).message)
    }
  }

  const logout = () => {
    localStorage.removeItem('narrativelens:token')
    setAuthenticated(false)
    setAccount(null)
    setLibrary([])
    setSelected([])
    setMessages([])
  }

  const prepareAnnotation = async () => {
    if (!annotationDraft) return
    try {
      const result = await api.prepareAnnotation({ ...annotationDraft, max_chapter: maxChapter })
      setPreparedAnnotation({ approval_token: result.approval_token })
    } catch (e) {
      setError((e as Error).message)
    }
  }

  const confirmAnnotation = async () => {
    if (!annotationDraft || !preparedAnnotation) return
    try {
      await api.saveAnnotation({ ...annotationDraft, max_chapter: maxChapter, approval_token: preparedAnnotation.approval_token })
      setNotice('Note marginale consignée.')
      setAnnotationDraft(null)
      setPreparedAnnotation(null)
    } catch (e) {
      setError((e as Error).message)
      setPreparedAnnotation(null)
    }
  }

  const archiveBook = (book: Book) => report(() => api.archiveBook(book.id), async () => { await refreshLibrary(); setSelected(current => current.filter(id => id !== book.id)) }, 'Ouvrage rangé aux archives.')
  const restoreBook = (book: Book) => report(() => api.restoreBook(book.id), async () => refreshLibrary(book.id), `« ${book.title} » est remis sur le rayonnage.`)
  const reindexBook = (book: Book) => report(() => api.reindexBook(book.id), async () => refreshLibrary(book.id), `« ${book.title} » a été réindexé.`)

  return (
    <div className="gazette-shell">
      {/* Bandeau supérieur type colophon de revue */}
      <div className="colophon-strip">
        <div className="colophon-left">
          <span>
            {isReaderMode
              ? 'Compagnon de lecture · Signet anti-spoiler, cahier annoté & graphe'
              : 'Atelier de librairie · Services de presse, conseil en rayon & rentrée littéraire'}
          </span>
          <span>·</span>
          <span>
            {activeLibrary.length}{' '}
            {isReaderMode
              ? (activeLibrary.length > 1 ? 'livres en bibliothèque' : 'livre en bibliothèque')
              : (activeLibrary.length > 1 ? 'titres en rayon' : 'titre en rayon')}
          </span>
          {!isReaderMode && activeLibrary.some(b => b.bookseller?.status === 'favorite') && (
            <>
              <span>·</span>
              <span style={{ color: 'var(--carmine-ink)', fontWeight: 600 }}>
                ♥ {activeLibrary.filter(b => b.bookseller?.status === 'favorite').length} coup(s) de cœur
              </span>
            </>
          )}
        </div>
        <div className="colophon-right">
          {embeddingJob && (
            <span className="topbar-job" role="status">
              <span className="loader" />
              Indexation sémantique « {embeddingJob.title} » : {embeddingJob.to_embed ? Math.round((100 * embeddingJob.embedded) / embeddingJob.to_embed) : 0} %
            </span>
          )}
          <div className="workspace-switch" role="group" aria-label="Mode d’interface">
            <button
              type="button"
              className={`workspace-switch-btn ${!isReaderMode ? 'is-active' : ''}`}
              aria-pressed={!isReaderMode}
              onClick={() => chooseWorkspace('librairie')}
            >
              Librairie
            </button>
            <button
              type="button"
              className={`workspace-switch-btn ${isReaderMode ? 'is-active' : ''}`}
              aria-pressed={isReaderMode}
              onClick={() => chooseWorkspace('lecteur')}
            >
              Lecteur
            </button>
          </div>
          <span className={`colophon-seal ${apiActive ? 'colophon-seal--api' : ''}`}>
            <i className="ink-dot" />
            {apiActive
              ? `API externe · ${health?.api?.host}`
              : `${isReaderMode ? 'Bibliothèque locale' : 'Arrière-boutique locale'} · ${model || 'Ollama'}`}
          </span>
          {authEnabled && authenticated && (
            <button className="text-button" onClick={logout}>Fermer la session</button>
          )}
        </div>
      </div>

      {/* Fronton principal (Masthead) */}
      <header className="masthead">
        <div className="masthead-brand">
          <ExLibrisMark />
          <div className="masthead-title-wrap">
            <h1 className="masthead-title">NarrativeLens</h1>
            <p className="masthead-subtitle">
              {isReaderMode
                ? 'Compagnon de lecture sans spoiler, cahier annoté et cartographie des personnages'
                : 'L’atelier de lecture, de conseil client au comptoir et de cartons « Coup de cœur » pour les librairies'}
            </p>
          </div>
        </div>
        <div className="masthead-actions">
          <button
            className="secondary-button mobile-drawer-toggle"
            aria-expanded={mobileNav}
            aria-label="Ouvrir le sommaire des rubriques"
            onClick={() => setMobileNav(!mobileNav)}
          >
            ☰ Sommaire ({sectionLabel(section, workspace)})
          </button>
          <button className="secondary-button" onClick={() => chooseSection('Explorer')}>
            {isReaderMode ? 'Explorer les classiques' : 'Fonds classique'}
          </button>
          <button className="primary-button" onClick={() => { setMetadataTarget(null); setCatalogOpen(true) }}>
            {isReaderMode ? '＋ Importer un livre' : '＋ Ajouter un service de presse'}
          </button>
        </div>
      </header>

      {/* Réglette de lecture : sélection directe des volumes & signet anti-spoiler */}
      <section className="reading-desk-collar" aria-label="Pupitre et réglages de lecture">
        <div className="volume-shelf">
          <span className="shelf-tag">PUPITRE</span>
          <div className="volume-tickets" role="group" aria-label="Titres sélectionnés pour l’analyse">
            {activeLibrary.map(book => {
              const isSelected = selected.includes(book.id)
              const isFav = book.bookseller?.status === 'favorite'
              return (
                <button
                  key={book.id}
                  className={`book-ticket ${isSelected ? 'is-selected' : ''}`}
                  aria-pressed={isSelected}
                  title={`${book.title} — ${book.author} (cliquer pour inclure ou retirer)`}
                  onClick={() => setSelected(current => current.includes(book.id) ? current.filter(id => id !== book.id) : [...current, book.id])}
                >
                  {book.cover_url ? (
                    <ProtectedImage className="ticket-mini-cover" src={book.cover_url} alt="" />
                  ) : (
                    <span className="ticket-mini-cover cover-blanche" aria-hidden="true">{book.title.slice(0, 1)}</span>
                  )}
                  <span className="ticket-copy">
                    <strong>{!isReaderMode && isFav && <i className="ticket-heart" aria-label="Coup de cœur">♥</i>}{book.title}</strong>
                    <small>{!isReaderMode && book.bookseller?.shelf ? `${book.bookseller.shelf} · ` : ''}{book.author}</small>
                  </span>
                  <span className="ticket-stamp" aria-hidden="true">{isSelected ? '✓' : ''}</span>
                </button>
              )
            })}
            {!activeLibrary.length && (
              <button className="empty-shelf-ticket" onClick={() => setCatalogOpen(true)}>
                {isReaderMode ? '＋ Importer un premier livre sur le pupitre' : '＋ Importer un premier service de presse sur le pupitre'}
              </button>
            )}
          </div>
        </div>

        <div className="desk-controls">
          <label className="desk-field" htmlFor="spoiler-mode">
            <span>Signet :</span>
            <select
              id="spoiler-mode"
              value={chapterMode}
              onChange={e => {
                const next = e.target.value as typeof chapterMode
                setChapterMode(next)
                setChapter(next === 'chapter' ? (progress[selected[0]] ?? activeChapters[0] ?? 1) : null)
              }}
            >
              <option value="none">Texte intégral</option>
              <option value="chapter">Arrêt au chapitre…</option>
              <option value="finished">Livre achevé</option>
            </select>
          </label>

          {chapterMode === 'chapter' && (
            <div className="inline-chapter-pick">
              <select
                id="chapter-limit"
                aria-label="Chapitre limite anti-spoiler"
                value={chapter ?? progress[selected[0]] ?? activeChapters[0] ?? 1}
                onChange={e => setChapter(Number(e.target.value))}
              >
                {activeChapters.map(n => <option key={n} value={n}>Ch. {n}</option>)}
              </select>
              <button className="subtle-button" onClick={saveProgress} disabled={!activeChapters.length}>
                Marquer
              </button>
            </div>
          )}

          <label className="desk-field" htmlFor="answer-mode">
            <span>Angle :</span>
            <select id="answer-mode" value={mode} onChange={e => setMode(e.target.value)}>
              {Object.keys(modes).map(item => <option key={item}>{item}</option>)}
            </select>
          </label>

          {health?.api && (
            <label className="desk-field" htmlFor="model-backend">
              <span>Moteur :</span>
              <select id="model-backend" value={backend} onChange={e => chooseBackend(e.target.value as ModelBackend)}>
                <option value="local">Local · {model || 'Ollama'}</option>
                <option value="api">API · {health.api.model}</option>
              </select>
            </label>
          )}
        </div>

        {apiActive && health?.api && (
          <p className="desk-api-warning">
            Attention : mode API actif ({health.api.host}). Les extraits interrogés quittent ce poste ; basculez sur le moteur local pour tout manuscrit inédit sous embargo.
          </p>
        )}
        {health?.ok && health.semantic === false && (
          <p className="desk-semantic-warning" role="status">
            Recherche par mots-clés uniquement : les embeddings ne sont pas disponibles (Ollama hors ligne). Une recherche dans une autre langue que celle du livre risque de manquer des passages. Sans Ollama, configurez <code>EMBEDDING_PROVIDER=sentence_transformers</code>.
          </p>
        )}
      </section>

      {/* Onglets de registre découpés — 4 pôles métier */}
      <nav className={`ledger-nav ${mobileNav ? 'ledger-nav--open' : ''}`} aria-label="Pôles de l’atelier">
        {navGroups.map(group => {
          const isActive = activeGroup.id === group.id
          return (
            <button
              key={group.id}
              className={`ledger-tab ${isActive ? 'ledger-tab--active' : ''} ${group.secondary ? 'ledger-tab--secondary' : ''}`}
              aria-current={isActive ? 'page' : undefined}
              onClick={() => chooseSection(isActive ? section : group.sections[0].id)}
            >
              <span className="tab-numeral">{group.numeral}</span>
              <span>{group.label}</span>
            </button>
          )
        })}
      </nav>

      {/* Feuillet principal imprimé */}
      <main className="printed-sheet">
        <div className="printed-sheet-inner">
          {activeGroup.sections.length > 1 && (
            <nav className="sub-ledger-nav" aria-label={`Rubriques de ${activeGroup.label}`}>
              {activeGroup.sections.map(item => (
                <button
                  key={item.id}
                  className={`sub-ledger-tab ${section === item.id ? 'sub-ledger-tab--active' : ''}`}
                  aria-current={section === item.id ? 'page' : undefined}
                  onClick={() => chooseSection(item.id)}
                >
                  {item.label}
                </button>
              ))}
            </nav>
          )}
          {error && (
            <div className="notice notice--error" role="alert">
              <span>!</span>
              <p>{error}</p>
              <button onClick={() => setError('')} aria-label="Fermer">×</button>
            </div>
          )}
          {notice && (
            <div className="notice notice--success" role="status">
              <span>✓</span>
              <p>{notice}</p>
              <button onClick={() => setNotice('')} aria-label="Fermer">×</button>
            </div>
          )}

          {section === 'Comptoir' && !isReaderMode && activeLibrary.length > 0 && (
            <BookshopPage
              books={library}
              initialBookId={bookshopBookId || activeBook?.id || activeLibrary[0]?.id}
              initialTab={bookshopTab}
              onOpenCahier={readBook}
              onLibraryChanged={refreshLibrary}
            />
          )}
          {section === 'Évaluation' && <EvaluationPage books={library} />}
          {section === 'Utilisateurs' && account?.role === 'admin' && <UsersPage me={account.username} />}
          {selectedBooks.length > 0 && section === 'Fiche éditoriale' && (
            <ReportPage key={selected.join('|')} books={selectedBooks} mode={workspace} />
          )}
          {section === 'Explorer' && (
            <ExplorePage
              library={library}
              jobs={openJobs}
              onOpen={openBook}
              onRead={readBook}
              onImportFile={() => { setMetadataTarget(null); setCatalogOpen(true) }}
            />
          )}

          {!selectedBooks.length && section !== 'Évaluation' && section !== 'Explorer' && section !== 'Utilisateurs' && !(section === 'Comptoir' && !isReaderMode && activeLibrary.length > 0) && !(section === 'Bibliothèque' && library.length > 0) && (
            <div className="empty-state">
              <div className="empty-ornament">❧</div>
              <h1>{isReaderMode ? 'Ouvrez un livre sur votre pupitre.' : 'Posez un service de presse sur le pupitre.'}</h1>
              <p>
                {isReaderMode
                  ? 'Importez un livre personnel (EPUB, PDF, DOCX ou texte) pour discuter du récit sans vous faire spoiler, suivre les personnages et conserver vos notes marginales. Vous pouvez aussi ouvrir directement un classique du domaine public.'
                  : 'Importez un service de presse numérique (EPUB, PDF, DOCX ou texte) : il reste indexé dans votre librairie, prêt pour le conseil client au comptoir et l’impression des cartons « Coup de cœur ». Pour tester aussitôt, ouvrez un classique depuis le fonds du domaine public.'}
              </p>
              <div className="button-row empty-actions">
                <button className="primary-button" onClick={() => setCatalogOpen(true)}>
                  {isReaderMode ? 'Importer un livre' : 'Ajouter un service de presse'}
                </button>
                <button className="secondary-button" onClick={() => chooseSection('Explorer')}>Parcourir le domaine public</button>
              </div>
            </div>
          )}

          {/* I. CAHIER DE LECTURE (DISCUSSION) */}
          {selectedBooks.length > 0 && section === 'Discussion' && (
            <div className="cahier-spread">
              <aside className="cahier-dossier" aria-label="Dossier de l’ouvrage actif">
                {activeBook && (
                  <div className="dossier-card">
                    <div className="dossier-cover-wrap">
                      {activeBook.cover_url ? (
                        <ProtectedImage className="dossier-cover" src={activeBook.cover_url} alt={`Couverture de ${activeBook.title}`} />
                      ) : (
                        <div className="dossier-cover cover-blanche"><span>{activeBook.title.slice(0, 1)}</span></div>
                      )}
                    </div>
                    <div className="page-kicker">VOLUME OUVERT</div>
                    <h2 className="dossier-title">{activeBook.title}</h2>
                    <p className="dossier-author">{activeBook.author}</p>
                    <div className="dossier-metrics">
                      <span>{activeBook.passage_count.toLocaleString('fr-FR')} passages indexés</span>
                      <span>{activeBook.chapters.length} chapitres repérés</span>
                      {maxChapter !== null && <span>Signet posé au chap. {maxChapter}</span>}
                      {selectedBooks.length > 1 && <span>+ {selectedBooks.length - 1} autre(s) volume(s) croisé(s)</span>}
                    </div>
                    <div className="dossier-shortcuts">
                      {isReaderMode ? (
                        <button className="primary-button" onClick={() => chooseSection('Chapitres')}>
                          Lire les feuillets
                        </button>
                      ) : (
                        <button className="primary-button" onClick={() => activeBook && openTableCard(activeBook.id)}>
                          Carton Coup de cœur &amp; Dédicace
                        </button>
                      )}
                      <button className="secondary-button" onClick={() => chooseSection('Fiche éditoriale')}>
                        Ouvrir la fiche de lecture
                      </button>
                      <button className="secondary-button" onClick={() => chooseSection('Graphe')}>
                        Planche des personnages
                      </button>
                    </div>
                  </div>
                )}

                <div className="dossier-section">
                  <label className="field-label" htmlFor="side-conversations">Cahiers enregistrés</label>
                  <select
                    id="side-conversations"
                    value={conversationChoice}
                    onChange={e => loadConversation(e.target.value)}
                    disabled={loading}
                  >
                    <option value="">Cahier en cours</option>
                    {conversations.map(c => (
                      <option key={c.id} value={c.id}>{c.title} · {conversationDate(c.updated_at)}</option>
                    ))}
                  </select>
                </div>
              </aside>

              <section className="chat-page">
                <div className="chat-heading">
                  <div>
                    <span className="rubric-tag">Cahier de lecture &amp; notes marginales</span>
                    <h1>{activeBook?.title}</h1>
                    <p>
                      {activeBook?.author}
                      {selectedBooks.length > 1 ? ` (avec ${selectedBooks.length - 1} autre(s) texte(s))` : ''} — chaque affirmation s’appuie sur les passages cités en bas de note.
                    </p>
                  </div>
                  <div className="chat-tools">
                    <button className="secondary-button" onClick={newConversation}>＋ Nouveau feuillet</button>
                    <button
                      className="icon-button bordered"
                      title="Exporter le cahier en Markdown"
                      aria-label="Exporter la discussion en Markdown"
                      disabled={!messages.length}
                      onClick={exportConversation}
                    >
                      ⇩
                    </button>
                  </div>
                </div>

                <div className="chat-options">
                  <label>
                    Profondeur de dépouillement :
                    <select value={topK} onChange={e => setTopK(Number(e.target.value))}>
                      {[3, 4, 5, 6, 7, 8].map(k => <option key={k} value={k}>{k} extraits confrontés</option>)}
                    </select>
                  </label>
                  <div className="conversation-picker">
                    <select
                      value={conversationChoice}
                      onChange={e => loadConversation(e.target.value)}
                      aria-label="Discussions enregistrées"
                      disabled={loading}
                    >
                      <option value="">Feuillets archivés ({conversations.length})</option>
                      {conversations.map(c => (
                        <option key={c.id} value={c.id}>{c.title} · {conversationDate(c.updated_at)}</option>
                      ))}
                    </select>
                    {conversationChoice && (
                      <button
                        className="text-button text-danger"
                        onClick={() => report(
                          () => api.archiveConversation(conversationChoice),
                          () => {
                            conversationRun.current++
                            setMessages([])
                            setConversationId(null)
                            setConversationChoice('')
                            setConversations(current => current.filter(c => c.id !== conversationChoice))
                          },
                          'Feuillet classé aux archives.',
                        )}
                      >
                        Classer
                      </button>
                    )}
                  </div>
                </div>

                <div className="conversation" aria-live="polite">
                  {!messages.length && !loading && (
                    <>
                      <div className="welcome-plate">
                        <h2>Interrogez le texte à livre ouvert</h2>
                        <p>
                          Vérifiez l’entrée en scène d’un personnage, élucidez un passage ambigu, ou joignez la photographie d’une planche illustrée ou d’une page de bande dessinée pour la recenser sans dévoiler la suite du récit.
                        </p>
                      </div>
                      <div className="prompt-grid">
                        {[
                          ['INCIPIT & ENJEUX', 'Que se passe-t-il au début du livre\u00A0?'],
                          ['MOTIFS LITTÉRAIRES', 'Quels sont les thèmes principaux\u00A0?'],
                          ['DRAMATIS PERSONÆ', 'Montre-moi les liens entre les personnages.'],
                        ].map(([tag, q]) => (
                          <button key={q} className="prompt-card" onClick={() => submitQuestion(q)}>
                            <span>{tag}</span>
                            {q}
                          </button>
                        ))}
                      </div>
                    </>
                  )}

                  {messages.map((message, index) => (
                    <div
                      key={`${index}-${message.content.slice(0, 10)}`}
                      className="message-anchor"
                      ref={!loading && index === messages.length - 1 ? conversationEnd : undefined}
                    >
                      <MessageView
                        message={message}
                        goGraph={() => chooseSection('Graphe')}
                        onAnnotate={() => {
                          const citation = message.citations?.[0]
                          if (citation) {
                            setAnnotationDraft({
                              work_id: citation.work_id,
                              chapter: Number(citation.chapter) || 1,
                              text: message.content,
                              evidence_ids: [citation.chunk_id],
                            })
                            setPreparedAnnotation(null)
                          }
                        }}
                      />
                    </div>
                  ))}

                  {loading && (
                    <div className="thinking" ref={conversationEnd} role="status">
                      <span className="loader" />
                      <div>
                        <strong>Compulsation des feuillets en cours…</strong>
                        <small>Vérification mot à mot des passages retenus dans l’édition.</small>
                      </div>
                    </div>
                  )}
                </div>

                <form className="composer" onSubmit={e => { e.preventDefault(); submitQuestion() }}>
                  <div className="composer-kicker">
                    <span>QUESTION AU TEXTE (ENCRE DU LECTEUR)</span>
                    <span>Mode : {mode}</span>
                  </div>
                  {questionImage && (
                    <div className="image-preview">
                      <img src={questionImagePreview} alt="Aperçu de la planche jointe" />
                      <span>{questionImage.name}</span>
                      <button type="button" className="text-button text-danger" onClick={() => { setQuestionImage(null); setQuestionImagePreview('') }}>
                        Retirer la planche
                      </button>
                    </div>
                  )}
                  <textarea
                    value={composer}
                    onChange={e => setComposer(e.target.value)}
                    onKeyDown={e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); submitQuestion() } }}
                    placeholder="Consignez votre question sur l’intrigue, un personnage, un motif ou une planche…"
                    aria-label="Question sur le livre"
                    disabled={loading}
                  />
                  <div className="composer-footer">
                    <label className="image-pick">
                      ＋ Joindre une planche (JPG, PNG, WebP)
                      <input
                        type="file"
                        accept="image/jpeg,image/png,image/webp"
                        onChange={e => {
                          const file = e.target.files?.[0] || null
                          if (file && file.size > 10 * 1024 * 1024) {
                            setError('L’image doit faire 10 Mo maximum.')
                            return
                          }
                          setQuestionImage(file)
                          if (file) {
                            const reader = new FileReader()
                            reader.onload = () => setQuestionImagePreview(String(reader.result || ''))
                            reader.readAsDataURL(file)
                          } else {
                            setQuestionImagePreview('')
                          }
                        }}
                      />
                    </label>
                    <span>Entrée : envoyer · Maj + Entrée : nouvelle ligne</span>
                    <button className="send-button" type="submit" aria-label="Envoyer la question" disabled={!composer.trim() || loading}>
                      Interroger ↵
                    </button>
                  </div>
                </form>
                <div className="chat-footnote">
                  Toute lecture critique mérite confrontation : dépliez les pièces justificatives numérotées pour relire le passage dans son contexte d’origine.
                </div>
              </section>
            </div>
          )}

          {/* RAYONNAGE SP (LIBRAIRIE) / MA BIBLIOTHÈQUE (LECTEUR) */}
          {section === 'Bibliothèque' && (
            <section className="library-page">
              <PageTitle
                k={isReaderMode ? 'MA BIBLIOTHÈQUE PERSONNELLE' : 'RAYONNAGE & SERVICES DE PRESSE'}
                title={isReaderMode ? 'Mes livres & lectures en cours' : 'Fonds de la librairie & suivi de rentrée littéraire'}
                subtitle={
                  isReaderMode
                    ? 'Retrouvez vos ouvrages importés et vos classiques du domaine public, poursuivez votre lecture sans spoiler et accédez à leurs graphes de personnages.'
                    : 'Suivez l’avancement de lecture de vos services de presse (SP à lire, En lecture, Coups de cœur, En rayon), préparez vos cartons de table et partagez les épreuves sous embargo au sein de l’équipe.'
                }
                action={
                  <button className="primary-button" onClick={() => { setMetadataTarget(null); setCatalogOpen(true) }}>
                    {isReaderMode ? '＋ Importer un livre' : '＋ Ajouter un service de presse'}
                  </button>
                }
              />

              {!isReaderMode && (
                <div className="shelf-filter-bar" role="group" aria-label="Filtrer par statut libraire">
                  <span>Filtrer la pile :</span>
                  <button
                    className={`shelf-filter-chip ${shelfStatusFilter === 'all' ? 'is-active' : ''}`}
                    onClick={() => setShelfStatusFilter('all')}
                  >
                    Tous ({activeLibrary.length})
                  </button>
                  {(Object.keys(BOOKSELLER_STATUS_LABELS) as BooksellerStatus[]).map(st => {
                    const count = activeLibrary.filter(b => (b.bookseller?.status || 'shelved') === st).length
                    return (
                      <button
                        key={st}
                        className={`shelf-filter-chip ${shelfStatusFilter === st ? 'is-active' : ''}`}
                        onClick={() => setShelfStatusFilter(st)}
                      >
                        {BOOKSELLER_STATUS_LABELS[st].label} ({count})
                      </button>
                    )
                  })}
                </div>
              )}

              <div className="book-grid">
                {activeLibrary
                  .filter(b => isReaderMode || shelfStatusFilter === 'all' || (b.bookseller?.status || 'shelved') === shelfStatusFilter)
                  .map(book => {
                    const bStatus = book.bookseller?.status || 'shelved'
                    const savedChapter = progress[book.id]
                    return (
                      <article className="book-detail" key={book.id}>
                        {book.cover_url ? (
                          <ProtectedImage className="detail-cover" src={book.cover_url} alt={`Couverture de ${book.title}`} />
                        ) : (
                          <div className="detail-cover cover-blanche"><span>{book.title.slice(0, 1)}</span></div>
                        )}
                        <div className="book-detail-copy">
                          <div className="inline-status-row">
                            <span className="book-lang">{(book.language || 'LANGUE N.C.').toUpperCase()}</span>
                            {isReaderMode ? (
                              savedChapter ? <span className="eval-tag eval-tag--limit">Signet · chap. {savedChapter}</span> : null
                            ) : (
                              <>
                                <span className={`bookseller-stamp bookseller-stamp--${bStatus}`}>
                                  {BOOKSELLER_STATUS_LABELS[bStatus].badge}
                                </span>
                                {book.bookseller?.shelf && <span className="eval-tag">{book.bookseller.shelf}</span>}
                                <select
                                  aria-label={`Changer le statut de ${book.title}`}
                                  value={bStatus}
                                  onChange={e => quickUpdateStatus(book.id, e.target.value as BooksellerStatus)}
                                >
                                  {(Object.keys(BOOKSELLER_STATUS_LABELS) as BooksellerStatus[]).map(st => (
                                    <option key={st} value={st}>{BOOKSELLER_STATUS_LABELS[st].label}</option>
                                  ))}
                                </select>
                              </>
                            )}
                          </div>
                          <h2>{book.title}</h2>
                          <p className="book-author">{book.author}</p>
                          <p>{book.passage_count.toLocaleString('fr-FR')} passages découpés · {book.chapters.length} chapitres repérés</p>
                          {!isReaderMode && book.bookseller?.note && (
                            <p className="counter-bookseller-note">
                              <strong>Mot du libraire :</strong> « {book.bookseller.note} »
                            </p>
                          )}
                          {!isReaderMode && !!book.bookseller?.tags?.length && (
                            <p className="book-subjects">Étiquettes : {book.bookseller.tags.join(' · ')}</p>
                          )}
                          <p className="source-line">Provenance : {book.source}{book.cover_origin ? ` · Couverture : ${book.cover_origin}` : ''}</p>
                          {book.confidential && <ShareBox book={book} onShared={() => refreshLibrary()} />}
                          {book.summary && (
                            <details className="book-summary">
                              <summary>Notice bibliographique · susceptible de dévoiler l’intrigue</summary>
                              <p>{book.summary}</p>
                              {book.metadata_sources?.filter(m => m.summary).map((m, i) => (
                                <small key={i}>
                                  {m.source_url ? <a href={m.source_url} target="_blank" rel="noreferrer">{m.source_name} ↗</a> : m.source_name}
                                </small>
                              ))}
                            </details>
                          )}
                          {!!book.subjects?.length && <p className="book-subjects">{book.subjects.slice(0, 6).join(' · ')}</p>}
                          <div className="button-row">
                            {isReaderMode ? (
                              <>
                                <button className="primary-button" onClick={() => readBook(book.id)}>
                                  Ouvrir le cahier
                                </button>
                                <button className="secondary-button" onClick={() => { setSelected([book.id]); setReadingBookId(book.id); chooseSection('Chapitres') }}>
                                  Lire les feuillets
                                </button>
                                <button className="secondary-button" onClick={() => { setSelected([book.id]); chooseSection('Graphe') }}>
                                  Planche personnages
                                </button>
                                <button className="secondary-button" onClick={() => { setSelected([book.id]); chooseSection('Fiche éditoriale') }}>
                                  Fiche de lecture
                                </button>
                              </>
                            ) : (
                              <>
                                <button className="primary-button" onClick={() => openTableCard(book.id)}>
                                  Carton Coup de cœur &amp; Dédicace
                                </button>
                                <button className="secondary-button" onClick={() => { setSelected([book.id]); chooseSection('Fiche éditoriale') }}>
                                  Fiche de lecture
                                </button>
                                <button className="secondary-button" onClick={() => readBook(book.id)}>
                                  Ouvrir le cahier
                                </button>
                              </>
                            )}
                            <button className="secondary-button" onClick={() => { setMetadataTarget(book); setCatalogOpen(true) }}>
                              Compléter la notice
                            </button>
                            <button className="secondary-button" onClick={() => reindexBook(book)} disabled={loading}>
                              Réindexer
                            </button>
                            <button className="text-button text-danger" onClick={() => archiveBook(book)} disabled={loading}>
                              {isReaderMode ? 'Archiver' : 'Retirer du rayon'}
                            </button>
                          </div>
                        </div>
                      </article>
                    )
                  })}
              </div>
              {archivedBooks.length > 0 && (
                <div className="archived-list">
                  <h2>{isReaderMode ? 'Livres archivés' : 'Réserve & volumes archivés'}</h2>
                  {archivedBooks.map(book => (
                    <div key={book.id}>
                      <span><strong>{book.title}</strong> — <em>{book.author}</em></span>
                      <button className="text-button" onClick={() => restoreBook(book)}>
                        {isReaderMode ? 'Restaurer' : 'Remettre en rayon'}
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </section>
          )}

          {/* III. FEUILLETS DU LIVRE (CHAPITRES) */}
          {selectedBooks.length > 0 && section === 'Chapitres' && (
            <section className="reading-page">
              <PageTitle
                k="ÉDITION DE TRAVAIL"
                title="Lecture suivie par feuillets"
                subtitle="Consultez les passages tels qu’ils ont été découpés dans le volume, dans la limite de votre signet anti-spoiler."
              />
              <div className="chapter-layout">
                <aside className="chapter-list">
                  <label className="field-label" htmlFor="chapter-book">Volume consulté</label>
                  <select
                    id="chapter-book"
                    value={activeBook?.id || ''}
                    onChange={e => { setReadingBookId(e.target.value); setBookChapter(null); setChapterPassages([]) }}
                  >
                    {selectedBooks.map(book => <option key={book.id} value={book.id}>{book.title}</option>)}
                  </select>
                  {activeBook?.chapters.filter(n => maxChapter === null || n <= maxChapter).map(n => (
                    <button
                      key={n}
                      className={bookChapter === n ? 'chapter-link chapter-link--active' : 'chapter-link'}
                      onClick={() => setBookChapter(n)}
                    >
                      <span>Chapitre {n}</span>
                      <i>f° {n}</i>
                    </button>
                  ))}
                </aside>
                <div className="chapter-content">
                  {bookChapter ? (
                    <>
                      <div className="chapter-running-head">
                        <span>{activeBook?.author} — <em>{activeBook?.title}</em></span>
                        <span>{chapterPassages.length} passages</span>
                      </div>
                      <h2>Chapitre {bookChapter}</h2>
                      {chapterPassages.map((p, idx) => <PassageCard key={p.chunk_id} passage={p} lead={idx === 0} />)}
                    </>
                  ) : (
                    <div className="empty-reading">
                      <span>❧</span>
                      <h2>Ouvrez un chapitre dans la table</h2>
                      <p>Les feuillets correspondants s’afficheront ici dans l’ordre continu de l’édition.</p>
                    </div>
                  )}
                </div>
              </div>
            </section>
          )}

          {/* VI. CONCORDANCE (RECHERCHE) */}
          {selectedBooks.length > 0 && section === 'Recherche' && (
            <section className="search-page">
              <PageTitle
                k="CONCORDANCE LEXICALE & SÉMANTIQUE"
                title="Rechercher un passage exact"
                subtitle="Retrouvez une réplique, un motif récurrent ou une scène à travers les chapitres autorisés par votre signet."
              />
              <div className="search-panel">
                <div className="search-input-wrap">
                  <span>⌕</span>
                  <input
                    value={searchQuery}
                    onChange={e => setSearchQuery(e.target.value)}
                    onKeyDown={e => e.key === 'Enter' && doSearch()}
                    placeholder="Mot, expression, motif ou souvenir de scène…"
                  />
                </div>
                <select value={searchMethod} onChange={e => setSearchMethod(e.target.value)} aria-label="Méthode de concordance">
                  <option value="Hybrid">Hybride (BM25 + Vecteurs)</option>
                  <option value="BM25">Lexicale pure (BM25)</option>
                  <option value="Sémantique">Sémantique (Embeddings)</option>
                </select>
                <button className="primary-button" onClick={doSearch} disabled={loading || searchQuery.trim().length < 2}>
                  Relever les occurrences
                </button>
              </div>
              {searchResults.length > 0 ? (
                <div className="results-list">
                  <p className="result-count">{searchResults.length} extraits relevés dans le corpus actif</p>
                  {searchResults.map(p => <PassageCard key={p.chunk_id} passage={p} />)}
                </div>
              ) : (
                <div className="quiet-empty">
                  <span>⌕</span>
                  <p>La concordance interroge exclusivement les ouvrages posés sur le pupitre et s’arrête à votre signet de chapitre.</p>
                </div>
              )}
            </section>
          )}

          {/* IV & V. PLANCHE DU GRAPHE & RÉPERTOIRE PERSONNAGES */}
          {selectedBooks.length > 0 && (section === 'Graphe' || section === 'Personnages') && (
            <section className="graph-page">
              <PageTitle
                k={section === 'Graphe' ? 'PLANCHE DRAMATIS PERSONÆ' : 'RÉPERTOIRE DES PERSONNAGES'}
                title={section === 'Graphe' ? 'Cartographie encrée des relations' : 'Distribution & apparitions attestées'}
                subtitle="Chaque trait tiré entre deux figures du récit est justifié par un extrait vérifié de l’œuvre."
              />
              <div className="graph-toolbar">
                <div className="search-input-wrap compact">
                  <span>⌕</span>
                  <input
                    value={graphSearch}
                    onChange={e => setGraphSearch(e.target.value)}
                    placeholder="Filtrer un nom ou un surnom…"
                  />
                </div>
                <label>
                  Portée :
                  <select value={graphDepth} onChange={e => setGraphDepth(Number(e.target.value))}>
                    <option value={1}>1 degré de liaison</option>
                    <option value={2}>2 degrés de liaison</option>
                  </select>
                </label>
                <button
                  className="secondary-button"
                  onClick={buildGraph}
                  disabled={loading || graphBuilding || (graph.coverage?.remaining === 0 && !graph.identities?.remaining)}
                >
                  {graphBuilding
                    ? (graph.coverage?.remaining === 0 ? 'Regroupement des identités…' : 'Dépouillement en cours…')
                    : graph.coverage?.remaining === 0
                      ? (graph.identities?.remaining ? 'Regrouper les alias' : 'Dépouillement complet')
                      : 'Dépouiller tous les passages'}
                </button>
                {graphBuilding && (
                  <button
                    className="text-button text-danger"
                    onClick={() => { stopGraph.current = true; setNotice('Suspension demandée : le feuillet en cours reste acquis.') }}
                  >
                    Suspendre
                  </button>
                )}
                <button
                  className="icon-button bordered"
                  title="Synchroniser avec Neo4j"
                  aria-label="Synchroniser le graphe avec Neo4j"
                  onClick={() => report(() => api.syncGraph({ work_ids: selected }), result => setNotice(`${result.synced} relations versées dans Neo4j.`))}
                >
                  ⟳
                </button>
              </div>

              {graph.coverage && (
                <div className="graph-progress" role="status">
                  <progress max={graph.coverage.total || 1} value={graph.coverage.processed} />
                  <span>
                    {graph.coverage.processed} / {graph.coverage.total} passages dépouillés
                    {graph.identities?.remaining ? ` · Alias restants : ${graph.identities.remaining} lots` : ' · Alias consolidés'}
                    {graph.coverage.remaining > 0 ? ' · Planche partielle' : ' · Intégralité des passages accessibles traitée'}
                  </span>
                  <small>L’extraction automatique peut omettre certaines figures implicites ; toute liaison tracée conserve sa preuve textuelle.</small>
                </div>
              )}

              {graphLoading && !graph.nodes.length ? (
                <div className="graph-empty" role="status">
                  <span className="loader" />
                  <p>Encrage des personnages et de leurs alliances…</p>
                </div>
              ) : section === 'Graphe' ? (
                <GraphCanvas key={scope} graph={graph} query={graphSearch} depth={graphDepth} />
              ) : (
                <CharacterList key={scope} graph={graph} query={graphSearch} />
              )}
            </section>
          )}

          {/* X. COLOPHON & APERÇU */}
          {selectedBooks.length > 0 && section === 'Aperçu' && (
            <section className="colophon-page">
              <PageTitle
                k="COLOPHON & ATELIER LOCAL"
                title="État de l’index et des presses locales"
                subtitle="Contrôle technique des volumes ouverts, du moteur d’embeddings et de la confidentialité du serveur."
              />
              <div className="insight-stats">
                {selectedBooks.map(book => (
                  <div className="stat-paper" key={book.id}>
                    <span>{book.title}</span>
                    <strong>{book.passage_count.toLocaleString('fr-FR')}</strong>
                    <small>passages découpés</small>
                    <div className="stat-rule" />
                    <strong>{book.chapters.length}</strong>
                    <small>chapitres détectés</small>
                  </div>
                ))}
              </div>

              <div className="service-panel">
                <div>
                  <h2>Services d’analyse locale</h2>
                  <p>Vectorisation sémantique opérée par <strong>{embedding || 'le modèle local configuré'}</strong>. Stockage sur le serveur local de la librairie.</p>
                </div>
                <button className="secondary-button" onClick={checkServices} disabled={loading}>
                  Sonder les services
                </button>
                {health && (
                  <div className="service-badges">
                    <span className={health.ollama ? 'service-ok' : 'service-off'}>
                      <i />Ollama : {health.ollama ? 'en service' : 'hors ligne'}
                    </span>
                    <span className={health.neo4j ? 'service-ok' : 'service-off'}>
                      <i />Neo4j (optionnel) : {health.neo4j ? 'connecté' : 'non connecté'}
                    </span>
                    <span className={health.semantic ? 'service-ok' : 'service-off'}>
                      <i />Recherche sémantique : {health.semantic ? 'active' : 'indisponible'}
                    </span>
                  </div>
                )}
                <button
                  className="text-button"
                  onClick={() => report(() => api.embeddings(), result => setNotice(`${result.count} passages vectorisés avec ${result.embedding_model}.`), 'Index vectoriel consolidé.')}
                >
                  Calculer ou réparer les embeddings
                </button>
              </div>

              <div className="acheve-imprimer">
                <strong>ACHEVÉ D’INDEXER EN CIRCUIT FERMÉ</strong>
                <p>
                  En mode local, services de presse sous embargo, cahiers de lecture, annotations et cartons « Coup de cœur » demeurent strictement sur cette machine. Seules les recherches volontaires dans le fonds classique interrogent Project Gutenberg, Wikisource et Open Library.
                </p>
              </div>
            </section>
          )}
        </div>
      </main>

      {/* Modale d'annotation à approbation explicite */}
      {annotationDraft && (
        <div className="modal-backdrop" role="presentation" onClick={e => e.target === e.currentTarget && (setAnnotationDraft(null), setPreparedAnnotation(null))}>
          <section className="annotation-modal" role="dialog" aria-modal="true" aria-labelledby="annotation-title">
            <div className="modal-head">
              <div>
                <div className="page-kicker">MARGINALIA · NOTE DU LECTEUR</div>
                <h2 id="annotation-title">Consigner une annotation</h2>
              </div>
              <button className="icon-button" onClick={() => { setAnnotationDraft(null); setPreparedAnnotation(null) }} aria-label="Fermer">×</button>
            </div>
            <label className="field-label" htmlFor="annotation-text" style={{ marginTop: 14 }}>Texte de la note marginale</label>
            <textarea
              id="annotation-text"
              value={annotationDraft.text}
              onChange={e => { setAnnotationDraft({ ...annotationDraft, text: e.target.value }); setPreparedAnnotation(null) }}
              disabled={!!preparedAnnotation}
            />
            <p>Chapitre {annotationDraft.chapter} · Pièce justificative : {annotationDraft.evidence_ids.join(', ')}</p>
            {preparedAnnotation ? (
              <>
                <div className="annotation-exact">
                  <strong>Épreuve prête à être paraphée</strong>
                  <p>{annotationDraft.text}</p>
                </div>
                <button className="primary-button" onClick={confirmAnnotation}>Parapher et enregistrer</button>
              </>
            ) : (
              <button className="primary-button" onClick={prepareAnnotation} disabled={!annotationDraft.text.trim()}>
                Préparer le bon d’annotation
              </button>
            )}
          </section>
        </div>
      )}

      {/* Écran d'authentification */}
      {authReady && authEnabled && !authenticated && (
        <div className="auth-overlay">
          <form className="auth-card" onSubmit={e => { e.preventDefault(); authenticate() }}>
            <div className="page-kicker">NARRATIVELENS · ACCÈS LIBRAIRIE</div>
            <h1>{authMode === 'login' ? 'Ouvrir votre pupitre' : 'Créer un compte libraire'}</h1>
            {authMode === 'register' && health?.registration_open && (
              <p className="auth-hint">Le premier compte créé devient administrateur : il pourra ensuite ouvrir les accès de toute l’équipe.</p>
            )}
            <p>Les services de presse confidentiels et cahiers personnels sont cloisonnés par compte ; le rayonnage et les cartons « Coup de cœur » sont partagés par l’équipe.</p>
            {error && <div className="notice notice--error" role="alert"><p>{error}</p></div>}
            <label className="field-label" htmlFor="auth-user">Identifiant lecteur</label>
            <input id="auth-user" autoComplete="username" value={authUser} onChange={e => setAuthUser(e.target.value)} />
            <label className="field-label" htmlFor="auth-password">Mot de passe</label>
            <input id="auth-password" type="password" autoComplete={authMode === 'login' ? 'current-password' : 'new-password'} value={authPassword} onChange={e => setAuthPassword(e.target.value)} />
            <button className="primary-button" type="submit">{authMode === 'login' ? 'Entrer au cabinet' : 'Enregistrer le compte'}</button>
            {(health?.registration_open || authMode === 'register') && (
              <button className="text-button" type="button" onClick={() => setAuthMode(authMode === 'login' ? 'register' : 'login')}>
                {authMode === 'login' ? 'Créer un nouveau compte' : 'J’ai déjà un compte'}
              </button>
            )}
            {!health?.registration_open && (
              <p className="auth-hint">Pas encore de compte ? Demandez-le à l’administrateur de la librairie.</p>
            )}
          </form>
        </div>
      )}

      {/* Guichet d'ajout de manuscrit */}
      {catalogOpen && (
        <BookImport
          target={metadataTarget}
          onClose={() => { setCatalogOpen(false); setMetadataTarget(null) }}
          onDone={async (id, message) => {
            await refreshLibrary(id)
            setCatalogOpen(false)
            setMetadataTarget(null)
            setNotice(message)
            setSection('Bibliothèque')
          }}
        />
      )}
    </div>
  )
}

function conversationDate(value: string) {
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? '' : date.toLocaleString('fr-FR', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })
}

function ShareBox({ book, onShared }: { book: Book; onShared: () => void }) {
  const [name, setName] = useState('')
  const [state, setState] = useState({ busy: false, message: '' })
  if (!book.is_owner) return <p className="confidential-line">Pli confidentiel — communiqué nominativement à votre compte.</p>
  const share = () => {
    if (!name.trim()) return
    setState({ busy: true, message: '' })
    api.shareBook(book.id, name.trim())
      .then(() => { setName(''); setState({ busy: false, message: 'Accès accordé.' }); onShared() })
      .catch(e => setState({ busy: false, message: (e as Error).message }))
  }
  return (
    <div className="confidential-line">
      <span>
        CONFIDENTIEL{book.shared_with?.length ? ` · partagé avec ${book.shared_with.join(', ')}` : ' · réservé à votre seul compte'}
      </span>
      <form onSubmit={e => { e.preventDefault(); share() }}>
        <input value={name} onChange={e => setName(e.target.value)} placeholder="Identifiant d’un collègue lecteur" aria-label="Partager avec un collègue" />
        <button className="subtle-button" disabled={state.busy || !name.trim()}>Autoriser la lecture</button>
      </form>
      {state.message && <small>{state.message}</small>}
    </div>
  )
}

function PageTitle({ k, title, subtitle, action }: { k?: string; title: string; subtitle: string; action?: React.ReactNode }) {
  return (
    <div className="page-title">
      <div>
        {k && <div className="page-kicker">{k}</div>}
        <h1>{title}</h1>
        <p>{subtitle}</p>
      </div>
      {action}
    </div>
  )
}

function MessageView({ message, goGraph, onAnnotate }: { message: Message; goGraph: () => void; onAnnotate: () => void }) {
  const [open, setOpen] = useState<number | null>(null)
  const visual = message.visualization
  const messageGraph: Graph = {
    nodes: visual?.nodes || [],
    edges: (visual?.edges || []).map(edge => ({
      source: edge.source,
      target: edge.target,
      source_label: visual?.nodes?.find(n => n.id === edge.source)?.label,
      target_label: visual?.nodes?.find(n => n.id === edge.target)?.label,
      label: edge.label,
      evidence_chunk_id: edge.evidence_chunk_id,
      evidence: message.citations?.find(c => c.chunk_id === edge.evidence_chunk_id)?.text || '',
      work_id: '',
      source_kind: 'character',
      target_kind: 'character',
    })),
  }

  return (
    <article className={`message message--${message.role}`}>
      <header className="message-header">
        <span className="message-role-label">
          {message.role === 'assistant' ? '❧ Note de lecture NarrativeLens' : '✎ Question du lecteur'}
        </span>
        {message.role === 'assistant' && message.answer_kind && answerBadges[message.answer_kind] && (
          <em className={`answer-badge answer-badge--${message.answer_kind}`}>{answerBadges[message.answer_kind]}</em>
        )}
        {message.elapsed_ms && <span className="message-elapsed">{(message.elapsed_ms / 1000).toFixed(1)} s</span>}
      </header>

      <div className="message-body">
        {message.image_url && <img className="message-image" src={message.image_url} alt="Planche envoyée avec la question" />}

        {message.role === 'assistant' ? (
          <AnswerText content={message.content} citations={message.citations || []} onCite={index => setOpen(index)} />
        ) : (
          <div className="message-text">{message.content}</div>
        )}

        {message.visual_observation && (
          <section className="visual-observation">
            <strong>CARTOUCHE D’OBSERVATION VISUELLE · À CONFRONTER AU TEXTE</strong>
            <p>{message.visual_observation.visual_description}</p>
            {message.visual_observation.ocr_text && <small>Texte relevé sur la planche : {message.visual_observation.ocr_text}</small>}
            {message.visual_observation.uncertainties.length > 0 && (
              <small>Points incertains : {message.visual_observation.uncertainties.join(' · ')}</small>
            )}
          </section>
        )}

        {message.visual_note && <p className="visual-note">{message.visual_note}</p>}

        {message.visual_citations && message.visual_citations.length > 0 && (
          <div className="visual-citations">
            <div className="citation-heading">PLANCHES &amp; FIGURES RETROUVÉES DANS L’OUVRAGE</div>
            {message.visual_citations.map(c => (
              <ProtectedVisual
                key={c.visual_id}
                src={c.local_url}
                caption={c.caption || `Chapitre ${c.chapter ?? 'inconnu'}${c.page ? `, p. ${c.page}` : ''}`}
              />
            ))}
          </div>
        )}

        {message.citations && message.citations.length > 0 && (
          <SourceList citations={message.citations} open={open} setOpen={setOpen} consulted={message.answer_kind === 'fallback'} />
        )}

        {message.role === 'assistant' && message.citations && message.citations.length > 0 && (
          <div className="message-footer-actions">
            <button className="text-button" onClick={onAnnotate}>＋ Consigner en note marginale</button>
          </div>
        )}

        {messageGraph.edges.length > 0 && (
          <div className="answer-graph">
            <div className="answer-graph-head">
              <div>
                <span className="page-kicker">LIAISONS RELEVÉES DANS L’EXTRAIT</span>
                <h3>{visual?.title || 'Relations entre personnages'}</h3>
              </div>
              <button className="text-button" onClick={goGraph}>Ouvrir la planche complète →</button>
            </div>
            <div className="answer-edges">
              {messageGraph.edges.slice(0, 6).map((edge, index) => (
                <div key={`${edge.source}-${edge.target}-${index}`}>
                  <span>{edge.source_label || edge.source}</span>
                  <small>{edge.label}</small>
                  <span>{edge.target_label || edge.target}</span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </article>
  )
}

function PassageCard({ passage, lead = false }: { passage: Passage; lead?: boolean }) {
  let heading = ''
  let body = passage.text
  if (lead) {
    const match = passage.text.match(/^([IVXLCDM0-9.\s-]{1,14}|CHAPITRE\s+[^\n]{1,12}|CHAPTER\s+[^\n]{1,12})\n\s*\n+([\s\S]+)$/i)
    if (match) {
      heading = match[1].trim()
      body = match[2]
    }
  }
  return (
    <article className="passage-card">
      <div className="passage-cite">
        <span>§</span>
        <strong>{passage.work_title}</strong> · Chapitre {passage.chapter}
        {passage.page ? ` · p. ${passage.page}` : ''}
      </div>
      {heading && <div className="passage-numeral">{heading}</div>}
      <blockquote className={lead ? 'has-lettrine' : undefined}>{body}</blockquote>
      <TranslateButton text={passage.text} />
    </article>
  )
}

function CharacterList({ graph, query }: { graph: Graph; query: string }) {
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const characters = graph.nodes.filter(
    n =>
      (n.kind === 'character' || n.kind === 'group') &&
      [n.label, ...(n.aliases || [])].some(label => label.toLocaleLowerCase().includes(query.toLocaleLowerCase())),
  )
  const person = characters.find(n => n.id === selectedId) || characters[0]
  const relations = graph.edges.filter(e => e.source === person?.id || e.target === person?.id)

  return (
    <div className="character-layout">
      <div className="character-list">
        {characters.map(item => {
          const count = graph.edges.filter(e => e.source === item.id || e.target === item.id).length
          const isActive = person?.id === item.id
          return (
            <button
              key={item.id}
              className={`character-row ${isActive ? 'is-active' : ''}`}
              onClick={() => setSelectedId(item.id)}
            >
              <span className="character-seal">{item.label.slice(0, 1)}</span>
              <span>
                <strong>{item.label}</strong>
                <small>{count} {count > 1 ? 'relations' : 'relation'} · {item.mentions?.length || 0} apparitions</small>
              </span>
              <i>›</i>
            </button>
          )
        })}
        {characters.length === 0 && (
          <div className="quiet-empty">
            <p>Aucune figure du récit ne répond à ce filtre. Lancez le dépouillement des passages si l’index est encore vierge.</p>
          </div>
        )}
      </div>

      <div className="evidence-panel">
        <div className="page-kicker">DOSSIER DU PERSONNAGE &amp; SOURCES</div>
        {person ? (
          <>
            <h3>{person.label}</h3>
            {!!person.aliases?.length && (
              <div className="character-aliases">
                <span>Désignations relevées dans le texte</span>
                <p>{person.aliases.join(' · ')}</p>
              </div>
            )}
            {relations.length === 0 && <p>Figure repérée dans l’œuvre ; aucune relation directe n’a encore été établie.</p>}
            {relations.map((edge, i) => (
              <details key={i}>
                <summary>{edge.source_label || edge.source} — {edge.label} → {edge.target_label || edge.target}</summary>
                <blockquote>{edge.evidence}</blockquote>
                <small>{edge.evidence_chunk_id}</small>
              </details>
            ))}
            <h4>Apparitions attestées dans l’édition</h4>
            {person.mentions?.map(m => (
              <details key={m.chunk_id}>
                <summary>{m.citation_label}</summary>
                <blockquote>{m.text}</blockquote>
              </details>
            ))}
          </>
        ) : (
          <p>Sélectionnez un personnage dans le répertoire pour examiner ses alliances et ses passages attestés.</p>
        )}
      </div>
    </div>
  )
}

export { App }
