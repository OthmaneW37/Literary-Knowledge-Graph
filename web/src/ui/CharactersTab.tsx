import { useState } from 'react'
import { CharacterList } from './CharacterList'
import { GraphCanvas } from './GraphCanvas'
import type { CharacterGraph } from './useCharacterGraph'

const VIEWS = [['schema', 'Schéma'], ['liste', 'Liste']]

export function CharactersTab({ characters, limit, blocked, view, onView }: {
  characters: CharacterGraph
  limit: number | null
  blocked: boolean
  view?: string
  onView: (view: string) => void
}) {
  const { graph, loading, building, stopping, error, build, stop } = characters
  const [query, setQuery] = useState('')
  const [depth, setDepth] = useState(1)
  // The diagram needs width: phones start with the list.
  const active = view ?? (window.matchMedia('(max-width: 700px)').matches ? 'liste' : 'schema')
  const coverage = graph.coverage
  const complete = coverage?.remaining === 0 && !graph.identities?.remaining
  const empty = !graph.nodes.some(node => node.kind === 'character' || node.kind === 'group')

  return (
    <section className="characters" aria-label="Personnages">
      {error && <div className="notice notice--error" role="alert"><p>{error}</p></div>}
      {coverage && !complete && (
        <div className="character-search">
          <div role="status">
            <strong>{building ? 'Recherche des personnages en cours…' : empty ? 'Les personnages n’ont pas encore été recherchés' : 'La recherche des personnages n’est pas terminée'}</strong>
            <p>
              {coverage.remaining > 0
                ? `${coverage.processed.toLocaleString('fr-FR')} extraits lus sur ${coverage.total.toLocaleString('fr-FR')}${limit !== null ? `, jusqu’au chapitre ${limit}` : ''}. C’est long pour un gros livre : vous pouvez arrêter et reprendre plus tard.`
                : 'Il reste à regrouper les différents noms d’un même personnage.'}
            </p>
            <progress max={coverage.total || 1} value={coverage.processed} aria-label="Extraits lus" />
          </div>
          {building
            ? <button className="secondary-button" disabled={stopping} onClick={stop}>{stopping ? 'Arrêt en cours…' : 'Arrêter'}</button>
            : <button className={empty ? 'primary-button' : 'secondary-button'} disabled={blocked} onClick={build}>{empty ? 'Rechercher les personnages' : 'Continuer la recherche'}</button>}
        </div>
      )}
      {loading && empty ? (
        <p className="loading-line" role="status"><span className="loader" /> Ouverture des personnages…</p>
      ) : empty ? (
        complete && <p className="empty-line">Aucun personnage n’a été repéré dans les chapitres que vous avez lus.</p>
      ) : (
        <>
          <div className="characters-bar">
            <div className="view-switch" role="group" aria-label="Affichage des personnages">
              {VIEWS.map(([id, label]) => <button key={id} aria-pressed={active === id} onClick={() => onView(id)}>{label}</button>)}
            </div>
            <label className="visually-hidden" htmlFor="character-filter">Chercher un personnage</label>
            <input id="character-filter" type="search" value={query} placeholder="Chercher un personnage" onChange={e => setQuery(e.target.value)} />
            {active !== 'liste' && (
              <label className="depth-choice">
                <span>Autour du personnage choisi :</span>
                <select value={depth} onChange={e => setDepth(Number(e.target.value))}>
                  <option value={1}>ses liens directs</option>
                  <option value={2}>et ceux de ses proches</option>
                </select>
              </label>
            )}
          </div>
          {active === 'liste'
            ? <CharacterList key={characters.scope} graph={graph} query={query} />
            : <GraphCanvas key={characters.scope} graph={graph} query={query} depth={depth} />}
          <p className="hint">Les personnages sont repérés automatiquement : il peut en manquer. Chaque lien est accompagné de l’extrait qui le montre.</p>
        </>
      )}
    </section>
  )
}
