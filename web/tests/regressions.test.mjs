import test from 'node:test'
import assert from 'node:assert/strict'
import {readFile} from 'node:fs/promises'
import ts from 'typescript'

// Transpile a TypeScript module, and its relative imports, into data: URLs
// (a data: module cannot resolve "./x" on its own).
async function toDataUrl(url) {
  const source=await readFile(url,'utf8')
  let code=ts.transpileModule(source,{compilerOptions:{target:ts.ScriptTarget.ES2022,module:ts.ModuleKind.ESNext}}).outputText
  for (const [, quote, spec] of [...code.matchAll(/from\s+(['"])(\.{1,2}\/[^'"]+)\1/g)]) {
    const dependency=await toDataUrl(new URL(spec.endsWith('.ts')?spec:`${spec}.ts`,url))
    code=code.replaceAll(`${quote}${spec}${quote}`,`${quote}${dependency}${quote}`)
  }
  return `data:text/javascript;base64,${Buffer.from(code).toString('base64')}`
}
const loadSource=async path=>import(await toDataUrl(new URL(path,import.meta.url)))
const {graphNeighborhood}=await loadSource('../src/ui/graphFilters.ts')
const {api,ApiError}=await loadSource('../src/api.ts')
const graph={nodes:[
  {id:'book:a',label:'Alice',kind:'character'},
  {id:'book:b',label:'Bernard',kind:'character'},
  {id:'book:c',label:'Clara',kind:'character'},
  {id:'book:d',label:'David',kind:'character'},
  {id:'book:alone',label:'Isolated',kind:'character'},
  {id:'other:a',label:'Alice',kind:'character'},
  {id:'book:place',label:'Paris',kind:'place'},
],edges:[{source:'book:a',target:'book:b'},{source:'book:b',target:'book:c'},
  {source:'book:c',target:'book:d'},{source:'book:a',target:'book:place'}]}

test('search retains matching people and their immediate neighbours',()=>{
  const result=graphNeighborhood(graph,' ALICE ',null,1,false)
  assert.deepEqual(result.nodes.map(n=>n.id),['book:a','book:b','other:a'])
  assert.equal(result.edges.length,1)
})
test('two-hop exploration stops before the third hop',()=>{
  const result=graphNeighborhood(graph,'','book:a',2,false)
  assert.deepEqual(result.nodes.map(n=>n.id),['book:a','book:b','book:c'])
})
test('an isolated character does not disappear when selected',()=>{
  const result=graphNeighborhood(graph,'','book:alone',2,false)
  assert.deepEqual(result.nodes.map(n=>n.id),['book:alone'])
  assert.deepEqual(result.edges,[])
})
test('new searches override a previous node focus',()=>{
  assert.deepEqual(graphNeighborhood(graph,'Isolated','book:a',1,false).nodes.map(n=>n.id),['book:alone'])
})
test('non-character nodes remain opt-in and absent queries return no nodes',()=>{
  assert.equal(graphNeighborhood(graph,'',null,1,false).nodes.length,6)
  assert.equal(graphNeighborhood(graph,'',null,1,true).nodes.length,7)
  assert.equal(graphNeighborhood(graph,'unknown',null,1,true).nodes.length,0)
})

function mockNetwork(t,fetch) {
  const originalFetch=globalThis.fetch
  const originalStorage=Object.getOwnPropertyDescriptor(globalThis,'localStorage')
  globalThis.fetch=fetch
  Object.defineProperty(globalThis,'localStorage',{configurable:true,value:{getItem:()=>null}})
  t.after(()=>{globalThis.fetch=originalFetch;if(originalStorage)Object.defineProperty(globalThis,'localStorage',originalStorage);else delete globalThis.localStorage})
}

test('reading loads all pages of a chapter longer than 100 passages',async t=>{
  const offsets=[]
  mockNetwork(t,async path=>{
    const offset=Number(new URL(path,'http://localhost').searchParams.get('offset'));offsets.push(offset)
    const count=Math.min(100,205-offset)
    return Response.json({total:205,passages:Array.from({length:count},(_,i)=>({chunk_id:String(offset+i)}))})
  })
  const result=await api.passages('book',1)
  assert.equal(result.passages.length,205)
  assert.deepEqual(offsets,[0,100,200])
  assert.equal(result.passages[204].chunk_id,'204')
})
test('network failures explain how to restore the API',async t=>{
  mockNetwork(t,async()=>{throw new TypeError('Failed to fetch')})
  await assert.rejects(api.library(),e=>e instanceof ApiError&&e.message.includes('8000'))
})
test('validation errors are readable strings instead of object Object',async t=>{
  mockNetwork(t,async()=>Response.json({detail:[{msg:'Question trop courte'}]},{status:422}))
  await assert.rejects(api.library(),e=>e.message==='Question trop courte')
})

const {graphLayout,groupRelations,wrapName,edgeLabelPositions}=await loadSource('../src/ui/graphLayout.ts')
test('alias searches find one canonical character, including groups',()=>{
  const data={nodes:[{id:'mother',label:'Mère de Gregor',kind:'character',aliases:['his mother',"Gregor's mother"]},{id:'lodgers',label:'Locataires',kind:'group'}],edges:[]}
  assert.deepEqual(graphNeighborhood(data,'his mother',null,1,false).nodes.map(n=>n.id),['mother'])
  assert.equal(graphNeighborhood(data,'',null,1,false).nodes.length,2)
})
test('family relation is the readable representative of a pair',()=>{
  const data=[{source:'a',target:'b',label:'menace'},{source:'b',target:'a',label:'père de',category:'family'}]
  const groups=groupRelations(data)
  assert.equal(groups.length,1);assert.equal(groups[0][0].label,'père de');assert.equal(data[0].label,'menace')
})
test('layout is deterministic, bounded, and spreads nodes across the canvas',()=>{
  const nodes=Array.from({length:10},(_,i)=>({id:String(i),label:'Person '+i,kind:'character'}))
  const edges=nodes.slice(1).map(n=>({source:'0',target:n.id,label:'parle à'}))
  const first=graphLayout(nodes,edges),second=graphLayout([...nodes].reverse(),edges)
  assert.deepEqual(first,second)
  const values=Object.values(first)
  assert.ok(values.every(p=>Number.isFinite(p.x)&&Number.isFinite(p.y)&&p.x>=75&&p.x<=845&&p.y>=50&&p.y<=480))
  assert.ok(Math.max(...values.map(p=>p.x))-Math.min(...values.map(p=>p.x))>650)
  assert.equal(Object.keys(edgeLabelPositions(groupRelations(edges),first)).length,9)
})
test('long names wrap instead of losing the distinguishing last word',()=>{
  const label='Le père du jeune voyageur'
  assert.equal(wrapName(label,15).join(' '),label)
  assert.ok(wrapName(label,15).length>1)
})

const {runDelta,verdictMark,ago}=await loadSource('../src/ui/evaluationStats.ts')
const run=(passed,state='done',count=76)=>({state,scenario_count:count,summary:{passed}})

test('evaluation delta compares the two latest complete runs of the same set',()=>{
  assert.equal(runDelta([run(60),run(40,'cancelled'),run(34)]),26)
  assert.equal(runDelta([run(60)]),null)
  assert.equal(runDelta([run(60,'done',76),run(30,'done',70)]),null)
})
test('evaluation verdict marks and relative times read naturally',()=>{
  assert.equal(verdictMark(null),'–')
  assert.equal(verdictMark({passed:true}),'✓')
  assert.equal(verdictMark({passed:false}),'✗')
  const now=Date.parse('2026-10-22T12:00:00Z')
  assert.equal(ago('2026-10-22T11:58:00Z',now),'il y a 2 min')
  assert.equal(ago('2026-10-22T09:00:00Z',now),'il y a 3 h')
})
test('a demo scenario run posts to its own route',async t=>{
  const calls=[]
  mockNetwork(t,async(path,init)=>{calls.push([path,init?.method]);return Response.json({passed:true})})
  await api.runScenario('spoil-01')
  await api.startEvaluation(null)
  assert.deepEqual(calls,[['/api/evaluation/scenarios/spoil-01/run','POST'],['/api/evaluation/runs','POST']])
})

const {localMatches,openProgress}=await loadSource('../src/ui/exploreSearch.ts')
test('explorer finds owned books by title or author, ignoring accents and case',()=>{
  const library=[{id:'a',title:'Les Misérables',author:'Victor Hugo',archived:false},{id:'b',title:'The Trial',author:'Franz Kafka',archived:false},{id:'c',title:'Old',author:'Hugo',archived:true}]
  assert.deepEqual(localMatches(library,'miserables').map(b=>b.id),['a'])
  assert.deepEqual(localMatches(library,'HUGO').map(b=>b.id),['a'])
  assert.deepEqual(localMatches(library,'de'),[])
})
test('opening progress moves from download to embeddings',()=>{
  assert.equal(openProgress(undefined),0)
  assert.equal(openProgress({state:'downloading'}),15)
  assert.equal(openProgress({state:'ready',embedded:30,to_embed:60}),70)
  assert.equal(openProgress({state:'done'}),100)
})
test('opening a public-domain book posts its Gutenberg number',async t=>{
  const calls=[]
  mockNetwork(t,async(path,init)=>{calls.push([path,init?.body]);return Response.json({job_id:'j',state:'queued'})})
  await api.openBook({provider:'gutendex',provider_id:'28054'})
  await api.openJob('j')
  assert.deepEqual(calls,[['/api/catalog/open','{"provider":"gutenberg","provider_id":28054}'],['/api/catalog/jobs/j',undefined]])
})

const {formatAnswer,highlightParts}=await loadSource('../src/ui/answerFormat.ts')
test('answers replace source ids with numbered references and keep lists, bold and quotes',()=>{
  const blocks=formatAnswer('Voici les liens :\n\n- **Polina** → belle-fille → **General** [b_ch08_p016]\n> « Exact words » [b_ch17_p015]\nFin [unknown_id].',['b_ch08_p016','b_ch17_p015'])
  assert.deepEqual(blocks.map(b=>b.kind),['paragraph','bullet','quote','paragraph'])
  assert.deepEqual(blocks[1].segments.filter(s=>s.kind!=='text'),[{kind:'bold',text:'Polina'},{kind:'bold',text:'General'},{kind:'cite',number:1}])
  assert.deepEqual(blocks[2].segments.at(-1),{kind:'cite',number:2})
  assert.equal(JSON.stringify(blocks[3]).includes('unknown_id'),false)
})
test('the verified quote is highlighted inside its passage',()=>{
  assert.deepEqual(highlightParts('He said yes today.',[3,11]),['He ','said yes',' today.'])
  assert.deepEqual(highlightParts('abc',null),['abc','',''])
})

const {reportMarkdown,readingTime}=await loadSource('../src/ui/reportFormat.ts')
test('the editorial report exports numbered sources and counted figures',()=>{
  const citation={work_id:'w',work_title:'Le Roman',author:'A',chapter:2,chunk_id:'w_002',text:'Avant. Marie quitte la ferme. Après.',score:1,section:'',page:null,pages:[],citation_label:'',highlight:[7,29]}
  const report={work_id:'w',title:'Le Roman',author:'A. Auteur',order:[{key:'summary',title:'Résumé'},{key:'themes',title:'Thèmes'}],
    stats:{sentence_words:14.5,dialogue_share:22,words:61250,reading_minutes:245,chapters:12,passages:300,language:'fr',characters:[{name:'Marie',passages:40}]},
    sections:{summary:{title:'Résumé',question:'q',content:'**Marie** quitte la ferme [w_002].',citations:[citation],answer_kind:'answered',elapsed_ms:9000,model:'qwen3.5:9b',generated_at:'2026-12-06T10:00:00Z'}}}
  const md=reportMarkdown(report,new Date('2026-12-06T12:00:00Z'))
  assert.match(md,/^# Fiche éditoriale — Le Roman/)
  assert.match(md,/61 250 mots|61 250 mots/)
  assert.match(md,/environ 4 h 05 de lecture/)
  assert.match(md,/14,5 mots par phrase en moyenne · 22 % de dialogue/)
  assert.match(md,/\*\*Marie\*\* quitte la ferme \[1\]\./)
  assert.match(md,/1\. Le Roman, chapitre 2 — « Marie quitte la ferme. »/)
  assert.doesNotMatch(md,/## Thèmes/)
  assert.match(md,/NarrativeLens \(qwen3\.5:9b\)/)
  assert.equal(readingTime(35),'35 min')
})

test('bookseller counter and table-card API routes send expected payloads',async t=>{
  const calls=[]
  mockNetwork(t,async(path,init)=>{
    calls.push([path,init?.method||'GET',init?.body?JSON.parse(init.body):null])
    return Response.json({ok:true,recommendations:[],record:{status:'favorite'}})
  })
  await api.booksellerDossier('metamorphosis')
  await api.updateBookseller('metamorphosis',{status:'favorite',shelf:'Rentrée littéraire'})
  await api.recommendAtCounter({query:'huis clos familial',max_reading_minutes:150,only_favorites:true,spoiler_safe:true,use_model:false})
  assert.deepEqual(calls,[
    ['/api/books/metamorphosis/bookseller','GET',null],
    ['/api/books/metamorphosis/bookseller','PUT',{status:'favorite',shelf:'Rentrée littéraire'}],
    ['/api/bookshop/recommend','POST',{query:'huis clos familial',max_reading_minutes:150,only_favorites:true,spoiler_safe:true,use_model:false}],
  ])
})

const {visibleNavGroups,groupForSection,sectionLabel,resolveSectionForProfile,defaultSectionForProfile}=await loadSource('../src/ui/navigation.ts')
test('navigation organizes all sections into 4 clear poles and scopes admin tab',()=>{
  const readerGroups=visibleNavGroups(false,'librairie')
  assert.equal(readerGroups.length,4)
  assert.deepEqual(readerGroups.map(g=>g.id),['comptoir','atelier','fonds','qualite'])
  assert.equal(readerGroups.flatMap(g=>g.sections).some(s=>s.id==='Utilisateurs'),false)

  const adminGroups=visibleNavGroups(true,'librairie')
  assert.equal(adminGroups.find(g=>g.id==='qualite')?.sections.some(s=>s.id==='Utilisateurs'),true)
  assert.equal(groupForSection(adminGroups,'Graphe').id,'atelier')
  assert.equal(groupForSection(adminGroups,'Bibliothèque').id,'comptoir')
  assert.equal(sectionLabel('Bibliothèque','librairie'),'Rayonnage SP')
})

test('double mode Librairie / Lecteur exposes a focused reader workspace and preserves context when switching',()=>{
  const readerGroups=visibleNavGroups(true,'lecteur')
  assert.deepEqual(readerGroups.map(g=>g.id),['atelier','bibliotheque','fonds'])
  const readerSections=readerGroups.flatMap(g=>g.sections).map(s=>s.id)
  assert.equal(readerSections.includes('Comptoir'),false)
  assert.equal(readerSections.includes('Évaluation'),false)
  assert.equal(readerSections.includes('Utilisateurs'),false)
  assert.equal(sectionLabel('Bibliothèque','lecteur'),'Mes livres')
  assert.equal(defaultSectionForProfile('librairie'),'Comptoir')
  assert.equal(defaultSectionForProfile('lecteur'),'Discussion')

  // Default tab switches directly between Comptoir and Cahier
  assert.equal(resolveSectionForProfile('Comptoir','librairie','lecteur',true),'Discussion')
  assert.equal(resolveSectionForProfile('Discussion','lecteur','librairie',true),'Comptoir')
  // Shared views (Graphe, Chapitres, Bibliothèque) stay on the exact same view
  assert.equal(resolveSectionForProfile('Graphe','librairie','lecteur',true),'Graphe')
  assert.equal(resolveSectionForProfile('Bibliothèque','lecteur','librairie',true),'Bibliothèque')
  // Bookshop-only views fall back cleanly to Cahier in reader mode
  assert.equal(resolveSectionForProfile('Évaluation','librairie','lecteur',true),'Discussion')
})
