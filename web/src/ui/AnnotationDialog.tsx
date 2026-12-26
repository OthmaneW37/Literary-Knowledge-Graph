import { useState } from 'react'
import { api } from '../api'
import { Dialog } from './Dialog'

/** The answer as plain text: no passage identifiers, no bold marks. */
const plain = (text: string) => text.replace(/\s*\[[\w-]+\]/g, '').replaceAll('**', '')

export type AnnotationDraft = { work_id: string; chapter: number; text: string; evidence_ids: string[] }

/** Two steps imposed by the API: the exact text is shown and approved before it is saved. */
export function AnnotationDialog({ draft, limit, onClose, onSaved }: { draft: AnnotationDraft; limit: number | null; onClose: () => void; onSaved: () => void }) {
  const [text, setText] = useState(() => plain(draft.text).slice(0, 4000))
  const [token, setToken] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const note = { ...draft, text, max_chapter: limit }

  const run = async (work: () => Promise<void>) => {
    setBusy(true); setError('')
    try { await work() } catch (e) { setError((e as Error).message); setToken('') } finally { setBusy(false) }
  }
  const prepare = () => run(async () => setToken((await api.prepareAnnotation(note)).approval_token))
  const save = () => run(async () => { await api.saveAnnotation({ ...note, approval_token: token }); onSaved() })

  return (
    <Dialog title={token ? 'Enregistrer cette note ?' : 'Garder en note'} onClose={onClose}>
      {error && <div className="notice notice--error" role="alert"><p>{error}</p></div>}
      {token ? (
        <>
          <blockquote className="note-preview">{text}</blockquote>
          <p className="hint">Note liée au chapitre {draft.chapter} et à l’extrait cité.</p>
          <div className="button-row">
            <button className="primary-button" onClick={save} disabled={busy}>Enregistrer la note</button>
            <button className="text-button" onClick={() => setToken('')} disabled={busy}>Modifier</button>
          </div>
        </>
      ) : (
        <>
          <label className="field-label" htmlFor="note-text">Votre note</label>
          <textarea id="note-text" rows={7} maxLength={4000} value={text} onChange={e => setText(e.target.value)} />
          <p className="hint">Note liée au chapitre {draft.chapter} et à l’extrait cité.</p>
          <div className="button-row">
            <button className="primary-button" onClick={prepare} disabled={busy || !text.trim()}>Relire avant d’enregistrer</button>
            <button className="text-button" onClick={onClose}>Annuler</button>
          </div>
        </>
      )}
    </Dialog>
  )
}
