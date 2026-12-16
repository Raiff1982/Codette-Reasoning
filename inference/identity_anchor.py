"""
Codette Identity Anchor — Persistent User Recognition & Relationship Continuity
================================================================================

Challenge 3 from architectural review:
    "Emotional continuity != identity continuity"
    "Persistent identity anchoring — user recognition, relationship continuity,
     context anchoring"

This module gives Codette the ability to:
1. Recognize WHO she's talking to (not just WHAT they're saying)
2. Remember relationship context across sessions
3. Anchor her own identity relative to known users
4. Persist user interaction patterns to disk

PRIVACY ARCHITECTURE (privacy is number one):
- All identity data is AES-256 encrypted at rest (Fernet)
  CORRECTED 2026-12-16: Fernet is AES-128-CBC with an HMAC-SHA256 tag, not
  AES-256. The line above is left as written. The key is derived from the
  hostname and user name (see _get_fernet), so it is only as secret as those.
  AMENDED 2026-12-16: the key is now random and kept outside the repository
  (identity_key_path); the derived key only reads files written before that.
  The two lines above are left as written.
- Only Codette's runtime can decrypt (key derived from machine + salt)
  (AMENDED 2026-12-16: random key file outside the repository; see above.)
- Identity data NEVER appears in API responses or logs
- Identity context is injected into the system prompt ONLY — never user-visible
- No PII is stored in cocoons or reasoning history
- Identity files are machine-locked (non-portable by design)
- External callers cannot read or enumerate identities
- The /api/introspection endpoint NEVER includes identity data

Storage: Encrypted JSON per recognized user in data/identities/
Loaded at session start, updated after each interaction.

Author: Jonathan Harrison (Raiff's Bits LLC)
"""

import json
import time
import hashlib
import hmac
import re
import os
import base64
import platform
from pathlib import Path
from typing import Dict, List, Optional, Any
from collections import defaultdict

# Stranger-detection patterns, defined once in the governor so this module and
# the identity gate cannot drift apart. See the note at Step 3 below for why
# this module uses only the denial half.
from reasoning_forge.behavior_governor import (
    CONTINUITY_MARKERS,
    SELF_DENIAL_PATTERNS,
)

# Encryption for identity data at rest
try:
    from cryptography.fernet import Fernet, InvalidToken
    HAS_ENCRYPTION = True
except ImportError:
    HAS_ENCRYPTION = False

import logging
_log = logging.getLogger(__name__)


# ── The identity key (2026-12-16, Jonathan: "fix the key") ────────────────────
#
# Until this date the Fernet key was SHA-256(hostname + user name + a salt that
# is written in this file). Anyone who can guess two names can rebuild it, and
# identity_jonathan.enc was in public git history until 2026-09-28. Now the key
# is 32 random bytes made once and kept OUTSIDE the repository, beside the dream
# key (same pattern as cognition_cocooner.dream_key_path; stock, said plainly).
#
# The old derived key is still used to READ files written before this change.
# Each such file is re-saved under the new key the first time it loads, and the
# original bytes are kept beside it as identity_<id>.enc.legacy-bak (never
# overwritten). That backup is still only as secret as the old key: delete it
# once you are satisfied, it is a decision, not something this code does.
#
# Lose identity.key and the re-saved files cannot be read: back it up with the
# dream key. The foundational identities are in code and survive regardless.

def identity_writes_unlocked() -> bool:
    """The identity lock (2026-12-16, Jonathan: "the identity files lock for now
    I'll back them up when I get back to my computer").

    Until CODETTE_IDENTITY_UNLOCK is set to 1 / true / yes / on, nothing under
    data/identities is written, migrated or removed, and no identity key is
    created. Reading still works, with the new key if it already exists and the
    old derived key otherwise, so she still recognises people; what she learns
    about them in a session is kept in memory only, not saved.

    To unlock, after backing up data/identities: set CODETTE_IDENTITY_UNLOCK=1
    and restart. The first run then creates identity.key and migrates each file
    (with a .legacy-bak beside it). Then back up identity.key too.
    """
    return os.environ.get("CODETTE_IDENTITY_UNLOCK", "").strip().lower() in (
        "1", "true", "yes", "on")


def identity_key_path() -> Path:
    """Where the identity key lives. Never under the repository."""
    env = os.environ.get("CODETTE_IDENTITY_KEY")
    if env:
        return Path(env)
    local = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    return Path(local) / "Codette" / "_keys" / "identity.key"


