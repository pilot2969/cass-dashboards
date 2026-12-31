'use strict';
/* CASS-PFA-EAE-001 — read-only lineage projection of existing fabricated PFA fixtures.
 * No registry implementation, evidence acquisition, new probabilities or scoring. */
const EAEview=()=>new URLSearchParams(location.hash.split('?')[1]||'').get('view')==='trace';
const EAEquery=()=>new URLSearchParams(location.hash.split('?')[1]||'');
const EAEhref=(view,id,index)=>'#forecasts?view='+view+(id?'&amp;claim='+encodeURIComponent(id):'')+(index!==null&&index!==undefined?'&amp;revision='+encodeURIComponent(index+1):'');
function EAEselection(id,rev){
 const F=CASSAssessmentDemo.fixtures;
 const r=id===null?F[0]:F.find(r=>r.id===id);
 if(!r)return {r:null,index:null,error:'Unknown fictional claim. No assessment was substituted.'};
 if(!r.revisions.length){
  if(rev!==null)return {r,index:null,error:'This fictional claim has no assessment revisions.'};
  return {r,index:null,error:null};
 }
 if(rev===null)return {r,index:r.revisions.length-1,error:null};
 if(!/^[1-9]\d*$/.test(rev)||Number(rev)>r.revisions.length)return {r,index:null,error:'Unknown revision. No estimate was substituted.'};
 return {r,index:Number(rev)-1,error:null};
}
function EAEprojection(r,index){
 // Only exact frozen local fixture objects are admissible.
 if(!CASSAssessmentDemo.fixtures.includes(r))return null;
 const a=index===null?null:r.revisions[index]??null;
 const v=index===null?null:CASSAssessmentDemo.assessment(r,index);
 const b=CASSAssessmentDemo.reference(r);
 const shown=a!==null&&v!==null;
 const evidence=shown?a.evidence.map(e=>{
  const uses=r.revisions.filter(rev=>rev.evidence.some(x=>x.id===e.id&&x.version===e.version)).map(rev=>rev.version);
  return {id:e.id,label:e.label,stance:e.stance,version:e.version,released:e.released,uses,cutoffOK:e.released<=a.cutoff};
 }):[];
 return Object.freeze({r,a:shown?a:null,index,assessed:shown?v:null,baseline:shown?b:null,evidence,
  match:shown&&b!==null?r.baseline.match:'none',
  gate:shown?'Illustrative fixture checks pass':'No eligible fictional assessment',
  reason:shown?null:r.reason||'No supplied or eligible assessment revision.',
  outcome:r.outcome});
}
function EAEnull(label,reason){return '<div class="eae-null"><span class="meta">'+esc(label)+'</span><h3>—</h3><p>'+esc(reason)+'</p></div>';}
function EAEsourceCard(e){
 return '<details class="eae-source"><summary><span class="eae-src-title">'+esc(e.label)+'</span>'+tag(e.stance,e.stance==='Challenges'?'amber':'green')+'</summary>'+
 '<dl><dt>Fixture identity</dt><dd>'+esc(e.id)+' · '+esc(e.version)+'</dd><dt>Source release UTC</dt><dd>'+esc(e.released)+'</dd><dt>Cutoff check</dt><dd>'+esc(e.cutoffOK?'At or before fictional cutoff':'Outside cutoff')+'</dd><dt>Appears in revisions</dt><dd>'+esc(e.uses.join(', '))+'</dd><dt>Source origin</dt><dd>Fabricated source label; no external evidence</dd></dl>'+
 (e.uses.length>1?'<p class="eae-note">Reused source version: not independent corroboration.</p>':'')+'</details>';
}
function EAEtime(a){
 return '<ol class="eae-timeline"><li><b>Admissible information cutoff</b><span>'+esc(a.cutoff)+'</span></li><li><b>Assessment as-of</b><span>'+esc(a.asOf)+'</span></li><li><b>Assessment lock</b><span>'+esc(a.locked)+'</span></li></ol>';
}
function EAEsummary(p){
 const {r,a}=p;const priced=p.assessed!==null;
 return '<section class="panel eae-claim"><div><span class="tag amber">FABRICATED · '+esc(r.id)+'</span><h2>'+esc(r.title)+'</h2><p>'+esc(r.claim)+'</p><small>Window '+esc(r.window)+' · adjudication deadline '+esc(r.deadline)+'</small></div><div class="eae-actions"><a href="'+EAEhref('assessment',r.id,p.index)+'">Open selected assessment</a><a href="'+IMhref(r.id,p.index)+'">Institutional evidence connections</a></div></section>'+
 '<div class="eae-lineage section" aria-label="Evidence and reference paths">'+
 '<section class="panel eae-inputs"><div class="row"><h2>Assessment evidence</h2>'+tag(p.evidence.length+' fixture sources')+'</div><p>Separate supporting observations from contradictions. These source labels are illustrative, not verified evidence.</p>'+
 (p.evidence.length?'<div class="eae-source-group"><h3>Supports</h3>'+ (p.evidence.filter(x=>x.stance==='Supports').map(EAEsourceCard).join('')||'<p>No supporting fixture source.</p>')+'</div><div class="eae-source-group"><h3>Challenges</h3>'+ (p.evidence.filter(x=>x.stance==='Challenges').map(EAEsourceCard).join('')||'<p>No challenging fixture source.</p>')+'</div>':'<p class="eae-note">No admissible assessment evidence supplied for this example.</p>')+
 '<div class="eae-source-group"><h3>Competing explanation</h3><p>'+esc(r.counter)+'</p></div></section>'+
 '<div class="eae-connector" aria-label="Evidence informs assessment, not a numerical mapping"><span aria-hidden="true">→</span><small>Informs judgment</small></div>'+
 '<section class="panel eae-assess"><h2>Locked assessment revision</h2>'+ (priced?'<div class="eae-value"><span class="meta">Illustrative assessed probability</span><strong>'+PFApct(p.assessed)+'</strong><p>'+esc(a.origin)+' · '+esc(a.method)+'</p></div><p>'+esc(a.rationale)+'</p>'+EAEtime(a):EAEnull('Assessed probability',p.reason))+
 '<div class="eae-gate">'+tag(p.gate,priced?'green':'amber')+'<p>Fixture structural checks only. No empirical validation, calibrated confidence or approved public display.</p></div></section></div>'+
 '<section class="panel section eae-benchmark"><div class="row"><h2>Independent reference-class comparator</h2>'+tag('Not an assessment input by default')+'</div>'+
 (p.baseline!==null?'<div class="eae-benchmark-grid"><div class="eae-value"><span class="meta">Illustrative reference rate</span><strong class="eae-teal">'+PFApct(p.baseline)+'</strong><p>'+esc(r.baseline.id)+' · version '+esc(r.baseline.version)+'</p></div><div>'+details([['Reference population',r.baseline.population],['Direction / threshold',r.baseline.direction],['Window',r.baseline.window],['Match',p.match],['Fictional numerator / denominator',r.baseline.numerator+' / '+r.baseline.denominator],['Source cutoff UTC',r.baseline.cutoff],['Method',r.baseline.method]])+'<p class="eae-note">'+esc(r.baseline.limitations)+'</p></div></div>':EAEnull('Reference base rate','No comparable reference class supplied for this example.'))+
 '<p class="eae-note">Comparison is not a mapping from baseline to assessment, and a missing benchmark never becomes 0%, 50%, or a CASS probability.</p></section>'+
 '<div class="grid halves section"><section class="panel"><h2>Uncertainty and scope</h2><p>'+esc(r.uncertainty)+'</p><div class="rule"></div><h3>Source dependence</h3><p>'+esc(r.dependence)+' · fictional grouping. No independence or corroboration inferred from reuse.</p></section>'+
 '<section class="panel"><h2>Separate outcome adjudication</h2><p>'+esc(r.rule)+'</p>'+details([['Outcome',r.outcome],['Resolution date',r.resolution?.date??null],['Resolution evidence',r.resolution?.evidence??null],['Resolution reviewer',r.resolution?.reviewer??null],['Narrative function',r.narrative],['Reason',r.resolution?.reason??null]])+'<p class="eae-note">Resolution does not create or rewrite an assessment.</p></section></div>';
}
function evidenceTrace(){
 const q=EAEquery(),s=EAEselection(q.get('claim'),q.get('revision')),F=CASSAssessmentDemo.fixtures,r=s.r;
 const navigation='<section class="panel section"><h2>Select a fabricated assessment</h2><div class="eae-claims">'+F.map(x=>'<a class="eae-choice '+(r===x?'active':'')+'" href="'+EAEhref('trace',x.id,null)+'" '+(r===x?'aria-current="page"':'')+'><b>'+esc(x.title)+'</b><span>'+esc(PFAstateLabels[x.state])+' · '+esc(x.outcome)+'</span></a>').join('')+'</div>'+
 (r&&r.revisions.length?'<h3 class="section">Select revision</h3><div class="eae-revisions">'+r.revisions.map((rev,i)=>'<a class="eae-choice '+(s.index===i&&!s.error?'active':'')+'" href="'+EAEhref('trace',r.id,i)+'" '+(s.index===i&&!s.error?'aria-current="page"':'')+'><b>'+esc(i===0?'Original':'Revision '+rev.version)+'</b><span>'+esc(rev.locked)+'</span></a>').join('')+'</div>':'')+'</section>';
 return headline('Intelligence Terminal','Forecast Center','Trace the evidence that informed a particular locked assessment, separately from the benchmark and outcome.',tag('PRIVATE REVIEW'))+PFnav()+
 '<section class="panel pfa-banner eae-trace-banner"><div><span class="tag amber">FABRICATED DEMONSTRATION</span><h2>Evidence-to-Assessment Explorer</h2><p>See the provenance and missing information behind a demonstration assessment. Real CASS evidence, source data and forecast probabilities are not integrated.</p></div><div class="eae-actions"><a href="#evidence">Return to Evidence Explorer</a><a href="#history?view=compare">Historical case comparison (separate archive)</a></div></section>'+
 navigation+(s.error?'<section class="panel section" role="status">'+EAEnull('Trace unavailable',s.error)+'</section>':EAEsummary(EAEprojection(r,s.index)))+
 '<section class="panel section"><h2>Qualification boundary</h2><p>PFA-002 registry design is still under review. No real registry entry or empirical probability has been created; future matching, temporal, source and approval checks require separately approved implementation. This trace is an undeployed overlay of the existing fabricated PFA laboratory.</p></section>'+footer();
}
