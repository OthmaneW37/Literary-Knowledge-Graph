import { useEffect, useRef, useState } from 'react'
import { api, type Book, type Report, type ReportSection } from '../api'
import { AnswerText, SourceList } from './AnswerView'
import { readingTime, reportMarkdown } from './reportFormat'

import type { WorkspaceProfile } from './navigation'

const kindNotes: Record<string, string> = {
  abstained: 'Le livre ne contient pas assez d’éléments directs pour rédiger cette partie.',
  quoted: 'Extraits repris mot pour mot, sans reformulation.',
}

const sectionNumerals = ['I.', 'II.', 'III.', 'IV.', 'V.', 'VI.']

export function ReportPage({ books, mode = 'librairie' }: { books: Book[]; mode?: WorkspaceProfile }) {
  const [bookId, setBookId] = useState(books[0]?.id || '')
  const book = books.find(b => b.id === bookId) || books[0]
  const [report, setReport] = useState<Report | null>(null)
  const [running, setRunning] = useState<string | null>(null)
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)
  const stop = useRef(false)

  useEffect(() => {
    if (!book) return
    let active = true
    stop.current = false; setReport(null); setError('')
    api.report(book.id).then(r => { if (active) setReport(r) }).catch(e => { if (active) setError((e as Error).message) })
    return () => { active = false; stop.current = true }
  }, [book?.id, attempt])

  const generate = async (keys: string[]) => {
    if (!book || running) return
    stop.current = false; setError('')
    for (const key of keys) {
      if (stop.current) break
      setRunning(key)
      try {
        const next = await api.generateReportSection(book.id, key)
        if (!stop.current) setReport(next)
      } catch (e) {
        setError((e as Error).message)
        break
      }
    }
    setRunning(null)
  }

  const exportMarkdown = () => {
    if (!report) return
    const url = URL.createObjectURL(new Blob([reportMarkdown(report)], { type: 'text/markdown' }))
    const link = document.createElement('a')
    link.href = url
    link.download = `fiche-${report.title.replace(/[^\p{L}\p{N}]+/gu, '-').toLowerCase()}.md`
    link.click()
    URL.revokeObjectURL(url)
  }

  if (!book) return null
  const keys = report?.order.map(s => s.key) || []
  const missing = keys.filter(key => !report?.sections[key])
  const written = keys.length - missing.length
  const stats = report?.stats

  return (
    <section className="report-page">
      <div className="report-blanche-frame">
        <div className="page-title report-head" style={{ marginBottom: 20 }}>
          <div>
            <h1>{book.title}</h1>
            <p>
              <em>{book.author}</em> —{' '}
              {mode === 'lecteur'
                ? 'fiche du livre avec extraits vérifiés dans le texte.'
                : 'fiche du livre pour votre équipe, avec extraits vérifiés dans le texte.'}
            </p>
          </div>
          <div className="report-actions">
            {books.length > 1 && (
              <select aria-label="Livre" value={book.id} onChange={e => setBookId(e.target.value)} disabled={!!running}>
                {books.map(b => <option key={b.id} value={b.id}>{b.title}</option>)}
              </select>
            )}
            <button className="primary-button" onClick={() => generate(missing.length ? missing : keys)} disabled={!report || !!running}>
              {running ? 'Rédaction en cours…' : !written ? 'Créer la fiche' : missing.length ? 'Compléter la fiche' : 'Tout régénérer'}
            </button>
            {running && (
              <button className="text-button text-danger" onClick={() => { stop.current = true }}>
                Arrêter après cette partie
              </button>
            )}
            <button className="secondary-button" onClick={exportMarkdown} disabled={!written}>Exporter .md</button>
            <button className="secondary-button" onClick={() => window.print()} disabled={!written}>Imprimer / PDF</button>
          </div>
        </div>

        {error && (
          <div className="notice notice--error" role="alert">
            <span>!</span>
            <p>{error}</p>
            <button onClick={() => setError('')} aria-label="Fermer">×</button>
          </div>
        )}

        {!report || !stats ? (
          error ? (
            <div className="graph-empty">
              <p>Impossible d’ouvrir la fiche.</p>
              <button className="secondary-button" onClick={() => setAttempt(n => n + 1)}>Réessayer</button>
            </div>
          ) : (
            <div className="graph-empty" role="status">
              <span className="loader" />
              <p>Calcul des statistiques du livre…</p>
            </div>
          )
        ) : (
          <>
            <div className="report-stats" aria-label="Statistiques du livre">
              <div><strong>{stats.words.toLocaleString('fr-FR')}</strong><small>mots</small></div>
              <div><strong>{readingTime(stats.reading_minutes)}</strong><small>temps de lecture</small></div>
              <div><strong>{stats.chapters || '—'}</strong><small>chapitres</small></div>
              <div><strong>{(stats.language || '—').toUpperCase()}</strong><small>langue</small></div>
              <div><strong>{stats.sentence_words.toLocaleString('fr-FR')}</strong><small>mots par phrase</small></div>
              <div><strong>{stats.dialogue_share} %</strong><small>de dialogues</small></div>
            </div>

            {stats.characters.length > 0 && (
              <div className="report-cast" style={{ marginBottom: 0 }}>
                <h2>Personnages les plus cités</h2>
                <div className="report-chips">
                  {stats.characters.map(c => (
                    <span key={c.name}>
                      {c.name}
                      <small>{c.passages} {c.passages > 1 ? 'extraits' : 'extrait'}</small>
                    </span>
                  ))}
                </div>
                <small className="report-hint">Comptage automatique des noms propres dans le texte du livre.</small>
              </div>
            )}
          </>
        )}
      </div>

      {report && stats && (
        <>
          {report.order.map(({ key, title }, idx) => (
            <SectionCard
              key={key}
              numeral={sectionNumerals[idx] || `${idx + 1}.`}
              title={title}
              section={report.sections[key]}
              running={running === key}
              busy={!!running}
              onGenerate={() => generate([key])}
            />
          ))}

          <p className="report-footnote">
            {Object.values(report.sections).some(s => s.model.endsWith('(API)'))
              ? 'Certaines parties ont été rédigées via une API externe ; les extraits utilisés ont été envoyés à ce service.'
              : 'Fiche rédigée en local sur cet ordinateur, sans envoi du texte à un service externe.'}{' '}
            {mode === 'lecteur'
              ? 'Relisez toujours les extraits cités pour vérifier la réponse.'
              : 'Relisez toujours les extraits cités avant de partager cette fiche à votre équipe.'}
          </p>
        </>
      )}
    </section>
  )
}