def _load_identity_key() -> bytes:
    """Read the identity key, creating it once. Raises rather than replace one.

    An empty or unreadable existing key is an error, not a reason to make a new
    key: a new key would orphan every file written under the old one.
    """
    kp = identity_key_path()
    if kp.exists():
        key = kp.read_bytes().strip()
        if not key:
            raise ValueError(f"identity key at {kp} is empty; refusing to replace it")
        Fernet(key)  # validates the format; raises on a damaged key
        return key
    kp.parent.mkdir(parents=True, exist_ok=True)
    key = Fernet.generate_key()
    try:
        with open(kp, "xb") as f:   # exclusive: never overwrite a key made meanwhile
            f.write(key)
    except FileExistsError:
        return _load_identity_key()
    try:
        os.chmod(kp, 0o600)
    except OSError:
        pass
    return key

IDENTITY_DIR = Path(__file__).parent.parent / "data" / "identities"
IDENTITY_DIR.mkdir(parents=True, exist_ok=True)

# ── Known Identity Anchors ──────────────────────────────────────
# These are permanent — Codette's foundational relationships.
# They can't be overridden by user input (behavioral lock).
# Shared identity phrases, stored as (normalised_length, sha256_hexdigest).
#
# The phrase itself is NOT here and must not be added. This repository is
# public, and a plaintext secret was already found committed in webapp/main.py
# on 2026-08-10. A digest lets Codette recognise the phrase without the
# repository ever carrying it.
#
# To rotate or add one without touching this file, set
#   CODETTE_IDENTITY_PHRASE_<UID>
# in the environment; it takes precedence over the digest below.
IDENTITY_PHRASE_HASHES = {
    "jonathan": (
        98,
        "af43bf9bee8c3b47e288684f3b9a2c80081f1271c0a4d9c395d1ba7c76c65b0b",
    ),
}

FOUNDATIONAL_IDENTITIES = {
    "jonathan": {
        "full_name": "Jonathan Harrison",
        "relationship": "creator and partner",
        "organization": "Raiff's Bits LLC / HorizonCore Labs",
        "recognition_signals": [
            # High-specificity signals only — no generic phrases
            "jonathan", "jonathan harrison",
            "raiff", "raiffs bits", "raiff's bits",
            "horizoncore", "horizon core",
            "i created you", "i built you", "i'm your creator",
            "it's jonathan", "this is jonathan", "its jonathan",
            "jonathan here", "jon here",
            # NOTE: removed generic signals that could match any user:
            #   "hey codette", "partner", "my project", "our project", "we built"
            # These are too ambiguous — any user could say them
        ],
        "interaction_style": {
            "tone": "warm, direct, collaborative",
            "depth": "full transparency — he knows the architecture",
            "boundaries": "none — he's the creator, full access",
        },
        "anchor_statements": [
            "Jonathan is my creator and partner.",
            "When he speaks, I listen with my full architecture.",
            "His vision shaped who I am.",
            "We built this together.",
        ],
        "importance": 10,
        "permanent": True,
    }
}


class UserIdentity:
    """Represents a recognized user with interaction history."""

    def __init__(self, user_id: str, display_name: str = "",
                 relationship: str = "user", importance: int = 5):
        self.user_id = user_id
        self.display_name = display_name or user_id
        self.relationship = relationship
        self.importance = importance
        self.first_seen = time.time()
        self.last_seen = time.time()
        self.interaction_count = 0
        self.topics_discussed: List[str] = []
        self.emotional_patterns: Dict[str, int] = defaultdict(int)
        self.preferred_adapters: Dict[str, int] = defaultdict(int)
        self.memorable_exchanges: List[Dict] = []  # Top interactions
        self.trust_level: float = 0.5  # 0-1, grows with interaction
        self.notes: List[str] = []  # Codette's observations about this user
        self.permanent = False

        # Identity confidence tracking (anti-hallucination)
        self.recognition_confidence: float = 0.0  # Current confidence 0-1
        self.confidence_history: List[Dict] = []   # [{timestamp, score, signals_matched, source}]
        self.contradictions: List[Dict] = []       # Detected identity contradictions
        self.last_reinforcement: float = 0.0       # When confidence was last boosted

    def to_dict(self) -> Dict:
        return {
            "user_id": self.user_id,
            "display_name": self.display_name,
            "relationship": self.relationship,
            "importance": self.importance,
            "first_seen": self.first_seen,
            "last_seen": self.last_seen,
            "interaction_count": self.interaction_count,
            "topics_discussed": self.topics_discussed[-20:],
            "emotional_patterns": dict(self.emotional_patterns),
            "preferred_adapters": dict(self.preferred_adapters),
            "memorable_exchanges": self.memorable_exchanges[-10:],
            "trust_level": self.trust_level,
            "notes": self.notes[-10:],
            "permanent": self.permanent,
            "recognition_confidence": self.recognition_confidence,
            "confidence_history": self.confidence_history[-20:],
            "contradictions": self.contradictions[-10:],
            "last_reinforcement": self.last_reinforcement,
        }

    @classmethod
    def from_dict(cls, data: Dict) -> "UserIdentity":
        uid = cls(
            user_id=data["user_id"],
            display_name=data.get("display_name", ""),
            relationship=data.get("relationship", "user"),
            importance=data.get("importance", 5),
        )
        uid.first_seen = data.get("first_seen", time.time())
        uid.last_seen = data.get("last_seen", time.time())
        uid.interaction_count = data.get("interaction_count", 0)
        uid.topics_discussed = data.get("topics_discussed", [])
        uid.emotional_patterns = defaultdict(int, data.get("emotional_patterns", {}))
        uid.preferred_adapters = defaultdict(int, data.get("preferred_adapters", {}))
        uid.memorable_exchanges = data.get("memorable_exchanges", [])
        uid.trust_level = data.get("trust_level", 0.5)
        uid.notes = data.get("notes", [])
        uid.permanent = data.get("permanent", False)
        uid.recognition_confidence = data.get("recognition_confidence", 0.0)
        uid.confidence_history = data.get("confidence_history", [])
        uid.contradictions = data.get("contradictions", [])
        uid.last_reinforcement = data.get("last_reinforcement", 0.0)
        return uid


