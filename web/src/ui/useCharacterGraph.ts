import { useEffect, useRef, useState } from 'react'
import { api, type Graph } from '../api'

const EMPTY: Graph = { nodes: [], edges: [] }

/** Characters found up to `limit`, and the passage-by-passage search that finds more. */
export function useCharacterGraph(workIds: string[], limit: number | null, visible: boolean) {
  const scope = `${workIds.join('|')}:${limit}`
  const scopeRef = useRef(scope)
  scopeRef.current = scope
  const graphRun = useRef<string | null>(null)
  const stopGraph = useRef(false)
  const [graph, setGraph] = useState<Graph>(EMPTY)
  const [loading, setLoading] = useState(false)
  const [building, setBuilding] = useState(false)
  const [stopping, setStopping] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    setGraph(EMPTY); setError('')
    return () => { stopGraph.current = true }
  }, [scope])

  useEffect(() => {
    if (!visible) return
    let active = true
    setLoading(true)
    api.graph(workIds, limit)
      .then(data => { if (active && graphRun.current !== scope) setGraph(data) })
      .catch(e => { if (active) setError((e as Error).message) })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [scope, visible])

  const build = async () => {
    if (graphRun.current) return
    graphRun.current = scope; stopGraph.current = false
    setBuilding(true); setStopping(false); setError('')
    const requestScope = scope
    try {
      while (!stopGraph.current && scopeRef.current === requestScope) {
        const result = await api.buildGraph({ work_ids: workIds, limit: 1, max_chapter: limit })
        if (scopeRef.current !== requestScope) break
        setGraph(result)
        if (result.remaining === 0 && !result.identities?.remaining) break
      }
    } catch (e) {
      if (scopeRef.current === requestScope) setError((e as Error).message)
    } finally {
      graphRun.current = null
      setBuilding(false); setStopping(false)
    }
  }
  const stop = () => { stopGraph.current = true; setStopping(true) }
  return { scope, graph, loading, building, stopping, error, setError, build, stop }
}

export type CharacterGraph = ReturnType<typeof useCharacterGraph>
