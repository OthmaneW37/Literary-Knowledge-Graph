import { useEffect, useRef, useState } from 'react'
import { api, type Book, type Report, type ReportSection } from '../api'
import { AnswerText, SourceList } from './AnswerView'
import { readingTime, reportMarkdown } from './reportFormat'

const kindNotes: Record<string,string> = {
  abstained: 'Le texte analysé ne donne pas assez d’éléments pour cette section.',
  quoted: 'Citations exactes, sans reformulation vérifiée.',
}

export function ReportPage({books}:{books:Book[]}) {
  const [bookId,setBookId]=useState(books[0]?.id||'')
  const book=books.find(b=>b.id===bookId)||books[0]
  const [report,setReport]=useState<Report|null>(null)
  const [running,setRunning]=useState<string|null>(null)
  const [error,setError]=useState('')
  const [attempt,setAttempt]=useState(0)
  const stop=useRef(false)

  useEffect(()=>{
    if(!book)return
    let active=true
    stop.current=false;setReport(null);setError('')
    api.report(book.id).then(r=>{if(active)setReport(r)}).catch(e=>{if(active)setError((e as Error).message)})
    return ()=>{active=false;stop.current=true}
  },[book?.id,attempt])

  // Sections are written one at a time: each one is a full verified answer.
  const generate=async(keys:string[])=>{
    if(!book||running)return
    stop.current=false;setError('')
    for(const key of keys){
      if(stop.current)break
      setRunning(key)
      try { const next=await api.generateReportSection(book.id,key); if(!stop.current)setReport(next) }
      catch(e) { setError((e as Error).message); break }
    }
    setRunning(null)
  }
  const exportMarkdown=()=>{
    if(!report)return
    const url=URL.createObjectURL(new Blob([reportMarkdown(report)],{type:'text/markdown'}))
    const link=document.createElement('a');link.href=url;link.download=`fiche-${report.title.replace(/[^\p{L}\p{N}]+/gu,'-').toLowerCase()}.md`;link.click();URL.revokeObjectURL(url)
  }

  if(!book)return null
  const keys=report?.order.map(s=>s.key)||[]
  const missing=keys.filter(key=>!report?.sections[key])
  const written=keys.length-missing.length
  const stats=report?.stats
  return <section className="report-page">
    <div className="page-title report-head">
      <div><div className="page-kicker">FICHE ÉDITORIALE · COMITÉ DE LECTURE</div><h1>{book.title}</h1><p>{book.author} · chaque affirmation renvoie à un passage du texte cité mot pour mot.</p></div>
      <div className="report-actions">
        {books.length>1&&<select aria-label="Manuscrit" value={book.id} onChange={e=>setBookId(e.target.value)} disabled={!!running}>{books.map(b=><option key={b.id} value={b.id}>{b.title}</option>)}</select>}
        <button className="primary-button" onClick={()=>generate(missing.length?missing:keys)} disabled={!report||!!running}>{running?'Rédaction en cours…':!written?'Rédiger la fiche':missing.length?'Compléter la fiche':'Tout rédiger à nouveau'}</button>
        {running&&<button className="text-button" onClick={()=>{stop.current=true}}>Arrêter après cette section</button>}
        <button className="secondary-button" onClick={exportMarkdown} disabled={!written}>Exporter</button>
        <button className="secondary-button" onClick={()=>window.print()} disabled={!written}>Imprimer / PDF</button>
      </div>
    </div>
    {error&&<div className="notice notice--error" role="alert"><span>!</span><p>{error}</p><button onClick={()=>setError('')} aria-label="Fermer">×</button></div>}
    {!report||!stats?(error?<div className="graph-empty"><p>La fiche n’a pas pu être chargée.</p><button className="secondary-button" onClick={()=>setAttempt(n=>n+1)}>Réessayer</button></div>
      :<div className="graph-empty" role="status"><span className="loader"/><p>Lecture du manuscrit…</p></div>):<>
      <div className="report-stats">
        <div><strong>{stats.words.toLocaleString('fr-FR')}</strong><small>mots</small></div>
        <div><strong>{readingTime(stats.reading_minutes)}</strong><small>de lecture environ</small></div>
        <div><strong>{stats.chapters||'—'}</strong><small>chapitres détectés</small></div>
        <div><strong>{(stats.language||'—').toUpperCase()}</strong><small>langue du texte</small></div>
        <div><strong>{stats.sentence_words.toLocaleString('fr-FR')}</strong><small>mots par phrase en moyenne</small></div>
        <div><strong>{stats.dialogue_share} %</strong><small>du texte en dialogue</small></div>
      </div>
      {stats.characters.length>0&&<div className="report-cast"><h2>Personnages les plus présents</h2><div className="report-chips">{stats.characters.map(c=><span key={c.name}>{c.name}<small>{c.passages} passages</small></span>)}</div><small className="report-hint">Comptés d’après la fréquence des noms propres dans le texte.</small></div>}
      {report.order.map(({key,title})=><SectionCard key={key} title={title} section={report.sections[key]} running={running===key} busy={!!running} onGenerate={()=>generate([key])}/>)}
      <p className="report-footnote">{Object.values(report.sections).some(s=>s.model.endsWith('(API)'))
        ?'Certaines sections ont été rédigées par le modèle hébergé (API) : les passages analysés lui ont été envoyés.'
        :'Rédigée sur ce serveur par le modèle local : le manuscrit n’est envoyé à aucun service extérieur.'} Relisez les sources avant de transmettre la fiche.</p>
    </>}
  </section>
}

function SectionCard({title,section,running,busy,onGenerate}:{title:string;section?:ReportSection;running:boolean;busy:boolean;onGenerate:()=>void}) {
  const [open,setOpen]=useState<number|null>(null)
  const note=section?.answer_kind?kindNotes[section.answer_kind]:undefined
  return <article className={`report-section ${section?'':'report-section--empty'}`}>
    <header><h2>{title}</h2>{section&&<small>{new Date(section.generated_at).toLocaleString('fr-FR',{day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'})} · {(section.elapsed_ms/1000).toFixed(0)} s</small>}
      <button className="text-button" onClick={onGenerate} disabled={busy}>{section?'Rédiger à nouveau':'Rédiger'}</button></header>
    {running?<div className="thinking" role="status"><span className="loader"/><div><strong>Lecture des passages et vérification des citations…</strong><small>Une section prend de 10 à 60 secondes avec le modèle local.</small></div></div>
      :section?<>{note&&<p className="visual-note">{note}</p>}<AnswerText content={section.content} citations={section.citations} onCite={setOpen}/>{section.citations.length>0&&<SourceList citations={section.citations} open={open} setOpen={setOpen} consulted={section.answer_kind==='fallback'}/>}</>
      :<p className="report-placeholder">Pas encore rédigée.</p>}
  </article>
}