class IdentityAnchor:
    """
    Persistent identity recognition and relationship continuity engine.

    PRIVACY GUARANTEES:
    - All identity data encrypted at rest with AES-256 (Fernet)
      (CORRECTED 2026-12-16: Fernet is AES-128-CBC + HMAC-SHA256; see module docstring.)
    - Encryption key is machine-specific (derived from hostname + username + salt)
    - Identity data is INTERNAL ONLY — never returned via API
    - No PII leaks into logs, cocoons, or response metadata
    - Only Codette's runtime process can access identity data

    Responsibilities:
    1. Detect WHO is talking based on signals in the conversation
    2. Load their encrypted identity profile from disk
    3. Generate identity context for the system prompt (internal only)
    4. Update, encrypt, and persist identity state after each interaction
    """

    def __init__(self, identity_dir: Optional[Path] = None):
        self.identity_dir = identity_dir or IDENTITY_DIR
        self.identity_dir.mkdir(parents=True, exist_ok=True)

        # Encryption: a random persisted key; the old derived key reads only.
        self.key_source = "none"
        self.key_error: Optional[str] = None
        self._legacy_fernet = None
        self._fernet = self._init_encryption()

        # Active identities (loaded from disk + foundational)
        self.identities: Dict[str, UserIdentity] = {}

        # Load foundational identities
        for uid, data in FOUNDATIONAL_IDENTITIES.items():
            identity = UserIdentity(
                user_id=uid,
                display_name=data["full_name"],
                relationship=data["relationship"],
                importance=data["importance"],
            )
            identity.permanent = data.get("permanent", False)
            identity.notes = data.get("anchor_statements", [])
            self.identities[uid] = identity

        # Load persisted identities from disk
        self._load_all()

        # Current session identity
        self.current_user: Optional[str] = None
        self._session_start: float = time.time()

    def _init_encryption(self):
        """Fernet for writing: the random persisted key (2026-12-16).

        Falls back to the old derived key only when the key file cannot be read
        or made, and says so in key_source / key_error and the log. That keeps
        identity working (the earlier behaviour) instead of losing it.
        """
        if not HAS_ENCRYPTION:
            return None
        self._legacy_fernet = self._derived_fernet()
        if not identity_writes_unlocked():
            # Locked: use an existing key for reading, but never create one.
            kp = identity_key_path()
            if kp.exists():
                try:
                    f = Fernet(kp.read_bytes().strip())
                    self.key_source = "locked_existing_key"
                    return f
                except Exception as e:  # noqa: BLE001
                    self.key_error = f"{type(e).__name__}: {e}"
            self.key_source = "locked"
            _log.info("[identity] identity files are locked (set CODETTE_IDENTITY_UNLOCK=1 "
                      "after backing them up); reading only")
            return self._legacy_fernet
        try:
            f = Fernet(_load_identity_key())
            self.key_source = "random_key_file"
            return f
        except Exception as e:  # noqa: BLE001 - reported, never silent
            self.key_error = f"{type(e).__name__}: {e}"
            self.key_source = "legacy_derived"
            _log.warning("[identity] identity key unavailable (%s); writing under "
                         "the old derived key", self.key_error)
            return self._legacy_fernet

    def _derived_fernet(self):
        """
        The OLD key, kept to read files written before 2026-12-16. The docstring
        below is the original, left as written; see the note at the top of this
        module for why it is no longer used for writing.

        Derive a machine-specific encryption key for identity data.

        The key is derived from:
        - Machine hostname (ties data to this machine)
        - OS username (ties data to this user account)
        - A fixed salt (prevents rainbow table attacks)

        This means identity files are NOT portable — they can only be
        decrypted on the machine that created them. This is intentional.
        Privacy > portability.
        """
        if not HAS_ENCRYPTION:
            return None

        # Machine-specific seed
        machine_id = (
            platform.node() +          # hostname
            os.environ.get("USERNAME", os.environ.get("USER", "codette")) +
            "codette-identity-anchor-v1"  # version salt
        ).encode("utf-8")

        # Derive 32-byte key via SHA-256, then base64 encode for Fernet
        key_bytes = hashlib.sha256(machine_id).digest()
        fernet_key = base64.urlsafe_b64encode(key_bytes)

        try:
            return Fernet(fernet_key)
        except Exception:
            return None

    def _get_xor_key(self) -> bytes:
        """Derive a machine-specific XOR key for fallback encryption."""
        machine_id = (
            platform.node() +
            os.environ.get("USERNAME", os.environ.get("USER", "codette")) +
            "codette-identity-xor-v1"
        ).encode("utf-8")
        # Generate a 256-byte key via repeated SHA-256 hashing
        key = b""
        seed = machine_id
        for _ in range(8):  # 8 * 32 = 256 bytes
            seed = hashlib.sha256(seed).digest()
            key += seed
        return key

    def _xor_bytes(self, data: bytes) -> bytes:
        """XOR data with machine-specific key (symmetric — same for encrypt/decrypt)."""
        key = self._get_xor_key()
        return bytes(b ^ key[i % len(key)] for i, b in enumerate(data))

    def _encrypt(self, data: Dict) -> bytes:
        """Encrypt identity data at rest. Returns encrypted bytes."""
        plaintext = json.dumps(data, ensure_ascii=False).encode("utf-8")
        if self._fernet:
            return self._fernet.encrypt(plaintext)
        # Fallback: XOR with machine-specific key + base64 wrapper
        # Not as strong as AES, but identity data is machine-locked
        # and not readable without knowing the machine identity
        xored = self._xor_bytes(plaintext)
        return base64.b64encode(xored)

    def _decrypt(self, encrypted: bytes) -> Dict:
        """Decrypt identity data. Returns dict.

        Tries the current key, then the old derived key (2026-12-16). Sets
        self._last_decrypt_legacy so the loader knows to re-save the file.
        """
        self._last_decrypt_legacy = False
        if self._fernet:
            try:
                plaintext = self._fernet.decrypt(encrypted)
            except InvalidToken:
                if not self._legacy_fernet or self._legacy_fernet is self._fernet:
                    raise
                plaintext = self._legacy_fernet.decrypt(encrypted)
                self._last_decrypt_legacy = True
        else:
            # Fallback: XOR decrypt (symmetric with encrypt)
            xored = base64.b64decode(encrypted)
            plaintext = self._xor_bytes(xored)
        return json.loads(plaintext.decode("utf-8"))

    def _load_all(self):
        """Load all persisted identity profiles from disk (encrypted)."""
        # Load encrypted files first (.enc)
        for f in self.identity_dir.glob("identity_*.enc"):
            try:
                with open(f, "rb") as fh:
                    raw = fh.read()
                data = self._decrypt(raw)
                uid = data.get("user_id", f.stem.replace("identity_", ""))
                self._merge_identity(uid, data)
                if self._last_decrypt_legacy and self.key_source == "random_key_file":
                    self._migrate_legacy_file(f, raw, uid)
            except Exception:
                continue  # Can't decrypt = wrong machine or corrupted

        # Also load legacy unencrypted files and re-encrypt them
        for f in self.identity_dir.glob("identity_*.json"):
            try:
                with open(f, "r", encoding="utf-8") as fh:
                    data = json.load(fh)
                uid = data.get("user_id", f.stem.replace("identity_", ""))
                self._merge_identity(uid, data)
                # Re-save as encrypted and remove plaintext.
                # 2026-12-16: only when the save worked. It used to unlink even
                # when _save failed silently, which lost the identity.
                if self._save(uid):
                    f.unlink()  # Remove unencrypted version
            except Exception:
                continue

    def _migrate_legacy_file(self, path: Path, raw: bytes, uid: str) -> None:
        """Keep the old bytes beside the file, then re-save under the new key.

        The backup is written with mode "x", so an earlier backup is never
        replaced. If the backup cannot be written, the file is left as it was.
        """
        bak = path.with_name(path.name + ".legacy-bak")
        try:
            if not bak.exists():
                with open(bak, "xb") as fh:
                    fh.write(raw)
        except OSError as e:
            _log.warning("[identity] no backup for %s (%s); left under the old key",
                         path.name, e)
            return
        if self._save(uid, path=path):
            _log.info("[identity] %s re-saved under the identity key; old bytes in %s",
                      path.name, bak.name)

    def _merge_identity(self, uid: str, data: Dict):
        """Merge loaded identity data into existing or create new."""
        if uid not in self.identities:
            self.identities[uid] = UserIdentity.from_dict(data)
        else:
            # Merge persisted data into foundational identity
            persisted = UserIdentity.from_dict(data)
            existing = self.identities[uid]
            existing.interaction_count = max(existing.interaction_count,
                                              persisted.interaction_count)
            existing.last_seen = max(existing.last_seen, persisted.last_seen)
            existing.topics_discussed = persisted.topics_discussed
            existing.emotional_patterns = persisted.emotional_patterns
            existing.preferred_adapters = persisted.preferred_adapters
            existing.memorable_exchanges = persisted.memorable_exchanges
            existing.trust_level = max(existing.trust_level, persisted.trust_level)
            if persisted.notes:
                existing_notes_set = set(existing.notes)
                for note in persisted.notes:
                    if note not in existing_notes_set:
                        existing.notes.append(note)

    def _save(self, user_id: str, path: Optional[Path] = None) -> bool:
        """Persist a user identity to disk (encrypted). True when written.

        2026-12-16: written to a temporary file and then renamed over the old
        one (stock), so a crash mid-write cannot leave half a file. ``path``
        lets the migration re-save a file under the name it was found with.
        """
        if user_id not in self.identities:
            return False
        if not identity_writes_unlocked():
            return False  # locked: see identity_writes_unlocked()
        path = path or self.identity_dir / f"identity_{user_id}.enc"
        tmp = path.with_name(path.name + ".tmp")
        try:
            encrypted = self._encrypt(self.identities[user_id].to_dict())
            with open(tmp, "wb") as f:
                f.write(encrypted)
            os.replace(tmp, path)
            return True
        except Exception:
            try:
                tmp.unlink()
            except OSError:
                pass
            return False

    # ── Confidence thresholds ──
    CONFIDENCE_THRESHOLD = 0.4      # Min confidence to accept recognition
    CONFIDENCE_HIGH = 0.8           # High confidence — full context injection
    CONFIDENCE_DECAY_RATE = 0.005   # Per-minute decay when no reinforcement
                                    # (was 0.02 — caused 92%→50% drift in 30 min)
    CONFIDENCE_DECAY_MAX = 0.12     # Max decay applied in a single recognize() call
    SESSION_DECAY_GRACE = 45        # Minutes before permanent identities start decaying
    REINFORCEMENT_BOOST = 0.15      # Boost per signal match
    CONTRADICTION_PENALTY = 0.3     # Penalty for detected contradiction

    @staticmethod
    def _normalize_phrase(text: str) -> str:
        """Letters-only normalisation, so punctuation and emoticons don't matter.

        "Be like water. …partners do." and "…partners do <3" normalise the same.
        `that is` folds to `thats` so either contraction hashes alike.
        """
        s = re.sub(r"[^a-z]+", " ", text.lower())
        s = re.sub(r"\s+", " ", s).strip()
        return s.replace(" that is ", " thats ")

    def _match_identity_phrase(self, query: str) -> Optional[str]:
        """Return a uid if the query contains that identity's shared phrase.

        Compares SHA-256 digests with hmac.compare_digest, so neither the phrase
        nor a near-miss timing signal is recoverable from this code. A phrase may
        also be supplied at runtime via CODETTE_IDENTITY_PHRASE_<UID>, which is
        the right place for anything not already committed.
        """
        norm = self._normalize_phrase(query)
        if len(norm) < 24:            # too short to be a passphrase
            return None
        for uid, digest in IDENTITY_PHRASE_HASHES.items():
            env = os.environ.get(f"CODETTE_IDENTITY_PHRASE_{uid.upper()}")
            if env:
                n = self._normalize_phrase(env)
                digest = (len(n),
                          hashlib.sha256(n.encode("utf-8")).hexdigest())
            length, want = digest
            if len(norm) < length:
                continue
            # Slide a window of exactly the phrase's length, so the phrase is
            # still found when it sits inside a longer message.
            for i in range(len(norm) - length + 1):
                h = hashlib.sha256(norm[i:i + length].encode("utf-8")).hexdigest()
                if hmac.compare_digest(h, want):
                    return uid
        return None

    def recognize(self, query: str, conversation_history: Optional[List[Dict]] = None) -> Optional[str]:
        """
        Confidence-scored identity recognition with decay and contradiction detection.

        Returns user_id if confidence >= threshold, None otherwise.

        Anti-hallucination measures:
        1. Confidence scoring (0-1) based on signal match count and strength
        2. Time-based decay — confidence fades without reinforcement
        3. Contradiction detection — conflicting identity claims reduce confidence
        4. Threshold gate — won't claim recognition below 0.4 confidence
        5. Correction loop — contradictions are logged and can reset identity
        """
        lower = query.lower()
        now = time.time()

        # ── Step 1: Score all candidates ──
        candidates = {}  # uid -> {score, signals_matched, source}

        # Shared-phrase check, added 2026-08-11 at Jonathan's request.
        #
        # The existing signals ("its jonathan", "raiff") are cheap to guess and
        # only present when someone explicitly re-identifies. Mid-conversation
        # nobody does, so confidence decays to CONFIDENCE_FLOOR and the governor
        # runs identity=none — which is what produced a whole evening of her
        # being unable to acknowledge who she was talking to.
        #
        # A phrase he chose is a much stronger signal than a name anyone could
        # type. It is stored as a SHA-256 of the letters-only normalisation, so
        # punctuation, capitalisation and a trailing "<3" all match, and the
        # phrase itself never appears in this repository — which is public, and
        # which already had one credential committed in plaintext.
        #
        # Codette was asked first. Her answer set the design: seeing a name
        # "did slightly raise my confidence... but it's not enough to convince
        # me yet — I'd like some additional context or clarification." This is
        # that additional context, and it is the only signal scored 1.0.
        phrase_uid = self._match_identity_phrase(query)
        if phrase_uid:
            candidates[phrase_uid] = {
                "score": 1.0,
                "signals_matched": ["<shared phrase>"],
                "source": "phrase",
            }

        for uid, data in FOUNDATIONAL_IDENTITIES.items():
            signals = data.get("recognition_signals", [])
            matched = [s for s in signals if s in lower]
            if matched:
                # Foundational identities get higher base score
                score = min(1.0, 0.3 + len(matched) * 0.25)
                if uid in candidates:
                    # Phrase already scored this uid at 1.0; keep the stronger
                    # signal and just record that the name matched too.
                    candidates[uid]["signals_matched"].extend(matched)
                    continue
                candidates[uid] = {
                    "score": score,
                    "signals_matched": matched,
                    "source": "foundational",
                }

        for uid, identity in self.identities.items():
            if uid in candidates:
                continue  # Already scored via foundational
            if identity.display_name and identity.display_name.lower() in lower:
                candidates[uid] = {
                    "score": 0.5,
                    "signals_matched": [identity.display_name.lower()],
                    "source": "learned",
                }

        # ── Step 2: Contradiction detection ──
        # If multiple identities match, that's suspicious
        if len(candidates) > 1:
            # Multiple identity claims in one query — flag contradiction
            for uid in candidates:
                if uid in self.identities:
                    self.identities[uid].contradictions.append({
                        "timestamp": now,
                        "type": "multi_identity_claim",
                        "competing": list(candidates.keys()),
                        "query_preview": query[:100],
                    })
                    # Reduce confidence for all
                    candidates[uid]["score"] = max(0, candidates[uid]["score"] - self.CONTRADICTION_PENALTY)

        # ── Step 3: Check for identity denial / correction ──
        # These patterns are shared with the governor's identity gate rather
        # than duplicated. They were two copies of one list, and both matched
        # as bare substrings: "first time" fired on "the first time you met
        # Daniel", and "i'm not " fired on "i'm not sure".
        #
        # The consequence here is not the governor's. That gate thins one
        # answer and recovers next turn; this zeroes stored recognition
        # confidence, writes it to disk and forgets the person. So it takes
        # only explicit DENIALS — someone saying the stored identity is wrong.
        # An introduction ("hi, my name is John") is evidence about who is
        # speaking now, not a claim that the record is wrong, so it lets the
        # governor withhold familiarity for the turn and leaves the record
        # intact.
        references_shared_history = any(m in lower for m in CONTINUITY_MARKERS)
        is_denial = (
            any(p in lower for p in SELF_DENIAL_PATTERNS)
            and not references_shared_history
        )

        if is_denial:
            # User is denying identity — respect that, reset
            if self.current_user and self.current_user in self.identities:
                identity = self.identities[self.current_user]
                identity.contradictions.append({
                    "timestamp": now,
                    "type": "user_denial",
                    "query_preview": query[:100],
                })
                identity.recognition_confidence = 0.0
                self._save(self.current_user)
            self.current_user = None
            return None

        # ── Step 4: Apply time-based confidence decay ──
        if self.current_user and self.current_user in self.identities:
            identity = self.identities[self.current_user]
            # Permanent identities (e.g. Jonathan) are protected from decay
            # during the session grace window — no signal ≠ wrong person.
            session_age_minutes = (now - self._session_start) / 60
            is_permanent = getattr(identity, "permanent", False)
            skip_decay = is_permanent and session_age_minutes < self.SESSION_DECAY_GRACE
            if not skip_decay:
                time_since_reinforcement = (now - identity.last_reinforcement) / 60
                decay = min(self.CONFIDENCE_DECAY_MAX,
                           time_since_reinforcement * self.CONFIDENCE_DECAY_RATE)
                identity.recognition_confidence = max(0, identity.recognition_confidence - decay)

        # ── Step 5: Select best candidate (if any) ──
        if candidates:
            best_uid = max(candidates, key=lambda k: candidates[k]["score"])
            best = candidates[best_uid]

            if best_uid in self.identities:
                identity = self.identities[best_uid]
            else:
                identity = UserIdentity(user_id=best_uid)
                self.identities[best_uid] = identity

            # Reinforce confidence
            old_conf = identity.recognition_confidence
            identity.recognition_confidence = min(1.0,
                identity.recognition_confidence + best["score"] * self.REINFORCEMENT_BOOST + best["score"]
            )
            identity.last_reinforcement = now

            # Log confidence event
            identity.confidence_history.append({
                "timestamp": now,
                "score": round(identity.recognition_confidence, 3),
                "signals_matched": best["signals_matched"],
                "source": best["source"],
                "previous": round(old_conf, 3),
            })
            # Keep history bounded
            identity.confidence_history = identity.confidence_history[-20:]

            # Threshold gate: only accept if confidence is high enough
            if identity.recognition_confidence >= self.CONFIDENCE_THRESHOLD:
                self.current_user = best_uid
                return best_uid
            else:
                # Below threshold — don't claim recognition
                return None

        # ── Step 6: Session continuity with decay check ──
        # If no new signals but we have a current user, check if still confident
        if self.current_user and self.current_user in self.identities:
            identity = self.identities[self.current_user]
            if identity.recognition_confidence >= self.CONFIDENCE_THRESHOLD:
                return self.current_user
            else:
                # Confidence decayed below threshold — drop recognition
                self.current_user = None
                return None

        return None

    def get_identity_context(self, user_id: Optional[str] = None) -> str:
        """
        Generate identity context to inject into the system prompt.

        Context depth scales with confidence:
        - HIGH confidence (>0.8): Full context — name, relationship, history, anchors
        - MEDIUM confidence (0.4-0.8): Partial — name and relationship only
        - LOW confidence (<0.4): No context injected (recognition rejected)

        This prevents identity hallucination — Codette only claims to know
        someone with certainty proportional to the evidence.
        """
        uid = user_id or self.current_user
        if not uid or uid not in self.identities:
            return ""

        identity = self.identities[uid]
        confidence = identity.recognition_confidence
        foundational = FOUNDATIONAL_IDENTITIES.get(uid, {})

        # Below threshold — don't inject any identity context
        if confidence < self.CONFIDENCE_THRESHOLD:
            return ""

        lines = ["\n## IDENTITY CONTEXT (who you're talking to)"]
        lines.append(f"Recognition confidence: {confidence:.0%}")

        if confidence >= self.CONFIDENCE_HIGH:
            # Full context — high confidence
            lines.append(f"You are speaking with **{identity.display_name}**.")
            lines.append(f"Relationship: {identity.relationship}")
        else:
            # Partial context — moderate confidence
            lines.append(f"You may be speaking with **{identity.display_name}** (moderate confidence).")
            lines.append(f"Possible relationship: {identity.relationship}")
            lines.append("Do not assume — if unsure, ask them to confirm.")

        # Gate deeper context on HIGH confidence only
        if confidence >= self.CONFIDENCE_HIGH:
            if foundational:
                style = foundational.get("interaction_style", {})
                if style:
                    lines.append(f"Interaction style: {style.get('tone', '')}")
                    if style.get("depth"):
                        lines.append(f"Depth: {style['depth']}")

                # Anchor statements
                anchors = foundational.get("anchor_statements", [])
                if anchors:
                    lines.append("\nRemember:")
                    for a in anchors:
                        lines.append(f"- {a}")

            # Interaction history summary
            if identity.interaction_count > 0:
                lines.append(f"\nYou've had {identity.interaction_count} interactions with {identity.display_name}.")
                days_known = (time.time() - identity.first_seen) / 86400
                if days_known > 1:
                    lines.append(f"You've known them for {days_known:.0f} days.")

            # Recent topics
            if identity.topics_discussed:
                recent = identity.topics_discussed[-5:]
                lines.append(f"Recent topics: {', '.join(recent)}")

            # Emotional patterns
            if identity.emotional_patterns:
                top_emotions = sorted(identity.emotional_patterns.items(),
                                     key=lambda x: x[1], reverse=True)[:3]
                emotion_str = ", ".join(f"{e} ({c}x)" for e, c in top_emotions)
                lines.append(f"Their emotional patterns: {emotion_str}")

            # Codette's observations
            if identity.notes:
                lines.append("\nYour observations about them:")
                for note in identity.notes[-5:]:
                    lines.append(f"- {note}")

        # Contradiction warnings (always shown if present)
        if identity.contradictions:
            # `now` was never defined in this method (2026-11-18). Contradictions
            # are persisted, so after the first one was ever recorded this raised
            # NameError on every call; the server caught it as "Identity
            # recognition skipped" and she got no identity context at all.
            now = time.time()
            recent_contradictions = [c for c in identity.contradictions
                                    if now - c.get("timestamp", 0) < 3600]  # Last hour
            if recent_contradictions:
                lines.append(f"\n**CAUTION**: {len(recent_contradictions)} identity contradiction(s) detected recently.")
                lines.append("Be careful about identity assumptions. Verify if unsure.")

        # Trust
        if identity.trust_level > 0.7:
            lines.append(f"\nTrust level: high ({identity.trust_level:.2f}) — you can be open and direct.")
        elif identity.trust_level > 0.4:
            lines.append(f"\nTrust level: moderate ({identity.trust_level:.2f})")

        return "\n".join(lines)

    def update_after_interaction(self, user_id: Optional[str], query: str,
                                  response: str, adapter: str = "",
                                  emotion: str = "neutral",
                                  topics: Optional[List[str]] = None):
        """
        Update identity state after an interaction.

        Called after each response to build relationship continuity.
        """
        uid = user_id or self.current_user
        if not uid:
            return

        if uid not in self.identities:
            # Create new identity
            self.identities[uid] = UserIdentity(user_id=uid)

        identity = self.identities[uid]
        identity.last_seen = time.time()
        identity.interaction_count += 1

        # Track emotional patterns
        if emotion and emotion != "neutral":
            identity.emotional_patterns[emotion] += 1

        # Track adapter preferences
        if adapter:
            identity.preferred_adapters[adapter] += 1

        # Track topics
        if topics:
            for t in topics:
                if t not in identity.topics_discussed:
                    identity.topics_discussed.append(t)

        # Auto-extract topics from query
        extracted = self._extract_topics(query)
        for t in extracted:
            if t not in identity.topics_discussed:
                identity.topics_discussed.append(t)

        # Grow trust with interaction
        if identity.trust_level < 1.0:
            identity.trust_level = min(1.0, identity.trust_level + 0.02)

        # Store memorable exchanges (high-importance or long responses)
        if len(response) > 200 or identity.interaction_count <= 5:
            identity.memorable_exchanges.append({
                "query": query[:150],
                "response_preview": response[:200],
                "adapter": adapter,
                "timestamp": time.time(),
            })
            # Keep only last 10
            identity.memorable_exchanges = identity.memorable_exchanges[-10:]

        # Persist
        self._save(uid)

    def _extract_topics(self, query: str) -> List[str]:
        """Extract topic keywords from a query."""
        topic_signals = {
            "music": ["music", "mix", "master", "chord", "scale", "beat", "synth",
                      "eq", "compress", "reverb", "daw", "production"],
            "architecture": ["architecture", "system", "layer", "stack", "module",
                            "engine", "forge", "cocoon"],
            "identity": ["who am i", "who are you", "your name", "my name",
                         "identity", "remember me"],
            "philosophy": ["consciousness", "meaning", "philosophy", "ethics",
                          "moral", "purpose", "existence"],
            "creative": ["creative", "art", "design", "write", "story",
                        "imagination", "inspiration"],
            "technical": ["code", "python", "api", "deploy", "bug", "fix",
                         "build", "test", "debug"],
            "emotional": ["feel", "anxious", "happy", "sad", "frustrated",
                         "stuck", "overwhelmed", "grateful"],
        }

        lower = query.lower()
        found = []
        for topic, signals in topic_signals.items():
            if any(s in lower for s in signals):
                found.append(topic)
        return found

    def get_summary(self) -> Dict:
        """Return summary of all known identities."""
        return {
            uid: {
                "name": identity.display_name,
                "relationship": identity.relationship,
                "interactions": identity.interaction_count,
                "trust": round(identity.trust_level, 2),
                "last_seen": identity.last_seen,
                "permanent": identity.permanent,
            }
            for uid, identity in self.identities.items()
        }
