import { useState } from 'react'
import type { Message } from '../api'
import { AnswerText, SourceList } from './AnswerView'
import { ProtectedVisual } from './ProtectedMedia'

const BADGES: Record<string, string> = {
  spoiler_guarded: 'Suite du livre cachée',
  premise_rejected: 'Question corrigée',
  quoted: 'Citation exacte',
  fallback: 'Pas de réponse certaine',
  abstained: 'Aucun extrait trouvé',
}

export function MessageView({ message, onCharacters, onAnnotate, onRetry }: {
  message: Message
  onCharacters: () => void
  onAnnotate: () => void
  onRetry?: () => void
}) {
  const [open, setOpen] = useState<number | null>(null)
  if (message.answer_kind === 'model_unavailable') {
    return (
      <div className="outage" role="alert">
        <strong>Panne : votre question n’a pas reçu de réponse</strong>
        <p>{message.content}</p>
        {onRetry && <button className="secondary-button" onClick={onRetry}>Réessayer</button>}
      </div>
    )
  }
  if (message.role === 'user') {
    return (
      <article className="message message--user" aria-label="Votre question">
        {message.image_url && <img className="message-image" src={message.image_url} alt="Image envoyée avec la question" />}
        <div className="message-text">{message.content}</div>
      </article>
    )
  }

  const citations = message.citations || []
  const badge = message.answer_kind && BADGES[message.answer_kind]
  const relations = message.visualization?.edges || []
  const nameOf = (id: string) => message.visualization?.nodes?.find(node => node.id === id)?.label || id
  const observation = message.visual_observation
  return (
    <article className="message message--assistant" aria-label="Réponse">
      {badge && <p><em className={`answer-badge answer-badge--${message.answer_kind}`}>{badge}</em></p>}
      <AnswerText content={message.content} citations={citations} onCite={setOpen} />

      {observation && (
        <section className="visual-observation">
          <strong>Ce qui est visible sur l’image</strong>
          <p>{observation.visual_description}</p>
          {observation.ocr_text && <p>Texte lu sur l’image : {observation.ocr_text}</p>}
          {observation.uncertainties.length > 0 && <p>À vérifier : {observation.uncertainties.join(', ')}</p>}
        </section>
      )}
      {message.visual_note && <p className="visual-note">{message.visual_note}</p>}
      {!!message.visual_citations?.length && (
        <div className="visual-citations">
          <div className="citation-heading">Images trouvées dans le livre</div>
          {message.visual_citations.map(visual => (
            <ProtectedVisual key={visual.visual_id} src={visual.local_url} caption={visual.caption || `Chapitre ${visual.chapter ?? 'inconnu'}${visual.page ? `, page ${visual.page}` : ''}`} />
          ))}
        </div>
      )}

      {relations.length > 0 && (
        <section className="answer-relations">
          <h3>{message.visualization?.title || 'Liens entre les personnages'}</h3>
          <ul>
            {relations.slice(0, 6).map((edge, index) => (
              <li key={index}><strong>{nameOf(edge.source)}</strong> <span>{edge.label}</span> <strong>{nameOf(edge.target)}</strong></li>
            ))}
          </ul>
          <button className="text-button" onClick={onCharacters}>Voir tous les personnages</button>
        </section>
      )}

      {citations.length > 0 && <SourceList citations={citations} open={open} setOpen={setOpen} consulted={message.answer_kind === 'fallback'} />}
      <footer className="message-footer">
        {citations.length > 0 && <button className="text-button" onClick={onAnnotate}>Garder en note</button>}
        {!!message.elapsed_ms && <span>Réponse en {(message.elapsed_ms / 1000).toLocaleString('fr-FR', { maximumFractionDigits: 1 })} s</span>}
      </footer>
    </article>
  )
}
