import type { Book, Health, Library, ModelBackend } from '../api'
import type { Account } from './App'
import { EvaluationPage } from './Evaluation'
import { TechnicalStatus } from './TechnicalStatus'
import { UsersPage } from './Users'
import type { SettingsSection } from './navigation'

export function SettingsPage({ section, library, books, health, account, backend, shopTools, onBackend, onShopTools, onLogout, onCheck }: {
  section: SettingsSection
  library: Library
  books: Book[]
  health: Health | null
  account: Account | null
  backend: ModelBackend
  shopTools: boolean
  onBackend: (backend: ModelBackend) => void
  onShopTools: (enabled: boolean) => void
  onLogout: () => void
  onCheck: () => Promise<Health>
}) {
  if (section !== 'accueil') {
    return (
      <div className="settings-section">
        <a className="back-link" href="#/reglages">← Réglages</a>
        {section === 'utilisateurs' && account && <UsersPage me={account.username} />}
        {section === 'qualite' && <EvaluationPage books={library.works} />}
        {section === 'technique' && <TechnicalStatus library={library} books={books} health={health} onCheck={onCheck} />}
      </div>
    )
  }
  return (
    <section className="settings-page">
      <h1>Réglages</h1>

      {account && (
        <div className="setting">
          <div>
            <h2>Votre compte</h2>
            <p>Vous êtes connecté sous le nom « {account.username} »{account.role === 'admin' ? ', avec les droits d’administrateur' : ''}.</p>
          </div>
          <button className="secondary-button" onClick={onLogout}>Se déconnecter</button>
        </div>
      )}

      <div className="setting">
        <div>
          <h2>Qui écrit les réponses</h2>
          {health?.api ? (
            <div role="radiogroup" aria-label="Qui écrit les réponses">
              <label className="check">
                <input type="radio" name="backend" checked={backend === 'local'} onChange={() => onBackend('local')} />
                <span><strong>Cet ordinateur</strong> ({library.model || 'modèle local'}). Le texte de vos livres ne sort pas de chez vous.</span>
              </label>
              <label className="check">
                <input type="radio" name="backend" checked={backend === 'api'} onChange={() => onBackend('api')} />
                <span><strong>Un service en ligne</strong> ({health.api.model}, {health.api.host}). Vos questions et des extraits de vos livres lui sont envoyés.</span>
              </label>
              {backend === 'api' && <p className="api-warning">N’utilisez pas le service en ligne pour un texte confidentiel ou inédit.</p>}
            </div>
          ) : (
            <p>Vos réponses sont écrites sur cet ordinateur{library.model ? ` par ${library.model}` : ''}. Le texte de vos livres ne sort pas de chez vous. Aucun service en ligne n’est configuré.</p>
          )}
        </div>
      </div>

      <div className="setting">
        <div>
          <h2 id="shop-tools">Outils libraire</h2>
          <p>Ajoute une entrée « Librairie » dans le menu : conseils aux clients, cartons « Coup de cœur » et suivi de vos lectures.</p>
        </div>
        <label className="switch">
          <input type="checkbox" role="switch" aria-labelledby="shop-tools" checked={shopTools} onChange={e => onShopTools(e.target.checked)} />
          <span aria-hidden="true">{shopTools ? 'Activés' : 'Désactivés'}</span>
        </label>
      </div>

      <nav className="settings-links" aria-label="Autres réglages">
        {account?.role === 'admin' && <a href="#/reglages/utilisateurs"><strong>Utilisateurs</strong><span>Créer des comptes et gérer les accès</span></a>}
        <a href="#/reglages/qualite"><strong>Tests de qualité</strong><span>Vérifier que les réponses sont justes et ne révèlent rien</span></a>
        <a href="#/reglages/technique"><strong>État technique</strong><span>Services, modèles et analyse des textes</span></a>
      </nav>
    </section>
  )
}
