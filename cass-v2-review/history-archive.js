'use strict';
const H=window.CASS_HISTORY_DATA;
const Hviews={overview:'Research Overview',archive:'Historical Archive',compare:'Case Comparison',studies:'Research Studies',results:'Results & Validation',pipeline:'Research Pipeline'};
const Hstatus={'graded':'Graded','blind-complete':'Blind-complete','in-progress':'In progress','queued':'Queued'};
const Hmethod={'leg-attribution':'Leg-attribution','blind-observer':'Blind-observer','prediction-grade':'Prediction-grade'};
const Horder=['graded','blind-complete','in-progress','queued'];
const Hstudy=Object.fromEntries(H.studies.map(s=>[s.id,s]));
// Editorial research questions, not independently graded findings.
const HstudyGuide={
 'delegitimization-enclosure':'When do challenges to expertise become restrictions on the institution that could resolve them? This study examines capacity and the five-rung enclosure framework.',
 'forced-gate-docking':'When a system confronts a serious institutional challenge, what separates compliance and restoration from persistent rupture? Cases include proposed nulls and false-positive traps.',
 'norm-inversion':'Can the direction of changes in institutional norms distinguish different paths of consolidation? The batch is a registration of record, explicitly not blind.',
 'turning-window':'Do changes in conflict and institutional pressure precede historically identified turning windows? Retrospective comparisons do not establish a predictive cycle.',
 'mget-component-testing':'Can individual components of the material-generational framework be measured and tested against historical outcomes without conflating the different legs?',
 'cross-domain-predictive-transfer':'Do the analytical methods transfer across finance, healthcare, regulation and other domains? Historical exercises and active forward tests remain distinct.'
};
const Hrecord=Object.fromEntries(H.records.map(x=>[x.id,x]));
const Hcount=rows=>[rows.length,rows.filter(r=>!r.successor).length];
const Hnum=rows=>Hcount(rows).join(' / ');
const Hdisplay=rows=>Hnum(rows)+' gross / analytical';
const Hsorted=rows=>[...rows].sort((a,b)=>Horder.indexOf(a.status)-Horder.indexOf(b.status)||a.date.localeCompare(b.date)||a.id.localeCompare(b.id));
const Hhref=(view,params={})=>'#history?'+new URLSearchParams({view,...params}).toString();
const Hparams=()=>new URLSearchParams(location.hash.split('?')[1]||'');
const Hview=()=>Hviews[Hparams().get('view')]?Hparams().get('view'):'overview';
const Hlink=(view,label,params={})=>'<a class="lab-action" href="'+esc(Hhref(view,params))+'">'+esc(label)+'</a>';
const Hfoot=()=>'<footer class="foot"><span>Historical research archive v1.5 · Decision 029 · private review</span><span>Contract '+H.commit.slice(0,7)+' · 49 hashes verified · other sections retain earlier pins</span></footer>';
const HmethodText={'leg-attribution':'Examine how one or more components of a proposed mechanism relate to a historical outcome. Attribution is not proof of causation.','blind-observer':'Assess a historical problem using a restricted source set; the label does not prove independent blinding or eliminate model hindsight.','prediction-grade':'Compare an assessment with an outcome under its recorded grading method. A lifecycle label is not validation of predictive skill.'};
const HstatusText={'graded':'Source records a grade; this interface does not independently verify it.','blind-complete':'The source marks its exercise complete; independent blinding and grading are not established by the label.','in-progress':'An active investigation. Protect assessments before resolution.','queued':'An investigation awaiting work; no finding is inferred.'};
const Hnegative=H.records.filter(r=>r.source_phrase);
const Hlimits=[
 ['DISC-01','Antebellum identity','Identifier suffix differs from its documented 1844–1861 coding window. Original identity and coding dates retained.'],
 ['DISC-02','Linked successors','Six queued restatements are provisional successor candidates, not duplicate deletions or new analytical admissions.'],
 ['DISC-03','Tobacco linkage','The recorded linkage was reconciled to an existing parent identity; no source record was rewritten.'],
 ['DISC-04','Date meaning','Some queued record dates are entry dates, not historical cutoffs. The source does not store a separate cutoff date.'],
 ['DISC-05','Missing structured fields','Locked assessment, resolution, limitations, null-result field and version history are not supplied as structured values. No retrospective reconstruction.'],
 ['DISC-06','Free-text outcome windows','Windows are shown verbatim, not silently normalized or repaired.']
];
function history(){
 let view=Hview();
 return headline('Research Laboratory','Historical Laboratory','Explore the complete research archive, methods, competing explanations and what remains unresolved.',tag('Historical archive · v1.5'))+
 '<div class="history-nav" role="navigation" aria-label="Historical Laboratory views">'+Object.entries(Hviews).map(([k,label])=>'<a href="'+esc(Hhref(k))+'" '+(view===k?'class="active" aria-current="page"':'')+'>'+label+'</a>').join('')+'</div>'+
 '<div class="lab-denom"><strong>37 archive records / 31 analytical inventory</strong><span>Six linked successor candidates excluded pending admission. These are record counts, not independent observations. Pinned fixture · '+esc(H.as_of)+'.</span></div>'+
 ({overview:Hoverview,archive:Harchive,compare:historicalComparison,studies:Hstudies,results:Hresults,pipeline:Hpipeline}[view]())+Hfoot();
}
function Hoverview(){
 return '<section class="panel lab-intro"><div class="eyebrow">Research Overview</div><h2>Test the framework. Preserve the evidence. Expose its limitations.</h2><p>CASS investigates how institutions respond to stress, how authority is challenged, and whether material and generational pressure can explain or help anticipate change. Historical exercises are used to probe these ideas, not to prove them by selecting favorable cases.</p><div class="lab-flow"><div><b>Question and evidence</b><p>What was known at the time? What would falsify the proposed explanation?</p></div><span class="lab-arrow" aria-hidden="true">→</span><div><b>Assessment and outcome</b><p>Separate what was predicted from what was observed later.</p></div><span class="lab-arrow" aria-hidden="true">→</span><div><b>Review and revision</b><p>Preserve failures, unresolved cases and limits on inference.</p></div></div>'+Hlink('archive','Explore the archive')+' '+Hlink('compare','Compare historical cases')+'</section>'+
 '<div class="grid three section">'+metric('Archive inventory','37 / 31','Gross / analytical · 6 provisional successors')+metric('Source-graded records','13 / 13','Gross / analytical · not an accuracy rate')+metric('Research pipeline','17 / 11','Gross / analytical · queued and in progress')+'</div>'+
 '<div class="grid halves section">'+panel('<h2>Research methods</h2><p>Different designs answer different questions. Never pool them as one performance measure.</p>'+Object.entries(Hmethod).map(([id,label])=>'<div class="story"><div class="row"><h3>'+label+'</h3>'+tag(Hnum(H.records.filter(r=>r.method===id)))+'</div><p>'+HmethodText[id]+'</p>'+Hlink('archive','Browse records',{method:id})+'</div>').join('')+'<small>Counts shown gross / analytical.</small>')+
 panel('<h2>Scientific lifecycle</h2>'+Object.entries(Hstatus).map(([id,label])=>'<div class="story"><div class="row"><h3>'+label+'</h3>'+tag(Hnum(H.records.filter(r=>r.status===id)))+'</div><p>'+HstatusText[id]+'</p>'+Hlink('archive','Browse records',{status:id})+'</div>').join('')+'<small>Counts shown gross / analytical.</small>')+'</div>'+
 '<div class="grid halves section">'+panel('<h2>Research Studies</h2><p>Six presentation-only groupings help readers navigate overlapping investigations. They are not validated constructs, mutually exclusive samples or independent replications.</p>'+Hlink('studies','Explore research studies'))+
 panel('<h2>Results and transparency</h2><p>Source-identified failure phrases and design constraints are discoverable. Review-gated interpretations are deliberately withheld, rather than replaced with generated findings.</p>'+Hlink('results','Inspect results and limitations'))+'</div>'+
 '<section class="panel section"><h2>Institutional recovery research</h2><p>A separate deferred hypothesis asks whether recovery velocity declines after comparable shocks. Historical research may test trajectories, but no measured recovery series or validated early-warning signal is supplied.</p><a href="#methods">Read Research &amp; Methods</a></section>';
}
function Hfilters(defaultStatus='all'){
 const p=Hparams(),opts=(obj,selected,all)=>'<option value="all">'+all+'</option>'+Object.entries(obj).map(([v,l])=>'<option value="'+esc(v)+'" '+(selected===v?'selected':'')+'>'+esc(l)+'</option>').join('');
 return '<div class="filter history-filters"><input id="ha-search" placeholder="Search title, eligible question, or identity" aria-label="Search archive"><select id="ha-method" aria-label="Filter research method">'+opts(Hmethod,p.get('method'),'All methods')+'</select><select id="ha-status" aria-label="Filter lifecycle">'+opts(Hstatus,p.get('status')||defaultStatus,'All lifecycle states')+'</select><select id="ha-study" aria-label="Filter study">'+opts(Object.fromEntries(H.studies.map(x=>[x.id,x.label])),p.get('study'),'All studies')+'</select><select id="ha-admission" aria-label="Filter admission"><option value="all">All records</option><option value="included">Analytical inventory</option><option value="successors">Successor candidates</option></select><button id="ha-reset">Reset</button></div>';
}
function Harchive(){return '<section class="panel"><div class="row"><div><h2>Historical Archive</h2><p>Search all 37 records. Default order is source status, then recorded date, rather than outcome. Select a record for its source question, time boundaries and evidence references.</p></div>'+tag('37 / 31 records')+'</div>'+Hfilters()+'<div id="ha-count" class="meta" aria-live="polite"></div><div id="ha-rows"></div></section>';}
function HstudyCards(){
 return '<div class="grid halves section">'+H.studies.map(x=>{const rows=H.records.filter(r=>r.studies.includes(x.id));return panel('<h3>'+esc(x.label)+'</h3><div class="study-count">'+Hnum(rows)+' <small>gross / analytical</small></div><p>'+esc(HstudyGuide[x.id]||x.basis)+'</p><div class="history-actions">'+Hlink('studies','Explore study',{study:x.id})+Hlink('archive','View records',{study:x.id})+'</div>')}).join('')+'</div>';
}
function Hstudies(){const id=Hparams().get('study'),x=Hstudy[id];
 if(!x)return '<section class="panel"><h2>Research Studies</h2><p>These study groupings organize the archive by research question. A record can belong to more than one study; counts overlap and do not measure study power or validated performance.</p></section>'+HstudyCards();
 let rows=H.records.filter(r=>r.studies.includes(id));return '<section class="panel lab-intro">'+Hlink('studies','All research studies')+'<h2>'+esc(x.label)+'</h2><p>'+esc(HstudyGuide[x.id]||x.basis)+'</p><div class="study-count">'+Hnum(rows)+' <small>gross / analytical records</small></div><p class="meta">Presentation classification only · cross-study overlap retained.</p>'+Hlink('archive','Inspect associated records',{study:id})+'</section>'+
 (id==='delegitimization-enclosure'?'<div id="enclosure-study" class="section">'+enclosureStudy()+'</div>':'<section class="panel section"><h2>Study record inventory</h2><p>Source questions and evidence references are available below. Reviewed findings are not yet eligible for display.</p>'+HrecordTable(rows)+'</section>');
}
function Hresults(){
 return '<section class="panel"><h2>Results &amp; Validation</h2><p>Scientific rigor requires failures to be as discoverable as successes. Source-flagged phrases are preserved exactly where eligible; they are not converted into outcome codes or a new success rate. The archive does not supply independently verified structured grades.</p><div class="grid halves section">'+metric('Source-graded','13 / 13','Gross / analytical · no skill score')+metric('Reviewable source flags',Hnum(Hnegative),'Gross / analytical · not all are negative results')+'</div></section>'+
 '<section class="panel section"><h2>Source-flagged findings and design limits</h2><p>Includes explicit negative findings, design limitations and a negative-case label. An absence of a phrase is not evidence of success.</p>'+table(['Record','Reported phrase','Lifecycle','Details'],Hsorted(Hnegative).map(r=>[esc(r.title),tag(r.source_phrase,'amber'),esc(Hstatus[r.status]),'<button class="link ha-inspect" data-id="'+esc(r.id)+'">Inspect</button>']))+'</section>'+
 '<section class="panel section"><h2>Graded archive</h2><p>All graded records are accessible, irrespective of result. The source grade itself has not been imported as a structured outcome.</p>'+HrecordTable(H.records.filter(r=>r.status==='graded'))+'</section>'+
 '<section class="panel section"><h2>Limitations and discrepancy register</h2>'+Hlimits.map(([id,a,b])=>'<div class="story"><div class="row"><h3>'+esc(a)+'</h3>'+tag(id)+'</div><p>'+esc(b)+'</p></div>').join('')+'</section>';
}
function Hpipeline(){
 const rows=H.records.filter(r=>['in-progress','queued'].includes(r.status));return '<section class="panel lab-intro"><h2>Research Pipeline</h2><p>See ongoing and planned investigations without treating them as evidence. Active forecasts and sealed assessments remain protected until authorized resolution.</p><div class="grid three section">'+metric('Pipeline',Hnum(rows),'Gross / analytical')+metric('In progress',Hnum(rows.filter(r=>r.status==='in-progress')),'Gross / analytical')+metric('Queued',Hnum(rows.filter(r=>r.status==='queued')),'Gross / analytical · includes six successors')+'</div></section>'+
 '<section class="panel section"><h2>Active and queued archive</h2><p>Source metadata only for protected forward cases; queued records have no assessed outcome.</p>'+HrecordTable(rows)+'</section>'+
 '<section class="panel section"><h2>Successor candidates</h2><p>Six related restatements carry revised questions or windows. Decision 029 excludes them from analytical inventory until separate admission review. The linked parent remains intact.</p>'+HrecordTable(rows.filter(r=>r.successor))+'</section>';
}
function HrecordTable(rows){
 return table(['Record / domain','Method / lifecycle','Recorded date','Admission','Details'],Hsorted(rows).map(r=>['<b>'+esc(r.title)+'</b><br><small>'+fmt(r.domain)+'</small>'+ (r.protected?'<br>'+tag('Protected assessment','amber'):''),esc(Hmethod[r.method])+'<br>'+tag(Hstatus[r.status]),esc(r.date)+'<br><small>'+ (r.date_meaning==='entry_date'?'Entry date':'Historical as-of label')+'</small>',r.successor?tag('Linked successor','amber'):tag('Included'),'<button class="link ha-inspect" data-id="'+esc(r.id)+'">Inspect</button>']))+(rows.length?'':empty('No matching records','Adjust the archive filters.'));
}
function HsourceList(label,values){return '<div class="story"><h3>'+label+'</h3>'+(values.length?'<ul class="history-sources">'+values.map(v=>'<li>'+esc(v)+'</li>').join('')+'</ul>':'<p class="meta">No references supplied.</p>')+'</div>'}
function Hdetail(id){
 let r=Hrecord[id];if(!r)return;
 openDetails(r.title,(HILeligible(r)?'<a class="lab-action hil-modal-link" href="'+esc(HILhref(r.id,HILdefault.find(x=>x!==r.id)))+'">Compare this case</a>'+' ':'')+tag(Hstatus[r.status])+ (r.successor?' '+tag('Linked successor candidate','amber'):'')+details([['Record identity',r.id],['Domain',r.domain],['Research method',Hmethod[r.method]],['Recorded date',r.date],['Date meaning',r.date_meaning==='entry_date'?'Entry date (not a cutoff)':'Historical as-of label; not a verified cutoff'],['Outcome window',r.window],['Analytical inventory',r.successor?'Excluded pending separate admission':'Included; not statistical independence'],['Linked parent',r.linked_to],['Information cutoff date',null],['Locked assessment',null],['Structured outcome resolution',null],['Scientific validation','Not established by lifecycle']])+
 (r.protected?notice('Active forward case. Question, evidence references, assessment and interpretation withheld in this owner-review projection.'):('<div class="story"><h3>Recorded research question</h3><p>'+(r.question_status==='available'?esc(r.question):esc(r.question_status==='withheld'?'Question withheld by projection rule.':'No question supplied.'))+'</p></div>'+HsourceList('Pre-outcome references (source labels, not verified cutoff)',r.pre_sources)+HsourceList('Grading references (not independently verified)',r.grading_sources)+(r.source_omissions?'<p class="meta">'+r.source_omissions+' internal or restricted reference(s) represented by withholding placeholders.</p>':'')+(r.source_phrase?'<div class="callout"><h3>Explicit source phrase</h3><p>'+esc(r.source_phrase)+'</p><small>Not a structured grade or independently verified finding.</small></div>':'')))+
 '<div class="story"><h3>Interpretation and limitations</h3><p>Original free-text findings require PI review and are not delivered to the browser. Structured methodological limitations and version history are not supplied. Missing fields are not retroactively reconstructed.</p></div><div class="story"><h3>Research study membership</h3><p>'+r.studies.map(k=>esc(Hstudy[k].label)).join(' · ')+'</p><small>Navigation classification only; groups can overlap.</small></div>'+source('D07 v1.5','Decision 029; '+H.commit.slice(0,7)+'; approved projection only'));
 const compareLink=document.querySelector('#dialog-content .hil-modal-link');if(compareLink)compareLink.onclick=()=>dialog.close();
}
function Hbind(){document.querySelectorAll('.ha-inspect').forEach(b=>b.onclick=()=>Hdetail(b.dataset.id))}
function HarchiveRows(){
 const val=id=>document.getElementById(id).value;let q=val('ha-search').toLowerCase().trim(),m=val('ha-method'),s=val('ha-status'),t=val('ha-study'),a=val('ha-admission');
 const rows=H.records.filter(r=>(!q||(r.title+' '+r.domain+' '+r.id+' '+(r.question||'')).toLowerCase().includes(q))&&(m==='all'||r.method===m)&&(s==='all'||r.status===s)&&(t==='all'||r.studies.includes(t))&&(a==='all'||(a==='successors'?r.successor:!r.successor)));
 document.getElementById('ha-count').textContent=Hdisplay(rows)+' records shown · archive total 37 / 31';document.getElementById('ha-rows').innerHTML=HrecordTable(rows);Hbind();
}
function initHistory(){let v=Hview();Hbind();if(v==='compare')initHIL();if(v==='archive'){let ids=['ha-search','ha-method','ha-status','ha-study','ha-admission'];ids.forEach(id=>document.getElementById(id).addEventListener(id==='ha-search'?'input':'change',HarchiveRows));document.getElementById('ha-reset').onclick=()=>{ids.forEach(id=>document.getElementById(id).value=id==='ha-search'?'':'all');HarchiveRows()};HarchiveRows()}if(v==='studies'&&Hparams().get('study')==='delegitimization-enclosure')initEnclosure()}
