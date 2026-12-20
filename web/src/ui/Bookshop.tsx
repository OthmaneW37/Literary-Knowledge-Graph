import { useEffect, useState } from 'react'
import {
  api,
  type Book,
  type BooksellerDossier,
  type BooksellerStatus,
  type CounterRecommendResponse,
  type SelectedQuote,
} from '../api'
import { AnswerText, SourceList, TranslateButton } from './AnswerView'
import { ProtectedImage } from './ProtectedMedia'
import { readingTime } from './reportFormat'

export const BOOKSELLER_STATUS_LABELS: Record<BooksellerStatus, { label: string; badge: string }> = {
  to_read: { label: 'SP à lire', badge: 'SP À LIRE' },
  reading: { label: 'En lecture', badge: 'EN LECTURE' },
  favorite: { label: '♥ Coup de cœur', badge: '♥ COUP DE CŒUR' },
  shelved: { label: 'En rayon', badge: 'EN RAYON' },
}

const COUNTER_EXAMPLES = [
  {
    tag: 'CLASSIQUE FRANÇAIS · COURT & IRONIQUE',
    query: 'Un conte philosophique court plein d’ironie, de voyage et d’optimisme',
    maxMinutes: 150,
  },
  {
    tag: 'AVENTURE EN FRANÇAIS · RYTHME HALETANT',
    query: 'Un pari fou à Londres pour faire le tour du monde en train et paquebot',
    maxMinutes: 300,
  },
  {
    tag: 'LECTURE COURTE · HUIS CLOS',
    query: 'Un récit court et oppressant sur la transformation et la famille',
    maxMinutes: 150,
  },
  {
    tag: 'GRANDE FRESQUE RUSSE EN FRANÇAIS',
    query: 'Trois frères, un père tyrannique, une enquête morale et spirituelle',
    maxMinutes: null,
  },
]

const SHELF_SUGGESTIONS = [
  'Rentrée littéraire',
  'Littérature étrangère',
  'Classiques & Poche',
  'Roman noir & Suspense',
  'Théâtre & Satire',
]

