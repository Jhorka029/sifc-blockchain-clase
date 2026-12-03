"""Export live evidence for the 20 classroom credentials, without private material."""
import argparse
import copy
import html
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import requests
from app.core.config import Settings


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--resume", action="store_true", help="Reuse successful receipts from an interrupted collection")
    args = parser.parse_args()
    out = args.output
    for folder in ("certificados", "verificaciones", "transacciones", "alteracion"):
        (out / folder).mkdir(parents=True, exist_ok=True)
    settings = Settings(_env_file=ROOT / ".env")
    session = requests.Session()
    session.headers["X-API-Key"] = settings.api_key.get_secret_value()

    def call(path, body=None):
        r = session.request("POST" if body is not None else "GET", "http://127.0.0.1:8000" + path, json=body, timeout=100)
        r.raise_for_status()
        return r.json()

    def save(path, value):
        (out / path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    dashboard = call("/api/v1/dashboard")
    items = [c for c in dashboard["certificates"] if c["mode"] == "bitcoin_testnet" and "Demo" in c["student"]]
    if len(items) != 20:
        raise SystemExit(f"Se esperaban 20 certificados de clase, hay {len(items)}")
    records, transactions = [], {}
    for index, item in enumerate(items, 1):
        cert = call("/api/v1/certificates/" + item["certificate_id"])
        path = "certificados/" + cert["credential"]["credentialSubject"]["id"].split(":")[-1] + ".json"
        save(path, cert["credential"])
        report_path = "verificaciones/" + item["certificate_id"] + ".json"
        verification = None
        if args.resume and (out / report_path).exists():
            previous = json.loads((out / report_path).read_text(encoding="utf-8"))
            if previous.get("valid"):
                verification = previous
        if verification is None:
            for attempt in range(3):
                verification = call("/api/v1/certificates/" + item["certificate_id"] + "/verify", {})
                if verification["valid"] or any(c["status"] == "fail" for c in verification["checks"]):
                    break
                time.sleep(2)
        save(report_path, verification)
        record = {**item, "file": path, "verification_file": report_path, "valid": verification["valid"],
                  "confirmations": verification["confirmations"], "target_hash": cert["target_hash"], "merkle_root": cert["merkle_root"]}
        records.append(record)
        txid = verification["transaction_id"]
        if txid and txid not in transactions:
            r = requests.get("https://blockstream.info/testnet/api/tx/" + txid, timeout=25)
            r.raise_for_status()
            tx = r.json()
            save("transacciones/" + txid + ".json", tx)
            r = requests.get("https://blockstream.info/testnet/api/tx/" + txid + "/hex", timeout=25)
            r.raise_for_status()
            (out / "transacciones" / (txid + ".hex")).write_text(r.text.strip(), encoding="utf-8")
            transactions[txid] = {"txid": txid, "blockstream": "https://blockstream.info/testnet/tx/" + txid,
                                  "mempool": "https://mempool.space/testnet/tx/" + txid, "merkle_root": cert["merkle_root"],
                                  "confirmed": tx["status"]["confirmed"], "block_height": tx["status"].get("block_height")}
        print(f"{index}/20 {item['student']}: valid={verification['valid']}, confirmations={verification['confirmations']}", flush=True)
        time.sleep(0.4)
    # Tampering never modifies the registered credential or a blockchain record.
    first = records[0]
    original = json.loads((out / first["file"]).read_text(encoding="utf-8"))
    altered = copy.deepcopy(original)
    altered["credentialSubject"]["finalGrade"] = "0.0"
    save("alteracion/certificado-alterado.json", altered)
    rejection = call("/api/v1/certificates/" + first["certificate_id"] + "/verify", {"credential": altered})
    save("alteracion/resultado-rechazado.json", rejection)
    response = requests.get(str(settings.issuer_profile_url), timeout=25)
    response.raise_for_status()
    save("issuer-testnet.json", response.json())
    manifest = {"captured_at": datetime.now(timezone.utc).isoformat(), "network": "Bitcoin Testnet3", "fictional_data": True,
                "certificate_count": len(records), "valid_count": sum(c["valid"] for c in records),
                "tampered_rejected": not rejection["valid"] and any(c["id"] == "document_hash" and c["status"] == "fail" for c in rejection["checks"]),
                "issuer_profile_url": str(settings.issuer_profile_url), "transactions": list(transactions.values()), "certificates": records}
    save("manifest.json", manifest)
    rows = "".join(f'<tr><td>{html.escape(c["student"])}</td><td>{html.escape(c["course"])}</td><td>{"VERIFICADO" if c["valid"] else "PENDIENTE"}</td><td>{c["confirmations"]}</td><td><a href="{c["file"]}">JSON-LD</a> · <a href="{c["verification_file"]}">Prueba</a></td></tr>' for c in records)
    links = "".join(f'<li><a href="{t["blockstream"]}" target="_blank" rel="noopener">{t["txid"]}</a><br>Bloque {t["block_height"]} · <a href="{t["mempool"]}" target="_blank" rel="noopener">Segundo explorador</a></li>' for t in transactions.values())
    captured_label = datetime.fromisoformat(manifest["captured_at"]).astimezone(ZoneInfo("America/Lima")).strftime("%d/%m/%Y %H:%M (Lima, UTC-5)")
    report = f'''<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Evidencia de blockchain · UNSM</title><style>body{{font:15px system-ui;background:#f4f7f1;color:#244a39;margin:0;padding:40px;line-height:1.6}}main{{max-width:1150px;margin:auto}}h1{{font-size:36px;line-height:1.2}}.banner{{background:#07513d;color:white;padding:30px;border-radius:12px;margin-bottom:25px}}table{{background:white;border-collapse:collapse;width:100%;font-size:12px}}td,th{{padding:15px;text-align:left;border-bottom:1px solid #e3e8df}}a{{color:#177451;overflow-wrap:anywhere}}code{{overflow-wrap:anywhere}}.card{{background:white;padding:24px;margin:20px 0;border:1px solid #dce6d5;border-radius:10px}}li{{margin:14px 0}}.table{{overflow:auto}}</style><main><p>UNSM · LABORATORIO ACADÉMICO</p><div class="banner"><h1>20 credenciales.<br>Evidencia pública en Bitcoin.</h1><p>{manifest['valid_count']} de 20 verificadas en Bitcoin Testnet3 · {len(transactions)} transacciones · Datos ficticios</p></div><p>Captura de evidencia: {html.escape(captured_label)}. Cada recibo individual incluye su propia fecha y confirmaciones observadas; los enlaces permiten comprobar el estado actual.</p><div class="card"><h2>Prueba de alteración</h2><p>Se cambió la nota de un documento descargado a 0.0. El resultado fue: <strong>{'RECHAZADO POR HASH DIFERENTE' if manifest['tampered_rejected'] else 'REVISAR'}</strong>.</p><a href="alteracion/certificado-alterado.json">Documento alterado</a> · <a href="alteracion/resultado-rechazado.json">Resultado de verificación</a></div><div class="table"><table><thead><tr><th>Estudiante ficticio</th><th>Curso</th><th>Verificación</th><th>Confirmaciones</th><th>Evidencia</th></tr></thead><tbody>{rows}</tbody></table></div><div class="card"><h2>Transacciones públicas</h2><ol>{links}</ol><a href="{html.escape(str(settings.issuer_profile_url))}">Perfil público del emisor de demostración</a></div><p>La verificación comprueba integridad, Merkle, anclaje, firmas y emisor configurado. No acredita estudios oficiales ni evalúa revocación. Testnet3 es una blockchain pública de pruebas; sus monedas no tienen valor económico.</p></main></html>'''
    (out / "ABRIR-EVIDENCIA.html").write_text(report, encoding="utf-8")
    from build_visual_evidence import build
    build(out)
    print(json.dumps({"valid_count": manifest["valid_count"], "tampered_rejected": manifest["tampered_rejected"], "output": str(out)}))
    if manifest["valid_count"] != 20 or not manifest["tampered_rejected"]:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
