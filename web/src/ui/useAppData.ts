import { useCallback, useEffect, useRef, useState } from 'react'
import { api, type DiscoveredBook, type Health, type OpenJob } from '../api'
import { jobKey } from './exploreSearch'
import { analysisPercent } from './reading'
import { parseRoute, routeHash, type Route } from './navigation'

/** The page lives in the URL hash, so Back, reload and shared links work. */
export function useRoute() {
  const [hash, setHash] = useState(() => window.location.hash)
  useEffect(() => {
    const update = () => setHash(window.location.hash)
    window.addEventListener('hashchange', update)
    return () => window.removeEventListener('hashchange', update)
  }, [])
  const go = useCallback((route: Route) => { window.location.hash = routeHash(route) }, [])
  return { route: parseRoute(hash), go }
}

/** Service state, asked again while something is broken or a book is being analysed. */
export function useHealth() {
  const [health, setHealth] = useState<Health | null>(null)
  const [checked, setChecked] = useState(false)
  const refresh = useCallback(async () => {
    try {
      const next = await api.health()
      setHealth(next)
      return next
    } finally {
      setChecked(true)
    }
  }, [])
  useEffect(() => { refresh().catch(() => {}) }, [refresh])

  const analysing = analysisPercent(health?.semantic_progress) !== null
  const broken = checked && (!health?.ok || !!health.model_message || health.model_available === false)
  const delay = analysing ? 4000 : broken ? 15000 : 0
  useEffect(() => {
    if (!delay) return
    const timer = window.setInterval(() => refresh().catch(() => {}), delay)
    return () => window.clearInterval(timer)
  }, [delay, refresh])
  return { health, checked, refresh }
}

/** Free books being downloaded, followed until they can be read. */
export function useOpenJobs(onReady: (job: OpenJob) => void, onError: (message: string) => void) {
  const [jobs, setJobs] = useState<Record<string, OpenJob>>({})
  const announced = useRef(new Set<string>())
  const ready = useRef(onReady)
  ready.current = onReady

  const open = (book: DiscoveredBook) => {
    api.openBook(book).then(job => setJobs(current => ({ ...current, [jobKey(job)]: job }))).catch(e => onError((e as Error).message))
  }

  const pending = Object.values(jobs).filter(job => !['done', 'failed'].includes(job.state))
  const pendingRef = useRef(pending)
  pendingRef.current = pending
  useEffect(() => {
    if (!pending.length) return
    const timer = window.setInterval(() => {
      pendingRef.current.forEach(job => api.openJob(job.job_id).then(next => {
        setJobs(current => ({ ...current, [jobKey(next)]: next }))
        if (next.work_id && ['ready', 'done'].includes(next.state) && !announced.current.has(next.job_id)) {
          announced.current.add(next.job_id)
          ready.current(next)
        }
      }).catch(() => {}))
    }, 1500)
    return () => window.clearInterval(timer)
  }, [pending.length > 0])
  return { jobs, open }
}
