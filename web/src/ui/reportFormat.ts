import type { Passage, Report } from '../api'
import { formatAnswer } from './answerFormat'

/** "4 h 05" or "35 min": reading time at the report's 250 words per minute. */
export function readingTime(minutes:number) {
  const hours=Math.floor(minutes/60)
  return hours?`${hours} h ${String(minutes%60).padStart(2,'0')}`:`${minutes} min`
}

/** The verified quote of a source, or the opening of the passage. */
function quoteOf(citation:Passage) {
  const span=citation.highlight
  const text=span&&span.length===2?citation.text.slice(span[0],span[1]):citation.text.slice(0,220)
  return text.replace(/\s+/g,' ').trim()
}

/**
 * The editorial report as Markdown, ready to send to a reading committee:
 * [chunk_id] markers become numbered references to the sources of their section.
 */
export function reportMarkdown(report:Report, date=new Date()):string {
  const stats=report.stats
  const lines=[
    `# Fiche éditoriale — ${report.title}`, '',
    `**Auteur :** ${report.author}  `,
    `**Longueur :** ${stats.words.toLocaleString('fr-FR')} mots · ${stats.chapters} chapitres · environ ${readingTime(stats.reading_minutes)} de lecture  `,
    `**Écriture :** ${stats.sentence_words.toLocaleString('fr-FR')} mots par phrase en moyenne · ${stats.dialogue_share} % de dialogue  `,
    `**Établie le :** ${date.toLocaleDateString('fr-FR')}`, '',
  ]
  if (stats.characters.length) {
    lines.push('## Personnages les plus présents', '', ...stats.characters.map(c=>`- ${c.name} : ${c.passages} passages`), '')
  }
  const models=new Set<string>()
  for (const {key,title} of report.order) {
    const section=report.sections[key]
    if (!section) continue
    models.add(section.model)
    lines.push(`## ${title}`, '')
    for (const block of formatAnswer(section.content,section.citations.map(c=>c.chunk_id))) {
      const text=block.segments.map(s=>s.kind==='bold'?`**${s.text}**`:s.kind==='cite'?` [${s.number}]`:s.text).join('')
      if (block.kind==='bullet') lines.push(`- ${text}`)
      else if (block.kind==='quote') lines.push(`> ${text}`, '')
      else lines.push(text, '')
    }
    if (section.citations.length) {
      lines.push('', '**Sources**', '', ...section.citations.map((c,i)=>`${i+1}. ${c.work_title}, chapitre ${c.chapter} — « ${quoteOf(c)} »`))
    }
    lines.push('')
  }
  // Sections written through the hosted API say so: their passages left the server.
  const where=[...models].some(m=>m.endsWith('(API)'))?'en partie par un modèle hébergé (API)':'sur le serveur de la maison d’édition'
  lines.push('---', '', `Fiche produite par NarrativeLens${models.size?` (${[...models].join(', ')})`:''}, ${where}. Chaque affirmation renvoie à un passage cité mot pour mot.`)
  return lines.join('\n').replace(/\n{3,}/g,'\n\n')
}
