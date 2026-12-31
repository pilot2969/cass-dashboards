'use strict';
/* CASS-IM-FC-001: read-only navigation and evidence change review of frozen fabricated fixtures. */
const IMview=()=>new URLSearchParams(location.hash.split('?')[1]||'').get('view')==='connections';
const IMhref=(id,index)=>'#institutions?view=connections'+(id?'&amp;claim='+encodeURIComponent(id):'')+(index!=null?'&amp;revision='+encodeURIComponent(index+1):'');
const IMkey=e=>e.id+'@'+e.version;
function IMchanges(r,index){
 const p=EAEprojection(r,index);if(!p)return null;
 const prior=p.a&&index>0?EAEprojection(r,index-1):null;
 const before=prior?.evidence??[],now=p.evidence;
 return {p,prior,added:now.filter(e=>!before.some(b=>IMkey(b)===IMkey(e))),retained:now.filter(e=>before.some(b=>IMkey(b)===IMkey(e))),removed:before.filter(e=>!now.some(b=>IMkey(b)===IMkey(e)))};
}
function IMsource(e,status){
 return '<article class="im-source"><div class="row"><span class="tag '+(status==='Retained'?'amber':'')+'">'+esc(status)+'</span><span class="meta">'+esc(e.stance)+'</span></div><h3>'+esc(e.label)+'</h3><p class="meta">'+esc(e.id)+' · '+esc(e.version)+' · released '+esc(e.released)+'</p><p>'+esc(status==='No longer listed'?'Present in prior revision only; removal does not establish refutation.':e.cutoffOK?'Within selected fictional cutoff.':'Outside selected fictional cutoff.')+'</p>'+(e.uses.length>1?'<p class="im-note">Same source version reused across revisions; not independent corroboration.</p>':'')+'</article>';
}
function IMbody(r,index){
 const {p,prior,added,retained,removed}=IMchanges(r,index);
 const a=p.a,baseline=p.baseline!==null;
 return '<section class="panel im-claim section"><div><span class="tag amber">FABRICATED · '+esc(r.id)+'</span><h2>'+esc(r.title)+'</h2><p>'+esc(r.claim)+'</p><p class="meta">Window '+esc(r.window)+' · '+esc(PFAstateLabels[r.state])+'</p></div><div class="im-actions"><a href="'+EAEhref('trace',r.id,index)+'">Inspect evidence trace →</a><a href="'+EAEhref('assessment',r.id,index)+'">Open selected assessment →</a></div></section>'+
 '<div class="im-layout section"><section class="panel"><div class="row"><h2>Evidence changes</h2>'+tag(a?'Revision '+a.version:'No revision','amber')+'</div><p>'+esc(a?(prior?'Compared with previous locked revision '+prior.a.version+'.':'Initial locked revision; no earlier comparison.'):'No eligible locked assessment evidence supplied.')+'</p>'+
 (a?'<div class="im-dates">'+details([['Information cutoff',a.cutoff],['Assessment as-of',a.asOf],['Lock',a.locked]])+'</div><div class="im-sources">'+added.map(e=>IMsource(e,prior?'Newly listed':'Initial source')).join('')+retained.map(e=>IMsource(e,'Retained')).join('')+removed.map(e=>IMsource(e,'No longer listed')).join('')+'</div>':'<p class="im-note">'+esc(p.reason)+'</p>')+
 '<p class="im-note">Changes in the source list are not changes in institutional condition or an estimated probability.</p></section>'+
 '<div class="stack"><section class="panel"><h2>Alternative explanation</h2><p>'+esc(r.counter)+'</p><h3>What remains uncertain</h3><p>'+esc(r.uncertainty)+'</p><p class="meta">Dependence grouping: '+esc(r.dependence)+' · fabricated</p></section>'+
 '<section class="panel"><h2>Comparison context</h2>'+(baseline?'<p>Existing fictional reference class: <b>'+esc(r.baseline.population)+'</b></p>'+details([['Reference identity',r.baseline.id+' · '+r.baseline.version],['Match',p.match],['Source cutoff',r.baseline.cutoff]])+'<p>'+esc(r.baseline.limitations)+'</p>':'<p>No comparable reference class supplied.</p>')+
 '<p class="im-note">No real historical case match established. Reference context is separate from assessment judgment.</p><a href="#history">Browse Historical Laboratory (separate archive)</a><p><a href="#history?view=compare">Compare historical records (no matched analog)</a></p></section></div></div>'+
 '<section class="panel section"><h2>Assessment and adjudication boundary</h2><p>'+esc(a?'An existing locked fictional assessment is available in Forecast Center.':'No eligible assessment is supplied for this example.')+'</p>'+details([['Outcome',r.outcome],['Resolution date',r.resolution?.date??null],['Adjudication rule',r.rule]])+'<p class="im-note">An outcome does not create an assessment. Institutional dial readings and historical cases do not generate forecast probabilities.</p></section>';
}
function institutionalConnections(){
 const q=EAEquery(),s=EAEselection(q.get('claim'),q.get('revision')),r=s.r;
 return headline('Intelligence Terminal','Institutional Monitor','Review how evidence could inform a forecast assessment without treating institutional readings as a probability.',tag('PRIVATE REVIEW'))+
 '<section class="panel im-banner"><div><span class="tag amber">FABRICATED DEMONSTRATION</span><h2>Evidence &amp; forecast connections</h2><p>Explore changes between locked fictional evidence sets, competing explanations and separate comparison context. No real CASS institution-to-forecast linkage is established.</p></div><a href="#institutions">Back to institutional readings</a></section>'+
 '<section class="panel section"><h2>Select a fictional case</h2><div class="eae-claims">'+CASSAssessmentDemo.fixtures.map(x=>'<a class="eae-choice '+(x===r?'active':'')+'" href="'+IMhref(x.id,null)+'" '+(x===r?'aria-current="page"':'')+'><b>'+esc(x.title)+'</b><span>'+esc(PFAstateLabels[x.state])+'</span></a>').join('')+'</div>'+
 (r?.revisions.length?'<h3 class="section">Locked revision</h3><div class="eae-revisions">'+r.revisions.map((a,i)=>'<a class="eae-choice '+(s.index===i&&!s.error?'active':'')+'" href="'+IMhref(r.id,i)+'" '+(s.index===i&&!s.error?'aria-current="page"':'')+'><b>'+esc(i?'Revision '+a.version:'Original')+'</b><span>'+esc(a.locked)+'</span></a>').join('')+'</div>':'')+'</section>'+
 (s.error?'<section class="panel section" role="status"><h2>Connection unavailable</h2><p>'+esc(s.error)+'</p></section>':IMbody(r,s.index))+footer();
}
