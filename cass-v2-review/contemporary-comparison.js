'use strict';
/* CASS-CIC-001 — review-only juxtaposition of existing D01 and D07 projections.
 * Neither case selection nor metadata overlap establishes a historical analog. */
const CICview=()=>new URLSearchParams(location.hash.split('?')[1]||'').get('view')==='contemporary';
const CIChref=(dial,record)=>'#institutions?'+new URLSearchParams({view:'contemporary',...(dial?{dial}:{}),...(record?{record}:{})}).toString();
function CICselect(dial,record){
 const x=dial===null||dial===''?null:di.current.find(d=>d.name===dial);
 const r=record===null||record===''?null:HILcases().find(h=>h.id===record);
 if((dial&& !x)||(record&&!r))return {error:'Unknown or ineligible selection. No reading or archive record was substituted.'};
 return {x,r,ready:!!(x&&r)};
}
function CICreading(x){
 if(!di.current.includes(x))return '';
 return '<section class="panel cic-reading"><span class="tag amber">D01 · OWNER-PRIVATE REVIEW</span><h2>'+esc(x.name)+'</h2><div class="cic-reading-value"><strong>'+esc(x.score)+'</strong>'+tag(x.band,colors[x.band])+'</div><p>Hand-reviewed impairment instrument, not a probability. Pinned review date, not live conditions.</p>'+
 details([['Reviewed',x.reviewed],['Previous supplied score',x.prev_score],['Source-reported delta',x.delta],['Derived set version',x.set_version],['Set attribution',x.set_version_source.derivation],['Reviewer',x.reviewer],['Original rationale','Withheld pending field review']])+
 '<p class="cic-note">No new observation, mechanism attribution or matched historical measurement is supplied. The original instrument record remains unchanged.</p><a href="#institutions">Open Institutional Monitor</a></section>';
}
function CICarchive(r){
 if(!HILeligible(r))return '';
 return '<section class="panel cic-archive"><span class="tag">D07 · '+esc(Hstatus[r.status])+'</span><h2>'+esc(r.title)+'</h2><p>'+esc(r.question)+'</p>'+details([['Record identity',r.id],['Recorded as-of label',r.date],['Outcome window (verbatim)',r.window],['Research method',Hmethod[r.method]],['Verified cutoff',null],['Structured outcome',null]])+
 '<h3>Source-coded context</h3>'+HILcoding(r)+'<p class="cic-note">Source coding is not a measured D01 dial, validated trajectory or independent finding.</p>'+
 '<h3>Reported source flag</h3>'+(r.source_phrase?'<p class="hil-flag">'+esc(r.source_phrase)+'</p>':'<p>None supplied; not evidence of success.</p>')+'<button class="link ha-inspect" data-id="'+esc(r.id)+'">Inspect archive record</button></section>';
}
function CICdimensions(x,r){
 const rows=[
 ['Measurement', 'D01 hand-reviewed impairment score and source band', 'D07 '+Hmethod[r.method]+' exercise; source-coded context where available', 'Different constructs and scales; no conversion.'],
 ['Unit of observation',x.name,r.domain+' · '+r.title,'Institutional unit and archive episode not established as equivalent.'],
 ['Time basis',x.reviewed+' · pinned review',r.date+' · historical as-of label; '+r.window,'Cutoffs, horizons and comparable intervals not established.'],
 ['Mechanism', 'Original rationale withheld', 'Recorded question, not a verified causal finding','Mechanism correspondence unassessed.'],
 ['Outcome and recovery','No qualified recovery time series','Structured outcome / time series not supplied','No shared outcome definition, recovery velocity or trajectories.']
 ];
 return '<section class="panel section"><h2>Structural differences</h2><p>These are review boundaries, not a similarity score.</p><div class="hil-matrix">'+rows.map(([label,a,b,n])=>'<div class="cic-dim"><h3>'+esc(label)+'</h3><div><small>D01 observation</small><p>'+esc(a)+'</p></div><div><small>D07 archive record</small><p>'+esc(b)+'</p></div><p class="cic-note">'+esc(n)+'</p></div>').join('')+'</div></section>';
}
function CICbody(x,r){
 return '<section class="panel cic-decision section"><div><span class="tag amber">UNASSESSED CANDIDATE · NO MATCH ESTABLISHED</span><h2>Comparison disposition</h2><p>Selection proposes a pair for investigation only. There is no adjudicated evidence that these cases share a mechanism, outcome or forecast risk.</p></div><div class="cic-status"><small>Qualified comparison</small><b>Not established</b><small>Forecast implication</small><b>Not assessed</b></div></section>'+
 '<div class="hil-two section">'+CICreading(x)+CICarchive(r)+'</div>'+CICdimensions(x,r)+
 '<section class="panel section"><h2>Evidence and counterevidence</h2><p>Historical source references are preserved as labels, not verified supporting evidence for the selected contemporary pairing.</p><div class="hil-two"><div class="cic-sub"><h3>Contemporary evidence boundary</h3><p>Available: D01 hand-review reading, prior supplied score and set attribution. Underlying rationale is withheld. No current mechanism or independent event evidence projected.</p><p class="cic-note">Supporting analog evidence: not supplied.<br>Contradictory analog evidence: not supplied.</p><a href="#evidence">Inspect Evidence Explorer separately</a></div><div class="cic-sub"><h3>Historical reference stages</h3>'+HILrefs('Pre-outcome references (cutoff not verified)',r.pre_sources)+HILrefs('Grading references (not independently verified)',r.grading_sources)+(r.source_omissions?'<p class="cic-note">'+r.source_omissions+' restricted or internal reference(s) represented by withholding placeholders.</p>':'')+'</div></div></section>'+
 '<section class="panel section"><h2>Competing explanations and potential falsifiers</h2><p>Unregistered research prompts, not CASS hypotheses admitted for testing. No measurement threshold or outcome has been locked for this pair.</p><div class="cic-hypotheses">'+[
 ['Shared functional constraint','Investigate whether the same mechanism impaired a comparable institutional function in both settings.','Independent observations establish the proposed shared mechanism with compatible outcomes and time boundaries.','Evidence shows the mechanism was absent in either setting, or the specified function continued despite the proposed constraint.'],
 ['Different mechanisms, similar labels','Similar language could describe different legal, organizational or historical processes.','Independent contextual evidence identifies materially different mechanisms, actors or outcome definitions.','A prospectively specified common mechanism explains both cases and withstands a credible alternative test.'],
 ['Measurement or documentation artifact','Apparent resemblance could be created by instrument definitions, source selection or retrospective framing.','The apparent relation changes when source coverage, definitions or comparison windows are aligned.','The relation survives a predeclared harmonized observation protocol and independent evidence review.']
 ].map(([h,q,yes,no])=>'<article class="cic-sub"><h3>'+esc(h)+'</h3><p>'+esc(q)+'</p><div class="cic-condition"><b>Would strengthen</b><p>'+esc(yes)+'</p></div><div class="cic-condition"><b>Would weaken or falsify the candidate explanation</b><p>'+esc(no)+'</p></div></article>').join('')+'</div><p class="cic-note">These are conditional design prompts; no evidence retrieval, registered hypothesis, inference, calibration or forecast change occurred.</p></section>'+
 '<section class="panel section"><h2>Next evidence required</h2><ul><li>Independent, dated observations of the same institutional function and a comparable outcome definition.</li><li>Predeclared source eligibility, cutoff and comparison units; explicit source dependence and alternative explanations.</li><li>Prospective falsifier and adjudication rules, with a separate review decision before any qualified analog or forecast use.</li></ul><div class="hil-links"><a href="#history?view=compare">Historical case comparison</a><a href="#forecasts">Forecast Center (independent ledger)</a><a href="#methods">Research &amp; Methods</a></div><p class="cic-note">Workspace navigation does not carry selected observations into a forecast assessment or assign a probability.</p></section>';
}
function contemporaryComparison(){
 const q=new URLSearchParams(location.hash.split('?')[1]||''),s=CICselect(q.get('dial'),q.get('record'));
 const opts=(items,selected,id,label)=>'<option value="">Select '+label+'</option>'+items.map(r=>'<option value="'+esc(id(r))+'" '+(id(r)===selected?'selected':'')+'>'+esc(id===CICdialName?r.name:r.title)+'</option>').join('');
 return headline('Intelligence Terminal','Institutional Monitor','Investigate a contemporary observation beside a historical record, without asserting equivalence.',tag('PRIVATE REVIEW'))+
 '<section class="panel cic-intro"><div><span class="tag amber">PINNED REVIEW DATA · NOT LIVE</span><h2>Contemporary intelligence comparison</h2><p>Choose an eight-dial review reading and an eligible historical archive record. No default pair, similarity ranking or empirical mapping.</p></div><a href="#institutions">Back to Institutional Monitor</a></section>'+
 '<section class="panel section"><h2>Choose a candidate pair</h2><p>Eight readings from the same reviewed set; historical admission-only readings excluded. '+HILcases().length+' completed eligible archive records, with protected and provisional entries excluded.</p><form id="cic-form" class="hil-form"><label>Institutional reading<select id="cic-dial" aria-label="Institutional reading">'+opts(di.current,q.get('dial'),CICdialName,'a reading')+'</select></label><label>Historical record<select id="cic-record" aria-label="Historical record">'+opts(HILcases(),q.get('record'),CICrecordId,'a record')+'</select></label><button type="submit">Inspect candidate</button></form></section>'+
 (s.error?'<section class="panel section" role="status"><h2>Comparison unavailable</h2><p>'+esc(s.error)+'</p></section>':s.ready?CICbody(s.x,s.r):'<section class="panel section" role="status"><h2>No comparison selected</h2><p>Choose both records before reviewing the comparison. No analog or forecast result is inferred.</p></section>')+footer();
}
const CICdialName=x=>x.name,CICrecordId=r=>r.id;
function initCIC(){document.getElementById('cic-form').onsubmit=e=>{e.preventDefault();location.hash=CIChref(document.getElementById('cic-dial').value,document.getElementById('cic-record').value)};Hbind()}