function SectionCard({
  numeral,
  title,
  section,
  running,
  busy,
  onGenerate,
}: {
  numeral: string
  title: string
  section?: ReportSection
  running: boolean
  busy: boolean
  onGenerate: () => void
}) {
  const [open, setOpen] = useState<number | null>(null)
  const note = section?.answer_kind ? kindNotes[section.answer_kind] : undefined
  return (
    <article className={`report-section ${section ? '' : 'report-section--empty'}`}>
      <header>
        <h2><span className="tab-numeral" style={{ marginRight: 8 }}>{numeral}</span>{title}</h2>
        {section && (
          <small>
            {new Date(section.generated_at).toLocaleString('fr-FR', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })}
            {' · '}{(section.elapsed_ms / 1000).toFixed(0)} s
          </small>
        )}
        <button className="text-button" onClick={onGenerate} disabled={busy}>
          {section ? 'Régénérer' : 'Rédiger'}
        </button>
      </header>
      {running ? (
        <div className="thinking" role="status">
          <span className="loader" />
          <div>
            <strong>Analyse des extraits et vérification des citations…</strong>
            <small>Comptez 10 à 60 secondes par partie en mode local.</small>
          </div>
        </div>
      ) : section ? (
        <>
          {note && <p className="visual-note">{note}</p>}
          <AnswerText content={section.content} citations={section.citations} onCite={setOpen} />
          {section.citations.length > 0 && (
            <SourceList citations={section.citations} open={open} setOpen={setOpen} consulted={section.answer_kind === 'fallback'} />
          )}
        </>
      ) : (
        <p className="report-placeholder">Cette partie n’est pas encore rédigée.</p>
      )}
    </article>
  )
}
