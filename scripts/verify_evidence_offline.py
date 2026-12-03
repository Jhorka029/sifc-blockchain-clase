"""Verify exported classroom evidence without the API or its database.

Uses captured public transaction data. Does NOT establish fresh confirmations.
Dependencies: cert-schema, pycoin, cbor2, py-multibase.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path

from cbor2 import loads
from cert_schema import normalize_jsonld
from multibase import decode
from pycoin.symbols.xtn import network


def verify(document, folder):
    doc = copy.deepcopy(document)
    proof = doc.pop("proof")
    if proof["cryptosuite"] != "merkle-proof-2019":
        return False, "Suite incompatible"
    encoded = dict(loads(decode(proof["proofValue"])))
    root, leaf = loads(encoded[0]), loads(encoded[1])
    digest = hashlib.sha256(normalize_jsonld(doc, detect_unmapped_fields=True).encode()).hexdigest()
    if digest != leaf:
        return False, "HASH DIFERENTE: contenido alterado"
    current = bytes.fromhex(leaf)
    for direction, sibling in encoded[3]:
        sibling = bytes.fromhex(loads(sibling))
        if direction not in (0, 1) or len(sibling) != 32:
            return False, "Prueba Merkle incompatible"
        current = hashlib.sha256(sibling + current if direction == 0 else current + sibling).digest()
    if current.hex() != root:
        return False, "Prueba Merkle incorrecta"
    anchor = dict(encoded[2][0])
    if anchor[0] != 0 or anchor[1] != 3:
        return False, "No es Bitcoin Testnet3"
    txid = loads(anchor[2])
    if len(txid) != 64 or any(c not in "0123456789abcdef" for c in txid):
        return False, "Identificador de transaccion invalido"
    raw = (folder / "transacciones" / (txid + ".hex")).read_text(encoding="utf-8")
    metadata = json.loads((folder / "transacciones" / (txid + ".json")).read_text(encoding="utf-8"))
    tx = network.tx.from_hex(raw.strip())
    if tx.id() != txid or metadata["txid"] != txid:
        return False, "Transaccion diferente"
    if not any(o.script == bytes.fromhex("6a20" + root) for o in tx.txs_out):
        return False, "Raiz ausente en OP_RETURN"
    tx.set_unspents([network.tx.TxOut(i["prevout"]["value"], bytes.fromhex(i["prevout"]["scriptpubkey"])) for i in metadata["vin"]])
    if tx.bad_solution_count():
        return False, "Firmas Bitcoin invalidas"
    profile = json.loads((folder / "issuer-testnet.json").read_text(encoding="utf-8"))
    method = proof["verificationMethod"]
    methods = [m for m in profile["verificationMethod"] if m["id"] == method and m["controller"] == profile["id"]]
    if doc["issuer"]["id"] != profile["id"] or method not in profile["assertionMethod"] or not methods:
        return False, "Emisor no autorizado por el perfil capturado"
    address = network.parse.sec(methods[0]["publicKeyHex"]).address()
    if {i["prevout"].get("scriptpubkey_address") for i in metadata["vin"]} != {address}:
        return False, "La transaccion no fue firmada por el emisor"
    if not metadata["status"]["confirmed"]:
        return False, "La captura no registra confirmacion"
    return True, "Hash, Merkle, OP_RETURN, firmas y perfil capturado correctos"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", nargs="?", type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    manifest = json.loads((args.folder / "manifest.json").read_text(encoding="utf-8"))
    passed = 0
    for item in manifest["certificates"]:
        document = json.loads((args.folder / item["file"]).read_text(encoding="utf-8"))
        valid, reason = verify(document, args.folder)
        passed += valid
        print(("OK " if valid else "ERROR ") + item["student"] + ": " + reason)
    changed = json.loads((args.folder / "alteracion" / "certificado-alterado.json").read_text(encoding="utf-8"))
    valid, reason = verify(changed, args.folder)
    print("ALTERACION: " + ("RECHAZADA" if not valid else "ERROR: ACEPTADA") + " - " + reason)
    comparison_error = False
    comparisons = args.folder / "comparisons" / "index.json"
    if comparisons.exists():
        cases = json.loads(comparisons.read_text(encoding="utf-8"))["cases"]
        for case in cases:
            original = json.loads((args.folder / case["files"]["original.json"]).read_text(encoding="utf-8"))
            altered = json.loads((args.folder / case["files"]["alterado.json"]).read_text(encoding="utf-8"))
            original_ok, _ = verify(original, args.folder)
            altered_ok, _ = verify(altered, args.folder)
            comparison_error |= not original_ok or altered_ok
            print(f"COMPARACION {case['field']}: original={'OK' if original_ok else 'ERROR'}, copia={'RECHAZADA' if not altered_ok else 'ERROR'}")
    print(f"Resultado: {passed}/{len(manifest['certificates'])} originales correctos.")
    print("Las confirmaciones corresponden a la captura. Abrir los exploradores para consultar el estado actual.")
    if passed != len(manifest["certificates"]) or valid or comparison_error:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
