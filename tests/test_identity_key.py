"""The identity key is random and kept outside the repository (2026-12-16).

Before: SHA-256(hostname + user name + a salt written in the source), which anyone
who can guess two names can rebuild. Every test uses a temp folder, a temp key
path and an invented identity; no real identity file is opened.
"""
import os

import pytest

pytest.importorskip("cryptography")

import inference.identity_anchor as ia


@pytest.fixture
def keyed(tmp_path, monkeypatch):
    kp = tmp_path / "keys" / "identity.key"
    monkeypatch.setenv("CODETTE_IDENTITY_KEY", str(kp))
    return tmp_path / "ids", kp


def _legacy_file(anchor, folder, uid="fixture_person"):
    """Write a file the way the code did before 2026-12-16."""
    ident = ia.UserIdentity(user_id=uid, display_name="Fixture Person")
    ident.topics_discussed = ["fixture-topic"]
    raw = anchor._derived_fernet().encrypt(
        ia.json.dumps(ident.to_dict()).encode("utf-8"))
    (folder / f"identity_{uid}.enc").write_bytes(raw)
    return raw


def test_key_is_random_persisted_and_outside_repo(keyed):
    folder, kp = keyed
    a = ia.IdentityAnchor(identity_dir=folder)
    assert a.key_source == "random_key_file" and kp.exists()
    key = kp.read_bytes()
    assert ia.IdentityAnchor(identity_dir=folder) and kp.read_bytes() == key  # reused


def test_default_key_path_is_outside_the_repository(monkeypatch):
    monkeypatch.delenv("CODETTE_IDENTITY_KEY", raising=False)
    repo = os.path.dirname(os.path.dirname(os.path.abspath(ia.__file__)))
    assert not str(ia.identity_key_path()).startswith(repo + os.sep)
    assert ia.identity_key_path().name == "identity.key"


def test_new_writes_not_readable_with_derived_key(keyed):
    folder, _ = keyed
    a = ia.IdentityAnchor(identity_dir=folder)
    a.identities["fixture_person"] = ia.UserIdentity(user_id="fixture_person")
    assert a._save("fixture_person")
    raw = (folder / "identity_fixture_person.enc").read_bytes()
    with pytest.raises(ia.InvalidToken):
        a._derived_fernet().decrypt(raw)


def test_legacy_file_is_read_migrated_and_backed_up(keyed):
    folder, kp = keyed
    folder.mkdir(parents=True)
    raw = _legacy_file(ia.IdentityAnchor(identity_dir=folder / "scratch"), folder)
    a = ia.IdentityAnchor(identity_dir=folder)
    assert a.identities["fixture_person"].topics_discussed == ["fixture-topic"]
    bak = folder / "identity_fixture_person.enc.legacy-bak"
    assert bak.read_bytes() == raw                      # old bytes kept
    new = (folder / "identity_fixture_person.enc").read_bytes()
    assert new != raw
    with pytest.raises(ia.InvalidToken):
        a._derived_fernet().decrypt(new)                # now under the new key
    # Loads again cleanly, and the backup is not overwritten.
    b = ia.IdentityAnchor(identity_dir=folder)
    assert b.identities["fixture_person"].topics_discussed == ["fixture-topic"]
    assert bak.read_bytes() == raw
    assert not list(folder.glob("*.tmp"))


def test_empty_key_is_refused_not_replaced(keyed):
    folder, kp = keyed
    kp.parent.mkdir(parents=True)
    kp.write_bytes(b"")
    a = ia.IdentityAnchor(identity_dir=folder)
    assert a.key_source == "legacy_derived" and "empty" in a.key_error
    assert kp.read_bytes() == b""                       # not replaced


def test_legacy_file_left_alone_when_key_unavailable(keyed):
    folder, kp = keyed
    folder.mkdir(parents=True)
    raw = _legacy_file(ia.IdentityAnchor(identity_dir=folder / "scratch"), folder)
    kp.write_bytes(b"not-a-fernet-key")
    a = ia.IdentityAnchor(identity_dir=folder)
    assert a.key_source == "legacy_derived"
    assert a.identities["fixture_person"].topics_discussed == ["fixture-topic"]
    assert (folder / "identity_fixture_person.enc").read_bytes() == raw
    assert not (folder / "identity_fixture_person.enc.legacy-bak").exists()


def test_locked_writes_nothing_and_still_reads(keyed, monkeypatch):
    folder, kp = keyed
    folder.mkdir(parents=True)
    raw = _legacy_file(ia.IdentityAnchor(identity_dir=folder / "scratch"), folder)
    kp.unlink()                  # the fixture made one; start with no key
    monkeypatch.delenv("CODETTE_IDENTITY_UNLOCK", raising=False)
    before = sorted(p.name for p in folder.iterdir())
    a = ia.IdentityAnchor(identity_dir=folder)
    assert a.key_source == "locked"
    assert a.identities["fixture_person"].topics_discussed == ["fixture-topic"]
    assert a._save("fixture_person") is False
    assert sorted(p.name for p in folder.iterdir()) == before     # no backup, no tmp
    assert (folder / "identity_fixture_person.enc").read_bytes() == raw
    assert not kp.exists()                                        # no key created


def test_locked_plaintext_json_is_not_deleted(keyed, monkeypatch):
    folder, _ = keyed
    folder.mkdir(parents=True)
    j = folder / "identity_fixture_person.json"
    j.write_text(ia.json.dumps(ia.UserIdentity(user_id="fixture_person").to_dict()))
    monkeypatch.delenv("CODETTE_IDENTITY_UNLOCK", raising=False)
    a = ia.IdentityAnchor(identity_dir=folder)
    assert "fixture_person" in a.identities
    assert j.exists()            # was: unlinked even when the save failed
