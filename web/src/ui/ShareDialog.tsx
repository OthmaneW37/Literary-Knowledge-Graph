import { useState } from 'react'
import { api, type Book } from '../api'
import { Dialog } from './Dialog'

export function ShareDialog({ book, onShared, onClose }: { book: Book; onShared: () => Promise<void>; onClose: () => void }) {
  const [name, setName] = useState('')
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const share = async () => {
    setBusy(true); setMessage('')
    try {
      await api.shareBook(book.id, name.trim())
      setMessage(`${name.trim()} peut maintenant lire ce livre.`)
      setName('')
      await onShared()
    } catch (e) {
      setMessage((e as Error).message)
    } finally {
      setBusy(false)
    }
  }
  return (
    <Dialog title={`Partager « ${book.title} »`} onClose={onClose}>
      {!book.is_owner ? (
        <p>Ce livre est confidentiel. Il a été partagé avec vous : seul son propriétaire peut y inviter d’autres personnes.</p>
      ) : (
        <>
          <p>Ce livre est confidentiel. {book.shared_with?.length ? `Il est partagé avec ${book.shared_with.join(', ')}.` : 'Vous êtes la seule personne à pouvoir l’ouvrir.'}</p>
          <form className="inline-form" onSubmit={e => { e.preventDefault(); share() }}>
            <label className="field-label" htmlFor="share-name">Nom d’utilisateur de la personne à inviter</label>
            <input id="share-name" autoComplete="off" value={name} onChange={e => setName(e.target.value)} />
            <button className="primary-button" disabled={busy || name.trim().length < 3}>Partager</button>
          </form>
          <p className="hint" role="status">{message}</p>
        </>
      )}
    </Dialog>
  )
}
