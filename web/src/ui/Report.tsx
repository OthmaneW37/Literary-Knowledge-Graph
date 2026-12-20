import { useEffect, useRef, useState } from 'react'
import { api, type Book, type Report, type ReportSection } from '../api'
import { AnswerText, SourceList } from './AnswerView'
import { readingTime, reportMarkdown } from './reportFormat'

import type { WorkspaceProfile } from './navigation'

const kindNotes: Record<string, string> = {
  abstained: 'L’ouvrage dépouillé ne fournit pas suffisamment de preuves directes pour établir cette rubrique.',
  quoted: 'Extraits littéraux retenus tels quels, sans paraphrase validée.',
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
            <div className="page-kicker">
              {mode === 'lecteur'
                ? 'FICHE DE LECTURE PERSONNELLE · EXTRAITS VÉRIFIÉS'
                : 'FICHE DE LECTURE LIBRAIRE · SERVICE DE PRESSE SOURCÉ'}
            </div>
            <h1>{book.title}</h1>
            <p>
              <em>{book.author}</em> —{' '}
              {mode === 'lecteur'
                ? 'synthèse critique et repères de lecture : toute assertion renvoie à un passage vérifié mot pour mot.'
                : 'synthèse approfondie pour l’équipe de la librairie : toute assertion renvoie à un passage vérifié mot pour mot.'}
            </p>
          </div>
          <div className="report-actions">
            {books.length > 1 && (
              <select aria-label="Ouvrage" value={book.id} onChange={e => setBookId(e.target.value)} disabled={!!running}>
                {books.map(b => <option key={b.id} value={b.id}>{b.title}</option>)}
              </select>
            )}
            <button className="primary-button" onClick={() => generate(missing.length ? missing : keys)} disabled={!report || !!running}>
              {running ? 'Composition en cours…' : !written ? 'Composer la fiche' : missing.length ? 'Achever les rubriques' : 'Recomposer intégralement'}
            </button>
            {running && (
              <button className="text-button text-danger" onClick={() => { stop.current = true }}>
                Interrompre après cette rubrique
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
              <p>La fiche de lecture n’a pas pu être ouverte.</p>
              <button className="secondary-button" onClick={() => setAttempt(n => n + 1)}>Réessayer</button>
            </div>
          ) : (
            <div className="graph-empty" role="status">
              <span className="loader" />
              <p>Calibrage typographique et comptage lexical de l’ouvrage…</p>
            </div>
          )
        ) : (
          <>
            <div className="report-stats" aria-label="Métriques comptées sur l’ouvrage">
              <div><strong>{stats.words.toLocaleString('fr-FR')}</strong><small>mots comptés</small></div>
              <div><strong>{readingTime(stats.reading_minutes)}</strong><small>durée de lecture</small></div>
              <div><strong>{stats.chapters || '—'}</strong><small>chapitres</small></div>
              <div><strong>{(stats.language || '—').toUpperCase()}</strong><small>langue détectée</small></div>
              <div><strong>{stats.sentence_words.toLocaleString('fr-FR')}</strong><small>mots / phrase</small></div>
              <div><strong>{stats.dialogue_share} %</strong><small>part dialoguée</small></div>
            </div>

            {stats.characters.length > 0 && (
              <div className="report-cast" style={{ marginBottom: 0 }}>
                <h2>Figures récurrentes relevées</h2>
                <div className="report-chips">
                  {stats.characters.map(c => (
                    <span key={c.name}>
                      {c.name}
                      <small>{c.passages} f°</small>
                    </span>
                  ))}
                </div>
                <small className="report-hint">Décompte mécanique des noms propres dans les passages indexés (hors estimation du modèle).</small>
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
              ? 'Note de confidentialité : certaines rubriques ont été composées via un modèle API distant ; les extraits correspondants ont transité hors de ce serveur.'
              : 'Certificat local : fiche composée exclusivement sur ce serveur, sans transmission du texte à un service tiers.'}{' '}
            {mode === 'lecteur'
              ? 'Confrontez toujours les pièces justificatives dans votre édition.'
              : 'Confrontez toujours les pièces justificatives avant diffusion à l’équipe de la librairie.'}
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
          {section ? 'Recomposer la rubrique' : 'Rédiger cette rubrique'}
        </button>
      </header>
      {running ? (
        <div className="thinking" role="status">
          <span className="loader" />
          <div>
            <strong>Dépouillement des passages et contrôle mot à mot des citations…</strong>
            <small>Comptez de 10 à 60 secondes par rubrique avec le moteur local.</small>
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
        <p className="report-placeholder">Rubrique en attente de rédaction.</p>
      )}
    </article>
  )
}
