#!/usr/bin/env node
/* verify_prod.js — CASS prod-surface gate. Single entry point for every push.
 * usage: node verify_prod.js --mode=prepush [--dir=.]   (local files, pre-commit)
 *        node verify_prod.js --mode=postdeploy --url=https://... (live pages)
 * exit 0 = all checks pass, exit 1 = at least one FAIL. WARN never fails a run.
 */
const fs=require('fs'),path=require('path');
// jsdom lives outside the repo (never committed) and outside /tmp (wiped on sleep)
const {createRequire}=require('module');
const GATE_HOME=process.env.CASS_GATE_HOME||path.join(process.env.HOME||'/root','.cass-gate');
let JSDOM;
try{ JSDOM=require('jsdom').JSDOM; }
catch(e){ JSDOM=createRequire(path.join(GATE_HOME,'node_modules/'))('jsdom').JSDOM; }
const A=process.argv.slice(2);
const arg=(k,d)=>{const h=A.find(x=>x.startsWith('--'+k+'='));return h?h.split('=').slice(1).join('='):d;};
const MODE=arg('mode','prepush'), DIR=path.resolve(arg('dir','.')), URLBASE=arg('url','');
const today=new Date().toISOString().slice(0,10);
const R=[]; const pass=(p,m)=>R.push(['PASS',p,m]); const fail=(p,m)=>R.push(['FAIL',p,m]); const warn=(p,m)=>R.push(['WARN',p,m]);
const daysBetween=(a,b)=>Math.round((new Date(b)-new Date(a))/864e5);

