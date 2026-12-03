"""Build visual classroom evidence and three clearly marked altered copies."""
import copy
import hashlib
import html
import json
import sys
import shutil
import csv
import argparse
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from cert_schema import normalize_jsonld
from app.core.config import Settings
from app.db.database import Database
from app.repositories.issuance import IssuanceRepository
from app.services.verification_service import verify_credential


def digest(document):
    doc=copy.deepcopy(document);doc.pop('proof',None)
    return hashlib.sha256(normalize_jsonld(doc,detect_unmapped_fields=True).encode()).hexdigest()


def printable(doc,altered,field,txid):
    subject=doc['credentialSubject'];course=subject['course'];e=html.escape
    label='COPIA ALTERADA · EJERCICIO DE SEGURIDAD' if altered else 'ORIGINAL · CREDENCIAL DE DEMOSTRACIÓN'
    return f'''<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(label)} · {e(subject['name'])}</title><style>body{{background:#eef2ec;font:15px Georgia,serif;color:#234537;margin:0;padding:35px}}article{{max-width:1000px;margin:auto;background:#fffef7;padding:45px 60px;border:10px double {'#b34c45' if altered else '#2c7451'};text-align:center;position:relative}}img{{height:85px}}h1{{font-size:38px;letter-spacing:5px;margin:28px 0 10px}}h2{{font-size:30px;margin:30px 0 15px}}h3{{font-size:24px;line-height:1.5}}.label{{font:700 11px Arial;letter-spacing:2px;color:{'#a24438' if altered else '#34774e'};margin:20px 0}}p{{line-height:1.8}}.facts{{display:flex;flex-wrap:wrap;justify-content:center;gap:40px;padding:25px;font:14px Arial;border-top:1px solid #d9dfd0;border-bottom:1px solid #d9dfd0}}code{{font-size:10px;overflow-wrap:anywhere}}small{{display:block;font:11px/1.8 Arial;color:#8b9488;margin-top:25px}}button{{display:block;margin:20px auto;padding:12px 25px;border:0;border-radius:5px;background:#185940;color:white;cursor:pointer}}@media(max-width:650px){{body{{padding:15px}}article{{padding:25px 20px}}h1{{font-size:26px;letter-spacing:3px}}h2{{font-size:24px}}h3{{font-size:20px}}.facts{{gap:20px}}}}@media print{{body{{padding:0;background:white}}button{{display:none}}article{{padding:35px;max-width:none}}}}@page{{size:A4 landscape;margin:15mm}}</style><button onclick="window.print()">Imprimir / Guardar como PDF</button><article><img src="../../assets/unsm.jpeg" alt="Escudo UNSM"><p>UNIVERSIDAD NACIONAL DE SAN MARTÍN<br>Laboratorio académico de blockchain</p><div class="label">{label}</div><h1>CERTIFICADO</h1><p>Se presenta una credencial de finalización a</p><h2>{e(subject['name'])}</h2><p>por el curso</p><h3>{e(course['name'])}</h3><div class="facts"><span>Nota: <b>{e(str(subject.get('finalGrade','—')))}</b></span><span>Duración: <b>{e(str(course.get('hours','—')))} horas</b></span><span>Finalización: <b>{e(course['completedOn'])}</b></span></div><p class="label">{'CONTENIDO MODIFICADO · LA PRUEBA ORIGINAL NO LO RESPALDA' if altered else 'ORIGINAL ANCLADO EN BITCOIN TESTNET3'}</p><small>Identificador: {e(doc['id'])}<br>Transacción original: <code>{e(txid)}</code><br>{'Campo alterado: '+e(field)+'. ' if altered else ''}Datos ficticios. No acredita estudios oficiales. La presentación visual es una representación del JSON-LD; su apariencia no sustituye la verificación criptográfica.</small></article></html>'''


