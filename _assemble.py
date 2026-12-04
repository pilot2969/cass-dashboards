import pickle, os
HERE=os.path.dirname(os.path.abspath(__file__))
BL=pickle.load(open(os.path.join(HERE,"_blocks.pkl"),"rb"))
M_CARD, G_CARD, E_CARD = BL["_M"], BL["_G"], BL["_E"]
head=open(os.path.join(HERE,"_head.html"),encoding="utf-8").read()
tail=open(os.path.join(HERE,"_tail.html"),encoding="utf-8").read()

CSS = """
/* ==== v5 tab shell (2026-12-04) ================================================
   Seven tabs, one sticky top bar. The readings strip stays visible on every tab:
   tabs fix one axis of organisation and hide the others, so the four numbers that
   define the state are never one click away.
   Hash routing (#tab-m) is real: a wire citation can point at a tab, and the
   anchor handler switches tab before it scrolls, so old #sec-2-4 links still land. */
.topbar{position:sticky;top:0;z-index:30;background:#0e1420;border-bottom:1px solid var(--line);
 margin:0 -20px 0;padding:0 20px;box-shadow:0 6px 18px -12px #000}
.strip{display:flex;gap:18px;flex-wrap:wrap;align-items:baseline;padding:10px 0 9px}
.stitem{display:flex;gap:6px;align-items:baseline}
.stitem span{font:700 9px/1 ui-sans-serif;letter-spacing:.12em;text-transform:uppercase;color:var(--dim)}
.stitem b{font:700 15px/1 ui-sans-serif;font-variant-numeric:tabular-nums}
.stitem i{font:400 10px/1.1 ui-sans-serif;color:var(--dim);font-style:normal;letter-spacing:.06em;text-transform:uppercase}
.stitem i.fired{color:var(--hot)}
.stitem i.absent{color:var(--dim);opacity:.7}
.stitem.stdate b{font-size:12px;font-weight:600;color:var(--dim)}
.stsep{width:1px;align-self:stretch;background:var(--line);margin:0 2px}
.tabs{display:flex;gap:2px;overflow-x:auto;scrollbar-width:none;margin:0 -20px;padding:0 20px}
.tabs::-webkit-scrollbar{display:none}
.tabbtn{appearance:none;background:none;border:0;border-bottom:2px solid transparent;color:var(--dim);
 font:inherit;cursor:pointer;padding:9px 12px 10px;display:flex;gap:7px;align-items:baseline;white-space:nowrap}
.tabbtn:hover{color:var(--ink);background:#141c29}
.tabbtn .tn{font:700 9.5px/1 ui-sans-serif;color:var(--acc);opacity:.75}
.tabbtn .tl{font:700 12.5px/1 ui-sans-serif;letter-spacing:.02em}
.tabbtn .ts{font:400 10.5px/1 ui-sans-serif;opacity:.65}
.tabbtn[aria-selected=true]{color:#fff;border-bottom-color:var(--acc);background:#151d2b}
.tabbtn[aria-selected=true] .ts{opacity:.8}
.tabbtn:focus-visible{outline:1px solid var(--acc);outline-offset:-3px}
.tab[hidden]{display:none}
main#tabpanes{padding-top:6px}
.tabhead{margin:26px 0 22px;padding-bottom:14px;border-bottom:1px solid var(--line)}
.tabnum{font:700 9.5px/1 ui-sans-serif;letter-spacing:.16em;color:var(--acc);opacity:.8;margin-bottom:7px}
.tabtitle{font-size:26px;line-height:1.15;letter-spacing:-.01em;margin:0;color:var(--ink);text-transform:none}
.tabkick{color:var(--dim);font-size:13.5px;margin-top:7px}
h2.grp{font-size:12px;letter-spacing:.14em;text-transform:uppercase;color:var(--acc);
 margin:34px 0 12px;padding-bottom:7px;border-bottom:1px solid var(--line);font-weight:700}
@media(max-width:700px){.tabbtn .ts{display:none}.strip{gap:12px}}
@media print{.topbar{display:none}.tab[hidden]{display:block}}
"""
head = head.replace("</style>", CSS + "</style>")

