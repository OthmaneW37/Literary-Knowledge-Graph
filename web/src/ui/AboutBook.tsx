import type { Book } from '../api'
import { Dialog } from './Dialog'

const languages = new Intl.DisplayNames(['fr'], { type: 'language' })
const languageName = (code: string) => { try { return languages.of(code) || code } catch { return code } }

export function AboutBook({ book, onClose }: { book: Book; onClose: () => void }) {
  const sources = (book.metadata_sources || []).filter(source => source.source_name)
  return (
    <Dialog title={book.title} onClose={onClose}>
      <dl className="facts">
        <div><dt>Auteur</dt><dd>{book.author || 'Inconnu'}</dd></div>
        {!!book.first_publish_year && <div><dt>Première parution</dt><dd>{book.first_publish_year}</dd></div>}
        <div><dt>Langue</dt><dd>{book.language ? languageName(book.language) : 'Inconnue'}</dd></div>
        <div><dt>Longueur</dt><dd>{book.chapters.length ? `${book.chapters.length} chapitres` : 'Chapitres non repérés'}</dd></div>
        <div><dt>Origine</dt><dd>{book.source}{book.cover_origin ? ` (couverture : ${book.cover_origin})` : ''}</dd></div>
        {!!book.subjects?.length && <div><dt>Sujets</dt><dd>{book.subjects.slice(0, 6).join(', ')}</dd></div>}
      </dl>
      {book.summary && (
        <details className="spoiler-details">
          <summary>Lire le résumé (il peut révéler l’intrigue)</summary>
          <p>{book.summary}</p>
        </details>
      )}
      {sources.length > 0 && (
        <p className="hint">
          Informations fournies par{' '}
          {sources.map((source, index) => (
            <span key={index}>
              {index > 0 && ', '}
              {source.source_url ? <a href={source.source_url} target="_blank" rel="noreferrer">{source.source_name}</a> : source.source_name}
            </span>
          ))}.
        </p>
      )}
    </Dialog>
  )
}