def build(evidence=None):
    evidence=Path(evidence) if evidence else ROOT/'data/classroom-evidence'
    manifest=json.loads((evidence/'manifest.json').read_text(encoding='utf-8'))
    settings=Settings(_env_file=ROOT/'.env');repo=IssuanceRepository(Database(settings.sqlite_path))
    cases=[]
    selections=[(0,'Nota final','grade'),(5,'Nombre del estudiante','name'),(15,'Nombre del curso','course')]
    for index,(position,field,kind) in enumerate(selections,1):
        record=manifest['certificates'][position]
        original=json.loads((evidence/record['file']).read_text(encoding='utf-8'))
        altered=copy.deepcopy(original);subject=altered['credentialSubject']
        if kind=='grade':before=subject['finalGrade'];after='20.0';subject['finalGrade']=after
        elif kind=='name':before=subject['name'];after='Identidad sustituida Demo';subject['name']=after
        else:before=subject['course']['name'];after='Curso sustituido: Auditoría de contratos';subject['course']['name']=after
        assert before!=after
        folder=evidence/'comparisons'/f'caso-{index}';folder.mkdir(parents=True,exist_ok=True)
        rejection=verify_credential(repo.by_certificate(record['certificate_id']),settings,altered)
        assert not rejection['valid'] and any(c['id']=='document_hash' and c['status']=='fail' for c in rejection['checks'])
        receipt=json.loads((evidence/record['verification_file']).read_text(encoding='utf-8'))
        assert receipt['valid']
        for filename,value in [('original.json',original),('alterado.json',altered),('original-verificacion.json',receipt),('alterado-verificacion.json',rejection)]:
            (folder/filename).write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
        for filename,doc,is_altered in [('original.html',original,False),('alterado.html',altered,True)]:
            (folder/filename).write_text(printable(doc,is_altered,field,record['transaction_id']),encoding='utf-8')
        cases.append({'id':f'caso-{index}','certificate_id':record['certificate_id'],'student':record['student'],'course':record['course'],'field':field,'before':before,'after':after,'original':original,'altered':altered,'original_hash':digest(original),'altered_hash':digest(altered),'anchored_hash':record['target_hash'],'merkle_root':record['merkle_root'],'transaction_id':record['transaction_id'],'original_report':receipt,'altered_report':rejection,'files':{name:f'comparisons/caso-{index}/{name}' for name in ['original.json','alterado.json','original.html','alterado.html','original-verificacion.json','alterado-verificacion.json']}})
    (evidence/'comparisons/index.json').write_text(json.dumps({'generated_at':datetime.now(timezone.utc).isoformat(),'fictional_data':True,'cases':cases},ensure_ascii=False,indent=2),encoding='utf-8')
    with repo.database.connect() as c:
        counts={row['status']:row['count'] for row in c.execute('SELECT status,count(*) count FROM issuance_jobs j JOIN issuance_job_certificates m ON m.job_id=j.job_id GROUP BY status')}
    (evidence/'presentation.json').write_text(json.dumps({'captured_at':datetime.now(timezone.utc).isoformat(),'counts':counts,'mode':settings.issuance_mode,'comparison_count':len(cases)},indent=2),encoding='utf-8')
    assets=evidence/'assets';assets.mkdir(exist_ok=True)
    for source,name in [('app/frontend/showcase.css','showcase.css'),('app/frontend/showcase.js','showcase.js'),('app/frontend/assets/unsm.jpeg','unsm.jpeg')]:
        shutil.copy2(ROOT/source,assets/name)
    presentation=json.loads((evidence/'presentation.json').read_text(encoding='utf-8'))
    embedded=json.dumps({'manifest':manifest,'comparisons':{'cases':cases},'presentation':presentation},ensure_ascii=False).replace('<','\\u003c')
    page='<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Evidencias visuales · Blockchain UNSM</title><link rel="stylesheet" href="assets/showcase.css"><script src="assets/showcase.js" data-evidence-base="" defer></script></head><body class="showcase-report"><main class="sc-report-shell" data-evidence-report></main><script id="showcase-data" type="application/json">'+embedded+'</script></body></html>'
    for name in ['index.html','ABRIR-EVIDENCIA.html']:(evidence/name).write_text(page,encoding='utf-8')
    with (evidence/'certificados.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.writer(f);writer.writerow(['estudiante','curso','estado','transaccion','confirmaciones_capturadas','valido'])
        for record in manifest['certificates']:writer.writerow([record['student'],record['course'],record['status'],record['transaction_id'],record['confirmations'],record['valid']])
    print(f'{len(cases)} pares generados: originales y copias alteradas con hashes distintos y rechazo comprobado.')

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--evidence',type=Path);args=parser.parse_args();build(args.evidence)
