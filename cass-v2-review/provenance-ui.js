'use strict';
const P=window.CASS_PROVENANCE;
function fieldDictionary(c){
 return '<h3>Contract field dictionary</h3><p class="meta">Schema metadata only, not underlying values or public disclosure permission. Package '+esc(c.package_version)+' · contract SHA-256 '+esc(c.contract_sha256)+'</p>'+
 (c.fields.length?table(['Field','Declared type','Allowed values / range'],c.fields.map(f=>[esc(f.name),esc(f.type),fmt(f.allowed)])):'<p>No structured field declaration in this contract. Requirements or diagnostic register only; no inferred schema.</p>');
}
function provenancePanels(){
 return '<section class="panel section"><h2>Data dictionary</h2><p>Inspect a dataset in the contract register to see its declared field names, types and allowed values. D01–D06 and D08–D12 use the verified base package; D07 uses v1.5. D09 remains the base diagnostic fixture, with successor annotations governed separately by D07 Decision 029.</p><p>Forecast assessment is a proposed contract, not an admitted metric. Record revision history was not supplied for any of the 37 historical records.</p></section>'+
 '<section class="panel section"><h2>Dashboard iteration register</h2><p>Append-only review-build history. Source commit dates are not inferred deployment timestamps. Each digest covers the named files listed in the build record; the current register excludes itself to avoid self-reference. A detached release attestation belongs in the review repository.</p>'+P.builds.slice().reverse().map(b=>'<details class="story"><summary><b>'+esc(b.build_id)+'</b> · '+esc(b.rationale)+'</summary>'+details([['Built / committed at UTC',b.built_at_utc],['Source commit',b.commit],['Contract package',b.contract_version],['Supersedes',b.supersedes],['Manifest SHA-256',b.sha256]])+'<h3>Changed files</h3><p>'+esc(b.changed_files.join(', '))+'</p><h3>Covered files and SHA-256</h3>'+table(['File','SHA-256'],Object.entries(b.file_sha256).map(([f,h])=>[esc(f),esc(h)]))+'</details>').join('')+'</section>';
}
