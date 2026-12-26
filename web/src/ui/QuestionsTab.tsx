import { useEffect, useRef, useState } from 'react'
import type { Book, Message } from '../api'
import { AnnotationDialog, type AnnotationDraft } from './AnnotationDialog'
import { MessageView } from './MessageView'
import { QuestionForm } from './QuestionForm'
import { SavedNotes } from './SavedNotes'
import type { AskOptions, Conversation } from './useConversation'

const EXAMPLES = [
  'Que se passe-t-il au début du livre\u00A0?',
  'Quels sont les thèmes principaux\u00A0?',
  'Quels sont les liens entre les personnages\u00A0?',
]

const dateOf = (value: string) => {
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? '' : ` (${date.toLocaleString('fr-FR', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })})`
}

export function QuestionsTab({ book, others, comparedIds, onCompare, conversation, limit, apiHost, blocked, keywordOnly, onCharacters, onNotice }: {
  book: Book
  others: Book[]
  comparedIds: string[]
  onCompare: (ids: string[]) => void
  conversation: Conversation
  limit: number | null
  apiHost: string | null
  blocked: boolean
  keywordOnly: boolean
  onCharacters: () => void
  onNotice: (message: string) => void
}) {
  const { messages, loading, saved, conversationId } = conversation
  const [options, setOptions] = useState<AskOptions>({ mode: 'Ask', topK: 4 })
  const [draft, setDraft] = useState<AnnotationDraft | null>(null)
  const [notesVersion, setNotesVersion] = useState(0)
  const end = useRef<HTMLDivElement>(null)
  const wasLoading = useRef(loading)

  // Follows a question being asked; an old conversation being opened stays at its beginning.
  useEffect(() => {
    if (loading || wasLoading.current) end.current?.scrollIntoView({ behavior: 'smooth', block: loading ? 'end' : 'start' })
    wasLoading.current = loading
  }, [loading])

  const annotate = (message: Message) => {
    const citation = message.citations?.[0]
    if (citation) setDraft({ work_id: citation.work_id, chapter: Number(citation.chapter) || 1, text: message.content, evidence_ids: [citation.chunk_id] })
  }

  return (
    <section className="questions" aria-label="Questions">
      {(saved.length > 0 || messages.length > 0) && (
        <div className="conversation-bar">
          <label htmlFor="conversation-choice" className="conversation-label">Conversation</label>
          <select id="conversation-choice" value={conversationId ?? ''} disabled={loading} onChange={e => e.target.value ? conversation.load(e.target.value) : conversation.start()}>
            <option value="">{messages.length && !conversationId ? 'En cours' : 'Nouvelle conversation'}</option>
            {conversationId && !saved.some(item => item.id === conversationId) && <option value={conversationId}>En cours</option>}
            {saved.map(item => <option key={item.id} value={item.id}>{item.title}{dateOf(item.updated_at)}</option>)}
          </select>
          {messages.length > 0 && <button className="text-button" onClick={conversation.start}>Nouvelle conversation</button>}
        </div>
      )}

      <div className="conversation" aria-live="polite">
        {!messages.length && !loading && (
          <div className="question-start">
            <h2>Que voulez-vous savoir ?</h2>
            <p>Chaque réponse montre les extraits du livre sur lesquels elle s’appuie.</p>
            <ul className="examples">
              {EXAMPLES.map(question => (
                <li key={question}><button disabled={blocked} onClick={() => conversation.ask(question, options)}>{question}</button></li>
              ))}
            </ul>
          </div>
        )}
        {messages.map((message, index) => {
          const last = index === messages.length - 1
          return (
            <div key={index} className="message-anchor" ref={last && !loading ? end : undefined}>
              <MessageView
                message={message}
                onCharacters={onCharacters}
                onAnnotate={() => annotate(message)}
                onRetry={last && !loading ? () => conversation.retry(options) : undefined}
              />
            </div>
          )
        })}
        {loading && (
          <div className="thinking" ref={end} role="status">
            <span className="loader" />
            <div>
              <strong>Recherche dans le livre…</strong>
              <small>La réponse peut prendre une minute.</small>
            </div>
          </div>
        )}
      </div>

      <QuestionForm
        conversation={conversation}
        options={options}
        onOptions={setOptions}
        others={others}
        comparedIds={comparedIds}
        onCompare={onCompare}
        apiHost={apiHost}
        blocked={blocked}
        keywordOnly={keywordOnly}
      />

      <SavedNotes workId={book.id} limit={limit} version={notesVersion} />
      {draft && (
        <AnnotationDialog
          draft={draft}
          limit={limit}
          onClose={() => setDraft(null)}
          onSaved={() => { setDraft(null); setNotesVersion(version => version + 1); onNotice('Note enregistrée. Vous la retrouverez sous les questions du livre.') }}
        />
      )}
    </section>
  )
}
