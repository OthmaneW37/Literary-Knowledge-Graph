import type { Book } from '../api'
import { finishedPosition, readableChapters, type ReadingState } from './reading'

/** Always says what is hidden; before any choice, says that nothing is. */
export function ReadingPosition({ book, state, onChange }: { book: Book; state: ReadingState; onChange: (position: number) => void }) {
  const chapters = readableChapters(book)
  if (!chapters.length) {
    return <p className="position"><span>Ce livre n’a pas de chapitres repérés : les réponses peuvent porter sur tout le texte, fin comprise.</span></p>
  }
  const finished = finishedPosition(book)
  const value = state.kind === 'finished' ? finished : state.kind === 'chapter' ? state.chapter : ''
  const select = (
    <select id="reading-position" value={value} onChange={e => onChange(Number(e.target.value))}>
      {state.kind === 'unset' && <option value="" disabled>Choisissez un chapitre</option>}
      {state.kind === 'chapter' && !chapters.includes(state.chapter) && <option value={value}>au chapitre {value}</option>}
      {chapters.map(chapter => <option key={chapter} value={chapter}>au chapitre {chapter}</option>)}
      <option value={finished}>J’ai fini le livre</option>
    </select>
  )
  if (state.kind === 'unset') {
    return (
      <section className="position position--ask" aria-labelledby="position-title">
        <div>
          <h2 id="position-title">Où en êtes-vous dans ce livre ?</h2>
          <p>Pour l’instant, rien n’est caché : les réponses peuvent révéler la suite.</p>
        </div>
        <div className="position-choice">
          <label htmlFor="reading-position">J’en suis :</label>
          {select}
          <button className="secondary-button finished-button" onClick={() => onChange(finished)}>J’ai fini le livre</button>
        </div>
      </section>
    )
  }
  return (
    <div className="position">
      <label htmlFor="reading-position">J’en suis :</label>
      {select}
      <span className="position-hint" role="status">
        {state.kind === 'chapter' ? `La suite, après le chapitre ${state.chapter}, reste cachée.` : 'Les réponses portent sur tout le livre.'}
      </span>
    </div>
  )
}