def sec(tid, num, label, kicker, blocks, open_=False):
    return ('<section class="tab" id="tab-%s" role="tabpanel" aria-labelledby="tabbtn-%s"%s>\n'
            '<div class="tabhead"><div class="tabnum">TAB %s</div><h2 class="tabtitle">%s</h2>'
            '<div class="tabkick">%s</div></div>\n%s\n</section>\n'
            % (tid, tid, "" if open_ else " hidden", num, label, kicker, "\n".join(blocks)))

T_STATUS = """<h2 class="grp">T status \u2014 the phase clock, and the structure underneath it</h2>
<div class="secintro"><p>T is the only leg that is not a flow. It fires on dated acts, not on a rate, so it carries a <b>phase</b> and a <b>closing date</b> instead of a gauge \u2014 the board prints no number for T that would look like the other three. What would make it fire sits in the docking test at 3.6 below.</p></div>
<div class="grid2">
  <div class="panel">
    <h3>Phase clock <span class="tag t-state">STATE</span></h3>
    <div class="big" id="tPhase">\u2013</div>
    <div class="kv"><span>Phase closes</span><b id="tCloses">\u2013</b></div>
    <div class="kv"><span>Gate</span><b id="tGate">\u2013</b></div>
    <div class="kv"><span>Days to close</span><b id="tDays">\u2013</b></div>
    <div class="note">A phase is a claim, so it can be early, late, or wrong. The close date is the day the claim is scored, not the day the world is expected to end.</div>
  </div>
  <div class="panel">
    <h3>T \u00b7 Vanguard <span class="tag t-state term" data-term="state">STATE</span></h3>
    <div class="big" id="tLoad">\u2013</div>
    <div class="kv"><span>State</span><b id="tState">\u2013</b></div>
    <div class="kv"><span>Legs fired</span><b id="tFired">\u2013</b></div>
    <div class="note">Load and state are different fields on purpose: T can read high and still be <b>absent</b> because nothing has docked. A leg can carry heavy pressure and not fire \u2014 that distinction is the whole model.</div>
  </div>
</div>
"""

KNOWN_GAPS = """<h2 class="grp">Known gaps \u2014 what the instrument cannot see</h2>
<div class="panel">
 <div class="note" style="margin-top:0;color:#c3d2e6">Every leg prints its own blind spot where the reading is made. Collected here so that "where is this board blind?" has one answer instead of seven. <b>A gap listed here is not a caveat added afterwards \u2014 it is the boundary of the instrument, written before the reading was taken.</b></div>
 <table style="margin-top:12px"><thead><tr><th style="width:13%">Leg</th><th style="width:28%">What it measures</th><th>What it cannot see</th></tr></thead><tbody>
  <tr><td><b>M</b></td><td>Cost of the base \u2014 Brent, gasoline, diesel, weekly</td><td>Whether the cost is <i>afforded</i>. A price series shows transmission, not household capacity: no income, savings or credit denominator sits under it, and M divides by a June baseline the desk chose. Also blind to food and fertiliser, which the leg's own text names.</td></tr>
  <tr><td><b>G</b></td><td>Institutional withdrawals of standing; the institutional pressure stock</td><td>Whether a withdrawal is <i>refusal</i> or <i>housekeeping</i>. G codes dated public acts; it cannot see the internal decision, nor the institution that declines silently. Counter-events exist but the split is thin.</td></tr>
  <tr><td><b>E</b></td><td>Recorded state enforcement events per hundred journal entries</td><td>Events the machine did not record and events the state did not publicise. The denominator is the desk's own recording rate, so E moves when the recording moves, and it cannot separate more illegal action from more willing courts.</td></tr>
  <tr><td><b>T</b></td><td>The phase clock; vanguard docking D1\u2013D4</td><td>Everything between the acts. T counts dated docks, so slow erosion that never produces an act reads as absent. The 14 docking cases were drafted by someone who knew the outcomes \u2014 7 of 7 separation on a specification built around its own answers is a warning, not a result.</td></tr>
  <tr><td><b>Legs 1\u20133</b></td><td>Complexity cap, elite overproduction, fence share</td><td>Leg 1 rests on an annualised estimate with a definitional break underneath it. Leg 2's rate means nothing until exits are coded by type. Leg 3 is one observation on 6 of 9 firms. The register's own line: <b>4 of 4 instrumented, 2 of 4 thin</b>.</td></tr>
  <tr><td><b>Absorption</b></td><td>Specimens coded per week, with direction and composition</td><td>A corpus with one sampler. Composition is now printed beside velocity so a demand-driven spike cannot be read as a supply-side campaign, but the sampler is still the desk.</td></tr>
  <tr><td><b>The calendar</b></td><td>Windows, as framing</td><td>Its first out-of-sample test returned 2 of 13 events against 1.6 expected. It is not a predictor and its timing is not presented as confirmed. Any panel ranking the present against a historical turning inherits this.</td></tr>
 </tbody></table>
</div>
"""

