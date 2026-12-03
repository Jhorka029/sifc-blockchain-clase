from pycoin.symbols.xtn import network


class BitcoinTestnetSigner:
    """Uses pycoin's network-bound helper, compatible with cert-issuer's pinned pycoin."""
    def __init__(self, issuing_address: str):
        self.issuing_address = issuing_address

    def sign_transaction(self, wif, transaction):
        key = network.parse.wif(wif)
        if key is None or not key.is_private() or key.address() != self.issuing_address:
            raise ValueError("La clave de testnet no corresponde a la direccion de emision.")
        lookup = network.tx.solve.build_hash160_lookup([key.secret_exponent()])
        signed = transaction.sign(lookup)
        if signed.bad_solution_count() != 0:
            raise ValueError("No se pudieron verificar todas las firmas de la transaccion.")
        return signed
