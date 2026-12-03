"""Portable Bitcoin Testnet3 transaction construction using pycoin.

No native python-bitcoinlib/OpenSSL imports are needed by this adapter.
Only testnet P2PKH inputs belonging to the configured issuer are accepted.
"""
from decimal import Decimal
from pathlib import Path

from pycoin.symbols.xtn import network

from app.services.bitcoin_signer import BitcoinTestnetSigner


def build_signed_transaction(config, root: bytes, provider):
    if len(root) != 32:
        raise ValueError("Expected a SHA-256 Merkle root")
    secret_path = Path(config.usb_name) / config.key_file
    wif = secret_path.read_text(encoding="utf-8").strip()
    key = network.parse.wif(wif)
    if key is None or key.address() != config.issuing_address:
        raise ValueError("Issuer key does not match the testnet address")
    script = network.contract.for_address(config.issuing_address)
    available = provider.get_unspent_outputs(config.issuing_address)
    minimum_fee = int(Decimal(str(config.tx_fee)) * 100_000_000)
    rate = int(config.satoshi_per_byte)
    if not 1 <= rate <= 100 or not 0 < minimum_fee <= 100_000:
        raise ValueError("Invalid testnet transaction fee")
    inputs, total = [], 0
    dust = max(546, int(Decimal(str(config.dust_threshold)) * 100_000_000))
    for spendable in sorted(available, key=lambda item: item.coin_value, reverse=True):
        if spendable.script != script or spendable.coin_value <= 0:
            raise ValueError("UTXO does not belong to the issuer")
        inputs.append(spendable)
        total += spendable.coin_value
        fee = max(minimum_fee, rate * (10 + 149 * len(inputs) + 34 + 43))
        if total >= fee + dust:
            break
    else:
        raise ValueError("Insufficient testnet funds for fee and non-dust change")
    tx = network.tx(
        version=1,
        txs_in=[item.tx_in() for item in inputs],
        txs_out=[network.tx.TxOut(total - fee, script), network.tx.TxOut(0, b"\x6a\x20" + root)],
        lock_time=0,
    )
    tx.set_unspents(inputs)
    signed = BitcoinTestnetSigner(config.issuing_address).sign_transaction(wif, tx)
    if len(bytes.fromhex(signed.as_hex())) * rate > fee:
        raise ValueError("Signed transaction exceeds the fee estimate")
    if signed.txs_out[-1].script != b"\x6a\x20" + root:
        raise ValueError("Merkle root was altered")
    return signed