RESEMBLE = """<div class="panel" style="margin-top:14px;border-style:dashed">
 <h3>Closest historical case \u2014 not built yet</h3>
 <div class="note" style="margin-top:2px">The 14 docking cases and the 25 control cases in <code>/space/mget_control</code> can be compared to the present at the <b>pattern level</b> \u2014 which legs fire, which hold \u2014 and that comparison is the planned resemblance panel: nearest cases ranked by legs agreeing, the disagreeing leg named, the outcome distribution across the matched set, and what would break the analogy. It is deliberately <b>not</b> a similarity score: the leg series are modern-only and thin (Leg 1 has 5 points, Leg 3 has 2) and no 1859 or 1933 series exists on the same definitions, so a percentage printed from them would be numerology. Work order: code <code>/space/mget_control</code> as a table, freeze the coding, exclude near-self cases, allow "no close match".</div>
</div>
"""

TABS=[("daily","1","Daily Read","MGET scores"),
      ("m","2","M","Material"),
      ("g","3","G","Governance"),
      ("e","4","E","Enforcement"),
      ("t","5","T","Structure"),
      ("rec","6","Record","Ledger"),
      ("ref","7","Reference","Dictionary \u00b7 Log")]

out=['<div class="mockbar"><b>STAGING PREVIEW</b><span>v5 tab shell \u2014 seven tabs \u2014 rendered from the live data layer, not the live board.</span><a href="./index.html">\u2190 current live board</a></div>',
'<div class="wrap">',
'<h1>CASS \u2014 the board<span class="staging-tag">, tabbed preview</span></h1>',
'<div class="sub" id="stamp">Loading the data layer\u2026</div>',
'<div id="fail" class="err hidden"></div>',
'<div class="topbar">',
'<div class="strip" id="strip">',
' <div class="stitem"><span>M</span><b id="stM">\u2013</b><i id="stMst">\u2013</i></div>',
' <div class="stitem"><span>G</span><b id="stG">\u2013</b><i id="stGst">\u2013</i></div>',
' <div class="stitem"><span>E</span><b id="stE">\u2013</b><i id="stEst">\u2013</i></div>',
' <div class="stitem"><span>T</span><b id="stT">\u2013</b><i id="stTst">\u2013</i></div>',
' <div class="stsep"></div>',
' <div class="stitem"><span>Legs fired</span><b id="stFired">\u2013</b></div>',
' <div class="stitem"><span>Phase</span><b id="stPhase">\u2013</b></div>',
' <div class="stitem"><span>Gate</span><b id="stGate">\u2013</b></div>',
' <div class="stitem stdate"><span>Data</span><b id="stDate">\u2013</b></div>',
'</div>',
'<nav class="tabs" role="tablist" aria-label="board sections">']
for tid,num,label,sub in TABS:
    out.append(' <button class="tabbtn" role="tab" id="tabbtn-%s" aria-controls="tab-%s" data-tab="%s" aria-selected="false" tabindex="-1"><span class="tn">%s</span><span class="tl">%s</span><span class="ts">%s</span></button>'%(tid,tid,tid,num,label,sub))
