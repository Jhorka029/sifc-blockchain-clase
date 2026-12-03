"""Live, explicit checks for this installation's registered Blockcerts credentials."""
import copy
import hashlib
import json
import re
from datetime import datetime, timezone

import requests
from cbor2 import loads
from cert_schema import normalize_jsonld
from multibase import decode
from pycoin.symbols.xtn import network

from app.services.blockchain_service import BitcoinTestnetProvider


def verify_credential(row, settings, supplied=None):
    original = json.loads(row["issued_json"] or row["unsigned_json"])
    document = copy.deepcopy(supplied if supplied is not None else original)
    checks = []
    result = {
        "certificate_id": row["certificate_id"], "network": "bitcoin_testnet3",
        "checked_at": datetime.now(timezone.utc).isoformat(), "valid": False,
        "checks": checks, "transaction_id": None, "confirmations": 0,
        "scope": "Integridad, Merkle, anclaje, firmas Bitcoin y emisor configurado. No valida la aprobacion academica ni revocacion.",
        "provider": BitcoinTestnetProvider.base_url,
    }

    def check(code, label, ok, detail):
        checks.append({"id": code, "label": label, "status": "pass" if ok else "fail", "detail": detail})
        return ok

    try:
        # Contexts come exclusively from the registered credential: arbitrary remote
        # JSON-LD contexts in uploaded documents must never be fetched by the verifier.
        if not check("format", "Documento registrado", document.get("id") == original["id"] and document.get("@context") == original["@context"], "Identificador y contextos del documento registrado"):
            return result
        proof = document.pop("proof", None)
        digest = hashlib.sha256(normalize_jsonld(document, detect_unmapped_fields=True).encode("utf-8")).hexdigest()
        if proof is None:
            check("document_hash", "Integridad del contenido", digest == row["target_hash"], "Hash recalculado: " + digest)
            checks.append({"id": "anchor", "label": "Anclaje blockchain", "status": "pending", "detail": "Documento preparado, sin prueba de emision"})
            return result
        if not isinstance(proof, dict) or proof.get("cryptosuite") != "merkle-proof-2019":
            check("proof", "Prueba compatible", False, "Se requiere merkle-proof-2019")
            return result
        encoded = dict(loads(decode(proof["proofValue"])))
        root, leaf = loads(encoded[0]), loads(encoded[1])
        if not check("document_hash", "Integridad del contenido", digest == leaf, "Hash recalculado: " + digest):
            return result
        current = bytes.fromhex(leaf)
        for direction, sibling_bytes in encoded[3]:
            sibling = bytes.fromhex(loads(sibling_bytes))
            if direction not in (0, 1) or len(sibling) != 32:
                raise ValueError("Invalid Merkle path")
            current = hashlib.sha256(sibling + current if direction == 0 else current + sibling).digest()
        if not check("merkle", "Pertenencia al arbol de Merkle", current.hex() == root, "Raiz calculada: " + current.hex()):
            return result
        anchor = dict(encoded[2][0])
        if not check("network", "Red publica de pruebas", anchor[0] == 0 and anchor[1] == 3 and row["mode"] == "bitcoin_testnet", "Solo Bitcoin Testnet3; las pruebas mockchain no son validas"):
            return result
        txid = loads(anchor[2])
        if not isinstance(txid, str) or not re.fullmatch(r"[0-9a-f]{64}", txid):
            raise ValueError("Invalid transaction id")
        result["transaction_id"] = txid
        base = BitcoinTestnetProvider.base_url
        response = requests.get(base + "/tx/" + txid, timeout=(5, 15))
        if response.status_code == 404:
            checks.append({"id": "anchor", "label": "Transaccion publica", "status": "pending", "detail": "El proveedor aun no observa la transaccion"})
            return result
        response.raise_for_status()
        tx = response.json()
        raw = requests.get(base + "/tx/" + txid + "/hex", timeout=(5, 15))
        raw.raise_for_status()
        parsed = network.tx.from_hex(raw.text.strip())
        if not check("anchor", "Raiz registrada en Bitcoin", parsed.id() == txid == tx["txid"] and any(o.script == bytes.fromhex("6a20" + root) for o in parsed.txs_out), "OP_RETURN contiene exactamente la raiz de Merkle"):
            return result
        parsed.set_unspents([network.tx.TxOut(i["prevout"]["value"], bytes.fromhex(i["prevout"]["scriptpubkey"])) for i in tx["vin"]])
        if not check("signatures", "Firmas de la transaccion", parsed.bad_solution_count() == 0, "Firmas Bitcoin comprobadas sobre la transaccion y sus salidas previas"):
            return result
        confirmations = 0
        if tx["status"]["confirmed"]:
            tip = requests.get(base + "/blocks/tip/height", timeout=(5, 15))
            tip.raise_for_status()
            confirmations = max(0, int(tip.text) - tx["status"]["block_height"] + 1)
        result["confirmations"] = confirmations
        if confirmations < settings.minimum_confirmations:
            checks.append({"id": "confirmations", "label": "Confirmaciones de red", "status": "pending", "detail": str(confirmations) + " confirmaciones"})
            return result
        check("confirmations", "Confirmaciones de red", True, str(confirmations) + " confirmaciones")
        expected = str(settings.issuer_profile_url)
        issuer_id = document["issuer"]["id"] if isinstance(document["issuer"], dict) else document["issuer"]
        if issuer_id != expected or proof.get("verificationMethod") != settings.verification_method:
            check("issuer", "Emisor publico autorizado", False, "El documento no corresponde al emisor configurado")
            return result
        response = requests.get(expected, timeout=(5, 15))
        response.raise_for_status()
        profile = response.json()
        methods = [m for m in profile.get("verificationMethod", []) if m.get("id") == settings.verification_method and m.get("controller") == expected]
        keys = {k["id"].removeprefix("ecdsa-koblitz-pubkey:") for k in profile.get("publicKey", []) if k["id"].startswith("ecdsa-koblitz-pubkey:") and not k.get("revoked")}
        input_addresses = {i["prevout"].get("scriptpubkey_address") for i in tx["vin"]}
        authorized = profile.get("id") == expected and settings.verification_method in profile.get("assertionMethod", []) and bool(methods)
        if authorized:
            address = network.keys.public(bytes.fromhex(methods[0]["publicKeyHex"])).address()
            authorized = address in keys and bool(input_addresses) and input_addresses == {address}
        check("issuer", "Emisor publico autorizado", authorized, "Perfil HTTPS, metodo autorizado y direccion que firma la transaccion")
        result["valid"] = bool(checks) and all(c["status"] == "pass" for c in checks)
        return result
    except requests.RequestException:
        checks.append({"id": "provider", "label": "Consulta externa", "status": "pending", "detail": "Proveedor o perfil no disponible; no se puede concluir la verificacion"})
        return result
    except Exception:
        check("format", "Estructura verificable", False, "Documento, prueba o respuesta externa incompatible")
        return result
