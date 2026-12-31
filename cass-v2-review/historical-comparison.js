'use strict';
/* CASS-HIL-001: compare existing Decision 029 owner-review projections, not historical analog validation. */
const HILeligible=r=>H.records.includes(r)&&!r.protected&&!r.successor&&['graded','blind-complete'].includes(r.status)&&r.question_status==='available';
const HILcases=()=>H.records.filter(HILeligible);
const HILdefault=['enclosure-backtest-tobacco-1953-1964','enclosure-backtest-aids-dissent-1987-1997'];
const HILhref=(a,b)=>Hhref('compare',{...(a?{a}:{}),...(b?{b}:{})});
function HILselect(a,b){
 const ids=a===null&&b===null?HILdefault:[a,b];
 if(ids.some(x=>!x))return {error:'Select two eligible archive records. No case was substituted.'};
 const pair=ids.map(id=>HILcases().find(r=>r.id===id));
 if(pair.some(x=>!x))return {error:'Unknown or ineligible archive record. No case was substituted.'};
 if(pair[0]===pair[1])return {error:'Select two distinct archive records.'};
 return {pair};
}
function HILproject(r){
 if(!HILeligible(r))return null;
 return {r,codes:H.discovery.filter(d=>d.archive_id===r.id)};
}
function HILfields(a,b){
 return [
 ['Research method',Hmethod[a.method],Hmethod[b.method],a.method===b.method],
 ['Domain',a.domain,b.domain,a.domain===b.domain],
 ['Recorded lifecycle',Hstatus[a.status],Hstatus[b.status],a.status===b.status],
 ['Shared study grouping',a.studies.map(x=>Hstudy[x].label).join(' · '),b.studies.map(x=>Hstudy[x].label).join(' · '),a.studies.some(x=>b.studies.includes(x))],
 ['Recorded date meaning',a.date_meaning,b.date_meaning,a.date_meaning===b.date_meaning],
 ['Outcome window (verbatim)',a.window,b.window,a.window===b.window]
 ];
}
function HILrefs(label,refs){return '<div class="hil-ref"><h4>'+esc(label)+'</h4>'+(refs.length?'<ul>'+refs.map(x=>'<li>'+esc(x)+'</li>').join('')+'</ul>':'<p class="meta">No eligible references supplied.</p>')+'</div>'}
function HILcard(r,side){
 return '<section class="panel hil-case"><span class="tag">'+esc(side)+' · '+esc(Hstatus[r.status])+'</span><h2>'+esc(r.title)+'</h2><p>'+esc(r.question)+'</p><p class="meta hil-id">'+esc(r.id)+'</p>'+
 '<div class="hil-stage"><h3>Recorded time boundaries</h3>'+details([['Historical as-of label',r.date],['Outcome window',r.window],['Verified information cutoff',null],['Locked assessment',null],['Structured outcome',null]])+'<p class="hil-note">Source labels are not verified timestamps or a reconstructed event chronology.</p></div>'+
 '<div class="hil-stage"><h3>Evidence references by source stage</h3>'+HILrefs('Pre-outcome labels (cutoff not verified)',r.pre_sources)+HILrefs('Grading labels (not independently verified)',r.grading_sources)+(r.source_omissions?'<p class="hil-note">'+r.source_omissions+' restricted or internal reference(s) represented by withholding placeholders.</p>':'')+'</div>'+
 '<div class="hil-stage"><h3>Reported failure or design flag</h3>'+(r.source_phrase?'<p class="hil-flag">'+esc(r.source_phrase)+'</p>':'<p>No explicit source flag supplied; not evidence of success.</p>')+'<p class="meta">Source wording, not a verified grade. Free-text findings remain review-gated.</p></div>'+
 '<button class="link ha-inspect" data-id="'+esc(r.id)+'">Inspect archive record</button><p><a href="'+esc(CIChref(null,r.id))+'">Compare with a contemporary reading</a></p></section>';
}
function HILcoding(r){
 const p=HILproject(r);if(!p.codes.length)return '<p>No discovery coding supplied for this record.</p>';
 return '<ul class="hil-codes">'+p.codes.map(c=>'<li><b>'+esc(c.capacity_label)+'</b><span>Source rung: '+esc(c.source_rung)+'</span><small>Source capacity: '+esc(c.source_capacity)+' · identity '+esc(c.source_id)+'</small></li>').join('')+'</ul>';
}
function HILbody(a,b){
 const f=HILfields(a,b);
 return '<div class="hil-two section">'+HILcard(a,'Case A')+HILcard(b,'Case B')+'</div>'+
 '<section class="panel section"><h2>Comparison dimensions</h2><p>Metadata overlap can motivate a comparison; it is not proof of a causal analogy. Differences and missing measures remain visible.</p><div class="hil-matrix">'+f.map(([label,x,y,same])=>'<div class="hil-matrix-row"><h3>'+esc(label)+'</h3><div><small>Case A</small><p>'+esc(x)+'</p></div><div><small>Case B</small><p>'+esc(y)+'</p></div><span class="tag '+(same?'':'amber')+'">'+(same?'Metadata overlap':'Different labels')+'</span></div>').join('')+'</div><p class="hil-note">No match score, ranking, normalization, historical analog qualification or probability mapping.</p></section>'+
 '<section class="panel section"><h2>Institutional trajectory context</h2><p>Existing source-coded capacity and rung observations, where supplied. These are not time-series measurements, score deltas or comparable institutional dial readings.</p><div class="hil-two"><div class="hil-context"><h3>Case A</h3>'+HILcoding(a)+'</div><div class="hil-context"><h3>Case B</h3>'+HILcoding(b)+'</div></div><p class="hil-note">Repeated source labels or regional rows are not independent cases. No slope, recovery velocity or historical-to-current equivalence can be inferred.</p></section>'+
 '<section class="panel section"><h2>Challenge the analogy</h2><div class="hil-two"><div><h3>Reasons to investigate</h3><p>Review shared research method, domain and study labels above. Shared labels establish a question for comparison, not supporting causal evidence.</p><h3>Disconfirming evidence to seek</h3><p>Check whether the same mechanism, independent source coverage and outcome definition actually apply to both cases. Preserve negative cases and contradictory observations.</p></div><div><h3>Contemporary comparison boundary</h3><p>Current institutional readings use a different instrument and observation set. No matched historical-to-current series, evidenced correspondence or competing explanation has been adjudicated. Do not infer a current forecast from a historical rung.</p><h3>Missing qualification</h3><p>Verified cutoffs, locked assessments, structured outcomes, independent contextual controls and comparable trajectories are not supplied in this projection.</p></div></div></section>';
}
function historicalComparison(){
 const q=Hparams(),s=HILselect(q.get('a'),q.get('b')),ids=s.pair?.map(r=>r.id)??[q.get('a'),q.get('b')];
 const options=id=>'<option value="">Select eligible record</option>'+HILcases().map(r=>'<option value="'+esc(r.id)+'" '+(r.id===id?'selected':'')+'>'+esc(r.title)+'</option>').join('');
 return '<section class="panel hil-intro"><div><span class="tag amber">PRIVATE REVIEW · PINNED ARCHIVE</span><h2>Historical comparison workbench</h2><p>Compare two eligible completed archive records, their recorded questions, evidence boundaries and source-coded context. No historical analogy is validated here.</p></div>'+Hlink('archive','Browse full archive')+'</section>'+
 '<section class="panel section"><h2>Select two archive records</h2><p>'+HILcases().length+' eligible completed records; protected forward cases, queued work and successor candidates excluded from comparison only. Full 37 / 31 inventory remains intact.</p><form id="hil-form" class="hil-form"><label>Case A<select id="hil-a" aria-label="Case A">'+options(ids[0])+'</select></label><label>Case B<select id="hil-b" aria-label="Case B">'+options(ids[1])+'</select></label><button type="submit">Compare cases</button></form></section>'+
 (s.error?'<section class="panel section" role="status"><h2>Comparison unavailable</h2><p>'+esc(s.error)+'</p></section>':HILbody(...s.pair))+
 '<section class="panel section"><h2>Continue investigation</h2><p>Independent workspaces; selection does not establish any historical-current or historical-forecast linkage.</p><div class="hil-links"><a href="#institutions">Institutional Monitor</a><a href="#evidence">Evidence Explorer</a><a href="#forecasts">Forecast Center</a></div></section>';
}
function initHIL(){const form=document.getElementById('hil-form');form.onsubmit=e=>{e.preventDefault();location.hash=Hhref('compare',{a:document.getElementById('hil-a').value,b:document.getElementById('hil-b').value})}}
