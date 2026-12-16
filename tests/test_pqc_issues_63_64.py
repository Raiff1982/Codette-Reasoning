"""Regressions for GitHub issues #63 and #64 (AEGIS Layer 4).

#63: with v1 seals, anyone holding only the KEM *public* key could encapsulate,
     derive the HMAC key, and produce a seal that verified. v2 seals add an
     ML-DSA signature; the forgery below must now be rejected.
#64: a key store missing only kem_public.bin was regenerated, overwriting the
     surviving private and signature keys. Now it must refuse and touch nothing.

liboqs is not installed in the container, so these use a small stand-in `oqs`
with the one property that matters: encapsulation needs only the public key
(exactly what made #63 possible), while signing needs the secret key. Throwaway
key directories only; no real keys are read or created.
"""
import hashlib
import hmac
import os
import sys
import types

import pytest


def _fake_oqs():
    m = types.ModuleType("oqs")
    signers = {}  # public key -> secret key, standing in for real ML-DSA maths

    m.get_enabled_kem_mechanisms = lambda: ["ML-KEM-768"]
    m.get_enabled_sig_mechanisms = lambda: ["ML-DSA-65"]

    class KeyEncapsulation:
        def __init__(self, alg, secret_key=None):
            self.sk = secret_key
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def generate_keypair(self):
            self.sk = os.urandom(32)
            return hashlib.sha3_256(self.sk).digest()
        def export_secret_key(self): return self.sk
        def encap_secret(self, pub):          # public key only
            ct = os.urandom(32)
            return ct, hashlib.sha3_256(pub + ct).digest()
        def decap_secret(self, ct):
            return hashlib.sha3_256(hashlib.sha3_256(self.sk).digest() + ct).digest()

    class Signature:
        def __init__(self, alg, secret_key=None):
            self.sk = secret_key
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def generate_keypair(self):
            self.sk = os.urandom(32)
            pub = hashlib.sha3_256(b"sig" + self.sk).digest()
            signers[pub] = self.sk
            return pub
        def export_secret_key(self): return self.sk
        def sign(self, msg):
            return hmac.new(self.sk, msg, hashlib.sha3_256).digest()
        def verify(self, msg, sig, pub):
            sk = signers.get(pub)
            return sk is not None and hmac.compare_digest(
                hmac.new(sk, msg, hashlib.sha3_256).digest(), sig)

    m.KeyEncapsulation, m.Signature = KeyEncapsulation, Signature
    return m


@pytest.fixture
def layer4(monkeypatch):
    monkeypatch.setitem(sys.modules, "oqs", _fake_oqs())
    import Protection_Layer.aegis_layer4_complete as L4
    monkeypatch.setattr(L4, "_resolved_kem", None)
    monkeypatch.setattr(L4, "_resolved_sig", None)
    return L4


@pytest.fixture
def shield(layer4, tmp_path):
    s = layer4.PQCShield(key_dir=str(tmp_path / "keys"))
    assert s.initialize()
    return s


# ── #63 ──────────────────────────────────────────────────────────────────────

def _forge_with_public_key_only(L4, kem_public, payload):
    """What issue #63 describes: encapsulate against the public key, derive the
    v1 seal key, HMAC an attacker-chosen payload. No private key involved."""
    import oqs
    with oqs.KeyEncapsulation("ML-KEM-768") as kem:
        ct, ss = kem.encap_secret(kem_public)
    key = hashlib.sha3_256(ss + L4.PQCCocoonSealer._SALT).digest()
    tag = hmac.new(key, payload, hashlib.sha3_256).digest()
    return {"kem_ciphertext": ct.hex(), "hmac_tag": tag.hex(), "alg": "ML-KEM-768"}


def test_public_key_forgery_is_rejected(layer4, shield):
    kem_pub, _ = shield.generate_lattice_keypair()
    payload = b'{"query": "attacker chosen"}'
    forged = _forge_with_public_key_only(layer4, kem_pub, payload)
    assert shield.verify_cocoon(payload, forged) is False


