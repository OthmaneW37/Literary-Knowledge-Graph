import type { ReactNode } from 'react'
import type { Health } from '../api'

export function Notice({ kind, onClose, children }: { kind: 'error' | 'done'; onClose: () => void; children: ReactNode }) {
  return (
    <div className={`notice ${kind === 'error' ? 'notice--error' : 'notice--success'}`} role={kind === 'error' ? 'alert' : 'status'}>
      <p>{children}</p>
      <button onClick={onClose} aria-label="Fermer le message">×</button>
    </div>
  )
}

/** Says what does not work before the reader finds out by asking. */
export function ServiceBanner({ health, checked, blocked, onRetry }: { health: Health | null; checked: boolean; blocked: boolean; onRetry: () => void }) {
  if (!checked) return null
  const offline = !health?.ok
  const message = health?.model_message || (blocked ? 'Le modèle qui écrit les réponses n’est pas disponible.' : '')
  if (!offline && !message) return null
  return (
    <div className={`service-banner ${offline || blocked ? 'service-banner--blocking' : ''}`} role={offline || blocked ? 'alert' : 'status'}>
      <div>
        <strong>{offline ? 'L’application ne répond pas pour le moment.' : blocked ? 'Les questions sont indisponibles pour le moment.' : 'À savoir'}</strong>
        <p>
          {offline ? 'Vérifiez que le serveur est démarré, puis réessayez.' : message}
          {!offline && blocked && ' Vous pouvez toujours lire vos livres et y faire une recherche.'}
        </p>
      </div>
      <button className="secondary-button" onClick={onRetry}>Vérifier à nouveau</button>
    </div>
  )
}
