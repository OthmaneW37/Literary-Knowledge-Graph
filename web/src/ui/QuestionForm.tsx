import type { Book } from '../api'
import { exportConversation } from './conversationExport'
import type { AskOptions, Conversation } from './useConversation'

/** Reader-facing names for the modes understood by the API. */
const MODES: [string, string][] = [
  ['Ask', 'Répondre à la question'],
  ['Explain', 'Expliquer'],
  ['Analyze', 'Analyser'],
  ['Summarize', 'Résumer'],
  ['Characters', 'Parler des personnages'],
  ['Quotes / Search', 'Trouver des citations'],
  ['Compare', 'Comparer'],
]
const MAX_IMAGE = 10 * 1024 * 1024
const MAX_COMPARED = 9

export function QuestionForm({ conversation, options, onOptions, others, comparedIds, onCompare, apiHost, blocked, keywordOnly }: {
  conversation: Conversation
  options: AskOptions
  onOptions: (options: AskOptions) => void
  others: Book[]
  comparedIds: string[]
  onCompare: (ids: string[]) => void
  apiHost: string | null
  blocked: boolean
  keywordOnly: boolean
}) {
  const { draft, setDraft, image, setImage, loading, error, setError, messages, conversationId } = conversation
  const ready = !!draft.trim() && !loading && !blocked
  const send = () => { if (ready) conversation.ask(draft, options) }

  const pickImage = (file: File | undefined) => {
    if (!file) return
    if (file.size > MAX_IMAGE) { setError('L’image doit faire 10 Mo au maximum.'); return }
    const reader = new FileReader()
    reader.onload = () => setImage({ file, preview: String(reader.result || '') })
    reader.readAsDataURL(file)
  }

  return (
    <form className="question-form" onSubmit={e => { e.preventDefault(); send() }}>
      {error && <div className="notice notice--error" role="alert"><p>{error}</p><button type="button" onClick={() => setError('')} aria-label="Fermer le message">×</button></div>}
      {apiHost && (
        <p className="api-warning">
          Les réponses sont écrites par un service en ligne ({apiHost}) : des extraits du livre quittent votre ordinateur. <a href="#/reglages">Changer</a>
        </p>
      )}
      {image && (
        <div className="image-preview">
          <img src={image.preview} alt="Aperçu de l’image jointe" />
          <span>{image.file.name}</span>
          <button type="button" className="text-button" onClick={() => setImage(null)}>Retirer</button>
        </div>
      )}
      <label className="visually-hidden" htmlFor="question">Votre question</label>
      <textarea
        id="question"
        rows={2}
        maxLength={4000}
        value={draft}
        onChange={e => setDraft(e.target.value)}
        onKeyDown={e => { if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); send() } }}
        placeholder={blocked ? 'Les questions sont indisponibles pour le moment.' : 'Posez votre question sur le livre…'}
        disabled={blocked}
      />
      <div className="question-actions">
        <label className={`file-button ${blocked ? 'is-disabled' : ''}`}>
          Joindre une image
          <input type="file" accept="image/jpeg,image/png,image/webp" disabled={blocked} onChange={e => { pickImage(e.target.files?.[0]); e.target.value = '' }} />
        </label>
        <details className="question-options">
          <summary>Options</summary>
          <div className="options-panel">
            <div className="field">
              <label htmlFor="answer-mode">Type de réponse</label>
              <select id="answer-mode" value={options.mode} onChange={e => onOptions({ ...options, mode: e.target.value })}>
                {MODES.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
              </select>
            </div>
            <div className="field">
              <label htmlFor="answer-depth">Extraits du livre utilisés</label>
              <select id="answer-depth" value={options.topK} onChange={e => onOptions({ ...options, topK: Number(e.target.value) })}>
                {[3, 4, 5, 6, 7, 8].map(count => <option key={count} value={count}>{count} extraits</option>)}
              </select>
            </div>
            {others.length > 0 && (
              <fieldset disabled={loading}>
                <legend>Comparer avec d’autres livres</legend>
                <p className="hint">Changer ce choix ouvre une nouvelle conversation.</p>
                {others.map(book => {
                  const checked = comparedIds.includes(book.id)
                  return (
                    <label key={book.id} className="check">
                      <input
                        type="checkbox"
                        checked={checked}
                        disabled={!checked && comparedIds.length >= MAX_COMPARED}
                        onChange={() => onCompare(checked ? comparedIds.filter(id => id !== book.id) : [...comparedIds, book.id])}
                      />
                      {book.title}
                    </label>
                  )
                })}
              </fieldset>
            )}
            <div className="button-row">
              <button type="button" className="secondary-button" disabled={!messages.length} onClick={() => exportConversation(messages)}>Exporter la conversation</button>
              <button type="button" className="text-button" disabled={!conversationId || loading} onClick={conversation.archive}>Archiver la conversation</button>
            </div>
          </div>
        </details>
        <button className="primary-button send" type="submit" disabled={!ready}>Envoyer</button>
      </div>
      {keywordOnly && <p className="hint">La recherche se fait par mots exacts pour le moment : reprenez de préférence les mots du livre.</p>}
    </form>
  )
}