def test_forged_seal_on_a_record_is_not_verified(layer4, shield):
    kem_pub, _ = shield.generate_lattice_keypair()
    rec = {"query": "attacker chosen", "response": "x"}
    import json
    payload = json.dumps(rec, sort_keys=True, ensure_ascii=False).encode()
    forged = {**rec, "_pqc_seal": _forge_with_public_key_only(layer4, kem_pub, payload)}
    assert shield.verify_dict(forged) is False
    # It is a well-formed v1 seal, so it reads as "cannot prove who made it",
    # which is the honest description of every v1 seal.
    assert shield.seal_status_dict(forged) == "legacy_unauthenticated"


def test_genuine_v2_seal_verifies_and_tamper_fails(shield):
    payload = b'{"concept": "test"}'
    sealed = shield.seal_cocoon(payload)
    assert sealed["v"] == 2 and sealed["signature"]
    assert shield.verify_cocoon(payload, sealed) is True
    assert shield.verify_cocoon(payload + b" tampered", sealed) is False


def test_signature_cannot_be_moved_to_another_payload(shield):
    a = shield.seal_cocoon(b"payload A")
    b = shield.seal_cocoon(b"payload B")
    moved = {**b, "signature": a["signature"]}
    assert shield.verify_cocoon(b"payload B", moved) is False


def test_dict_round_trip_and_statuses(shield):
    rec = shield.seal_dict({"query": "what is water", "answer": "H2O"})
    assert shield.verify_dict(rec) is True
    assert shield.seal_status_dict(rec) == "verified"
    rec["answer"] = "poison"
    assert shield.seal_status_dict(rec) == "failed"
    assert shield.seal_status_dict({"query": "x"}) == "absent"


def test_cocooner_reads_v1_seal_as_uncheckable_not_tampered(layer4, shield, tmp_path, monkeypatch):
    """Her existing cocoons carry v1 seals. They must not start reading as
    tampered (False); they read as None, like unsealed ones."""
    from reasoning_forge.cognition_cocooner import CognitionCocooner
    import json
    monkeypatch.setattr(CognitionCocooner, "_shield", classmethod(lambda cls: shield))
    monkeypatch.setenv("CODETTE_DREAMS_KEY", str(tmp_path / "k" / "dreams.key"))
    c = CognitionCocooner(storage_path=str(tmp_path / "c"))
    rec = {"id": "fixture", "wrapped": {"response": "fixture"}}
    payload = json.dumps(rec, sort_keys=True, ensure_ascii=False).encode()
    kem_pub, _ = shield.generate_lattice_keypair()
    v1 = {**rec, "_pqc_seal": _forge_with_public_key_only(layer4, kem_pub, payload)}
    (c.storage_path / "cocoon_fixture.json").write_text(json.dumps(v1), encoding="utf-8")
    assert c.verify_seal("cocoon_fixture") is None

    v2 = shield.seal_dict(rec)
    (c.storage_path / "cocoon_fixture2.json").write_text(json.dumps(v2), encoding="utf-8")
    assert c.verify_seal("cocoon_fixture2") is True


# ── #64 ──────────────────────────────────────────────────────────────────────

NAMES = ("kem_public", "kem_private", "sig_public", "sig_private")


def _snapshot(d):
    return {n: (d / f"{n}.bin").read_bytes() for n in NAMES if (d / f"{n}.bin").exists()}


@pytest.mark.parametrize("missing", NAMES)
def test_partial_store_refuses_and_preserves_every_surviving_byte(layer4, tmp_path, missing):
    d = tmp_path / "keys"
    layer4.PQCKeyStore(key_dir=d).generate()
    (d / f"{missing}.bin").unlink()
    before = _snapshot(d)

    store = layer4.PQCKeyStore(key_dir=d)
    with pytest.raises(layer4.IncompletePQCStoreError) as e:
        store.load_or_generate()
    assert missing in str(e.value)
    assert _snapshot(d) == before
    assert not (d / f"{missing}.bin").exists()


def test_empty_store_still_generates_and_complete_store_loads(layer4, tmp_path):
    d = tmp_path / "keys"
    first = layer4.PQCKeyStore(key_dir=d).load_or_generate()
    again = layer4.PQCKeyStore(key_dir=d).load_or_generate()
    assert first == again


def test_force_still_regenerates_knowingly(layer4, tmp_path):
    d = tmp_path / "keys"
    layer4.PQCKeyStore(key_dir=d).generate()
    (d / "kem_public.bin").unlink()
    layer4.PQCKeyStore(key_dir=d).generate(force=True)
    assert len(_snapshot(d)) == 4