async function loadPage(file){
  const html=fs.readFileSync(path.join(DIR,file),'utf8');
  const dataTxt=fs.readFileSync(path.join(DIR,'data.json'),'utf8');
  const dom=new JSDOM(html,{runScripts:'dangerously',url:'https://gate.invalid/'+encodeURIComponent(file),
    beforeParse(w){ w.fetch=(u)=>{ // serve the real local file the page asks for
                      let rel=decodeURIComponent(String(u).split('?')[0]);
                      try{ rel=decodeURIComponent(new URL(u,'https://gate.invalid/'+encodeURIComponent(file)).pathname).replace(/^\//,''); }catch(e){}
                      let body; try{ body=fs.readFileSync(path.join(DIR,rel),'utf8'); }catch(e){ body=dataTxt; }
                      return Promise.resolve({ok:true,json:()=>Promise.resolve(JSON.parse(body)),text:()=>Promise.resolve(body)}); };
                    w.console.error=()=>{}; w.console.warn=()=>{}; }});
  await new Promise(r=>setTimeout(r,2500));
  return {dom,doc:dom.window.document,data:JSON.parse(dataTxt),html};
}
const txt=s=>String(s||'').replace(/\s+/g,' ').trim();

function proseText(doc){
  const c=doc.body.cloneNode(true);
  c.querySelectorAll('script,style,noscript,template').forEach(n=>n.remove());
  return txt(c.textContent);
}

async function main(){
  const data=JSON.parse(fs.readFileSync(path.join(DIR,'data.json'),'utf8'));

  /* ---------- canonical-source checks (independent of any page) ---------- */
  {
    const P='/space/prediction/', files=fs.readdirSync(P).filter(f=>f.endsWith('.json')&&!f.startsWith('.'));
    const REQ=['card_class','resolution','window_closes','grace_horizon','grace_locked','skill_eligible','public_status'];
    const miss=[];
    for(const f of files){const o=JSON.parse(fs.readFileSync(P+f,'utf8'));
      const gaps=REQ.filter(k=>!(k in o)); if(gaps.length)miss.push(f+':'+gaps.join(','));}
    miss.length?fail('schema.complete',`${miss.length} prediction(s) missing card-schema fields — ${miss.slice(0,3).join(' | ')}`)
               :pass('schema.complete',`all ${files.length} predictions carry the card schema`);
    const und=[]; for(const f of files){const o=JSON.parse(fs.readFileSync(P+f,'utf8'));
      if(['hit','miss'].includes(o.resolution)&&!o.resolution_date)und.push(f);}
    und.length?fail('schema.resolution_dates',`${und.length} resolved card(s) with no resolution_date — ${und.slice(0,3).join(', ')}`)
              :pass('schema.resolution_dates','every scored outcome is dated');
    const unl=[]; for(const f of files){const o=JSON.parse(fs.readFileSync(P+f,'utf8'));
      if(o.grace_locked===true&&!o.grace_locked_date)unl.push(f);}
    unl.length?fail('schema.grace_lock',`${unl.length} card(s) claim a locked grace horizon with no lock date`)
              :pass('schema.grace_lock','grace-lock claims are all dated');
  }



  /* ---------- record-level reconciliation: data.json predictions[] vs /space/prediction (Phase 1B item 1).
     Counts are not the test: every eligible card is keyed by basename and compared field by
     field. The eligibility exclusion list is pinned at eligibility_exclusions.json and its
     digest is verified first, so an eligibility change fails the gate before any record is
     compared. NON-OVERRIDABLE INTEGRITY CHECK: there is no flag, env var or argument that
     skips it, and a missing source, list or digest is a FAIL (fail closed), never a WARN.
     No mtime, no network, no cache — /space and the pinned list only. */
  {
    const REC_FIELDS=['card_class','resolution','resolution_date','window_closes','grace_horizon','grace_locked','skill_eligible','public_status','status','anchor_grade','anchor_type','anchor_source','window_opens','window_basis','expiry_date','expiry_basis','tracking_state','title','statement','date_made'];
    const SP='/space/prediction/';
    const EFL=path.join(DIR,'eligibility_exclusions.json');
    let OK=[]; let er=null;
    try{
      const e=JSON.parse(fs.readFileSync(EFL,'utf8'));
      const canon=JSON.stringify((e.exclusions||[]).slice().sort());
      const dig=require('crypto').createHash('sha256').update(canon,'utf8').digest('hex');
      if(!Array.isArray(e.exclusions)) er='eligibility list has no exclusions array';
      else if(dig!==e.exclusions_digest_sha256) er=`eligibility list digest ${dig.slice(0,12)} differs from the pinned digest — the list was altered outside its version`;
      else OK=new Set(e.exclusions);
      /* Phase 2B — authorization integrity. The eligibility list beside the data is a working
         copy; its authority is the separately held authorization record outside the repo,
         pinned here by digest. A self-consistent re-pin of the list (exclusions and digest
         both rewritten) passes the digest check above but cannot pass this one.
         NON-OVERRIDABLE, fail closed. */
      /* The path may be redirected for isolated replay (--auth-record=DIR/eligibility_authorization.json)
         so tests never touch the operational record. The redirect CANNOT bypass: the record's sha256
         is still checked against the constant below, so only a byte-identical copy passes. */
      const AUTH=arg('auth-record','/rool-drive/CASS-Pipeline-Authorizations/eligibility_authorization.json');
      const AUTH_SHA='92137ac53b73c54a010e9bd44515018982fdc1b67c5a4ac0c2ab6d0183d04feb';
      let araw=null, a=null, aerr=null;
      try{ araw=fs.readFileSync(AUTH); }catch(e2){ aerr='authorization record unreadable or missing: '+e2.message.slice(0,70); }
      if(!aerr){
        const adig=require('crypto').createHash('sha256').update(araw).digest('hex');
        if(adig!==AUTH_SHA) aerr=`authorization record digest ${adig.slice(0,12)} differs from the pinned ${AUTH_SHA.slice(0,12)} — the record was altered`;
        else{
          try{ a=JSON.parse(araw.toString('utf8')); }catch(e3){ aerr='authorization record is not valid JSON'; }
          if(a){
            const rdig=require('crypto').createHash('sha256').update(JSON.stringify((a.exclusions||[]).slice().sort()),'utf8').digest('hex');
            if(a.status!=='active') aerr='authorization record is not active';
            else if(!a.effective_date||!a.pi_approval||!a.pi_approval.reference) aerr='authorization record lacks effective date or PI approval reference';
            else if(a.policy_version!==(e.version||a.policy_version)) aerr=`policy version ${e.version} differs from authorized ${a.policy_version}`;
            else if(a.exclusions_digest_sha256!==rdig) aerr='authorized list digest does not match the authorized exclusions';
            else if(rdig!==e.exclusions_digest_sha256) aerr='eligibility list differs from the authorized list (unauthorized change)';
            else if(JSON.stringify((a.exclusions||[]).slice().sort())!==JSON.stringify((e.exclusions||[]).slice().sort())) aerr='eligibility exclusions differ from the authorized exclusions';
          }
        }
      }
      if(aerr){ fail('record.authorization',aerr); er='eligibility not established: '+aerr; }
      else{ pass('record.authorization',`eligibility authorized: ${a.authorization_id}, policy v${a.policy_version}, effective ${a.effective_date}, ${a.exclusions_count} exclusions, authorization record ${AUTH_SHA.slice(0,12)}`); }
    }catch(err){ er='eligibility_exclusions.json unreadable or missing: '+err.message.slice(0,80); }
    if(er) fail('record.eligibility',er);
    else{
      pass('record.eligibility',`eligibility list pinned: ${OK.size} exclusions, digest ${JSON.parse(fs.readFileSync(EFL,'utf8')).exclusions_digest_sha256.slice(0,12)}`);
      let exp={};
      try{
        for(const f of fs.readdirSync(SP).filter(x=>x.endsWith('.json')&&!x.startsWith('.'))){
          const b=f.slice(0,-5); if(OK.has(b)) continue;
          exp[b]=JSON.parse(fs.readFileSync(SP+f,'utf8'));
        }
      }catch(err){ er='source unreadable: '+err.message.slice(0,80); }
      if(er) fail('record.reconcile',er);
      else{
        const preds=Array.isArray(data.predictions)?data.predictions:[];
        const seen={},dups=[]; for(const p of preds){const b=p&&p.basename; if(b in seen) dups.push(b); seen[b]=p;}
        const missing=Object.keys(exp).filter(b=>!(b in seen)).sort();
        const unexpected=Object.keys(seen).filter(b=>!(b in exp)).sort();
        const altered=[];
        for(const b of Object.keys(exp).filter(b=>b in seen)){
          for(const k of REC_FIELDS) if(k in exp[b] && JSON.stringify(seen[b][k])!==JSON.stringify(exp[b][k])) altered.push(b+'.'+k);
        }
        const total=missing.length+unexpected.length+dups.length+altered.length;
        const which=missing.length?` missing: ${missing.slice(0,3).join(', ')}`:'';
        total?fail('record.reconcile',`${missing.length} missing, ${unexpected.length} unexpected, ${dups.length} duplicate, ${altered.length} altered field(s) across ${new Set(altered.map(a=>a.split('.')[0])).size} card(s) against ${Object.keys(exp).length} eligible cards${which}`)
             :pass('record.reconcile',`${preds.length} predictions reconcile to ${Object.keys(exp).length} eligible /space cards — 0 missing, 0 unexpected, 0 duplicate, 0 altered`);
      }
    }
  }

  /* ---------- the data dictionary must survive as data ----------
     2026-12-01: six entries were appended to DICT with trailing double commas and one
     with no comma at all. Array elisions are legal JS, so nothing failed to parse; DICT
     simply gained undefined members, render() threw at DICT.map(r=>r[0]), and the catch
     around the data layer blanked the whole board with "Cannot read properties of
     undefined". 176 checks were green. Parse the literal, count the holes. */
  {
    const t=fs.readFileSync(path.join(DIR,'Internal Telemetry.html'),'utf8');
    const i=t.indexOf('const DICT=[');
    const j=i<0?-1:t.indexOf('\n];',i);
    if(i<0||j<0) fail('dict.entries','no DICT literal found on the promoted page');
    else{
      let arr=null, why='';
      try{ arr=require('vm').runInNewContext(t.slice(i+11,j+2)+'',{},{timeout:1000}); }
      catch(e){ why=e.message; }
      if(!Array.isArray(arr)) fail('dict.entries',`DICT did not evaluate to an array${why?': '+why:''}`);
      else{
        const bad=[];
        for(let k=0;k<arr.length;k++){
          const r=arr[k];
          if(!(k in arr)){ bad.push(k+': hole'); continue; }
          if(!Array.isArray(r)){ bad.push(k+': '+typeof r); continue; }
          const wrong=[0,1,2].filter(c=>typeof r[c]!=='string');
          if(r.length!==3||wrong.length) bad.push(k+`: ${r.length} fields`);
        }
        bad.length?fail('dict.entries',`${bad.length} malformed DICT entr${bad.length===1?'y':'ies'} — ${bad.slice(0,4).join(' | ')}`)
                  :pass('dict.entries',`all ${arr.length} dictionary entries are three-string rows, no holes`);
        if(arr.length<20) warn('dict.entries',`only ${arr.length} entries — the dictionary may have been truncated`);
      }
    }
    if(/,\s*,/.test(t.slice(i+11,j+2))) fail('dict.entries','DICT literal contains a double comma (array elision)');
  }

  /* ---------- the promoted page must carry no staging furniture ----------
     2026-11-11: found live with the footer reading "Preview page, staging only" and 113
     checks green. Nothing looked for it. The promoted file is generated from preview.html,
     so any scrub that silently stops matching ships staging copy to the public. */
  {
    const t=fs.readFileSync(path.join(DIR,'Internal Telemetry.html'),'utf8');
    const marks=[];
    if(/class="mockbar"/.test(t)) marks.push('staging bar present');
    if(/\(STAGING\)/.test(t)) marks.push('title says STAGING');
    if(/staging only|staging preview build/i.test(t)) marks.push('a note still calls the page staging');
    if(/<span class="ftver">[^<]*-(?:preview|staging)<\/span>/.test(t)) marks.push('footer version carries a -preview suffix');
    if(/class="staging-tag"/.test(t)) marks.push('a .staging-tag span survived the scrub');
    const h1=(t.match(/<h1>([\s\S]*?)<\/h1>/)||[])[1]||'';
    if(/preview|staging/i.test(h1)) marks.push(`h1 reads "${h1.replace(/<[^>]+>/g,'').trim()}"`);
    const stampLines=t.split('\n').filter(l=>l.includes('"stamp"'));
    if(stampLines.some(l=>l.includes('reads the same data.json the live board does'))) marks.push('stamp still says the page is not the live board');
    marks.length?fail('deploy.no-staging-furniture',`promoted page is not shippable: ${marks.join('; ')}`)
               :pass('deploy.no-staging-furniture','promoted page carries no staging furniture');
  }

  /* ---------- promoted prose must not deny its own promotion ----------
     2026-11-17: the v4.36 footer shipped live with a change-log entry that said
     "the promoted page does not carry the section yet, because this is a staging
     build awaiting approval" — and every check passed, because docs.changelog only
     asked whether the footer version appeared in an entry, never whether the entry
     described the page it was printed on. A shipped page whose own text says it is
     not shipped is worse than a missing entry: the reader is told the thing they
     are looking at does not exist. Checked on the promoted page only. */
  if(MODE==='postdeploy'||MODE==='prepush'){
    try{
      const live=fs.readFileSync(path.join(DIR,'Internal Telemetry.html'),'utf8');
      const deny=/(does not carry the section|not yet promoted|staging build awaiting approval|awaiting approval|staging only)/i;
      const m=live.match(deny);
      m?fail('promote.prose',`promoted page contradicts its own status: "${live.slice(Math.max(0,m.index-60),m.index+60).replace(/<[^>]+>/g,'').trim()}"`)
       :pass('promote.prose','promoted page does not deny its own promotion');
    }catch(e){fail('promote.prose','cannot read promoted page: '+e.message);}
  }

  /* ---------- generator sources must be committed with their output ---------- */
  if(MODE==='prepush'){
    try{
      const {execSync}=require('child_process');
      // sync_data.sh runs this AFTER `git add -A`, so a clean index means the fix
      // is in the commit. Only unstaged (index char ' ') or untracked '??' count.
      const dirty=execSync("git status --porcelain -- '*.py' '*.sh' '*.css' '*.js'",{cwd:DIR,encoding:'utf8'})
        .split('\n').filter(l=>l&&!/node_modules/.test(l))
        .filter(l=>/^\?\?|^ [MDAR]/.test(l));
      dirty.length?fail('source.committed',`generator/source file(s) uncommitted — next rebuild reverts the fix: ${dirty.map(d=>d.replace(/^[A-Z?!]{1,2}\s+/,'')).join(', ')}`)
                  :pass('source.committed','every generator and source file is committed with its output');
    }catch(e){warn('source.committed','git unavailable — could not check source/output parity');}
  }

  /* ---------- data-layer freshness (the root-cause class) ---------- */
  {
    const gen=data.meta&&data.meta.generated;
    const gd=gen&&!isNaN(new Date(gen))?daysBetween(gen,today):null;
    (gd!==null&&gd>1)?fail('data.generated',`data.json stamped ${gen} — ${gd}d behind today`):pass('data.generated',`data.json stamped ${gen}`);
    const ds=(data.mget_ledger||[]).map(e=>String(e.date||'').slice(0,10)).filter(Boolean).sort();
    const nd=ds[ds.length-1];
    (nd&&daysBetween(nd,today)>2)?fail('data.ledger_fresh',`newest ledger entry ${nd} — ${daysBetween(nd,today)}d behind`):pass('data.ledger_fresh',`newest ledger entry ${nd}`);
  }

  /* ---------- generated flow panel (2026-11-09) ----------
     The E panel was hand-built on 11-07 and went stale in two days: a derived number
     that was not derived at build time. Three things are checked so it cannot happen
     again silently: the panel must be as new as the export carrying it; the counts
     must reconcile against the object count it claims; and the declared-dedupe
     arithmetic must close (objects - merged - undated = unique dated), because that
     subtraction IS the series denominator. */
  if(data.flow_panel){
    const fp=data.flow_panel, gen=(data.meta&&data.meta.generated)||data.generated;
    fp.generated===gen?pass('flow_panel.fresh',`flow panel generated ${fp.generated}, same as export`)
      :fail('flow_panel.fresh',`flow panel generated ${fp.generated} but export is ${gen} — panel is stale by design failure`);
    const i=fp.integrity||{};
    const e=fp.panels&&fp.panels.find(p=>p.id==='e-leg-flow');
    const sumSer=e?e.series.reduce((a,b)=>a+(b.raw||0),0):null;
    (e&&sumSer===i.unique_dated)?pass('flow_panel.reconcile',`${sumSer} events in the series = ${i.unique_dated} unique dated`)
      :fail('flow_panel.reconcile',`series sums to ${sumSer} but integrity claims ${i.unique_dated} unique dated`);
    const calc=(i.objects||0)-(i.merged_pairs||[]).length-(i.undated_excluded||[]).length;
    calc===i.unique_dated?pass('flow_panel.dedupe',`${i.objects} objects − ${(i.merged_pairs||[]).length} merged − ${(i.undated_excluded||[]).length} undated = ${calc}`)
      :fail('flow_panel.dedupe',`dedupe arithmetic does not close: ${i.objects} − ${(i.merged_pairs||[]).length} − ${(i.undated_excluded||[]).length} = ${calc}, claims ${i.unique_dated}`);
    const rev=(i.same_date_review||[]).length;
    rev?pass('flow_panel.review',`${rev} same-date pair(s) with differing event_type listed for review, not merged`)
       :pass('flow_panel.review','no same-date double-coding candidates');
  } else {
    fail('flow_panel.present','data.json carries no flow_panel — the E flow panel has no generated source in this export');
  }

  /* ---------- Daily Read section header (2026-11-10) ----------
     The summary row is an edition line, not a lead story. It used to be filled from
     cards[0].title, which printed the newest headline above the cards and again as the
     first card — one story appearing to float over the rest of the section. A section
     header may carry the date, the count and the sort order; it may never carry a
     headline or a filing stamp. */
  {
    let src=''; try{ src=fs.readFileSync(path.join(DIR,'preview.html'),'utf8'); }catch(e){}
    if(!src){ warn('dailyread.summary','preview.html not present — header checks skipped'); }
    else{
      const bad=src.match(/\$\("drlead"\)\.textContent=first\.title/);
      !bad?pass('dailyread.summary','section header is not filled from the newest card headline')
          :fail('dailyread.summary','section header is filled from cards[0].title — a single story renders above the edition line');
      const hdr=(src.match(/<summary>([\s\S]*?)<\/summary>/)||[])[1]||'';
      const cue=(src.match(/id="drcue">([^<]*)</)||[])[1]||'';
      /^DAILY READ$/.test(cue.trim())?pass('dailyread.cue','section cue reads DAILY READ, not a story')
          :fail('dailyread.cue',`section cue is "${cue.trim()}" — expected the section name`);
      !/\[[0-9]{1,2}:[0-9]{2}\]/.test(hdr)?pass('dailyread.nostamp','no filing stamp leaks into the section header')
          :fail('dailyread.nostamp','a [HH:MM] filing stamp appears in the Daily Read section header');
      /\$\("drlead"\)\.textContent=\(dr\.date/.test(src)
        ?pass('dailyread.headerline','header prints edition date, card count and sort order in that order')
        :fail('dailyread.headerline','header does not print the edition line (date · count · sort)');
    }
  }

  /* ---------- Leg G macro gauge (2026-11-09) ----------
     G carried a score with no series until this build, then a series with no entry
     point from the macro row. The gauge is now a fourth macro panel, and the rule is
     the same as the other three: the number on the box must be derivable from the
     generated file the detail section prints. A panel that can drift from its own
     source is a hand-set number with extra steps. */
  {
    let gg=null; try{ gg=JSON.parse(fs.readFileSync(path.join(DIR,'leg_g.json'),'utf8')); }catch(e){}
    if(!gg){ fail('macro.leg_g','leg_g.json missing — the G gauge has no generated source'); }
    else{
      const t=gg.totals||{}, ser=gg.series||[];
      (t.withdrawals+t.grants)===t.events_total
        ? pass('macro.leg_g.split',`${t.withdrawals} withdrawals + ${t.grants} grants = ${t.events_total} events`)
        : fail('macro.leg_g.split',`direction split does not close: ${t.withdrawals}+${t.grants} vs ${t.events_total} claimed`);
      const sw=ser.reduce((a,b)=>a+(b.withdrawals||0),0), sg=ser.reduce((a,b)=>a+(b.grants||0),0);
      (sw===t.withdrawals&&sg===t.grants)
        ? pass('macro.leg_g.series',`series sums to ${sw} withdrawals / ${sg} grants = totals`)
        : fail('macro.leg_g.series',`series sums to ${sw}/${sg} but totals claim ${t.withdrawals}/${t.grants}`);
      // per_month is WITHDRAWALS over a 30.44-day month, not all events — grants are
      // the counter-series and must never enter the rate. Fixed to the generator's own
      // definition so the box cannot drift from what build_leg_g.py computed.
      const denom=Math.round((t.withdrawals/Math.max(1,(gg.window||{}).days/30.44))*10)/10;
      Math.abs(denom-t.per_month)<=0.15
        ? pass('macro.leg_g.rate',`${t.per_month}/month = ${t.withdrawals} withdrawals over ${(gg.window||{}).days}d (30.44-day month)`)
        : fail('macro.leg_g.rate',`${t.per_month}/month does not reconcile: ${t.withdrawals} withdrawals over ${(gg.window||{}).days}d implies ${denom}`);
      // the rate on the box must be the withdrawal rate, never a total-event rate
      (t.per_month<t.events_total)?pass('macro.leg_g.rate_def','box rate is the withdrawal series, not the event count'):null;
      let src=''; try{ src=fs.readFileSync(path.join(DIR,'preview.html'),'utf8'); }catch(e){}
      const box=/id="legGBig"/.test(src)&&/id="legGWin"/.test(src)&&/href="#sec-2-4-g"/.test(src);
      box?pass('macro.leg_g.present','fourth macro panel present, carrying a jump to its own series')
         :fail('macro.leg_g.present','G macro panel, its window line or its jump control is missing from preview.html');
      /id="sec-2-4-g"/.test(src)
        ? pass('macro.leg_g.anchor','jump target #sec-2-4-g exists in the page')
        : fail('macro.leg_g.anchor','jump control points at #sec-2-4-g but no such id exists');
    }
  }

  /* ---------- anchor provenance + the legacy gap (pre-cutover only) ---------- */
  {
    // The gap column (computed load vs hand-set live board) is the ONLY external
    // check on the dial numbers and it dies at cutover. Until then it must stay
    // inside ±10 (warn) / ±20 (fail); after cutover it must be gone, not printing "–".
    // Rule: /space/protocol/dial-anchor-provenance.json
    let src=''; try{ src=fs.readFileSync(path.join(DIR,'preview.html'),'utf8'); }catch(e){}
    if(!src){ warn('anchors.source','preview.html not present — anchor checks skipped'); }
    else{
      const m=src.match(/const ANCHORS=(\{[\s\S]*?\n\});/);
      let A=null; try{ A=m?Function('return ('+m[1]+')')():null; }catch(e){}
      if(!A){ fail('anchors.parse','ANCHORS block missing or unparseable in preview.html'); }
      else{
        const bad=[];
        for(const k of ['M','G','E','T']){
          const a=A[k]; if(!a||!Array.isArray(a.anchors)||a.anchors.length!==4){ bad.push(k+':not-4-anchors'); continue; }
          a.anchors.forEach(x=>{
            if(!Array.isArray(x)||x.length<3) return bad.push(k+':malformed');
            if(!Number.isInteger(x[2])||x[2]<0||x[2]>5) bad.push(k+':value-out-of-range:'+x[2]);
            if(txt(x[1]).length<20) bad.push(k+':justification-too-short');
          });
        }
        bad.length?fail('anchors.provenance',`${bad.length} anchor defect(s) — ${bad.slice(0,4).join(', ')}`)
                  :pass('anchors.provenance','all 16 anchors carry a value, a justification and a 0-5 bound');

        // gap discipline: G is an identity (load IS the dial mean, live is the same dial mean)
        const legs=(data.mget&&data.mget.legs)||[];
        let EXC=[]; try{ EXC=JSON.parse(fs.readFileSync(path.join(DIR,'anchor_exceptions.json'),'utf8')).exceptions||[]; }catch(e){ warn('anchors.exceptions','anchor_exceptions.json unreadable — every gap treated as undeclared'); }
        const gapm=[];
        for(const k of ['M','E','T']){
          const a=A[k]; if(!a) continue;
          const load=Math.round(a.anchors.reduce((s,x)=>s+x[2],0)/4*20);
          const live=(legs.find(l=>l.letter===k)||{}).score;
          if(live==null) continue;
          const gap=load-live; gapm.push(k+' '+(gap>0?'+':'')+gap);
          const exc=EXC.find(e=>e.leg===k);
          if(Math.abs(gap)>20){
            if(exc&&exc.frozen_gap===gap&&exc.computed===load&&exc.live===live)
              warn('anchors.gap:'+k,`computed ${load} vs hand-set ${live} — gap ${gap>0?'+':''}${gap} DECLARED in anchor_exceptions.json (${exc.declared}): known-unsupported, not endorsed`);
            else if(exc)
              fail('anchors.gap:'+k,`gap ${gap>0?'+':''}${gap} no longer matches its declaration (${exc.frozen_gap}) — the numbers moved and the declaration is stale`);
            else fail('anchors.gap:'+k,`computed ${load} vs hand-set ${live} — gap ${gap>0?'+':''}${gap}, beyond ±20 and undeclared. Hand-set number is unsupported by its own anchors`);
          }
          else if(Math.abs(gap)>10) warn('anchors.gap:'+k,`computed ${load} vs hand-set ${live} — gap ${gap>0?'+':''}${gap}, beyond ±10`);
        }
        if(gapm.length) pass('anchors.gap',`gap within tolerance — ${gapm.join(', ')} (G excluded: identity, not agreement)`);
        // the vacuous-comparison claim must not reappear
        /counter-example that shows the method works/.test(src)
          ? fail('anchors.g_identity','Governance gap is described as proof the method works — it is an identity and cannot be')
          : pass('anchors.g_identity','Governance gap labelled as identity, not validation');
        // the column must be labelled as a migration artifact, not a live control
        /retires at cutover/i.test(src)
          ? pass('anchors.gap_label','gap column labelled legacy-vs-computed, retires at cutover')
          : warn('anchors.gap_label','gap column not labelled as a cutover artifact');
      }
    }
  }

  /* ---------- substrate tracker: canonical checks (2026-11-17) ----------
     Section 2.5 renders outage_panel.json, built by build_outage.py from
     outage_ledger.csv. These checks recompute the ledger independently, so a
     panel cannot print a figure the CSV does not support — the same defect class
     as a hand-typed flow table (v4.16). They also enforce the two refusals that
     make this an independent tracker rather than a leg: no dial, no leg input. */
  {
    let OP=null, LED=[];
    try{ OP=JSON.parse(fs.readFileSync(path.join(DIR,'outage_panel.json'),'utf8')); }catch(e){}
    const csvPath=path.join(DIR,'outage_ledger.csv');
    if(fs.existsSync(csvPath)){
      const lines=fs.readFileSync(csvPath,'utf8').trim().split(/\r?\n/);
      const head=lines[0].split(',');
      LED=lines.slice(1).map(l=>{const c=l.split(',');const o={};head.forEach((h,i)=>o[h]=(c[i]||'').trim());return o;})
                        .filter(o=>o.date);
    }
    if(!OP) fail('obs.panel','outage_panel.json missing — section 2.5 has no data layer');
    else if(!LED.length) fail('obs.ledger','outage_ledger.csv missing or empty');
    else{
      // count parity: every coded row, once
      OP.n_events===LED.length
        ? pass('obs.ledger',`panel counts ${OP.n_events} events = ledger rows`)
        : fail('obs.ledger',`panel counts ${OP.n_events}, ledger has ${LED.length}`);

      // per-year frequency parity
      const byYear={}; for(const r of LED){const y=r.date.slice(0,4);byYear[y]=(byYear[y]||0)+1;}
      const drift=(OP.frequency.years||[]).filter(y=>byYear[y.year]!==y.n).map(y=>`${y.year}:${y.n}vs${byYear[y.year]}`);
      drift.length?fail('obs.frequency',`per-year counts disagree with the ledger — ${drift.join(', ')}`)
                  :pass('obs.frequency',`${Object.keys(byYear).length} year counts match the ledger`);

      // composition must sum to each year's total, or a band silently vanished
      for(const y of ['2025','2026']){
        const c=OP.composition?.years?.[y]; if(!c) continue;
        const s=c.bands.reduce((a,b)=>a+b.n,0);
        s===c.n?pass('obs.composition:'+y,`${c.bands.length} bands sum to ${s}`)
              :fail('obs.composition:'+y,`bands sum to ${s}, year has ${c.n} events`);
      }

      // legibility: the floor count must equal the ledger's coded attacks, and the
      // caveat must be present in the payload — not only in the page.
      const attacks=LED.filter(r=>r.deliberate_attack==='yes').length;
      const saidL=OP.legibility?.attacks?.length;
      saidL===attacks?pass('obs.legibility',`${attacks} deliberate attack(s), panel agrees`)
                     :fail('obs.legibility',`panel lists ${saidL}, ledger codes ${attacks}`);
      /floor/i.test((OP.legibility?.headline||'')+' '+(OP.legibility?.floor_banner||''))
        ?pass('obs.floor_caveat','legibility payload carries the floor framing')
        :fail('obs.floor_caveat','legibility payload lost the word "floor" — 3.3% would read as a rate');
      /dwell/i.test(OP.legibility?.floor_banner||'')
        ?pass('obs.dwell','dwell-window caveat present in the payload')
        :fail('obs.dwell','dwell-window caveat stripped from the payload');

      // freshness: ADVISORY, never a hard stop (amended 2026-11-20).
      // The coded series records provider-level events only — customer-facing
      // incidents are excluded as downstream symptoms. That makes the sampling
      // rate ~19 events/year: the 2026 median gap between events is 13 days and
      // 14 of 17 gaps exceed 7. A 7-day window therefore failed the whole site
      // on the data's normal condition, roughly four days in five, and held
      // unrelated wires hostage. The panel's own STALE banner is the disclosure;
      // this check only asserts that the banner is truthful, via obs.stale_render.
      const newest=LED.map(r=>r.date).sort().pop();
      const age=daysBetween(newest,today);
      age<=7?pass('obs.fresh',`latest observation ${newest}, ${age}d`)
            :warn('obs.fresh',`latest observation ${newest} — ${age}d. Panel prints STALE; advisory only (2026 median gap ${OP?.guards?.['obs.fresh']?.median_gap_2026 ?? '—'}d).`);

      // duration precision: a partial month is not a month. The panel used to print
      // round(days/30), which turned 261d and 260d both into "9 months" — overstating
      // the outage AND collapsing two distinct durations into one identical string.
      // Guard: every still-down label must be present, must floor to whole months plus
      // remainder days, and two different day counts must not print the same label.
      const atks=(OP.legibility?.attacks||[]).filter(a=>a.still_down_days!=null);
      const badLab=atks.filter(a=>!a.still_down_label||!/^\d+ mo \d+ d$/.test(a.still_down_label));
      const labColl=new Map(); let coll=[];
      atks.forEach(a=>{ const k=a.still_down_label;
        if(labColl.has(k) && labColl.get(k)!==a.still_down_days) coll.push(k);
        labColl.set(k,a.still_down_days); });
      const overstated=atks.filter(a=>a.still_down_months*30+a.still_down_rem > a.still_down_days);
      atks.length===0?warn('obs.duration_precision','no open attack durations to check')
        : (badLab.length===0 && coll.length===0 && overstated.length===0)
          ? pass('obs.duration_precision',`${atks.length} open duration(s), calendar months + days: ${atks.map(a=>a.still_down_label).join(' / ')}`)
          : fail('obs.duration_precision', badLab.length?`label missing or malformed on ${badLab.length} attack(s)`
                : coll.length?`two different day counts print the same label (${[...new Set(coll)].join(', ')})`
                : `${overstated.length} duration(s) round a partial month up — overstates the outage`);

      // breadth: the November window is the question the panel exists to answer, so
      // the count shown must be counted, not recalled.
      const nov26=LED.filter(r=>r.date.slice(0,7)==='2026-11').length;
      const saidNov=(OP.breadth?.nov_window||[]).find(w=>w.year==='2026')?.n;
      saidNov===nov26?pass('obs.breadth',`Nov 2026 window: ${nov26} event(s), panel agrees`)
                     :fail('obs.breadth',`panel says ${saidNov}, ledger has ${nov26} in November 2026`);

      // the refusals, enforced rather than promised: the independent tracker must not
      // appear inside the leg model. If a future build wires it in, this FAILs.
      // Note: leg E's own definition says "the substrate everybody now depends on",
      // which is enclosure theory and has nothing to do with this panel. The test is
      // for WIRING — an outage reference inside the leg model — not for the word.
      const legsTxt=JSON.stringify(data.mget?.legs||[]);
      !/outage|op\.critical|outage_panel/i.test(legsTxt)
        ?pass('obs.independent','no leg reads the substrate panel — independent tracker holds')
        :fail('obs.independent','a leg now references the outage panel; that is a design change and needs a decision, not a silent merge');
      const legCount=(data.mget?.legs||[]).length;
      legCount===4?pass('obs.leg_count','model still carries 4 legs'):warn('obs.leg_count',`model carries ${legCount} legs`);
    }
  }


  /* ---------- leg 2 numerator layer: canonical checks (2026-12-01) ----------
     Section 2.6 renders leg2_panel.json, built by build_leg2.py from the NCES
     Digest tables. Leg 2 has no reading, by design, so these checks enforce the
     two things that could go wrong instead: a payload that has quietly started
     publishing a claim, and a trend that the gate cannot reproduce from the
     series it ships with. The fit is re-derived here independently. */
  {
    let L2=null;
    try{ L2=JSON.parse(fs.readFileSync(path.join(DIR,'leg2_panel.json'),'utf8')); }catch(e){}
    if(!L2) fail('leg2.panel','leg2_panel.json missing — section 2.6 has no data layer');
    else {
      const ch=L2.channels||[];
      ch.length===3?pass('leg2.channels',`${ch.length} numerator channels`)
                   :fail('leg2.channels',`${ch.length} channels — the panel is specified for 3 (law, academe, professional)`);
      const short=ch.filter(c=>c.n_points!==(c.series||[]).length).map(c=>c.name);
      short.length?fail('leg2.channels_series',`channel(s) whose point count disagrees with the series: ${short.join(', ')}`)
                   :pass('leg2.channels_series',`every channel's point count equals its series length`);
      const noseries=ch.filter(c=>!Array.isArray(c.series)||c.series.length<10).map(c=>c.name);
      noseries.length?fail('leg2.series',`channel(s) with fewer than 10 points: ${noseries.join(', ')}`)
                     :pass('leg2.series',`series present: ${ch.map(c=>c.name+' '+c.n_points).join(', ')}`);

      // re-derive the log-linear fit from the shipped series, independently
      const bad=[];
      for(const c of ch){
        const pts=c.series||[]; if(pts.length<5){bad.push(c.name+': too few points');continue;}
        const xs=pts.map(p=>p.year), ys=pts.map(p=>Math.log(p.n)), n=xs.length;
        const mx=xs.reduce((a,b)=>a+b,0)/n, my=ys.reduce((a,b)=>a+b,0)/n;
        let sxx=0,sxy=0; for(let i=0;i<n;i++){sxx+=(xs[i]-mx)**2;sxy+=(xs[i]-mx)*(ys[i]-my);}
        const b=sxy/sxx, a=my-b*mx;
        const res=ys.map((y,i)=>y-(a+b*xs[i]));
        const ssr=res.reduce((t,r)=>t+r*r,0), sst=ys.reduce((t,y)=>t+(y-my)**2,0);
        const sd=Math.sqrt(ssr/(n-2));
        const pdp=Math.round((Math.exp(b*10)-1)*100*100)/100;
        const r2=Math.round((1-ssr/sst)*10000)/10000;
        const lat=Math.round(res[n-1]/sd*100)/100;
        const t=c.trend||{};
        if(Math.abs((t.pct_per_decade??0)-pdp)>0.05) bad.push(`${c.name}: pct/decade ${t.pct_per_decade} vs ${pdp}`);
        if(Math.abs((t.r2??0)-r2)>0.001) bad.push(`${c.name}: r2 ${t.r2} vs ${r2}`);
        if(Math.abs((t.latest_resid_sd??0)-lat)>0.02) bad.push(`${c.name}: residual ${t.latest_resid_sd} vs ${lat}`);
        const pk=Math.max(...pts.map(p=>p.n));
        if((c.peak||{}).n!==pk) bad.push(`${c.name}: peak ${c.peak&&c.peak.n} vs ${pk}`);
      }
      bad.length?fail('leg2.trend',`fit does not reproduce from the shipped series — ${bad.slice(0,3).join(' | ')}`)
                :pass('leg2.trend',`log-linear fits, peaks and latest residuals reproduce from all ${ch.length} series`);

      // the leg must not have acquired a reading on the way through
      (L2.leg_status==='unpopulated')?pass('leg2.noclaim',`leg status reads unpopulated, as specified`)
        :fail('leg2.noclaim',`leg2_panel.json claims status "${L2.leg_status}" — the leg has no denominator and no absorption term, so it cannot read`);
      const claimed=ch.filter(c=>['band','reading','score','stage','ratio','pressure'].some(k=>k in c)).map(c=>c.name);
      const leaked=ch.filter(c=>(c.series||[]).some(p=>'band' in p)).map(c=>c.name);
      (claimed.length||leaked.length)
        ? fail('leg2.noband',`band/ratio field(s) attached to ${claimed.concat(leaked).join(', ')} — a numerator with no denominator is not a reading`)
        : pass('leg2.noband','no channel carries a band, ratio, score or stage field');

      const mt=L2.missing_terms||[];
      const unbuilt=mt.filter(m=>m.status==='unbuilt');
      mt.length>=3?pass('leg2.missing',`${mt.length} missing terms named, ${unbuilt.length} marked unbuilt`)
                  :fail('leg2.missing',`only ${mt.length} missing term(s) named — denominator, absorption and outlet latency are the specified three`);
      const why=mt.filter(m=>!m.what_it_needs||!m.why_it_matters).map(m=>m.term);
      why.length?fail('leg2.missing_prose',`missing term(s) with no statement of what they need or why: ${why.join(', ')}`)
                :pass('leg2.missing_prose','every missing term states what it needs and why it matters');

      // independence: nothing in the model may read this panel
      {
        let readers=[];
        try{
          for(const f of fs.readdirSync('/space/instrument').filter(f=>f.endsWith('.json'))){
            const t=fs.readFileSync('/space/instrument/'+f,'utf8');
            if(t.includes('leg2_panel')) readers.push(f);
          }
        }catch(e){}
        const inData=JSON.stringify(data).includes('leg2_panel');
        (readers.length||inData)?fail('leg2.independent',`a leg now reads the panel (${readers.join(', ')||'data.json'}) — that is a design change, not a merge`)
                                :pass('leg2.independent','no leg reads the leg 2 numerator panel');
      }
    }
  }

  /* ---------- render-verified page checks ---------- */
  const pages=fs.readdirSync(DIR).filter(f=>f.endsWith('.html'));
  for(const f of pages){
    let doc,dd;
    CURRENT=f;
    let raw='';
    try{ const r=await loadPage(f); doc=r.doc; dd=r.data; raw=r.html||''; }
    catch(e){ fail('render.throws:'+f,e.message.slice(0,120)); continue; }
    const body=proseText(doc);

    /* ---------- v5 board (2026-11-11 restructure) ----------
       The restructure replaced every container the checks below were written against:
       dials became bars, the baked register and counts row were deleted, the ledger
       renders grouped and truncated, the Daily Read renders as its own fold. Leaving
       the legacy checks in place meant the gate measured ids that no longer exist and
       FAILED the promoted page on ten counts — a gate that fails a correct build is
       worse than no gate, because it trains you to skip the line that matters.
       These are the same invariants re-pointed at the containers that actually render. */
    const isV5=/id="legs-live"/.test(raw)&&(f==='preview.html'||f==='Internal Telemetry.html');
    if(isV5){
      const q=(sel)=>[...doc.querySelectorAll(sel)];
      const gid=(id)=>doc.getElementById(id);
      const C=dd.counts||{};
      let REC={}; try{ REC=JSON.parse(fs.readFileSync(path.join(DIR,'record.json'),'utf8')); }catch(e){}

      // every panel note must render prose, not a bare JS value. 2026-12-01: a stray '<'
      // in the debt-service note turned a string concatenation into a comparison, so
      // dbNote printed "true". Valid JS, no throw, every other check green — the
      // debt.nodial check reads dbNote *plus* the surrounding panel, so it passed anyway.
      {
        const BARE=/^(true|false|undefined|null|NaN|Infinity|\[object Object\]|-?\d+(\.\d+)?)$/;
        const bad=q('[id$="Note"]').map(n=>txt(n.textContent)).filter(t=>t&&!['-','\u2013','\u2014'].includes(t)&&(BARE.test(t)||t.length<40));
        bad.length?fail('render.note-text:'+f,`note(s) rendering a bare value or fragment: ${bad.map(t=>'"'+t.slice(0,30)+'"').join(', ')}`)
                 :pass('render.note-text:'+f,`${q('[id$="Note"]').length} panel note(s) render prose`);
      }

      // ledger: group counts must sum to the export, and no row may be undated
      {
        const n=(dd.mget_ledger||[]).length;
        const groups=q('#ledger .wlgroup');
        const said=groups.map(g=>{const m=txt(g.querySelector('.wlhead .cnt')?.textContent).match(/(\d+)/);return m?+m[1]:0;});
        const sum=said.reduce((a,b)=>a+b,0);
        n? (sum===n?pass('ledger.groups:'+f,`group counts sum to ${sum} = ${n} entries`):fail('ledger.groups',`group counts sum to ${sum}, export has ${n}`))
         : warn('ledger.groups','export carries no ledger entries');
        const rows=q('#ledger .ledrow');
        const dateless=rows.filter(r=>!/\d{4}-\d{2}-\d{2}/.test(txt(r.textContent))).length;
        dateless?fail('ledger.dated:'+f,`${dateless} rendered row(s) with no date`):pass('ledger.dated',`${rows.length} rendered row(s), all dated`);
        const lead=txt(gid('ledlead')?.textContent);
        lead.startsWith(String(n)+' entries')?pass('ledger.lead:'+f,lead.slice(0,60)):fail('ledger.lead',`ledger header reads "${lead.slice(0,60)}" vs ${n} entries`);
        const keys=(dd.mget_ledger||[]).map(e=>e.basename||'');
        const noKey=keys.filter(k=>!k).length, dupes=keys.length-new Set(keys).size;
        (noKey||dupes)?fail('ledger.deduped:'+f,`${keys.length} entries — ${dupes} duplicate basename(s), ${noKey} with no basename`)
                      :pass('ledger.deduped',`${keys.length} entries, all unique`);
        const nd=(dd.mget_ledger||[]).map(e=>e.date).filter(Boolean).sort().pop();
        (nd&&daysBetween(nd,today)>2)?fail('ledger.fresh:'+f,`newest entry ${nd} — ${daysBetween(nd,today)}d behind`):pass('ledger.fresh',`newest entry ${nd}`);
      }

      // 2.5 substrate tracker rendered (2026-11-17): the panel must actually appear,
      // carry the floor framing where a reader sees it, offer no dial, and print
      // STALE when the data layer is old rather than quietly showing an old picture.
      {
        const sect=gid('sec-2-5');
        const carries=/id="sec-2-5"/.test(raw);
        // The promoted page is REGENERATED from preview.html at promote time, so a page
        // that does not carry the section yet is a staging-only state, not a defect.
        // What is a defect: carrying the section and failing to render it.
        if(!carries) warn('obs.render:'+f,'this file does not carry section 2.5 yet (staging-only build)');
        else if(!sect) fail('obs.render:'+f,'section 2.5 is in the markup but did not render');
        else{
          const st=txt(sect.parentNode.textContent||'');
          const scope=txt([...sect.parentNode.querySelectorAll('.panel')].map(n=>n.textContent).join(' '));
          /floor,\s*not a rate|floor not a rate/i.test(scope)||/floor/i.test(scope)
            ?pass('obs.floor_render:'+f,'legibility panel renders the floor framing')
            :fail('obs.floor_render:'+f,'the word "floor" is gone from the rendered panel — 3.3% now reads as a rate');
          /dwell/i.test(scope)?pass('obs.dwell_render:'+f,'dwell caveat renders in the panel body')
                              :fail('obs.dwell_render:'+f,'dwell caveat no longer rendered');
          /one event, many symptoms/i.test(scope)?pass('obs.breadth_render:'+f,'breadth banner renders')
                                                :fail('obs.breadth_render:'+f,'"one event, many symptoms" banner missing');
          // The panel must NAME what it counted. A percentage a reader cannot resolve to
          // actual events is a number, not a finding. Both events: place, month, status.
          {
            const pay=JSON.parse(fs.readFileSync(path.join(DIR,'outage_panel.json'),'utf8'));
            const A=pay.legibility?.attacks||[];
            const named=A.filter(a=>a.when&&a.where&&a.what&&a.status);
            const shown=A.every(a=>scope.includes(a.when)&&scope.includes(a.where));
            const status=A.length>0&&A.every(a=>a.still_down_label ? scope.includes(a.still_down_label) : /restored/i.test(scope));
            named.length===2&&shown&&status
              ? pass('obs.events_render:'+f,'both counted events named in the panel: place, date, what happened, still down')
              : fail('obs.events_render:'+f,`counted events not resolvable in the panel prose — named ${named.length}/2, shown ${shown}, status ${status}`);
          }
          // Build-side provenance must never reach a public board. "By rule", "the gate
          // FAILs the build" and "Rendered with the word" describe our assembly line to
          // our own reviewers; a reader has no gate and should never be shown one.
          {
            const legPanel=(gid('obsLegBanner')?.closest('.panel')?.textContent)||'';
            const leak=/(the gate FAILs|by rule|Rendered with the word|this caveat in the same panel)/i.exec(legPanel);
            leak? fail('obs.no_buildprose:'+f,`internal build prose reached public copy: "${leak[0]}"`)
                : pass('obs.no_buildprose:'+f,'no build-side prose in the rendered panel');
          }
          // Danger is a dial ELEMENT — a 0-100 gauge wired to the panel — not the word
          // "dial" in the refusal copy, which is the panel's whole claim.
          const dialEl=[...sect.parentNode.querySelectorAll('.gauge,[id^="obsDial"],[id^="obsScore"]')].length;
          dialEl?fail('obs.nodial:'+f,`${dialEl} dial element(s) inside section 2.5 — a composite has been wired in`)
                :pass('obs.nodial:'+f,'no dial element in the substrate section, only the printed refusal');
          const stale=gid('obsStale');
          if(stale){
            let OPn=null; try{ OPn=JSON.parse(fs.readFileSync(path.join(DIR,'outage_panel.json'),'utf8')); }catch(e){}
            const old=OPn&&OPn.guards&&OPn.guards['obs.fresh']&&OPn.guards['obs.fresh'].ok===false;
            const shown=/\bon\b/.test(stale.className);
            (old===shown)?pass('obs.stale_render:'+f,old?'stale state printed as required':'fresh, no stale banner')
                         :fail('obs.stale_render:'+f,'staleness render disagrees with the data layer');
          }
          // the readings must be rendered figures, not em-dashes left behind by a
          // failed fetch — a panel of "—" is the silent-empty failure this gate exists for.
          const bigs=['obsFreqBig','obsSevBig','obsLegBig'].map(i=>txt(gid(i)?.textContent));
          bigs.every(v=>v&&v!=='—')?pass('obs.values:'+f,`headline readings ${bigs.join(' / ')}`)
                                   :fail('obs.values:'+f,`a headline reading failed to render: ${bigs.join(' / ')}`);
        }
      }

      // leg 2 numerator panel: renders, and prints the refusal
      if(gid('sec-2-6')){
        let L2=null; try{ L2=JSON.parse(fs.readFileSync(path.join(DIR,'leg2_panel.json'),'utf8')); }catch(e){}
        const cards=gid('l2Cards')?gid('l2Cards').querySelectorAll('.panel').length:0;
        const nc=(L2&&L2.channels||[]).length;
        cards===nc?pass('leg2.render:'+f,`${cards} channel cards rendered`):fail('leg2.render:'+f,`${cards} cards rendered vs ${nc} channels`);
        const banner=txt(gid('l2Banner')&&gid('l2Banner').textContent);
        /unpopulated/i.test(banner)?pass('leg2.noclaim_render:'+f,'the panel prints its own unpopulated status')
                                   :fail('leg2.noclaim_render:'+f,'the unpopulated status is not on the rendered panel');
        const rows=q('#l2Missing tr').length;
        rows>=3?pass('leg2.missing_render:'+f,`${rows} missing terms rendered`):fail('leg2.missing_render:'+f,`${rows} missing-term row(s) rendered`);
        const chans=q('#l2ChanTable tr').length;
        chans===nc?pass('leg2.table_render:'+f,`${chans} channel rows`):fail('leg2.table_render:'+f,`${chans} rows vs ${nc} channels`);
        const dials=q('#sec-2-6 .gauge, #sec-2-6 svg .dial').length;
        dials?fail('leg2.nodial:'+f,`${dials} dial element(s) inside section 2.6 — a composite has been wired in`)
             :pass('leg2.nodial:'+f,'no dial element in the leg 2 section');
      } else {
        warn('leg2.render:'+f,'this file does not carry section 2.6 yet');
      }

      // daily read: one card per card, edition stamp, freshness
      {
        const cards=q('#dailyread details.drcard').length, dc=(dd.daily_read?.cards||[]).length;
        cards===dc?pass('dailyread.live:'+f,`${cards} cards = ${dc} in data.json`):fail('dailyread.live',`${cards} cards rendered vs ${dc}`);
        const lead=txt(gid('drlead')?.textContent);
        const dr=dd.daily_read?.date||'';
        lead.includes(dr)?pass('dailyread.edition:'+f,`edition stamp ${dr}`):fail('dailyread.edition',`header "${lead.slice(0,50)}" carries no edition ${dr}`);
        daysBetween(dr,today)>1?fail('dailyread.fresh:'+f,`edition ${dr} is ${daysBetween(dr,today)}d behind`):pass('dailyread.fresh',`edition is current (${dr})`);
      }

      // institutions: one bar row per dial the export scores (plus the v2 additions rendered from the page)
      {
        const inst=((dd.institutions||{}).institutions||[]);
        const rows=q('#dialBody tr').length;
        rows>=inst.length?pass('gauges.live:'+f,`${rows} scored row(s) for ${inst.length} exported institutions`)
          :fail('gauges.live',`${rows} rows rendered vs ${inst.length} institutions`);
        const big=txt(gid('stockBig')?.textContent);
        (!isNaN(Number(big))&&big!=='')?pass('stock.mean:'+f,`mean ${big}`):fail('stock.mean',`mean reads "${big}"`);
        const rv=txt(gid('dialNote')?.textContent).match(/(\d{4}-\d{2}-\d{2})/)?.[1];
        (rv&&daysBetween(rv,today)>7)?fail('gauges.fresh:'+f,`hand review dated ${rv} — ${daysBetween(rv,today)}d old`):pass('gauges.fresh',`review dated ${rv}`);
      }

      // register: three piles, and the card count in the legend must equal the export
      {
        const preds=(dd.predictions||[]).filter(x=>String(x.resolution||"")!=="excluded");
        const rows=q('#regBody tr').length;
        rows===3?pass('register.piles:'+f,`${rows} pile row(s) rendered`):fail('register.piles',`${rows} pile row(s), expected 3`);
        const leg=txt(gid('legend')?.textContent);
        leg.includes(String(preds.length)+' forecast cards')?pass('register.count:'+f,`legend states ${preds.length} cards`)
          :fail('register.count',`legend "${leg.slice(0,60)}" — no ${preds.length}-card count`);
        const ids=preds.map(p=>p.basename), dupes=ids.filter((b,i)=>ids.indexOf(b)!==i);
        dupes.length?fail('data.predictions_unique:'+f,`${ids.length} entries for ${new Set(ids).size} cards`)
                    :pass('data.predictions_unique',`${ids.length} predictions, all unique`);
      }

      // the watch: a top-level standing-claims panel, one row per open condition,
      // and every row must carry an expiry. Added 2026-11-11 when the watch was
      // promoted out of 2.1b to sit beside the record — it is the open half of the
      // same accounting, and a count with no date on the face of the page is the
      // exact defect the strip was built to prevent.
      {
        const wd=(dd.watch||{}), wc=wd.counts||{};
        const open=(wd.rows||[]).filter(r=>true);
        const shown=q('#watchBody tr').length;
        const panel=!!gid('watchKpis')&&!!gid('watchBody');
        panel?pass('watch.present:'+f,'watch panel rendered with KPI strip and table')
             :fail('watch.present','watch panel missing — the standing-claims half of the record is not on the page');
        shown===open.length?pass('watch.rows:'+f,`${shown} condition row(s) = ${open.length} open in the export`)
          :fail('watch.rows',`${shown} rows rendered vs ${open.length} open conditions — the watch has drifted from the register`);
        (wc.active===open.length)
          ?pass('watch.count:'+f,`strip ${wc.active} active = ${open.length} rows`)
          :fail('watch.count',`strip says ${wc.active} active but ${open.length} rows were exported`);
        const undated=open.filter(r=>!r.expire||!/^\d{4}-\d{2}-\d{2}$/.test(String(r.expire)));
        undated.length?fail('watch.dated',`${undated.length} open condition(s) carry no usable expiry — a watch with no date is permanent framing`)
          :pass('watch.dated',`all ${open.length} open conditions carry an expiry`);
        const kpi=txt(gid('watchKpis')?.textContent);
        (wd.next&&kpi.includes(String(wd.next)))
          ?pass('watch.next:'+f,`nearest expiry ${wd.next} printed on the strip`)
          :fail('watch.next',`nearest expiry ${wd.next||'(none)'} not shown on the strip`);
      }

      // the record: one row per resolved card, and it must equal the export
      {
        const rr=(REC.rows||[]);
        const resolved=(dd.predictions||[]).filter(x=>["hit","miss"].includes(String(x.resolution||"")));
        const shown=q('#recBody details.recrow').length;
        shown===resolved.length?pass('record.rows:'+f,`${shown} adjudicated rows = ${resolved.length} resolved cards in the export`)
          :fail('record.rows',`${shown} rows rendered vs ${resolved.length} resolved cards — the record has drifted from the register`);
        const bad=rr.filter(x=>!['confirmed','partial','not-fired','unadjudicable'].includes(x.mech));
        bad.length?fail('record.mech',`${bad.length} row(s) carry no valid mechanism state`):pass('record.mech',`all ${rr.length} rows carry a mechanism state`);
        const hits=rr.filter(x=>x.res==='hit').length, misses=rr.filter(x=>x.res==='miss').length;
        const strip=txt(gid('recStrip')?.textContent);
        (strip.includes(String(hits))&&strip.includes(String(misses)))?pass('record.strip:'+f,`strip shows ${hits} right / ${misses} wrong`)
          :fail('record.strip',`count strip "${strip.slice(0,60)}" does not carry ${hits}/${misses}`);
        const ids=new Set(rr.map(x=>x.t));
        ids.size!==rr.length?fail('record.unique',`${rr.length} rows for ${ids.size} distinct cards`):pass('record.unique',`${rr.length} rows, all distinct`);
        // every miss must say WHY it missed; the three reasons must sum to the misses
        {
          const co=x=>x.res==='hit'?'confirmed':x.window==='world'?'contradicted':x.window==='instrument'?'unmeasured':'expired';
          const badw=rr.filter(x=>!['hit','miss'].includes(x.res)||!['world','clock','instrument'].includes(x.window));
          badw.length?fail('record.close',`${badw.length} row(s) carry no usable close state`):null;
          const c=n=>rr.filter(x=>co(x)===n).length;
          const sum=c('contradicted')+c('expired')+c('unmeasured');
          const labels=q('#recBody .rverd').map(n=>txt(n.textContent));
          const decided=labels.filter(t=>['EXPIRED','UNMEASURED'].includes(t)).length;
          (sum===misses&&decided===c('expired')+c('unmeasured'))
            ?pass('record.close:'+f,`${misses} misses = ${c('contradicted')} contradicted + ${c('expired')} expired + ${c('unmeasured')} unmeasured`)
            :fail('record.close',`close reasons sum to ${sum} but there are ${misses} misses; ${decided} rows are labelled EXPIRED/UNMEASURED vs ${c('expired')+c('unmeasured')} expected`);
          // an expired verdict must never be dressed as a hit or as a contradiction
          // the verdict label must follow the row's own close field: a card cannot say
          // "Ended by: Our clock" and be labelled WRONG (contradicted), or vice versa.
          {
            const wl={world:'The world',clock:'Our clock',instrument:'The instrument'};
            const rows=q('#recBody details.recrow');
            let mis=0;
            rows.forEach((el,i)=>{
              const t=txt(el.querySelector('summary')?.textContent||'');
              const lab=txt(el.querySelector('.rverd')?.textContent||'');
              const win=Object.keys(wl).find(k=>t.includes(wl[k]));
              const src=rr[i]||{};
              // a hit only closes on the world; a miss inherits its reason from the close field
              const want=src.res==='hit'?'RIGHT':win==='world'?'WRONG':win==='instrument'?'UNMEASURED':'EXPIRED';
              if(lab!==want) mis++;
            });
            mis?fail('record.close_consistent',`${mis} row(s) labelled against their own "ended by" field`):
              pass('record.close_consistent',`every verdict label matches its close field`);
          }
          const wrong=rr.filter(x=>x.res==='hit'&&x.window!=='world').length;
          wrong?fail('record.expiry_not_promoted',`${wrong} hit(s) did not close on the world — an expiry cannot be scored as a hit`):
            pass('record.expiry_not_promoted',`no expiry is scored as a hit`);
        }
      }

      // flow gauges: the three that can carry one must render bars
      {
        const bars=q('#mgSpark b').length;
        bars>=8?pass('flow.m.bars:'+f,`${bars} weekly bars in the M sparkline`):fail('flow.m.bars',`M sparkline renders ${bars} bar(s)`);
        const gv={M:txt(gid('mgBig')?.textContent),E:txt(gid('egBig')?.textContent),G:txt(gid('ggBig')?.textContent)};
        const have=Object.keys(gv).filter(k=>gv[k]&&gv[k]!=='–');
        have.length===3?pass('flow.gauges:'+f,`M ${gv.M} · E ${gv.E} · G ${gv.G}`):fail('flow.gauges',`only ${have.length} of 3 flow readings rendered (${JSON.stringify(gv)})`);
      }

      // 2.4c debt service (2026-12-01): a DESCRIPTIVE series that must stay descriptive.
      // It ships beside M because the fiscal fact is worth publishing; it must never
      // acquire a dial, a leg reading or a forecast claim, and its number must be the
      // file's number. A panel whose whole justification is "we tested it and it failed"
      // is exactly the panel that gets quietly promoted later if nobody asserts otherwise.
      {
        const ds=dd.m_flow&&dd.m_flow.debt_service;
        if(ds&&ds.history&&ds.history.length){
          const shown=txt(gid('dbBig')?.textContent||'');
          const want=ds.latest.pct.toFixed(2)+'%';
          shown===want?pass('debt.service:'+f,`panel ${shown} = debt_service.json (FY${ds.latest.year})`)
                      :fail('debt.service',`panel prints "${shown}", debt_service.json says ${want}`);
          const bars=q('#dbSpark b').length;
          bars===ds.history.length?pass('debt.series:'+f,`${bars} annual bars = ${ds.history.length} in the export`)
                                  :fail('debt.series',`${bars} bar(s) rendered vs ${ds.history.length} annual points`);
          const read=txt(gid('dbRead')?.textContent||'');
          ((/FY[0-9]{4}/.test(read))&&(/% of GDP/.test(read)))?pass('debt.read:'+f,'sparkline read line carries a dated fiscal year and a share of GDP')
            :fail('debt.read',`sparkline read line is "${read.slice(0,60)}" — the defSay/row shape does not line up`);
          const note=txt(gid('dbNote')?.textContent||'')+' '+txt(gid('dbBig')?.parentElement?.textContent||'');
          const hasNoDial=/no dial/i.test(note), hasNoFeed=/moves? no leg|not a leg reading|feeds no leg|moves no leg score/i.test(note);
          (hasNoDial&&hasNoFeed)?pass('debt.nodial:'+f,'panel states it carries no dial and feeds no leg')
            :fail('debt.nodial',`panel must say it carries no dial (${hasNoDial}) and feeds no leg (${hasNoFeed})`);
          const vals=ds.history.map(r=>r.pct);
          const rank=vals.slice().sort((a,b)=>a-b).indexOf(ds.latest.pct)+1;
          rank===ds.rank_of.rank?pass('debt.rank',`rank ${rank} of ${vals.length} recomputed from the series`)
            :fail('debt.rank',`stated rank ${ds.rank_of.rank}, series says ${rank} of ${vals.length}`);
          // no leg may read it
          const poll=(dd.predictions||[]).filter(x=>JSON.stringify(x).includes('net_interest')).length;
          poll?fail('debt.noleg',`${poll} prediction card(s) cite net interest — the series is descriptive`):
               pass('debt.noleg','no forecast card reads the debt-service series');
        } else {
          fail('debt.service','debt_service.json missing from data layer (m_flow.debt_service)');
        }
      }

      // 2.4d housing by tenure (2026-12-14): TWO descriptive series, and the gate holds
      // them to it. The owner series is a payment (it moves with the rate); the renter
      // series is a rent (it does not appear in a sale price at all). The failure this
      // guards is the one that has already happened twice on this board: a descriptive
      // panel quietly promoted into a signal, or a number that drifts from its file.
      {
        const hs=dd.m_flow&&dd.m_flow.housing;
        if(hs&&hs.owner&&hs.renter){
          const wPay=hs.owner.payment_income.latest.payment_income.toFixed(1)+'%';
          const wRent=hs.renter.rent_income.latest.rent_income.toFixed(1)+'%';
          const sPay=txt(gid('hwBig')?.textContent||''), sRent=txt(gid('hrBig')?.textContent||'');
          (sPay===wPay&&sRent===wRent)?pass('housing.service:'+f,`panel ${sPay} / ${sRent} = housing.json`)
            :fail('housing.service',`panel prints "${sPay}" / "${sRent}", housing.json says "${wPay}" / "${wRent}"`);
          const bPay=q('#hwSpark b').length, bRent=q('#hrSpark b').length;
          (bPay===hs.owner.payment_income.series.length&&bRent===hs.renter.rent_income.series.length)
            ?pass('housing.series:'+f,`${bPay} owner bars / ${bRent} renter bars, both equal to the export`)
            :fail('housing.series',`${bPay}/${bRent} bars vs ${hs.owner.payment_income.series.length}/${hs.renter.rent_income.series.length} points`);
          const rPay=txt(gid('hwRead')?.textContent||''), rRent=txt(gid('hrRead')?.textContent||'');
          (/(19|20)[0-9]{2}/.test(rPay)&&/%/.test(rPay)&&/(19|20)[0-9]{2}/.test(rRent)&&/%/.test(rRent))
            ?pass('housing.read:'+f,'both read lines carry a dated year and a percentage')
            :fail('housing.read',`read lines carry no dated year/percent: "${rPay.slice(0,50)}" / "${rRent.slice(0,50)}"`);
          const panel=txt(gid('hwBig')?.closest('.panel')?.textContent||'');
          const noDial=/no dial/i.test(panel), noLeg=/moves the M score|feeds no leg|moves no leg score/i.test(panel);
          (noDial&&noLeg)?pass('housing.nodial:'+f,'panel states it carries no dial and moves no leg')
            :fail('housing.nodial',`panel must say it carries no dial (${noDial}) and moves no leg (${noLeg})`);
          // the renter and owner ratios are separate readings: a single composite would
          // collapse two populations into one number and neither side would be described
          const composite=JSON.stringify(hs).match(/"composite"\s*:/i);
          !composite?pass('housing.split','no composite is exported across the two tenures')
                    :fail('housing.split','housing.json carries a composite across tenures — the two populations are not one series');
          const cited=(dd.predictions||[]).filter(x=>/rent_income|payment_income/.test(JSON.stringify(x))).length;
          !cited?pass('housing.noleg','no forecast card reads the housing series'):
                 fail('housing.noleg',`${cited} prediction card(s) cite housing — the series is descriptive`);
        } else {
          fail('housing.service','housing.json missing from data layer (m_flow.housing)');
        }
      }

      // 2.6 relief capacity (2026-12-14): a matrix, not a dial. The gates hold it to
      // five things it must never do — drift from the file, lose a parameter, export a
      // composite, hide an unclaimed pressure, or start feeding a leg.
      {
        const rl=dd.relief;
        if(rl&&rl.relief&&rl.relief.length){
          const rows=q('#rlBody tr').length;
          rows===rl.relief.length?pass('relief.service:'+f,`${rows} matrix rows = relief.json`)
            :fail('relief.service',`${rows} matrix row(s) rendered vs ${rl.relief.length} in relief.json`);
          const REQ=['authority','throughput','incidence','latency','ratchet'];
          const thin=rl.relief.filter(r=>REQ.some(k=>!r[k]||String(r[k]).trim()==='')).map(r=>r.institution);
          !thin.length?pass('relief.vector:'+f,`all ${rl.relief.length} rows carry the five parameters`)
            :fail('relief.vector',`row(s) missing a parameter: ${thin.join(', ')}`);
          const comp=(rl.composite!==null&&rl.composite!==undefined)||/"composite"\s*:\s*[^n]/i.test(JSON.stringify(rl.relief));
          !comp?pass('relief.nocomposite','no pooled score is exported — the matrix stays text')
               :fail('relief.nocomposite','relief.json exports a composite across heterogeneous parameters');
          const unclaimed=rl.relief.filter(r=>r.institution==='NOBODY');
          const rendered=txt(gid('rlBody')?.textContent||'');
          (unclaimed.length&&unclaimed.every(r=>rendered.includes(r.pressure)))
            ?pass('relief.unclaimed:'+f,`${unclaimed.length} unclaimed pressure(s) printed in the matrix`)
            :fail('relief.unclaimed','an unclaimed pressure (institution NOBODY) is not printed — the absence of a holder is the finding');
          const cited=(dd.predictions||[]).filter(x=>/relief_capacity|relief\.json|owns_outcome/.test(JSON.stringify(x))).length;
          !cited?pass('relief.noleg','no forecast card reads the relief matrix'):
                 fail('relief.noleg',`${cited} prediction card(s) cite relief capacity — it moves no leg`);
          const panel=txt(gid('rlBody')?.closest('.panel')?.textContent||'');
          (/no dial/i.test(panel)&&/moves no leg/i.test(panel))?pass('relief.nodial:'+f,'panel states it carries no dial and moves no leg')
            :fail('relief.nodial','panel must say it carries no dial and moves no leg');
          const cards=q('#rlComputed .rl-card').length+q('#rlJudgement .rl-card').length;
          cards===rl.pressure.length?pass('relief.monitors:'+f,`${cards} monitor cards = ${rl.pressure.length} exported`)
            :fail('relief.monitors',`${cards} monitor card(s) vs ${rl.pressure.length} in relief.json`);
        } else {
          fail('relief.service','relief.json missing from data layer (relief)');
        }
      }

      // version in the footer must appear in the change log
      {
        const ver=txt(doc.querySelector('.ftver')?.textContent);
        const logged=q('.z12').map(n=>txt(n.textContent).slice(0,140));
        logged.some(t=>ver&&t.includes(ver))?pass('docs.changelog:'+f,`footer ${ver} has a change-log entry`)
          :fail('docs.changelog',`footer version ${ver||'MISSING'} appears in no change-log entry`);
        const newestLog=(logged.join(' ').match(/\d{4}-\d{2}-\d{2}/)||[])[0];
        (newestLog&&daysBetween(newestLog,today)>30)?fail('docs.changelog_fresh:'+f,`newest entry ${newestLog} — ${daysBetween(newestLog,today)}d behind`)
          :pass('docs.changelog_fresh',`newest change-log entry ${newestLog}`);
      // (c2) the entry count must be read off the table, never typed: it read
      //      "29 entries" against a 39-row table for weeks.
      const logN=doc.querySelectorAll('#changelog tbody tr.z12').length;
      const cEl=doc.querySelector('.logcount');
      !doc.querySelector('.tabbtn') ? pass('docs.logcount','not a tabbed board page — count rule not applied')
      : !cEl ? fail('docs.logcount','change-log heading types its own count; expected <span class="logcount">')
        : (+cEl.textContent.trim()===logN ? pass('docs.logcount',`change-log count reads ${logN} from the table`)
          : fail('docs.logcount',`change-log count says ${cEl.textContent.trim()}, table holds ${logN}`));
      }
      // 10a. TAB SHELL INTEGRITY (2026-12-04). The v5 restructure made the page a
      // seven-tab document. A tab that renders empty, a button pointing at a pane that
      // does not exist, or a pane no button reaches all read as "the board lost a
      // section" to anyone who clicks it, and none of them break the JSON layer, so
      // nothing else in this gate would catch them. Skipped on a build with no tab shell.
      if(doc.querySelector('.tabbtn[data-tab]')){
        const btnEls=[...doc.querySelectorAll('.tabbtn[data-tab]')];
        const paneEls=[...doc.querySelectorAll('.tab')];
        const btns=new Set(btnEls.map(b=>b.getAttribute('data-tab')));
        const panes=new Set(paneEls.map(p=>p.id.replace(/^tab-/,'')));
        const orphans=[...btns].filter(t=>!panes.has(t));
        const unreached=[...panes].filter(t=>!btns.has(t));
        const empties=paneEls.filter(p=>txt(p.textContent).length<200).map(p=>p.id);
        const headless=paneEls.filter(p=>!p.querySelector('h2,h3')).map(p=>p.id);
        (orphans.length||unreached.length||empties.length||headless.length||btnEls.length!==paneEls.length)
          ?fail('nav.integrity',`tabs ${btnEls.length} / panes ${paneEls.length}`
              +(orphans.length?` | orphan button(s): ${orphans.join(',')}`:'')
              +(unreached.length?` | unreached pane(s): ${unreached.join(',')}`:'')
              +(empties.length?` | empty pane(s): ${empties.join(',')}`:'')
              +(headless.length?` | no heading: ${headless.join(',')}`:''))
          :pass('nav.integrity',`${btnEls.length} tabs, every pane reached, headed and non-empty`);
      }
      continue;
    }


    // Q5 hover terms (2026-11-07): every .term must resolve to a key in data.terms, and the
    // definition must actually be injected. data.terms is generated from /space/term, so this
    // is docs.dictionary pointed at the rendering — a tooltip cannot invent its own term.
    {
      const termEls=[...doc.querySelectorAll('.term')];
      if(termEls.length){
        const keys=Object.keys(dd.terms||{});
        const orphan=[...new Set(termEls.map(e=>e.getAttribute('data-term')).filter(k=>!k||!keys.includes(k)))];
        const noDef=termEls.filter(e=>e.getAttribute('data-term')&&keys.includes(e.getAttribute('data-term'))&&!e.getAttribute('data-def')).length;
        orphan.length?fail('docs.hover_terms:'+f,`term(s) with no data.terms entry: ${orphan.join(', ')}`)
          :pass('docs.hover_terms:'+f,`${termEls.length} term(s) resolve to ${keys.length} generated definitions`);
        noDef?fail('docs.hover_terms_def:'+f,`${noDef} term element(s) carry no injected definition`)
             :pass('docs.hover_terms_def:'+f,'every term carries its definition');
      }
    }

    // 1. internal class tokens must never reach prose
    const leaks=[...new Set((body.match(/\bz\d{1,2}\b/g)||[]))];
    leaks.length?fail('prose.no-class-tokens:'+f,`internal token(s) in public text: ${leaks.join(' ')}`)
                :pass('prose.no-class-tokens:'+f,'no internal class tokens in prose');

    // 2. markdown that cannot render inside innerHTML
    const md=(body.match(/\*\*|\[[^\]]+\]\([^)]+\)/g)||[]);
    md.length?fail('prose.no-raw-markdown:'+f,`${md.length} markdown fragment(s) that innerHTML will not render`)
             :pass('prose.no-raw-markdown:'+f,'no unrenderable markdown');

    // 2b. literal \uXXXX escapes in RENDERED prose (added 2026-11-04). A stray escape that
    // never reaches the JS engine shows the reader "100 \u00d7 the mean" instead of a
    // multiplication sign. Only checked against rendered text, so legitimate escapes inside
    // script source (regex classes, '\u25b2' arrows) are untouched — they decode before render.
    const esc=(body.match(/\\u[0-9a-fA-F]{4}/g)||[]);
    esc.length?fail('prose.no-literal-escapes:'+f,`${esc.length} literal escape(s) on the page: ${[...new Set(esc)].join(' ')}`)
             :pass('prose.no-literal-escapes:'+f,'no literal unicode escapes in rendered prose');


    // 3b. direction words must match document order (added 2026-11-04). The panel footer
    // told the reader the Institutional Stress dials were "above" when the Model State
    // panel renders first, so the dials it derives from sit BELOW it. A reader who trusts
    // the sentence looks the wrong way and concludes the two panels contradict. Cheap to
    // check, and it just cost a push.
    if(raw){
      const at=(re)=>{const m=raw.match(re);return m?m.index:null;};
      const headingAt=(name)=>{const m=raw.match(new RegExp('class=zhead>'+name));return m?m.index:null;};
      const mget=headingAt('Model State'), inst=headingAt('Institutional Stress');
      const bad=[];
      if(mget!==null&&inst!==null){
        // "Institutional Stress dials above|below" — the claim is about where that panel sits.
        const re=/Institutional Stress dials? (above|below)/g; let m;
        while((m=re.exec(raw))){
          const says=m[1], really=inst<m.index?'above':'below';
          if(says!==really) bad.push(`"Institutional Stress dials ${says}" at byte ${m.index} — that panel renders ${really}`);
        }
        // "panel above|below Institutional Stress"
        const re2=/panel (above|below) Institutional Stress/g;
        while((m=re2.exec(raw))){
          const says=m[1], really=mget<inst?'above':'below';
          if(says!==really) bad.push(`"panel ${says} Institutional Stress" — Model State renders ${really}`);
        }
      }
      bad.length?fail('prose.panel-direction:'+f,bad.join(' | '))
                :pass('prose.panel-direction:'+f,'direction words match document order');
    }

    // 3. every container the scripts are supposed to fill must be non-empty
    // -grid / -live containers must be filled by their script. -host is legacy
    // in some pages (cards mount to the panel, not the host div) so it only warns.
    const must=[...doc.querySelectorAll('[id$="-live"],[id$="-grid"]')];
    const empty=must.filter(h=>h.innerHTML.trim()==='').map(h=>h.id);
    empty.length?fail('render.containers-filled:'+f,`empty after scripts ran: ${empty.join(', ')}`)
                :pass('render.containers-filled:'+f,`${must.length} live container(s) filled`);
    const dh=[...doc.querySelectorAll('[id$="-host"]')].filter(h=>h.innerHTML.trim()==='').map(h=>h.id);
    if(dh.length)warn('render.legacy-host:'+f,`unused host div(s): ${dh.join(', ')} — cards mount elsewhere; cosmetic`);

    // 3b. panel notes must render prose, not a bare JS value. 2026-12-01: a stray
    // '<' on the debt-service note turned a string concatenation into a comparison,
    // so dbNote rendered "true". Valid JS, no throw, 200+ checks green. A rendered
    // type name is never prose: catch it here.
    const BARE=/^(true|false|undefined|null|NaN|Infinity|\[object Object\]|-?\d+(\.\d+)?)$/;
    const badNotes=[...doc.querySelectorAll('[id$="Note"]')].map(n=>({id:n.id,t:txt(n.textContent)}))
      .filter(o=>o.t&&!['-','\u2013','\u2014',''].includes(o.t)&&(BARE.test(o.t)||o.t.length<40))
      .map(o=>o.id+'="'+o.t.slice(0,30)+'"');
    badNotes.length?fail('render.note-text:'+f,`note(s) rendering a bare value: ${badNotes.join(', ')}`)
                 :pass('render.note-text:'+f,'panel notes render prose');

    // 4. fallback banners must be suppressed when live data rendered
    const fb=[...doc.querySelectorAll('[id$="-fallback"]')].filter(n=>n.style.display!=='none');
    fb.length?warn('render.fallback-visible:'+f,`${fb.length} fallback banner(s) visible — live render missing`)
             :pass('render.fallback-visible:'+f,'no fallback banners showing');

    if(f==='Internal Telemetry.html' && !(dd&&dd.counts)){
      // A data.json with no counts/institutions is a half-merged artifact, not a
      // data error to be diagnosed page by page — name it once and move on.
      fail('data.shape','data.json has no counts object — generated file was merged instead of restored');
    }
    if(f==='Internal Telemetry.html'&&dd&&dd.counts){
      // 5. counts row must equal the data layer
      const got={items:txt(doc.getElementById('zc-items')?.textContent),preds:txt(doc.getElementById('zc-preds')?.textContent),claims:txt(doc.getElementById('zc-claims')?.textContent)};
      const exp={items:String(dd.counts.items_today),preds:String(dd.counts.tracked_predictions),claims:String(dd.counts.claims_tested)};
      JSON.stringify(got)===JSON.stringify(exp)?pass('counts.match',JSON.stringify(exp))
        :fail('counts.match',`rendered ${JSON.stringify(got)} vs data ${JSON.stringify(exp)}`);

      // 6. gauges
      const dials=doc.querySelectorAll('#zinst-grid svg').length, inst=dd.institutions.institutions.length;
      dials===inst?pass('gauges.live',`${dials} dials = ${inst} institutions`):fail('gauges.live',`${dials} dials rendered vs ${inst} institutions`);
      const rv=txt(doc.getElementById('zinst-reviewed')?.textContent);
      const age=rv&&!isNaN(new Date(rv))?daysBetween(rv,today):null;
      (age!==null&&age>7)?fail('gauges.fresh',`hand review dated ${rv} — ${age}d old (limit 7)`):pass('gauges.fresh',`review dated ${rv}, ${age}d old`);

      // 6b. confirmation indicator + lead delta (2026-11-04). The owner read six recorded
      // hits and could not see one confirmed: the resolution lived in a faint metadata
      // line. A resolved card must now carry a badge in its headline row, and every
      // resolved card with a resolved date must print a lead. Dates that resolve before
      // the card was written are a data error, not a rounding difference.
      if(dd.predictions){
        const res=dd.predictions.filter(p=>['hit','miss','holding'].includes(p.resolution||'unresolved'));
        const badges=doc.querySelectorAll('#zreg .zconf').length;
        badges>=res.length?pass('confirmation.badge',`${badges} badge(s) for ${res.length} resolved card(s)`)
          :fail('confirmation.badge',`${res.length} resolved card(s) but only ${badges} confirmation badge(s) rendered`);
        const wantLead=res.filter(p=>p.resolution_date&&p.date_made&&p.resolution!=='holding').length;
        const gotLead=(doc.getElementById('zreg')?.innerHTML.match(/class="zconflead">\d+d lead/g)||[]).length;
        gotLead>=wantLead?pass('confirmation.lead',`${gotLead} lead delta(s) for ${wantLead} dated resolution(s)`)
          :fail('confirmation.lead',`${wantLead} resolved card(s) have both dates but only ${gotLead} printed a lead`);
        const bad=res.filter(p=>p.resolution_date&&p.date_made&&new Date(p.resolution_date)<new Date(p.date_made)).map(p=>p.basename);
        bad.length?fail('confirmation.dates',`resolved before written: ${bad.join(', ')}`)
                  :pass('confirmation.dates','no card resolves before it was written');
      }

      // 7. ledger
      const rows=doc.querySelectorAll('#ledger-live .row');
      const n=(dd.mget_ledger||[]).length;
      rows.length===n?pass('ledger.live',`${rows.length} rows = ${n} ledger entries`):fail('ledger.live',`${rows.length} rows rendered vs ${n} entries in data.json`);
      const dates=[...rows].map(r=>txt(r.textContent).match(/\d{4}-\d{2}-\d{2}/)?.[0]).filter(Boolean).sort();
      const newestD=dates[dates.length-1];
      (newestD&&daysBetween(newestD,today)>2)?fail('ledger.fresh',`newest rendered entry ${newestD} — ${daysBetween(newestD,today)}d behind`):pass('ledger.fresh',`newest entry ${newestD}`);
      const dateless=[...rows].filter(r=>!/\d{4}-\d{2}-\d{2}/.test(txt(r.textContent))).length;
      dateless?fail('ledger.dated',`${dateless} row(s) with no date`):pass('ledger.dated','every ledger row is dated');
      // The second writer APPENDS to data.json rather than reconciling, so merges
      // republished entries two and three times over: 717 rows carrying 418 events.
      // Rendering duplicates is invisible to a reader and lethal to every count on
      // the page, so dedupe is asserted, not assumed.
      {
        const keys=(dd.mget_ledger||[]).map(e=>e.basename||'');
        const noKey=keys.filter(k=>!k).length;
        const dupes=keys.length-new Set(keys).size;
        (noKey||dupes)?fail('ledger.deduped',`${keys.length} entries — ${dupes} duplicate basename(s), ${noKey} with no basename`)
                      :pass('ledger.deduped',`${keys.length} entries, all unique`);
      }

      // 8. daily read
      const drPanel=[...doc.querySelectorAll('details.zpanel')].find(p=>/Daily Read/i.test(txt(p.querySelector('summary h2, summary .zhead')?.textContent)));
      const cards=drPanel?drPanel.querySelectorAll('div[style*="cursor: pointer"]').length:0;
      const dc=(dd.daily_read?.cards||[]).length;
      cards===dc?pass('dailyread.live',`${cards} cards = ${dc} in data.json`):fail('dailyread.live',`${cards} cards rendered vs ${dc}`);
      const ed=(body.match(/Edition (\d{4}-\d{2}-\d{2})/)||[])[1];
      ed===dd.daily_read?.date?pass('dailyread.edition',`edition stamp ${ed}`):fail('dailyread.edition',`stamp ${ed||'MISSING'} vs data ${dd.daily_read?.date}`);
      daysBetween(dd.daily_read?.date,today)>1?fail('dailyread.fresh',`edition ${dd.daily_read?.date} is ${daysBetween(dd.daily_read?.date,today)}d behind — a dated card stack is the product`):pass('dailyread.fresh',`edition is current (${dd.daily_read?.date})`);

      // 9. register completeness
      const reg=doc.querySelectorAll('details.evt').length;
      reg===dd.counts.tracked_predictions?pass('register.count',`${reg} cards = ${dd.counts.tracked_predictions} tracked`):fail('register.count',`${reg} cards rendered vs ${dd.counts.tracked_predictions} tracked`);
      // class vocabulary: ROLLING added 2026-11-02 with the fifth class (skill_eligible=false).
      // Any new class must be added here in the same push as the class itself, or the
      // cards it labels read as unlabelled and the gate blocks the build.
      const noClass=[...doc.querySelectorAll('details.evt')].filter(c=>!/\b(EVENT|THESIS|MECHANISM|PERSISTENCE|ROLLING)\b/.test(txt(c.textContent))).length;
      noClass?fail('register.class',`${noClass} card(s) with no class label`):pass('register.class','every card states its class');

      // 10. documentation must describe the data it sits above (2026-11-02).
      // The register, the dictionary and the change log are all "technical" surfaces
      // that a reader trusts to be current. Twice today they described a schema the
      // board no longer used, so currency is now asserted rather than assumed.
      // (a) no duplicate card IDs — a second writer appends to predictions[], and
      //     81 entries for 69 cards is what that looks like before it is caught.
      const ids=(dd.predictions||[]).map(p=>p.basename);
      const dupes=ids.filter((b,i)=>ids.indexOf(b)!==i);
      dupes.length?fail('data.predictions_unique',`${ids.length} entries for ${new Set(ids).size} cards — duplicated: ${[...new Set(dupes)].slice(0,4).join(', ')}`)
                  :pass('data.predictions_unique',`${ids.length} predictions, all unique`);

      // (b) every field published on a card has a dictionary entry, found by its
      //     data-field marker. Add a field without documenting it and the push fails.
      const present=[...new Set((dd.predictions||[]).flatMap(p=>Object.keys(p)))];
      const documented=new Set([...doc.querySelectorAll('[data-field]')].map(n=>n.getAttribute('data-field')));
      const undocumented=present.filter(k=>!documented.has(k));
      undocumented.length?fail('docs.dictionary',`field(s) on cards with no dictionary entry: ${undocumented.join(', ')}`)
                         :pass('docs.dictionary',`all ${present.length} card fields documented`);

      // (c) the version in the footer must appear in the change log, and the newest
      //     log entry must be recent — otherwise the footer advertises a build the
      //     log has never heard of, which is how this drifted before.
      const ver=txt(doc.querySelector('.ftver')?.textContent);
      const logged=[...doc.querySelectorAll('.z12')].map(n=>txt(n.textContent).slice(0,120));
      logged.some(t=>ver&&t.includes(ver))?pass('docs.changelog',`footer ${ver} has a change-log entry`)
        :fail('docs.changelog',`footer version ${ver||'MISSING'} appears in no change-log entry`);
      const newestLog=(logged.join(' ').match(/\d{4}-\d{2}-\d{2}/)||[])[0];
      (newestLog&&daysBetween(newestLog,today)>30)?fail('docs.changelog_fresh',`newest change-log entry ${newestLog} — ${daysBetween(newestLog,today)}d behind`)
        :pass('docs.changelog_fresh',`newest change-log entry ${newestLog}`);
      // (c2) the entry count must be read off the table, never typed: it read
      //      "29 entries" against a 39-row table for weeks.
      const logN=doc.querySelectorAll('#changelog tbody tr.z12').length;
      const cEl=doc.querySelector('.logcount');
      !doc.querySelector('.tabbtn') ? pass('docs.logcount','not a tabbed board page — count rule not applied')
      : !cEl ? fail('docs.logcount','change-log heading types its own count; expected <span class="logcount">')
        : (+cEl.textContent.trim()===logN ? pass('docs.logcount',`change-log count reads ${logN} from the table`)
          : fail('docs.logcount',`change-log count says ${cEl.textContent.trim()}, table holds ${logN}`));

      // 10b. the "big questions" section is legacy baked HTML with no renderer —
      // exactly the failure mode that kept this board stale. Its numbers are now
      // asserted against data.json's macro_forecast, so drift surfaces as a FAIL
      // instead of a figure nobody re-reads.
      const mf=dd.macro_forecast;
      if(mf){
        const mfSect=[...doc.querySelectorAll('details')].map(d=>d.textContent).join(' ');
        const ttl=mfSect.includes((mf.title||'').slice(0,30));
        const pct=mfSect.includes(String(Math.round((mf.confidence||0)*100))+'%');
        (ttl&&pct)?pass('bigquestions.match',`macro forecast ${Math.round((mf.confidence||0)*100)}% matches data layer`)
          :fail('bigquestions.match',`big questions section disagrees with data.json macro_forecast (${mf.title||'?'} ${Math.round((mf.confidence||0)*100)}%)`);
      }

      // 11. resolution calendar present and honest
      const cal=[...doc.querySelectorAll('details')].find(d=>/Resolving next 45 days/.test(txt(d.querySelector('summary')?.textContent)));
      cal?pass('calendar.present',txt(cal.querySelector('summary').textContent).slice(0,60)):fail('calendar.present','resolution calendar missing');
    }
  }

  /* ---------- post-deploy: live bytes must equal local bytes ---------- */
  if(MODE==='postdeploy'){
    if(!URLBASE)fail('deploy.url','--url required for postdeploy');
    else{
      const files=fs.readdirSync(DIR).filter(f=>f.endsWith('.html'));
      for(const f of files){
        try{
          const res=await fetch(URLBASE.replace(/\/$/,'')+'/'+encodeURIComponent(f)+'?cb='+Date.now());
          const live=await res.text(), local=fs.readFileSync(path.join(DIR,f),'utf8');
          live===local?pass('deploy.match:'+f,`live ${live.length}b == local`):fail('deploy.match:'+f,`live ${live.length}b != local ${local.length}b — deploy not serving current build`);
        }catch(e){fail('deploy.reach:'+f,e.message.slice(0,100));}
      }
      try{
        const res=await fetch(URLBASE.replace(/\/$/,'')+'/data.json?cb='+Date.now());
        const live=await res.json();
        JSON.stringify(live.counts)===JSON.stringify(data.counts)?pass('deploy.data',`counts ${JSON.stringify(live.counts)}`):fail('deploy.data',`live counts ${JSON.stringify(live.counts)} vs local ${JSON.stringify(data.counts)}`);
      }catch(e){fail('deploy.data',e.message.slice(0,100));}
    }
  }

  /* ---------- report ---------- */
  const w=Math.max(...R.map(r=>r[1].length));
  for(const [s,k,m] of R) console.log(`[${s}] ${k.padEnd(w)}  ${m}`);
  const nf=R.filter(r=>r[0]==='FAIL').length, nw=R.filter(r=>r[0]==='WARN').length;
  console.log(`\n${MODE}: ${R.length-nf-nw} pass, ${nw} warn, ${nf} FAIL`);
  process.exit(nf?1:0);
}
let CURRENT='?';process.on('unhandledRejection',(e)=>{console.log('[FAIL] page.runtime:'+CURRENT+'  script threw during render: '+String(e&&e.message||e).slice(0,140));});
main().catch(e=>{console.error('GATE ERROR',e);process.exit(1);});
