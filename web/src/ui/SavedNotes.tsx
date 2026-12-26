import { useEffect, useState } from 'react'
import { api, type Annotation } from '../api'

/** Notes kept for this book, within the chapters already read. */
export function SavedNotes({ workId, limit, version }: { workId: string; limit: number | null; version: number }) {
  const [notes, setNotes] = useState<Annotation[]>([])
  useEffect(() => {
    let active = true
    api.annotations(workId).then(data => { if (active) setNotes(data.annotations) }).catch(() => {})
    return () => { active = false }
  }, [workId, version])
  const readable = notes.filter(note => limit === null || note.chapter <= limit)
  if (!readable.length) return null
  return (
    <details className="saved-notes">
      <summary>Vos notes ({readable.length})</summary>
      <ul>
        {readable.map(note => <li key={note.id}><strong>Chapitre {note.chapter}</strong><p>{note.text}</p></li>)}
      </ul>
    </details>
  )
}
