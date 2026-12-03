(() => {
'use strict';
const $ = s => document.querySelector(s);
const $$ = s => [...document.querySelectorAll(s)];
let key = '', data = null, issuer = null, refreshing = false, pendingRequest = null, detailId = null;
const labels = {queued:'En cola',preparing:'Preparando',prepared:'Preparado',broadcasting:'Transmitiendo',pending_confirmation:'Esperando confirmación',mock_issued:'Simulado',issued:'Emitido en blockchain',failed:'Fallido',needs_review:'Revisión necesaria'};
const modes = {prepare:'Preparación',mockchain:'Simulación',bitcoin_testnet:'Bitcoin Testnet3'};
const copy = {lab:['Original vs. alterado','Misma apariencia. Distinta integridad.','Tres comparaciones reales para entender el mecanismo de seguridad de blockchain.'],verify:['Verificar evidencia','La evidencia se comprueba.','Verificación criptográfica y consulta en vivo de Bitcoin Testnet3.'],panel:['Vista general','Certificados con respaldo digital.','Gestiona credenciales académicas y sigue su recorrido hacia la blockchain.'],certificates:['Certificados','Cada logro, una credencial.','Consulta el registro y revisa la evidencia digital de cada certificado.'],blockchain:['Red blockchain','La confianza también se verifica.','Consulta el emisor, los fondos de prueba y los requisitos para emitir.'],guide:['Cómo funciona','De un logro a una prueba verificable.','Conoce qué hace el proyecto y cómo aplica los conceptos de blockchain.']};
const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const pill = status => `<span class="pill ${status==='issued'?'green':status==='failed'||status==='needs_review'?'red':status==='prepared'?'neutral':'amber'}">${esc(labels[status] || status)}</span>`;
const date = value => new Intl.DateTimeFormat('es-PE',{day:'2-digit',month:'short',year:'numeric',timeZone:'America/Lima'}).format(new Date(value));
function notify(message, bad=false) { $('#notice').textContent=message; $('#notice').hidden=false; $('#notice').classList.toggle('bad',bad); }
function navigate() { window.scrollTo({top:0,behavior:'instant'}); let page=location.hash.slice(1)||'panel'; if(!copy[page]) page='panel'; $$('[data-view]').forEach(e=>e.hidden=e.dataset.view!==page); $$('[data-page]').forEach(e=>e.classList.toggle('active',e.dataset.page===page)); $('#breadcrumb').textContent=copy[page][0]; $('#page-title').textContent=copy[page][1]; $('#page-subtitle').textContent=copy[page][2]; }
async function api(path, options={}) {
 if(!key) throw new Error('Conecta con tu API para realizar esta acción.');
 const controller=new AbortController(); const timeout=setTimeout(()=>controller.abort(),path.endsWith('/verify')?90000:20000);
 try {
  const response=await fetch(path,{...options,headers:{'X-API-Key':key,...(options.body?{'Content-Type':'application/json'}:{}),...options.headers},cache:'no-store',signal:controller.signal});
  const result=await response.json();
  if(!response.ok) {
   const detail=result.detail;
   const message=Array.isArray(detail)?detail.map(e=>`${e.loc.slice(1).join('.')}: ${e.msg}`).join('; '):typeof detail==='object'?detail.message:detail;
   throw new Error(response.status===401?'Clave de acceso incorrecta.':message || `Error HTTP ${response.status}`);
  }
  return result;
 } catch(error) { if(error.name==='AbortError') throw new Error('La API tardó demasiado. Puedes reintentar; se conservará la misma solicitud.'); throw error; }
 finally { clearTimeout(timeout); }
}
function render() {
 if(!data) return;
 window.sifcDashboardConnected=true;
 if(data.worker_enabled===false){$('#new-certificate').disabled=true; $('#new-certificate').textContent='Demostración · emisión desactivada'; $('#new-certificate').title='Consulta y verifica los certificados ya emitidos.';}
 const source=$('#dashboard-source'); if(source) source.textContent='Datos actuales de la API del servidor · '+new Date().toLocaleTimeString('es-PE',{timeZone:'America/Lima'})+' (Lima).';
 const c=data.counts, total=Object.values(c).reduce((a,b)=>a+b,0);
 $('#stat-total').textContent=total; $('#nav-count').textContent=total; $('#stat-prepared').textContent=c.prepared||0; $('#stat-issued').textContent=c.issued||0;
 $('#stat-mode').textContent=modes[data.mode]||data.mode;
 $('#mode-description').textContent=data.mode==='bitcoin_testnet'?'Publicación en red de prueba':data.mode==='mockchain'?'Prueba sin transacción real':'Sin publicación en blockchain';
 $('#creation-mode').textContent=`Modo actual: ${modes[data.mode]}. ${data.mode==='bitcoin_testnet'?'Se intentará publicar en Bitcoin Testnet3.':'Esta solicitud no publicará en blockchain.'}`;
 $('#recent-list').innerHTML=data.certificates.length?data.certificates.slice(0,4).map(c=>`<button class="recent-item" data-detail="${esc(c.certificate_id)}"><span class="doc-icon">▤</span><span class="recent-name"><strong>${esc(c.student)}</strong><small>${esc(c.course)}</small></span>${pill(c.status)}<span aria-hidden="true">↗</span></button>`).join(''):'<div class="empty">Aún no hay certificados. Crea el primero con datos ficticios.</div>';
 const current=$('#verify-certificate').value;
 $('#verify-certificate').innerHTML=data.certificates.map(c=>`<option value="${esc(c.certificate_id)}">${esc(c.student)} · ${esc(c.course)} · ${esc(labels[c.status])}</option>`).join('');
 if(data.certificates.some(c=>c.certificate_id===current)) $('#verify-certificate').value=current;
 renderTable();
}
function renderTable() {
 if(!data) return;
 const q=$('#search').value.toLocaleLowerCase('es'), status=$('#status-filter').value;
 const rows=data.certificates.filter(c=>(!status||c.status===status)&&`${c.student} ${c.course}`.toLocaleLowerCase('es').includes(q));
 $('#certificate-rows').innerHTML=rows.map(c=>`<tr><td>${esc(c.student)}<small>${esc(c.course)}</small></td><td>${esc(date(c.created_at))}</td><td>${pill(c.status)}</td><td>${esc(modes[c.mode])}</td><td><button class="text-button" data-detail="${esc(c.certificate_id)}">Ver detalle ↗</button></td></tr>`).join('');
 $('#table-empty').hidden=rows.length>0; $('#table-empty').textContent=data.certificates.length?'No hay resultados para estos filtros.':'Aún no hay certificados registrados.';
}
async function refresh(silent=false) {
 if(refreshing || !key) return; refreshing=true;
 try { data=await api('/api/v1/dashboard'); render(); if(!silent) $('#notice').hidden=true; }
 catch(error) { if(!silent) notify(error.message,true); }
 finally { refreshing=false; }
}
async function loadIssuer() {
 issuer=await api('/api/v1/issuer'); $('#issuer-address').textContent=issuer.testnet_address;
 $('#explorer').href='https://blockstream.info/testnet/address/'+encodeURIComponent(issuer.testnet_address);
}
async function balance() {
 $('#check-balance').disabled=true;
 try { const result=await api('/api/v1/issuer/balance'); const text=new Intl.NumberFormat('es-PE').format(result.balance_satoshis)+' sats'; $('#balance').textContent=text; $('#balance-small').textContent=text; }
 catch(error) { $('#balance').textContent='No disponible'; notify(error.message,true); }
 finally { $('#check-balance').disabled=false; }
}
function showAuth() { $('#auth-error').textContent=''; $('#auth-dialog').showModal(); }
function showCreate() { if(!key) return showAuth(); $('#create-error').textContent=''; $('#create-dialog').showModal(); }
async function showDetail(id) {
 detailId=id; $('#detail-content').textContent='Consultando credencial…'; if(!$('#detail-dialog').open) $('#detail-dialog').showModal();
 try {
  const c=await api('/api/v1/certificates/'+encodeURIComponent(id)); if(detailId!==id) return;
  const subject=c.credential.credentialSubject, course=subject.course;
  const tx=c.transaction_id && /^[a-f0-9]{64}$/i.test(c.transaction_id) ? `<a class="text-button" href="https://blockstream.info/testnet/tx/${c.transaction_id}" target="_blank" rel="noopener noreferrer">Ver transacción en el explorador ↗</a>` : '';
  $('#detail-content').innerHTML=`<div class="status-heading">${pill(c.status)}<span class="footnote">${esc(modes[c.mode])}</span></div><div class="credential-preview"><img src="/assets/unsm.jpeg" alt="Escudo UNSM"><p>UNIVERSIDAD NACIONAL DE SAN MARTÍN<br>Formación continua</p><div class="credential-name">${esc(subject.name)}</div><p>Credencial de finalización de</p><h3>${esc(course.name)}</h3><p>${course.hours?esc(course.hours)+' horas · ':''}${esc(course.completedOn)}</p><span class="pill ${c.blockchain_anchored?'green':'amber'}">${c.blockchain_anchored?'ANCLADO EN TESTNET3':'SIN ANCLAJE EN BLOCKCHAIN'}</span><p>Representación visual del JSON-LD · ${c.blockchain_anchored?'credencial de prueba':'documento de desarrollo'}</p></div><div class="detail-data">Identificador<code>${esc(c.certificate_id)}</code>Hash del documento<code>${esc(c.target_hash||'Pendiente de preparación')}</code>Raíz de Merkle<code>${esc(c.merkle_root||'Pendiente')}</code>Transacción<code>${esc(c.transaction_id||'No existe una transacción real')}</code>Confirmaciones: ${esc(c.confirmations)}<br>${tx}</div><div class="detail-actions"><button class="button primary" id="download-document">Descargar JSON-LD ↓</button><button class="button outline" id="refresh-detail">↻ Actualizar</button></div><div class="actions"><button class="button primary" id="verify-detail">Verificar evidencia →</button><button class="button outline" id="tamper-detail">Probar alteración</button></div><div id="detail-verification" class="verification-output" aria-live="polite"></div><details><summary class="text-button">Inspeccionar documento JSON</summary><pre class="detail-json">${esc(JSON.stringify(c.credential,null,2))}</pre></details>`;
  $('#download-document').onclick=async()=>{try{const doc=await api(c.issued_document_url||c.unsigned_document_url); const blob=new Blob([JSON.stringify(doc,null,2)],{type:'application/ld+json'}); const url=URL.createObjectURL(blob); const a=document.createElement('a'); a.href=url; a.download=c.certificate_id+'.json'; a.click(); setTimeout(()=>URL.revokeObjectURL(url),1000);}catch(error){notify(error.message,true);}};
  $('#refresh-detail').onclick=()=>showDetail(id);
  $('#verify-detail').onclick=()=>runVerification(id,null,'detail-verification');
  $('#tamper-detail').onclick=()=>tamperVerification(id,'detail-verification');
 } catch(error) { $('#detail-content').textContent=error.message; }
}
async function runVerification(id,credential=null,target='verification-output',altered=false) {
 const output=document.getElementById(target);
 if(!id){ output.innerHTML='<p class="error">Conecta y selecciona un certificado registrado.</p>'; return; }
 output.innerHTML='<p class="muted">Comprobando hash, Merkle y evidencia externa…</p>';
 try {
  const report=await api('/api/v1/certificates/'+encodeURIComponent(id)+'/verify',{method:'POST',body:JSON.stringify(credential?{credential}:{})});
  const failed=report.checks.some(c=>c.status==='fail');
  const title=report.valid?'Evidencia blockchain verificada':failed?'La verificación no es válida':'Verificación pendiente de blockchain';
  output.innerHTML=`<div class="verification-banner ${report.valid?'verified':failed?'invalid':'pending'}"><strong>${esc(title)}</strong><p>${altered?'Se modificó el nombre del curso en una copia; el original sigue intacto.':report.valid?'Las comprobaciones de esta instalación pasaron consultando la red de pruebas.':'Un documento preparado o una consulta incompleta no acredita anclaje blockchain.'}</p></div><div class="verification-checks">${report.checks.map(c=>`<div class="verification-check"><span class="pill ${c.status==='pass'?'green':c.status==='fail'?'red':'amber'}">${c.status==='pass'?'✓ CORRECTO':c.status==='fail'?'× FALLÓ':'… PENDIENTE'}</span><div><strong>${esc(c.label)}</strong><p>${esc(c.detail)}</p></div></div>`).join('')}</div><p class="footnote">${esc(report.scope)}<br>Consulta: ${esc(new Date(report.checked_at).toLocaleString('es-PE',{timeZone:'America/Lima'}))}</p>${report.transaction_id?`<a class="text-button" href="https://blockstream.info/testnet/tx/${encodeURIComponent(report.transaction_id)}" target="_blank" rel="noopener noreferrer">Abrir transacción pública · ${report.confirmations} confirmaciones ↗</a>`:''}`;
 output.scrollIntoView({behavior:'smooth',block:'start'});
 }catch(error){ output.innerHTML=`<p class="error">${esc(error.message)}</p>`; }
}
async function tamperVerification(id,target='verification-output') {
 try{ if(!id) return runVerification(id,null,target); const cert=await api('/api/v1/certificates/'+encodeURIComponent(id)); const copy=structuredClone(cert.credential); copy.credentialSubject.course.name+=' (ALTERADO EN CLASE)'; await runVerification(id,copy,target,true); }
 catch(error){document.getElementById(target).textContent=error.message;}
}
$('#verify-selected').onclick=()=>runVerification($('#verify-certificate').value);
$('#tamper-selected').onclick=()=>tamperVerification($('#verify-certificate').value);
$('#verify-file').onchange=async event=>{
 const file=event.target.files[0]; if(!file) return;
 try{if(file.size>1000000) throw new Error('El archivo no debe superar 1 MB.'); const doc=JSON.parse(await file.text()); const id=String(doc.id||'').replace('urn:uuid:',''); if(!/^[0-9a-f-]{36}$/i.test(id)) throw new Error('El archivo no contiene un identificador de certificado válido.'); await runVerification(id,doc);}
 catch(error){$('#verification-output').textContent=error.message;}
};
$('#auth-form').addEventListener('submit',async event=>{
 event.preventDefault(); const button=event.submitter; button.disabled=true; const previous=key; key=$('#api-key').value.trim();
 try { data=await api('/api/v1/dashboard'); render(); $('#api-key').value=''; $('#auth-dialog').close(); $('#connect').textContent='✓'; $('#connect').title='Cambiar clave de acceso'; $('#notice').hidden=true; try { await loadIssuer(); } catch(error) { notify(error.message,true); } }
 catch(error) { key=previous; $('#auth-error').textContent=error.message; }
 finally { button.disabled=false; }
});
$('#create-form').addEventListener('submit',async event=>{
 event.preventDefault(); const form=event.currentTarget, v=new FormData(form), button=$('#submit-certificate'); button.disabled=true; $('#create-error').textContent='';
 const payload={student:{id:v.get('student_id').trim(),name:v.get('student_name').trim()},course:{id:v.get('course_id').trim(),name:v.get('course_name').trim(),completed_on:v.get('completed_on')},template_id:'course-completion-v1'};
 if(v.get('hours')!=='') payload.course.hours=Number(v.get('hours'));
 if(v.get('grade')!=='') payload.result={final_grade:Number(v.get('grade'))};
 const signature=JSON.stringify(payload); if(!pendingRequest||pendingRequest.signature!==signature) pendingRequest={signature,id:crypto.randomUUID()};
 try { const job=await api('/api/v1/certificates',{method:'POST',body:JSON.stringify({...payload,request_id:pendingRequest.id})}); pendingRequest=null; form.reset(); $('#create-dialog').close(); location.hash='certificates'; await refresh(true); notify('Solicitud registrada. El estado se actualiza automáticamente; registrar no significa emitir en blockchain.'); await showDetail(job.certificate_id); }
 catch(error) { $('#create-error').textContent=error.message; }
 finally { button.disabled=false; }
});
$('#fill-example').onclick=()=>{const f=$('#create-form'); const values={student_name:'Estudiante de ejemplo',student_id:'DEMO-'+Date.now().toString().slice(-6),course_name:'Fundamentos de blockchain',course_id:'BC-101',completed_on:new Intl.DateTimeFormat('en-CA',{timeZone:'America/Lima',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date()),hours:'48',grade:'18'}; for(const [name,value] of Object.entries(values)) f.elements.namedItem(name).value=value;};
document.addEventListener('click',event=>{const go=event.target.closest('[data-go]'); if(go) location.hash=go.dataset.go; if(event.target.closest('[data-connect]')) showAuth(); const close=event.target.closest('[data-close]'); if(close) close.closest('dialog').close(); const detail=event.target.closest('[data-detail]'); if(detail) showDetail(detail.dataset.detail);});
$('#connect').onclick=showAuth; $('#new-certificate').onclick=showCreate; $('#check-balance').onclick=balance; $('#refresh').onclick=()=>refresh(); $('#search').oninput=renderTable; $('#status-filter').onchange=renderTable;
window.sifcVerify=(id,credential)=>api('/api/v1/certificates/'+encodeURIComponent(id)+'/verify',{method:'POST',body:JSON.stringify({credential})});
window.addEventListener('hashchange',navigate); navigate();
async function health(){try{const r=await fetch('/health',{cache:'no-store',signal:AbortSignal.timeout(5000)}); if(!r.ok) throw new Error(); $('#api-status').textContent='API disponible'; $('#api-status').classList.add('online');}catch{$('#api-status').textContent='API no disponible'; $('#api-status').classList.remove('online');}}
health(); setInterval(()=>{if(!document.hidden){health(); refresh(true);}},8000);
})();