out.append('</nav>')
out.append('</div>')
out.append('<main id="tabpanes">')

intro_fold=('<details class="fold" id="aboutfold"><summary><h2 class="foldh2" style="margin:0;border:none;padding:0">What this board is measuring</h2><span class="foldcue"></span></summary>\n<div class="foldbody">'
  + BL["intro"].replace('<h2>What this board is measuring</h2>','') + '</div></details>')

out.append(sec("daily","1","Daily Read and MGET scores","what happened, then what the instrument reads",[
  intro_fold, BL["daily"], '<h2 class="grp">MGET scores \u2014 the four readings</h2>', BL["s21"],
  '<h2 class="grp">How the three rates are built</h2>', BL["flowintro"], BL["rates_note"], RESEMBLE], open_=True))
out.append(sec("m","2","M \u2014 Material","cost of the base",[
  '<div class="grid2">'+M_CARD+'</div>', BL["m24a"], BL["d24c"],
  '<div class="note">The weekly series and the state\'s own bill are the only two M instruments that produce a dated number. The anchors behind the 0\u2013100 score are on Tab 5, 2.2.</div>']))
out.append(sec("g","3","G \u2014 Governance","institutional pressure and withdrawals",[
  '<div class="grid2">'+G_CARD+'</div>', BL["g24g"], BL["s23"], BL["cov4"],
  '<div class="note">G is the only leg with two instruments that disagree by construction: the dial set is a stock scored at review, the withdrawals series is a flow coded from dated acts. When they diverge, the flow is the one that moved.</div>']))
out.append(sec("e","4","E \u2014 Enforcement","what the state does, and how fast the frame is absorbed",[
  '<div class="grid2">'+E_CARD+'</div>', BL["e24b"],
  '<h2 class="grp">Absorption velocity \u2014 the information environment the E leg rides on</h2>', BL["abs"]]))
out.append(sec("t","5","T and Structure","the phase clock, and the conditions underneath it",[
  T_STATUS, BL["s22"], BL["s36"], BL["s25"], BL["s26"]]))
out.append(sec("rec","6","The Record and the Ledger","how the forecasts turned out, and every adjudication behind them",[
  BL["record"], BL["watch"], BL["led6"]]))
out.append(sec("ref","7","Reference","dictionary, changelog, version, known gaps",[
  BL["dict7"], BL["reg5"], BL["updates"], KNOWN_GAPS, BL["chg8"], BL["bel9"]]))
out.append('</main>')

