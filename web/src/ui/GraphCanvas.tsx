import { useEffect, useMemo, useRef, useState } from 'react'
import type { Graph, Edge } from '../api'
import { graphNeighborhood } from './graphFilters'
import { graphLayout, groupRelations, pairKey, wrapName, edgeLabelPositions, type Point } from './graphLayout'

const roman = ['I', 'II', 'III', 'IV', 'V', 'VI', 'VII', 'VIII']

export function GraphCanvas({ graph, query, depth }: { graph: Graph; query: string; depth: number }) {
  const [selection, setSelection] = useState<Edge | null>(null)
  const [focus, setFocus] = useState<string | null>(null)
  const [zoom, setZoom] = useState(1)
  const [showOther, setShowOther] = useState(false)
  const [manual, setManual] = useState<Record<string, Point>>({})
  const dragging = useRef(false)
  const releaseDrag = useRef<() => void>(() => {})

  useEffect(() => () => releaseDrag.current(), [])

  const visible = graphNeighborhood(graph, query, focus, depth, showOther)
  const groups = groupRelations(visible.edges)
  const connected = new Set(visible.edges.flatMap(e => [e.source, e.target]))
  const drawn = visible.nodes.filter(n => connected.has(n.id))
  const isolated = visible.nodes.filter(n => !connected.has(n.id))
  const automatic = useMemo(() => graphLayout(drawn, visible.edges), [graph, query, focus, depth, showOther])
  const positions = { ...automatic, ...manual }
  const labelPositions = edgeLabelPositions(groups, positions)
  const focusedNode = visible.nodes.find(n => n.id === focus)
  const selected = selection && visible.edges.find(e =>
    e.source === selection.source &&
    e.target === selection.target &&
    e.label === selection.label &&
    e.evidence_chunk_id === selection.evidence_chunk_id,
  )
  const selectedGroup = selected ? groups.find(g => pairKey(g[0]) === pairKey(selected)) : null

  const chooseNode = (id: string) => { setFocus(current => current === id ? null : id); setSelection(null) }
  const reset = () => { setZoom(1); setFocus(null); setSelection(null); setManual({}) }

  const startDrag = (event: React.PointerEvent<SVGCircleElement>, id: string) => {
    releaseDrag.current(); dragging.current = false
    const svg = event.currentTarget.ownerSVGElement; if (!svg) return
    const start = { x: event.clientX, y: event.clientY }
    event.currentTarget.setPointerCapture(event.pointerId)
    const move = (e: PointerEvent) => {
      if (Math.hypot(e.clientX - start.x, e.clientY - start.y) < 4 && !dragging.current) return
      dragging.current = true
      const p = svg.createSVGPoint(); p.x = e.clientX; p.y = e.clientY
      const xy = p.matrixTransform(svg.getScreenCTM()?.inverse())
      setManual(current => ({
        ...current,
        [id]: {
          x: Math.max(75, Math.min(845, (xy.x - 460) / zoom + 460)),
          y: Math.max(50, Math.min(480, (xy.y - 285) / zoom + 285)),
        },
      }))
    }
    const end = () => {
      window.removeEventListener('pointermove', move)
      window.removeEventListener('pointerup', end)
      window.removeEventListener('pointercancel', end)
    }
    releaseDrag.current = end
    window.addEventListener('pointermove', move)
    window.addEventListener('pointerup', end)
    window.addEventListener('pointercancel', end)
  }

  if (!graph.nodes.length) {
    return (
      <div className="graph-empty">
        <h2>La planche attend son premier dépouillement.</h2>
        <p>Lancez le dépouillement des passages accessibles pour tracer les médaillons des personnages et leurs liaisons.</p>
      </div>
    )
  }

  return (
    <div className="graph-workspace">
      <div className="graph-canvas-wrap">
        <div className="graph-canvas-meta">
          <span><i className="legend-dot" />Personnage</span>
          <span><i className="legend-dot legend-group" />Groupe / Famille</span>
          {showOther && <span><i className="legend-dot legend-other" />Lieu / Motif</span>}
          <span className="graph-count">
            {visible.nodes.filter(n => n.kind === 'character').length} personnages
            {visible.nodes.some(n => n.kind === 'group') ? ` · ${visible.nodes.filter(n => n.kind === 'group').length} groupe(s)` : ''}
            {' · '}{groups.length} {groups.length > 1 ? 'liaisons' : 'liaison'}
          </span>
        </div>

        <div className="graph-view-options">
          <label>
            <input
              type="checkbox"
              checked={showOther}
              onChange={e => { setShowOther(e.target.checked); setFocus(null); setSelection(null) }}
            />
            Inclure lieux, motifs et événements sur la planche
          </label>
          {focus && <button className="text-button" onClick={reset}>Réinitialiser le cadrage</button>}
        </div>

        {!!drawn.length && (
          <div className="graph-scroll" tabIndex={0} aria-label="Planche du graphe, défilement horizontal possible">
            <svg className="relation-graph" viewBox="0 0 920 560" role="group" aria-label="Planche interactive des relations entre personnages">
              <defs>
                <pattern id="bristol-dots" width="16" height="16" patternUnits="userSpaceOnUse">
                  <circle cx="2" cy="2" r="0.95" fill="rgba(22, 20, 18, 0.13)" />
                </pattern>
                <marker id="graph-arrow" markerWidth="9" markerHeight="9" refX="8" refY="4.5" orient="auto">
                  <path d="M0.5 1L8 4.5L0.5 8Z" fill="#161412" />
                </marker>
                <marker id="graph-arrow-active" markerWidth="9" markerHeight="9" refX="8" refY="4.5" orient="auto">
                  <path d="M0.5 1L8 4.5L0.5 8Z" fill="#9E2424" />
                </marker>
              </defs>

              {/* Fond papier Bristol tramé + double cadre de planche BD */}
              <rect x="0" y="0" width="920" height="560" fill="url(#bristol-dots)" />
              <rect x="8" y="8" width="904" height="544" fill="none" stroke="#161412" strokeWidth="1.5" />
              <rect x="12" y="12" width="896" height="536" fill="none" stroke="#C8BCA4" strokeWidth="0.8" />

              <g transform={`translate(${460 - 460 * zoom} ${285 - 285 * zoom}) scale(${zoom})`}>
                {groups.map(items => {
                  const edge = items[0], a = positions[edge.source], b = positions[edge.target]
                  if (!a || !b) return null
                  const active = !!selected && pairKey(selected) === pairKey(edge)
                  const distance = Math.max(Math.hypot(b.x - a.x, b.y - a.y), 1)
                  const dx = (b.x - a.x) / distance, dy = (b.y - a.y) / distance
                  const center = labelPositions[pairKey(edge)]
                  const label = edge.label.replaceAll('_', ' ')
                  const lines = wrapName(label, 24)
                  const width = Math.max(...lines.map(l => l.length)) * 6.4 + 16
                  const boxHeight = lines.length * 15 + 7
                  return (
                    <g
                      key={pairKey(edge)}
                      className={`graph-edge${active ? ' graph-edge--selected' : ''}${groups.length <= 16 ? ' graph-edge--readable' : ''}`}
                      role="button"
                      tabIndex={0}
                      aria-label={`${edge.source_label} ${label} ${edge.target_label}`}
                      onClick={() => setSelection(edge)}
                      onKeyDown={e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); setSelection(edge) } }}
                    >
                      <title>{edge.source_label} {label} {edge.target_label} · {items.length} relation(s)</title>
                      <line
                        x1={a.x + dx * 27}
                        y1={a.y + dy * 27}
                        x2={b.x - dx * 30}
                        y2={b.y - dy * 30}
                        className={`edge-line${active ? ' edge-line--active' : ''}`}
                        markerEnd={active ? 'url(#graph-arrow-active)' : 'url(#graph-arrow)'}
                      />
                      <line x1={a.x} y1={a.y} x2={b.x} y2={b.y} className="edge-hit" />
                      {/* Ombre franche et cartouche rectangulaire BD */}
                      <rect
                        x={center.x - width / 2 + 2}
                        y={center.y - 12 + 2}
                        width={width}
                        height={boxHeight}
                        fill="#161412"
                        className="edge-label-bg"
                      />
                      <rect
                        x={center.x - width / 2}
                        y={center.y - 12}
                        width={width}
                        height={boxHeight}
                        rx="0"
                        className="edge-label-bg"
                      />
                      <text x={center.x} y={center.y + 3} className="edge-label">
                        {lines.map((line, i) => <tspan key={i} x={center.x} dy={i ? 16 : 0}>{line}</tspan>)}
                      </text>
                    </g>
                  )
                })}

                {drawn.map(node => {
                  const p = positions[node.id]
                  const active = focus === node.id
                  const radius = active ? 26 : 23
                  const fill = active
                    ? '#F1D683'
                    : node.kind === 'group'
                      ? '#F1D683'
                      : node.kind === 'character'
                        ? '#FAF6EC'
                        : '#E6EEF3'
                  const initial = (node.label.trim()[0] || '?').toUpperCase()
                  return (
                    <g
                      key={node.id}
                      className="graph-node"
                      role="button"
                      tabIndex={0}
                      aria-label={`${node.kind === 'group' ? 'Groupe' : 'Personnage'} : ${node.label}`}
                      onKeyDown={e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); chooseNode(node.id) } }}
                      onClick={() => { if (!dragging.current) chooseNode(node.id); dragging.current = false }}
                    >
                      <title>{node.label}</title>
                      <circle cx={p.x + 3} cy={p.y + 3} r={radius} className="node-shadow" />
                      <circle
                        cx={p.x}
                        cy={p.y}
                        r={radius}
                        fill={fill}
                        className={`node-orb${active ? ' node-orb--active' : ''}`}
                        onPointerDown={e => startDrag(e, node.id)}
                      />
                      <circle cx={p.x} cy={p.y} r={radius - 4} className="node-inner-ring" />
                      <text x={p.x} y={p.y} className="node-initial">{initial}</text>
                      <text x={p.x} y={p.y + 43} textAnchor="middle" className="node-name">
                        {wrapName(node.label).map((line, i) => <tspan key={i} x={p.x} dy={i ? 17 : 0}>{line}</tspan>)}
                      </text>
                    </g>
                  )
                })}
              </g>
            </svg>
          </div>
        )}

        {!!drawn.length && <p className="graph-scroll-hint">↔ Faites glisser la planche horizontalement pour parcourir tous les médaillons.</p>}
        {!visible.nodes.length && <p className="graph-no-results">Aucune figure ne correspond à ce filtre.</p>}

        {!!isolated.length && (
          <div className="graph-isolated">
            <span>FIGURES REPÉRÉES SANS LIAISON TRACÉE ({isolated.length})</span>
            <div>
              {isolated.map(n => (
                <button key={n.id} onClick={() => chooseNode(n.id)} aria-pressed={focus === n.id}>
                  {n.label}
                </button>
              ))}
            </div>
          </div>
        )}

        <div className="graph-bottom">
          <p className="graph-hint">Cliquez sur un cartouche de liaison pour lire l’extrait source, ou déplacez un médaillon à la souris.</p>
          <div className="graph-zoom">
            <button onClick={() => setZoom(z => Math.min(1.6, z + 0.12))} aria-label="Zoom avant">＋</button>
            <button onClick={() => setZoom(z => Math.max(0.7, z - 0.12))} aria-label="Zoom arrière">−</button>
            <button onClick={reset}>Cadrer</button>
          </div>
        </div>
      </div>

      <aside className="graph-evidence">
        <div className="page-kicker">CARNET DE PREUVES</div>
        {selected ? (
          <>
            <div className="relation-title">
              <span>{selected.source_label}</span>
              <small>{selected.label}</small>
              <span>{selected.target_label}</span>
            </div>
            {(selectedGroup?.length || 0) > 1 && (
              <div className="relation-options">
                <p>Autres liaisons attestées pour ce duo :</p>
                {selectedGroup?.map((edge, i) => (
                  <button key={i} className="text-button" aria-pressed={edge === selected} onClick={() => setSelection(edge)}>
                    {roman[i] || i + 1}. {edge.label}
                  </button>
                ))}
              </div>
            )}
            <blockquote>{selected.evidence}</blockquote>
            <div className="evidence-citation">Réf. feuillet : {selected.evidence_chunk_id}</div>
          </>
        ) : focusedNode ? (
          <>
            <h3>{focusedNode.label}</h3>
            {!!focusedNode.aliases?.length && (
              <div className="character-aliases">
                <span>Appellations relevées</span>
                <p>{focusedNode.aliases.join(' · ')}</p>
              </div>
            )}
            <div className="character-connections">
              {groups
                .filter(items => items[0].source === focusedNode.id || items[0].target === focusedNode.id)
                .map(items => {
                  const edge = items[0]
                  return (
                    <button key={pairKey(edge)} onClick={() => setSelection(edge)}>
                      {edge.source_label} <em>[{edge.label}]</em> {edge.target_label}
                    </button>
                  )
                })}
            </div>
            <h4>Apparitions dans le texte</h4>
            {focusedNode.mentions?.map(m => (
              <details key={m.chunk_id}>
                <summary>{m.citation_label}</summary>
                <blockquote>{m.text}</blockquote>
              </details>
            ))}
          </>
        ) : (
          <div className="graph-reading-key">
            <h3>Légende de la planche</h3>
            <p>La flèche à l’encre oriente la relation du premier personnage vers le second.</p>
            <p>Les variantes de noms et surnoms sont fondues sous un même médaillon lorsque le texte permet de les relier.</p>
            <h4>Index de la distribution</h4>
            <div className="graph-cast-index">
              {visible.nodes.filter(n => connected.has(n.id)).map(n => (
                <button key={n.id} onClick={() => chooseNode(n.id)}>
                  <span>{n.label}</span>
                  <span>→</span>
                </button>
              ))}
            </div>
            {!!graph.identities?.unresolved_mentions && (
              <small>
                {graph.identities.unresolved_mentions} mentions ambiguës ont été écartées afin de ne pas créer de doublons fictifs.
              </small>
            )}
          </div>
        )}
      </aside>
    </div>
  )
}
