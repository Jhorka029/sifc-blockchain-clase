"""Register and export 20 fictional credentials; safely replay by mode and course."""
import argparse
import json
import sys
import time
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import requests
from app.core.config import Settings

NAMES = ["Ana Torres Demo", "Luis Medina Demo", "Carla Rios Demo", "Diego Vargas Demo", "Elena Flores Demo",
         "Fabian Ruiz Demo", "Gabriela Soto Demo", "Hugo Leon Demo", "Irene Castro Demo", "Javier Paredes Demo",
         "Karen Silva Demo", "Lucas Herrera Demo", "Mariana Vega Demo", "Nicolas Ramos Demo", "Olivia Salas Demo",
         "Pablo Mendoza Demo", "Renata Campos Demo", "Sergio Aguilar Demo", "Tamara Lopez Demo", "Victor Navarro Demo"]
COURSES = [("BC-101", "Fundamentos de blockchain", 48), ("BC-102", "Criptografia y firmas digitales", 64),
           ("BC-103", "Arboles de Merkle y credenciales verificables", 40), ("BC-104", "Transacciones y verificacion en Bitcoin", 56)]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=ROOT / "data" / "classroom")
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--require-blockchain", action="store_true")
    args = parser.parse_args()
    settings = Settings(_env_file=ROOT / ".env")
    session = requests.Session()
    session.headers["X-API-Key"] = settings.api_key.get_secret_value()

    def call(path, body=None):
        response = session.request("POST" if body is not None else "GET", args.url + path, json=body, timeout=100)
        response.raise_for_status()
        return response.json()

    mode = call("/api/v1/dashboard")["mode"]
    if args.require_blockchain and mode != "bitcoin_testnet":
        raise SystemExit("El servidor debe estar configurado en bitcoin_testnet")
    out = args.output / mode
    out.mkdir(parents=True, exist_ok=True)
    jobs, records = [], []
    for group, (course_id, course_name, hours) in enumerate(COURSES):
        payload = {
            "request_id": str(uuid5(NAMESPACE_URL, "unsm-classroom-2026-v1:" + mode + ":" + course_id)),
            "course": {"id": course_id, "name": course_name, "hours": hours, "completed_on": f"2026-10-{20 + group:02}"},
            "section": {"id": "DEMO-2026", "name": "Exposicion academica - datos ficticios"},
            "recipients": [{"student": {"id": f"DEMO-2026-{i+1:03}", "name": NAMES[i]},
                            "result": {"final_grade": 14 + (i % 13) / 2}} for i in range(group * 5, group * 5 + 5)],
            "template_id": "course-completion-v1",
        }
        (out / (course_id + "-request.json")).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        job = call("/api/v1/certificate-batches", payload)
        jobs.append(job)
        print(f"{course_id}: {job['job_id']} ({job['status']})", flush=True)
    # Wait only for preparation or broadcast; mining can take much longer.
    for job in jobs:
        for attempt in range(90):
            batch = call(job["batch_url"])
            if batch["status"] not in ("queued", "preparing", "broadcasting"):
                break
            time.sleep(1)
        for member in batch["certificates"]:
            cert = call(member["certificate_url"])
            filename = member["student_id"] + ".json"
            (out / filename).write_text(json.dumps(cert["credential"], ensure_ascii=False, indent=2), encoding="utf-8")
            records.append({"student_id": member["student_id"], "certificate_id": cert["certificate_id"],
                            "name": cert["credential"]["credentialSubject"]["name"],
                            "course": cert["credential"]["credentialSubject"]["course"]["name"],
                            "status": cert["status"], "mode": cert["mode"], "target_hash": cert["target_hash"],
                            "merkle_root": cert["merkle_root"], "transaction_id": cert["transaction_id"],
                            "confirmations": cert["confirmations"], "file": filename})
        print(f"Lote {batch['job_id']}: {batch['status']}", flush=True)
    manifest = {"fictional_data": True, "mode": mode, "certificate_count": len(records), "certificates": records}
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"count": len(records), "mode": mode, "output": str(out)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
