import { useState } from 'react'
import { api } from '../api'

export function LoginPage({ registrationOpen, onLogin }: { registrationOpen: boolean; onLogin: (token: string) => void }) {
  const [creating, setCreating] = useState(false)
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const submit = async () => {
    setError(''); setBusy(true)
    try {
      if (creating) await api.register(username, password)
      onLogin((await api.login(username, password)).access_token)
    } catch (e) {
      setError((e as Error).message)
      setBusy(false)
    }
  }

  return (
    <main className="login-page">
      <form className="login-card" onSubmit={e => { e.preventDefault(); submit() }}>
        <p className="brand">NarrativeLens</p>
        <h1>{creating ? 'Créer un compte' : 'Se connecter'}</h1>
        <p>Posez des questions sur vos livres, sans qu’on vous révèle la suite.</p>
        {error && <div className="notice notice--error" role="alert"><p>{error}</p></div>}
        <label className="field-label" htmlFor="auth-user">Nom d’utilisateur</label>
        <input id="auth-user" autoComplete="username" autoFocus required value={username} onChange={e => setUsername(e.target.value)} />
        <label className="field-label" htmlFor="auth-password">Mot de passe</label>
        <input id="auth-password" type="password" autoComplete={creating ? 'new-password' : 'current-password'} required value={password} onChange={e => setPassword(e.target.value)} />
        {creating && <p className="hint">12 caractères au minimum. Le premier compte créé devient administrateur et pourra ouvrir des accès aux autres.</p>}
        <button className="primary-button" type="submit" disabled={busy}>{busy ? 'Un instant…' : creating ? 'Créer le compte' : 'Se connecter'}</button>
        {registrationOpen || creating ? (
          <button className="text-button" type="button" onClick={() => { setCreating(!creating); setError('') }}>
            {creating ? 'J’ai déjà un compte' : 'Créer un compte'}
          </button>
        ) : (
          <p className="hint">Pas encore de compte ? Demandez-le à votre administrateur.</p>
        )}
      </form>
    </main>
  )
}
