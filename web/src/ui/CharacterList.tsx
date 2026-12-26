import { useMemo, useState } from 'react'
import type { Graph } from '../api'

const plural = (count: number, one: string, many: string) => `${count} ${count > 1 ? many : one}`

export function CharacterList({ graph, query }: { graph: Graph; query: string }) {
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const places = useMemo(() => new Map(graph.nodes.flatMap(node => node.mentions || []).map(mention => [mention.chunk_id, mention.citation_label])), [graph])
  const term = query.trim().toLocaleLowerCase()
  const relationsOf = (id: string) => graph.edges.filter(edge => edge.source === id || edge.target === id)
  const characters = graph.nodes
    .filter(node => (node.kind === 'character' || node.kind === 'group') && [node.label, ...(node.aliases || [])].some(label => label.toLocaleLowerCase().includes(term)))
    .sort((a, b) => (b.mentions?.length || 0) - (a.mentions?.length || 0))
  const person = characters.find(node => node.id === selectedId) || characters[0]
  if (!person) return <p className="empty-line">Aucun personnage ne porte ce nom.</p>
  const relations = relationsOf(person.id)

  return (
    <div className="character-layout">
      <ul className="character-list">
        {characters.map(item => (
          <li key={item.id}>
            <button aria-pressed={item.id === person.id} onClick={() => setSelectedId(item.id)}>
              <strong>{item.label}</strong>
              <small>{plural(relationsOf(item.id).length, 'lien', 'liens')}, {plural(item.mentions?.length || 0, 'extrait', 'extraits')}</small>
            </button>
          </li>
        ))}
      </ul>
      <section className="character-detail" aria-live="polite">
        <h2>{person.label}</h2>
        {!!person.aliases?.length && <p>Aussi appelé : {person.aliases.join(', ')}</p>}
        <h3>Liens</h3>
        {!relations.length && <p>Aucun lien repéré pour le moment.</p>}
        {relations.map((edge, index) => (
          <details key={index}>
            <summary>{edge.source_label || edge.source} <em>{edge.label}</em> {edge.target_label || edge.target}</summary>
            <blockquote>{edge.evidence}</blockquote>
            {places.has(edge.evidence_chunk_id) && <small>{places.get(edge.evidence_chunk_id)}</small>}
          </details>
        ))}
        {!!person.mentions?.length && <h3>Extraits où ce personnage apparaît</h3>}
        {person.mentions?.map(mention => (
          <details key={mention.chunk_id}>
            <summary>{mention.citation_label}</summary>
            <blockquote>{mention.text}</blockquote>
          </details>
        ))}
      </section>
    </div>
  )
}