export function BookshopPage({
  books,
  initialBookId,
  initialTab = 'counter',
  onOpenCahier,
  onLibraryChanged,
}: {
  books: Book[]
  initialBookId?: string
  initialTab?: 'counter' | 'card'
  onOpenCahier: (workId: string) => void
  onLibraryChanged: () => Promise<void> | void
}) {
  const activeBooks = books.filter(b => !b.archived)
  const [subTab, setSubTab] = useState<'counter' | 'card'>(initialTab)
  const [targetId, setTargetId] = useState(initialBookId || activeBooks[0]?.id || '')

  useEffect(() => {
    if (initialBookId && activeBooks.some(b => b.id === initialBookId)) {
      setTargetId(initialBookId)
    } else if (!activeBooks.some(b => b.id === targetId) && activeBooks[0]) {
      setTargetId(activeBooks[0].id)
    }
  }, [initialBookId, activeBooks, targetId])

  useEffect(() => {
    setSubTab(initialTab)
  }, [initialTab])

  // --- Counter Recommendation State ---
  const [customerQuery, setCustomerQuery] = useState('')
  const [maxMinutes, setMaxMinutes] = useState<number | null>(null)
  const [onlyFavorites, setOnlyFavorites] = useState(false)
  const [spoilerSafe, setSpoilerSafe] = useState(true)
  const [useModelPitch, setUseModelPitch] = useState(false)
  const [counterBusy, setCounterBusy] = useState(false)
  const [counterError, setCounterError] = useState('')
  const [counterResult, setCounterResult] = useState<CounterRecommendResponse | null>(null)
  const [synthOpenCite, setSynthOpenCite] = useState<number | null>(null)

  const runCounterSearch = async (
    overrideQuery?: string,
    overrideMaxMinutes?: number | null,
  ) => {
    const q = (overrideQuery ?? customerQuery).trim()
    if (q.length < 2 || counterBusy) return
    if (overrideQuery !== undefined) setCustomerQuery(overrideQuery)
    if (overrideMaxMinutes !== undefined) setMaxMinutes(overrideMaxMinutes)
    setCounterBusy(true)
    setCounterError('')
    setSynthOpenCite(null)
    try {
      const res = await api.recommendAtCounter({
        query: q,
        max_reading_minutes: overrideMaxMinutes !== undefined ? overrideMaxMinutes : maxMinutes,
        only_favorites: onlyFavorites,
        spoiler_safe: spoilerSafe,
        use_model: useModelPitch,
      })
      setCounterResult(res)
    } catch (e) {
      setCounterError((e as Error).message)
    } finally {
      setCounterBusy(false)
    }
  }

  // --- Table Card & Author Event State ---
  const [dossier, setDossier] = useState<BooksellerDossier | null>(null)
  const [dossierLoading, setDossierLoading] = useState(false)
  const [dossierError, setDossierError] = useState('')
  const [dossierNotice, setDossierNotice] = useState('')
  const [pitchBusy, setPitchBusy] = useState(false)
  const [interviewBusy, setInterviewBusy] = useState(false)
  const [interviewOpenCite, setInterviewOpenCite] = useState<number | null>(null)

  // Editable form fields
  const [status, setStatus] = useState<BooksellerStatus>('shelved')
  const [shelf, setShelf] = useState('')
  const [tagsText, setTagsText] = useState('')
  const [booksellerName, setBooksellerName] = useState('')
  const [note, setNote] = useState('')
  const [audience, setAudience] = useState('')
  const [selectedQuote, setSelectedQuote] = useState<SelectedQuote | null>(null)
  const [saving, setSaving] = useState(false)

  const syncFormFromDossier = (d: BooksellerDossier) => {
    setDossier(d)
    setStatus(d.record.status || 'shelved')
    setShelf(d.record.shelf || '')
    setTagsText((d.record.tags || []).join(', '))
    setBooksellerName(d.record.bookseller_name || '')
    setNote(d.record.note || '')
    setAudience(d.record.audience || '')
    setSelectedQuote(d.record.selected_quote || d.opening_quotes[0] || null)
  }

  useEffect(() => {
    if (subTab !== 'card' || !targetId) return
    let active = true
    setDossierLoading(true)
    setDossierError('')
    setDossierNotice('')
    api.booksellerDossier(targetId)
      .then(d => { if (active) syncFormFromDossier(d) })
      .catch(e => { if (active) setDossierError((e as Error).message) })
      .finally(() => { if (active) setDossierLoading(false) })
    return () => { active = false }
  }, [subTab, targetId])

  const saveCard = async (nextStatus?: BooksellerStatus) => {
    if (!targetId || saving) return
    const statusToSave = nextStatus ?? status
    if (nextStatus) setStatus(nextStatus)
    setSaving(true)
    setDossierError('')
    setDossierNotice('')
    try {
      const tags = tagsText.split(',').map(s => s.trim()).filter(Boolean)
      const updated = await api.updateBookseller(targetId, {
        status: statusToSave,
        shelf,
        tags,
        bookseller_name: booksellerName,
        note,
        audience,
        selected_quote: selectedQuote,
      })
      syncFormFromDossier(updated)
      setDossierNotice('Fiche libraire et carton de table enregistrés.')
      await onLibraryChanged()
    } catch (e) {
      setDossierError((e as Error).message)
    } finally {
      setSaving(false)
    }
  }

  const draftPitch = async () => {
    if (!targetId || pitchBusy) return
    setPitchBusy(true)
    setDossierError('')
    setDossierNotice('')
    try {
      const updated = await api.generateBooksellerPitch(targetId)
      syncFormFromDossier(updated)
      if (updated.pitch_result?.clean_text) {
        setNote(updated.pitch_result.clean_text)
      }
      setDossierNotice('Accroche rédigée à partir des premiers chapitres (garantie sans spoiler).')
      await onLibraryChanged()
    } catch (e) {
      setDossierError((e as Error).message)
    } finally {
      setPitchBusy(false)
    }
  }

  const draftInterview = async () => {
    if (!targetId || interviewBusy) return
    setInterviewBusy(true)
    setDossierError('')
    setDossierNotice('')
    setInterviewOpenCite(null)
    try {
      const updated = await api.generateAuthorInterview(targetId)
      syncFormFromDossier(updated)
      setDossierNotice('Questions de rencontre auteur générées avec leurs passages de référence.')
    } catch (e) {
      setDossierError((e as Error).message)
    } finally {
      setInterviewBusy(false)
    }
  }

  const printTableCard = () => {
    document.body.classList.add('printing-table-card')
    const cleanup = () => {
      document.body.classList.remove('printing-table-card')
      window.removeEventListener('afterprint', cleanup)
    }
    window.addEventListener('afterprint', cleanup)
    window.print()
    setTimeout(cleanup, 1500)
  }

  return (
    <section className="bookshop-page">
      <div className="page-title">
        <div>
          <div className="page-kicker">ATELIER MÉTIER LIBRAIRIE · CONSEIL &amp; MISE EN TABLE</div>
          <h1>Comptoir client &amp; Cartons « Coup de cœur »</h1>
          <p>
            Orientez un client en quelques secondes parmi tout votre fonds actif avec preuves textuelles sans spoiler, ou composez vos cartons de table imprimables et rencontres auteurs.
          </p>
        </div>

        <div className="bookshop-mode-switch" role="tablist" aria-label="Outils libraire">
          <button
            role="tab"
            aria-selected={subTab === 'counter'}
            className={subTab === 'counter' ? 'primary-button' : 'secondary-button'}
            onClick={() => setSubTab('counter')}
          >
            1. Conseil au comptoir
          </button>
          <button
            role="tab"
            aria-selected={subTab === 'card'}
            className={subTab === 'card' ? 'primary-button' : 'secondary-button'}
            onClick={() => setSubTab('card')}
          >
            2. Carton « Coup de cœur » &amp; Dédicace
          </button>
        </div>
      </div>

      {/* ====================================================================
          VOLET 1 : CONSEIL CLIENT AU COMPTOIR (SUR TOUT LE FONDS)
         ==================================================================== */}
      {subTab === 'counter' && (
        <div className="counter-workspace">
          <form
            className="counter-form"
            onSubmit={e => { e.preventDefault(); runCounterSearch() }}
          >
            <label className="field-label" htmlFor="counter-query">
              Que recherche votre client au comptoir ? (ambiance, thème, type d’intrigue, personnages…)
            </label>
            <div className="counter-search-row">
              <div className="search-input-wrap">
                <span>⌕</span>
                <input
                  id="counter-query"
                  value={customerQuery}
                  onChange={e => setCustomerQuery(e.target.value)}
                  placeholder="Ex. Un roman court et angoissant sur l’enfermement familial, ou une grande fresque russe…"
                />
              </div>
              <select
                aria-label="Durée de lecture maximale"
                value={maxMinutes ?? ''}
                onChange={e => setMaxMinutes(e.target.value ? Number(e.target.value) : null)}
              >
                <option value="">Toutes durées de lecture</option>
                <option value="150">Court (moins de 2 h 30)</option>
                <option value="300">Moyen (moins de 5 h)</option>
                <option value="600">Long (moins de 10 h)</option>
              </select>
              <button
                className="primary-button"
                type="submit"
                disabled={counterBusy || customerQuery.trim().length < 2 || !activeBooks.length}
              >
                {counterBusy ? 'Recherche en rayon…' : 'Conseiller parmi le fonds'}
              </button>
            </div>

            <div className="counter-toggles">
              <label>
                <input
                  type="checkbox"
                  checked={spoilerSafe}
                  onChange={e => setSpoilerSafe(e.target.checked)}
                />
                Garanti sans spoiler (extraits limités au premier tiers du livre)
              </label>
              <label>
                <input
                  type="checkbox"
                  checked={onlyFavorites}
                  onChange={e => setOnlyFavorites(e.target.checked)}
                />
                Parmi nos « Coups de cœur » uniquement
              </label>
              <label>
                <input
                  type="checkbox"
                  checked={useModelPitch}
                  onChange={e => setUseModelPitch(e.target.checked)}
                />
                Rédiger en plus un argumentaire comparatif par le moteur
              </label>
            </div>
          </form>

          {!counterResult && !counterBusy && (
            <div className="counter-presets">
              <span className="field-label">Exemples de demandes clients en caisse :</span>
              <div className="prompt-grid counter-preset-grid">
                {COUNTER_EXAMPLES.map(ex => (
                  <button
                    key={ex.query}
                    type="button"
                    className="prompt-card"
                    onClick={() => runCounterSearch(ex.query, ex.maxMinutes)}
                  >
                    <span>{ex.tag}</span>
                    {ex.query}
                  </button>
                ))}
              </div>
            </div>
          )}

          {counterError && (
            <div className="notice notice--error" role="alert">
              <span>!</span>
              <p>{counterError}</p>
              <button onClick={() => setCounterError('')} aria-label="Fermer">×</button>
            </div>
          )}

          {counterBusy && (
            <div className="thinking" role="status">
              <span className="loader" />
              <div>
                <strong>Inspection transversale des {activeBooks.length} titres en rayon…</strong>
                <small>
                  {useModelPitch
                    ? 'Sélection des ouvrages, filtrage anti-spoiler et rédaction de l’argumentaire sourcé.'
                    : 'Classement hybride instantané et extraction des preuves textuelles.'}
                </small>
              </div>
            </div>
          )}

          {counterResult && !counterBusy && (
            <div className="counter-results">
              <div className="counter-results-head">
                <strong>
                  {counterResult.recommendations.length} {counterResult.recommendations.length > 1 ? 'ouvrages recommandés' : 'ouvrage recommandé'} sur {counterResult.total_eligible} titres en rayon
                </strong>
                <span>Requête traitée en {(counterResult.elapsed_ms / 1000).toFixed(2)} s</span>
              </div>

              {counterResult.synthesis && (
                <article className="counter-synthesis">
                  <div className="page-kicker">
                    ARGUMENTAIRE COMPARATIF DU COMPTOIR ({counterResult.synthesis.model})
                    {counterResult.synthesis.spoiler_cap ? ` · SANS SPOILER (≤ CH. ${counterResult.synthesis.spoiler_cap})` : ''}
                  </div>
                  <AnswerText
                    content={counterResult.synthesis.content}
                    citations={counterResult.synthesis.citations}
                    onCite={setSynthOpenCite}
                  />
                  {counterResult.synthesis.citations.length > 0 && (
                    <SourceList
                      citations={counterResult.synthesis.citations}
                      open={synthOpenCite}
                      setOpen={setSynthOpenCite}
                    />
                  )}
                </article>
              )}

              {counterResult.recommendations.length === 0 ? (
                <div className="quiet-empty">
                  <p>Aucun livre du rayon ne correspond à ces critères (vérifiez le filtre de durée ou la case « Coups de cœur uniquement »).</p>
                </div>
              ) : (
                <div className="counter-cards">
                  {counterResult.recommendations.map((rec, index) => {
                    const st = BOOKSELLER_STATUS_LABELS[rec.bookseller?.status || 'shelved']
                    return (
                      <article key={rec.work_id} className="counter-book-card">
                        <div className="counter-rank">#{index + 1}</div>
                        {rec.cover_url ? (
                          <ProtectedImage className="detail-cover" src={rec.cover_url} alt="" />
                        ) : (
                          <div className="detail-cover cover-blanche"><span>{rec.title.slice(0, 1)}</span></div>
                        )}
                        <div className="counter-book-body">
                          <div className="counter-book-badges">
                            <span className={`bookseller-stamp bookseller-stamp--${rec.bookseller?.status || 'shelved'}`}>
                              {st.badge}
                            </span>
                            {rec.bookseller?.shelf && <span className="eval-tag">{rec.bookseller.shelf}</span>}
                            <span className="eval-tag">⏱ {readingTime(rec.stats.reading_minutes)}</span>
                            <span className="eval-tag">{rec.stats.words.toLocaleString('fr-FR')} mots</span>
                            <span className="eval-tag">{rec.stats.dialogue_share} % dialogues</span>
                            {rec.spoiler_cap && (
                              <span className="eval-tag eval-tag--limit">Sans spoiler (≤ ch. {rec.spoiler_cap})</span>
                            )}
                          </div>

                          <h2>{rec.title}</h2>
                          <p className="book-author">{rec.author}</p>

                          {rec.bookseller?.note && (
                            <p className="counter-bookseller-note">
                              <strong>Mot du libraire :</strong> « {rec.bookseller.note} »
                            </p>
                          )}

                          <div className="counter-passages">
                            <div className="citation-heading">PASSAGES DU LIVRE JUSTIFIANT CE CONSEIL</div>
                            {rec.passages.map(p => (
                              <div key={p.chunk_id} className="counter-quote">
                                <small>Chapitre {p.chapter}</small>
                                <blockquote>{p.text.length > 340 ? `${p.text.slice(0, 340).trim()}…` : p.text}</blockquote>
                                <TranslateButton text={p.text} />
                              </div>
                            ))}
                          </div>

                          <div className="button-row">
                            <button
                              className="primary-button"
                              onClick={() => { setTargetId(rec.work_id); setSubTab('card') }}
                            >
                              Carton « Coup de cœur » &amp; Dédicace
                            </button>
                            <button className="secondary-button" onClick={() => onOpenCahier(rec.work_id)}>
                              Interroger ce titre au cahier
                            </button>
                          </div>
                        </div>
                      </article>
                    )
                  })}
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {/* ====================================================================
          VOLET 2 : CARTON « COUP DE CŒUR » IMPRIMABLE & RENCONTRE AUTEUR
         ==================================================================== */}
      {subTab === 'card' && (
        <div className="table-card-workspace">
          <div className="table-card-picker">
            <label className="field-label" htmlFor="card-book-select">Ouvrage sélectionné en rayon :</label>
            <select
              id="card-book-select"
              value={targetId}
              onChange={e => setTargetId(e.target.value)}
            >
              {activeBooks.map(b => (
                <option key={b.id} value={b.id}>
                  {b.bookseller?.status === 'favorite' ? '♥ ' : ''}{b.title} — {b.author}
                </option>
              ))}
            </select>
          </div>

          {dossierError && (
            <div className="notice notice--error" role="alert">
              <span>!</span>
              <p>{dossierError}</p>
              <button onClick={() => setDossierError('')} aria-label="Fermer">×</button>
            </div>
          )}
          {dossierNotice && (
            <div className="notice notice--success" role="status">
              <span>✓</span>
              <p>{dossierNotice}</p>
              <button onClick={() => setDossierNotice('')} aria-label="Fermer">×</button>
            </div>
          )}

          {dossierLoading || !dossier ? (
            <div className="thinking" role="status">
              <span className="loader" />
              <div><strong>Préparation du carton de table et extraction des citations d’ouverture…</strong></div>
            </div>
          ) : (
            <>
              <div className="card-studio-grid">
                {/* Éditeur de fiche libraire */}
                <div className="card-editor-panel">
                  <div className="page-kicker">
                    1. SUIVI SERVICE DE PRESSE &amp; TEXTE DU CARTON
                    {dossier.record.updated_by ? ` · MIS À JOUR PAR ${dossier.record.updated_by.toUpperCase()}` : ''}
                  </div>
                  <h3>Personnaliser la mise en table</h3>

                  <span className="field-label">Statut dans la librairie</span>
                  <div className="status-stamp-bar" role="group" aria-label="Statut libraire">
                    {(Object.keys(BOOKSELLER_STATUS_LABELS) as BooksellerStatus[]).map(key => (
                      <button
                        key={key}
                        type="button"
                        className={`status-choice ${status === key ? 'is-active' : ''} status-choice--${key}`}
                        aria-pressed={status === key}
                        onClick={() => saveCard(key)}
                      >
                        {BOOKSELLER_STATUS_LABELS[key].label}
                      </button>
                    ))}
                  </div>

                  <div className="editor-two-cols">
                    <div>
                      <label className="field-label" htmlFor="bs-shelf">Table / Rayon</label>
                      <input
                        id="bs-shelf"
                        list="shelf-presets"
                        value={shelf}
                        onChange={e => setShelf(e.target.value)}
                        placeholder="Ex. Littérature étrangère"
                      />
                      <datalist id="shelf-presets">
                        {SHELF_SUGGESTIONS.map(item => <option key={item} value={item} />)}
                      </datalist>
                    </div>
                    <div>
                      <label className="field-label" htmlFor="bs-signature">Signature sur le carton</label>
                      <input
                        id="bs-signature"
                        value={booksellerName}
                        onChange={e => setBooksellerName(e.target.value)}
                        placeholder="Ex. Librairie du Passage"
                      />
                    </div>
                  </div>

                  <label className="field-label" htmlFor="bs-tags">Étiquettes de conseil (séparées par des virgules)</label>
                  <input
                    id="bs-tags"
                    value={tagsText}
                    onChange={e => setTagsText(e.target.value)}
                    placeholder="Ex. Huis clos, Court, Absurde, Classique"
                  />

                  <div className="pitch-label-row">
                    <label className="field-label" htmlFor="bs-note">Mot coup de cœur du libraire</label>
                    <button
                      type="button"
                      className="text-button"
                      onClick={draftPitch}
                      disabled={pitchBusy}
                    >
                      {pitchBusy ? 'Rédaction en cours…' : '✦ Suggérer une accroche sourcée (sans spoiler)'}
                    </button>
                  </div>
                  <textarea
                    id="bs-note"
                    rows={4}
                    value={note}
                    onChange={e => setNote(e.target.value)}
                    placeholder="Écrivez votre mot de conseil pour la table, ou générez un premier jet sourcé ci-dessus…"
                  />

                  <label className="field-label" htmlFor="bs-audience">Pour quels lecteurs ?</label>
                  <input
                    id="bs-audience"
                    value={audience}
                    onChange={e => setAudience(e.target.value)}
                    placeholder="Ex. Pour les amateurs de récits tendus, de Kafka, Camus ou Buzzati"
                  />

                  <div className="quote-picker-block">
                    <span className="field-label">
                      Citation exacte imprimée sur le carton (extraite des premiers chapitres · 0 spoiler)
                    </span>
                    <div className="quote-choices">
                      {dossier.opening_quotes.map((q, idx) => {
                        const active = selectedQuote?.text === q.text
                        return (
                          <button
                            key={`${q.chunk_id}-${idx}`}
                            type="button"
                            className={`quote-choice ${active ? 'is-active' : ''}`}
                            onClick={() => setSelectedQuote(q)}
                          >
                            <small>Extrait #{idx + 1} · Chapitre {q.chapter}</small>
                            <span>« {q.text} »</span>
                          </button>
                        )
                      })}
                    </div>
                  </div>

                  <div className="button-row">
                    <button className="primary-button" type="button" onClick={() => saveCard()} disabled={saving}>
                      {saving ? 'Enregistrement…' : 'Enregistrer la fiche libraire'}
                    </button>
                    <button className="secondary-button" type="button" onClick={printTableCard}>
                      ⎙ Imprimer le carton de table
                    </button>
                  </div>
                </div>

                {/* Aperçu grandeur nature du Carton physique de table */}
                <div className="card-preview-column">
                  <div className="preview-caption">
                    <span>APERÇU DU CARTON BRISTOL À GLISSER SUR LA TABLE</span>
                    <button className="subtle-button" type="button" onClick={printTableCard}>
                      ⎙ Imprimer / PDF
                    </button>
                  </div>

                  <article className="printable-table-card" aria-label="Aperçu du carton Coup de cœur">
                    <div className="ptc-inner">
                      <div className="ptc-top-stamp">
                        <span>{status === 'favorite' ? '♥ COUP DE CŒUR DE LA LIBRAIRIE' : 'CONSEIL DE LECTURE DE LA LIBRAIRIE'}</span>
                        {shelf && <em>{shelf}</em>}
                      </div>

                      <h2 className="ptc-title">{dossier.title}</h2>
                      <p className="ptc-author">{dossier.author}</p>

                      <div className="ptc-metrics">
                        <span>⏱ {readingTime(dossier.stats.reading_minutes)} de lecture</span>
                        <span>·</span>
                        <span>{dossier.stats.words.toLocaleString('fr-FR')} mots</span>
                        <span>·</span>
                        <span>{dossier.stats.dialogue_share} % dialogues</span>
                      </div>

                      <div className="ptc-rule">◆</div>

                      <p className="ptc-note">
                        {note.trim()
                          ? note
                          : 'Un texte singulier à découvrir sur notre table : saisissez votre mot de libraire à gauche ou générez une accroche vérifiée sur les premiers chapitres.'}
                      </p>

                      {selectedQuote && (
                        <blockquote className="ptc-quote">
                          <p>« {selectedQuote.text} »</p>
                          <footer>— Extrait vérifié, chapitre {selectedQuote.chapter}</footer>
                        </blockquote>
                      )}

                      <div className="ptc-bottom">
                        {audience.trim() ? (
                          <span className="ptc-audience">{audience}</span>
                        ) : (
                          <span className="ptc-audience">Sélection de l’équipe · texte intégral indexé</span>
                        )}
                        <strong className="ptc-signature">
                          {booksellerName.trim() || 'Votre libraire'}
                        </strong>
                      </div>
                    </div>
                  </article>
                </div>
              </div>

              {/* Volet Rencontre & Dédicace auteur */}
              <section className="author-event-panel">
                <header className="author-event-head">
                  <div>
                    <div className="page-kicker">2. ANIMATION EN LIBRAIRIE · SOIRÉE &amp; DÉDICACE</div>
                    <h3>Trame d’entretien pour une rencontre auteur</h3>
                    <p>
                      Préparez 4 questions d’animation précises, chacune reliée au passage exact du livre pour garder vos repères de chapitres pendant l’échange en public.
                    </p>
                  </div>
                  <button
                    className="primary-button"
                    type="button"
                    onClick={draftInterview}
                    disabled={interviewBusy}
                  >
                    {interviewBusy
                      ? 'Préparation des questions…'
                      : dossier.record.interview
                        ? 'Régénérer les questions'
                        : 'Générer 4 questions sourcées'}
                  </button>
                </header>

                {interviewBusy && (
                  <div className="thinking" role="status">
                    <span className="loader" />
                    <div>
                      <strong>Relecture de l’ouvrage et vérification des références…</strong>
                      <small>Chaque question d’entretien est adossée à un extrait réel du livre.</small>
                    </div>
                  </div>
                )}

                {!interviewBusy && dossier.record.interview && (
                  <div className="author-event-body">
                    <AnswerText
                      content={dossier.record.interview.content}
                      citations={dossier.record.interview.citations}
                      onCite={setInterviewOpenCite}
                    />
                    {dossier.record.interview.citations.length > 0 && (
                      <SourceList
                        citations={dossier.record.interview.citations}
                        open={interviewOpenCite}
                        setOpen={setInterviewOpenCite}
                      />
                    )}
                  </div>
                )}
              </section>
            </>
          )}
        </div>
      )}
    </section>
  )
}
