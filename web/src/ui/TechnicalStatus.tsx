import { useState } from 'react'
import { api, type Book, type Health, type Library } from '../api'

const MAX_BOOKS_PER_CALL = 10

export function TechnicalStatus({ library, books, health, onCheck }: { library: Library; books: Book[]; health: Health | null; onCheck: () => Promise<Health> }) {
  const [busy, setBusy] = useState('')
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const run = async (name: string, work: () => Promise<string>) => {
    setBusy(name); setMessage(''); setError('')
    try { setMessage(await work()) } catch (e) { setError((e as Error).message) } finally { setBusy('') }
  }
  const sync = async () => {
    let synced = 0
    for (let start = 0; start < books.length; start += MAX_BOOKS_PER_CALL) {
      synced += (await api.syncGraph({ work_ids: books.slice(start, start + MAX_BOOKS_PER_CALL).map(book => book.id) })).synced
    }
    return `${synced} relations envoyées à Neo4j.`
  }
  const progress = health?.semantic_progress
  const trainedModels = health?.trained_models ?? []
  const services: [string, boolean, string][] = health ? [
    ['Ollama (modèles locaux)', health.ollama, health.ollama ? 'En service' : 'Ne répond pas'],
    [`Modèle des réponses${library.model ? ` (${library.model})` : ''}`, health.model_available ?? health.ollama, health.model_available === false ? health.model_message || 'Indisponible' : health.ollama ? 'Disponible' : 'Indisponible tant qu’Ollama ne répond pas'],
    [`Recherche par sens${library.embedding_model ? ` (${library.embedding_model})` : ''}`, !!health.semantic, health.semantic ? 'Active' : 'Inactive : la recherche se fait par mots exacts (BM25)'],
    ['Neo4j (facultatif)', health.neo4j, health.neo4j ? 'Connecté' : 'Non connecté : les personnages sont gardés dans un fichier local'],
  ] : []

  return (
    <section className="technical-page">
      <h1>État technique</h1>
      {error && <div className="notice notice--error" role="alert"><p>{error}</p></div>}
      {message && <div className="notice notice--success" role="status"><p>{message}</p></div>}

      <h2>Services</h2>
      {!health && <p>L’état des services n’a pas pu être lu.</p>}
      <dl className="services">
        {services.map(([name, ok, text]) => (
          <div key={name}><dt>{name}</dt><dd className={ok ? 'is-ok' : 'is-off'}>{text}</dd></div>
        ))}
        {progress && <div><dt>Passages analysés par sens (embeddings)</dt><dd>{progress.embedded.toLocaleString('fr-FR')} sur {progress.total.toLocaleString('fr-FR')}</dd></div>}
        {!!health?.installed_models?.length && <div><dt>Modèles installés dans Ollama</dt><dd>{health.installed_models.join(', ')}</dd></div>}
        {health?.api && <div><dt>Service en ligne configuré</dt><dd>{health.api.model} ({health.api.host})</dd></div>}
      </dl>
      <div className="button-row">
        <button className="secondary-button" disabled={!!busy} onClick={() => run('check', async () => { await onCheck(); return 'État des services mis à jour.' })}>{busy === 'check' ? 'Vérification…' : 'Vérifier les services'}</button>
        <button className="secondary-button" disabled={!!busy} onClick={() => run('embed', async () => { const done = await api.embeddings(); await onCheck(); return `${done.count.toLocaleString('fr-FR')} passages analysés avec ${done.embedding_model}.` })}>{busy === 'embed' ? 'Calcul en cours…' : 'Calculer ou réparer les embeddings'}</button>
        <button className="secondary-button" disabled={!!busy || !books.length || !health?.neo4j} onClick={() => run('sync', sync)}>{busy === 'sync' ? 'Envoi en cours…' : 'Synchroniser avec Neo4j'}</button>
      </div>

      <h2>Modèles locaux réentraînés</h2>
      {trainedModels.length ? (
        <dl className="services">
          {trainedModels.map(model => {
            const statusClass = model.active ? 'is-ok' : model.available ? 'is-idle' : 'is-off'
            const statusLabel = model.active ? 'Actif' : model.available ? 'Installé (inactif)' : 'Non entraîné'
            const metrics = Object.entries(model.metrics || {})
            return (
              <div key={model.id}>
                <dt>
                  <strong>{model.name}</strong>
                  <span className="service-meta">Base : {model.base_model}</span>
                </dt>
                <dd className={statusClass}>
                  <span>{statusLabel}</span>
                  {model.examples != null && (
                    <span className="service-meta">
                      {model.examples.toLocaleString('fr-FR')} {model.examples > 1 ? 'exemples d’entraînement' : 'exemple d’entraînement'}
                    </span>
                  )}
                  {!!metrics.length && (
                    <span className="service-meta">
                      {metrics
                        .map(([key, value]) => `${key} : ${typeof value === 'number' ? value.toLocaleString('fr-FR') : value}`)
                        .join(' · ')}
                    </span>
                  )}
                </dd>
              </div>
            )
          })}
        </dl>
      ) : (
        <p>Aucun modèle local réentraîné n’est déclaré par le serveur pour le moment.</p>
      )}

      <h2>Livres analysés</h2>
      {books.length ? (
        <table className="plain-table">
          <thead><tr><th scope="col">Livre</th><th scope="col">Passages</th><th scope="col">Chapitres</th></tr></thead>
          <tbody>{books.map(book => <tr key={book.id}><td>{book.title}</td><td>{book.passage_count.toLocaleString('fr-FR')}</td><td>{book.chapters.length}</td></tr>)}</tbody>
        </table>
      ) : <p>Aucun livre.</p>}

      <h2>Vos données</h2>
      <p>Avec le modèle local, les textes, les conversations et les notes restent sur ce serveur. Seules les recherches de livres interrogent Project Gutenberg, Wikisource et Open Library.</p>
    </section>
  )
}
