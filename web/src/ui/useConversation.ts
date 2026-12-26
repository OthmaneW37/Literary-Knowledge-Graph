import { useCallback, useEffect, useRef, useState } from 'react'
import { api, type Message } from '../api'
import { answeredHistory, isFailure } from './conversationHistory'

export type AskOptions = { mode: string; topK: number }
export type QuestionImage = { file: File; preview: string }
export type SavedConversation = { id: string; title: string; updated_at: string }

/**
 * One conversation about `workIds`, never past `limit`. Changing either starts afresh:
 * scopeRef and run discard answers that arrive for a previous scope or conversation.
 */
export function useConversation(workIds: string[], limit: number | null, onFailure: () => void) {
  const scope = `${workIds.join('|')}:${limit}`
  const storageKey = `narrativelens:conversation:${scope}`
  const scopeRef = useRef(scope)
  scopeRef.current = scope
  const run = useRef(0)
  const [messages, setMessages] = useState<Message[]>([])
  const [conversationId, setConversationId] = useState<string | null>(null)
  const [saved, setSaved] = useState<SavedConversation[]>([])
  const [draft, setDraft] = useState('')
  const [image, setImage] = useState<QuestionImage | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const reset = useCallback(() => {
    run.current++
    setMessages([]); setConversationId(null); setLoading(false); setError('')
  }, [])

  const load = useCallback(async (id: string, quiet = false) => {
    const requestScope = scopeRef.current, requestRun = ++run.current
    const current = () => scopeRef.current === requestScope && run.current === requestRun
    setLoading(false); setError('')
    try {
      const data = await api.loadConversation(id, workIds, limit)
      if (!current()) return
      setMessages(data.messages)
      setConversationId(data.id)
      sessionStorage.setItem(storageKey, data.id)
    } catch (e) {
      if (quiet) sessionStorage.removeItem(storageKey)
      else if (current()) setError((e as Error).message)
    }
  }, [scope])

  // Reopens the conversation of this visit after a reload or a detour through another page.
  useEffect(() => {
    reset()
    const last = sessionStorage.getItem(storageKey)
    if (last) load(last, true)
  }, [scope, reset, load])

  useEffect(() => {
    let active = true
    setSaved([])
    api.conversations(workIds, limit).then(data => { if (active) setSaved(data.conversations) }).catch(() => {})
    return () => { active = false }
  }, [scope])

  const ask = async (question: string, options: AskOptions, previous = messages) => {
    const prompt = question.trim()
    if (!prompt || loading) return
    const requestScope = scope, requestRun = ++run.current
    const current = () => scopeRef.current === requestScope && run.current === requestRun
    const sent = image
    setDraft(''); setImage(null); setError(''); setLoading(true)
    setMessages([...previous, { role: 'user', content: prompt, image_url: sent?.preview }])
    const payload = {
      question: prompt, work_ids: workIds, top_k: options.topK, max_chapter: limit, mode: options.mode,
      history: answeredHistory(previous), conversation_id: conversationId,
    }
    try {
      const answer = sent ? await api.multimodalChat({ ...payload, file: sent.file }) : await api.chat(payload)
      if (!current()) return
      setMessages(list => [...list, answer])
      if (isFailure(answer)) { setImage(sent); onFailure() }
      if (answer.conversation_id) {
        setConversationId(answer.conversation_id)
        sessionStorage.setItem(storageKey, answer.conversation_id)
      }
      const list = await api.conversations(workIds, limit).catch(() => null)
      if (list && current()) setSaved(list.conversations)
    } catch (e) {
      if (!current()) return
      setError((e as Error).message)
      setDraft(prompt); setImage(sent)
      setMessages(previous)
    } finally {
      if (current()) setLoading(false)
    }
  }

  /** Asks the last question again after an outage, in place of the failed exchange. */
  const retry = (options: AskOptions) => {
    const question = messages.at(-2)
    if (isFailure(messages.at(-1)) && question?.role === 'user') ask(question.content, options, messages.slice(0, -2))
  }

  const start = () => { sessionStorage.removeItem(storageKey); reset() }

  const archive = async () => {
    if (!conversationId) return
    const id = conversationId
    try {
      await api.archiveConversation(id)
      setSaved(list => list.filter(item => item.id !== id))
      start()
    } catch (e) {
      setError((e as Error).message)
    }
  }

  return { scope, messages, conversationId, saved, draft, setDraft, image, setImage, loading, error, setError, ask, retry, load, start, archive }
}

export type Conversation = ReturnType<typeof useConversation>