JS = r"""
<script>
/* v5 tab shell: routing, state strip, T panel. No framework, no build step. */
(function(){
  var btns = Array.prototype.slice.call(document.querySelectorAll('.tabbtn'));
  var panes = Array.prototype.slice.call(document.querySelectorAll('.tab'));
  var ids = btns.map(function(b){ return b.dataset.tab; });
  function activate(id, focus){
    if (ids.indexOf(id) < 0) id = ids[0];
    btns.forEach(function(b){
      var on = b.dataset.tab === id;
      b.setAttribute('aria-selected', on ? 'true' : 'false');
      b.tabIndex = on ? 0 : -1;
    });
    panes.forEach(function(p){ p.hidden = (p.id !== 'tab-' + id); });
    if (focus) {
      var b = document.getElementById('tabbtn-' + id);
      if (b) b.focus({preventScroll:true});
    }
  }
  function fromHash(){
    var h = (location.hash || '').replace('#','');
    if (h.indexOf('tab-') === 0) return h.slice(4);
    return null;
  }
  btns.forEach(function(b){
    b.addEventListener('click', function(){
      activate(b.dataset.tab, false);
      history.replaceState(null, '', '#tab-' + b.dataset.tab);
      window.scrollTo({top:0, behavior:'smooth'});
    });
    b.addEventListener('keydown', function(e){
      var i = ids.indexOf(b.dataset.tab), n = null;
      if (e.key === 'ArrowRight') n = (i + 1) % ids.length;
      if (e.key === 'ArrowLeft')  n = (i - 1 + ids.length) % ids.length;
      if (e.key === 'Home') n = 0;
      if (e.key === 'End')  n = ids.length - 1;
      if (n !== null){ e.preventDefault(); activate(ids[n], true);
        history.replaceState(null, '', '#tab-' + ids[n]); }
    });
  });
  /* Old #sec-2-4 style anchors and the in-page jump chips: switch tab first, then scroll.
     This is what keeps every cross-reference written before the restructure working. */
  document.addEventListener('click', function(e){
    var a = e.target.closest && e.target.closest('a[href^="#"]');
    if (!a) return;
    var href = a.getAttribute('href');
    if (href.length < 2) return;
    var t = document.getElementById(href.slice(1));
    if (!t) return;
    var pane = t.closest('.tab');
    if (pane){ activate(pane.id.replace('tab-',''), false); history.replaceState(null,'', '#' + pane.id); }
    e.preventDefault();
    setTimeout(function(){ t.scrollIntoView({block:'start', behavior:'smooth'}); }, 30);
  });
  window.addEventListener('hashchange', function(){
    var id = fromHash();
    if (id) activate(id, false);
  });
  activate(fromHash() || 'daily', false);

  /* readings strip + T panel: derived from data.json at load, never typed here. */
  fetch('data.json', {cache:'no-store'}).then(function(r){ return r.json(); }).then(function(d){
    var th = (d.mget && d.mget.threshold) || {}, legs = (d.mget && d.mget.legs) || [];
    var by = {}; legs.forEach(function(l){ by[l.letter] = l; });
    ['M','G','E','T'].forEach(function(k){
      var l = by[k] || {}, b = document.getElementById('st'+k), s = document.getElementById('st'+k+'st');
      if (b) b.textContent = (l.score == null ? '\u2013' : l.score);
      if (s){ s.textContent = (l.state || '\u2013'); s.className = (l.state || ''); }
    });
    var f = document.getElementById('stFired');
    if (f) f.textContent = (th.legs_fired != null ? th.legs_fired + ' of ' + th.of : '\u2013');
    var p = document.getElementById('stPhase'), g = document.getElementById('stGate');
    if (p) p.textContent = (th.phase || '\u2013').replace(/^Phase\s*/,'P');
    if (g) g.textContent = (th.gate || '\u2013');
    var dt = document.getElementById('stDate');
    if (dt) dt.textContent = ((d.meta && d.meta.generated) || '\u2013');

    var tp = document.getElementById('tPhase'); if (tp) tp.textContent = th.phase || '\u2013';
    var tc = document.getElementById('tCloses'); if (tc) tc.textContent = th.phase_closes || '\u2013';
    var tg = document.getElementById('tGate'); if (tg) tg.textContent = th.gate || '\u2013';
    var td = document.getElementById('tDays');
    if (td && th.phase_closes){
      var days = Math.round((new Date(th.phase_closes + 'T00:00:00') - new Date()) / 86400000);
      td.textContent = (days >= 0 ? days + ' days' : Math.abs(days) + ' days past');
    }
    var l = by['T'] || {};
    var tl = document.getElementById('tLoad'); if (tl) tl.textContent = (l.score == null ? '\u2013' : l.score);
    var ts = document.getElementById('tState'); if (ts) ts.textContent = l.state || '\u2013';
    var tf = document.getElementById('tFired');
    if (tf) tf.textContent = (th.legs_fired != null ? th.legs_fired + ' of ' + th.of : '\u2013');
  }).catch(function(){});
})();
</script>
"""
tail = tail.replace("</body></html>", JS + "</body></html>")
open(os.path.join(HERE,"preview.html"),"w",encoding="utf-8").write(head+"\n"+"\n".join(out)+tail)
print("wrote preview.html")
