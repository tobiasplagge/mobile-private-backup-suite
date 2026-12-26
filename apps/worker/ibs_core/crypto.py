"""Authenticated encryption (ADR-0003). Only primitives from `cryptography`.

Blob format: MAGIC || salt(32) || chunk*; chunk = AES-256-GCM(plaintext[<=CHUNK]).
STREAM construction: key = HKDF(account_key, salt), nonce = counter(11) || final(1).
Truncated, reordered or swapped chunks fail authentication.
"""
import base64
import hashlib
import hmac
import os
from collections.abc import Iterator
from typing import BinaryIO

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey, X25519PublicKey
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

MAGIC = b"IBSB1"
SALT = 32
HEADER = len(MAGIC) + SALT
CHUNK = 1024 * 1024
TAG = 16


class CryptoError(Exception):
    """Data is damaged, manipulated or the key is wrong."""


def new_key() -> bytes:
    return os.urandom(32)


def derive(key: bytes, purpose: str, salt: bytes = b"") -> bytes:
    return HKDF(hashes.SHA256(), 32, salt or None, purpose.encode()).derive(key)


def name_for(account_key: bytes, plaintext_sha256: str) -> str:
    """Object name that does not reveal the plaintext hash."""
    return hmac.new(derive(account_key, "names"), plaintext_sha256.encode(), hashlib.sha256).hexdigest()


def seal(key: bytes, data: bytes, aad: str) -> bytes:
    nonce = os.urandom(12)
    return nonce + AESGCM(key).encrypt(nonce, data, aad.encode())


def unseal(key: bytes, blob: bytes, aad: str) -> bytes:
    try:
        return AESGCM(key).decrypt(blob[:12], blob[12:], aad.encode())
    except (InvalidTag, ValueError) as exc:
        raise CryptoError("authentication failed") from exc


def _nonce(index: int, final: bool) -> bytes:
    return index.to_bytes(11, "big") + (b"\x01" if final else b"\x00")


def _read_exact(source: BinaryIO, size: int) -> bytes:
    parts = []
    while size:
        part = source.read(size)
        if not part:
            break
        parts.append(part)
        size -= len(part)
    return b"".join(parts)


class Encrypted:
    def __init__(self, salt: str, sha256: str, cipher_sha256: str, size: int):
        self.salt, self.sha256, self.cipher_sha256, self.size = salt, sha256, cipher_sha256, size


def encrypt_stream(account_key: bytes, account_id: str, source: BinaryIO, target: BinaryIO) -> Encrypted:
    salt = os.urandom(SALT)
    header = MAGIC + salt
    aead = AESGCM(derive(account_key, "blob", salt))
    aad = header + account_id.encode()
    plain, cipher, size, index = hashlib.sha256(), hashlib.sha256(header), 0, 0
    target.write(header)
    current = _read_exact(source, CHUNK)
    while True:
        following = _read_exact(source, CHUNK) if len(current) == CHUNK else b""
        final = not following
        out = aead.encrypt(_nonce(index, final), current, aad)
        target.write(out)
        plain.update(current)
        cipher.update(out)
        size += len(current)
        if final:
            return Encrypted(salt.hex(), plain.hexdigest(), cipher.hexdigest(), size)
        current, index = following, index + 1


def decrypt_range(account_key: bytes, account_id: str, source: BinaryIO, salt: str,
                  start: int = 0, end: int | None = None) -> Iterator[bytes]:
    """Yield plaintext bytes [start, end). `salt` comes from the manifest and pins the blob."""
    header = source.read(HEADER)
    if header != MAGIC + bytes.fromhex(salt):
        raise CryptoError("blob does not match manifest")
    total = source.seek(0, os.SEEK_END) - HEADER
    chunks = -(-total // (CHUNK + TAG))
    size = total - chunks * TAG
    if chunks < 1 or size < 0:
        raise CryptoError("truncated blob")
    end = size if end is None else min(end, size)
    aead = AESGCM(derive(account_key, "blob", bytes.fromhex(salt)))
    aad = header + account_id.encode()
    # An empty range on an empty file still authenticates the single chunk.
    first = min(start // CHUNK, chunks - 1)
    last = max(first, min((end - 1) // CHUNK, chunks - 1))
    for index in range(first, last + 1):
        source.seek(HEADER + index * (CHUNK + TAG))
        try:
            data = aead.decrypt(_nonce(index, index == chunks - 1), source.read(CHUNK + TAG), aad)
        except (InvalidTag, ValueError) as exc:
            raise CryptoError("authentication failed") from exc
        low, high = max(start - index * CHUNK, 0), max(end - index * CHUNK, 0)
        yield data[low:high]


def new_recovery_pair() -> tuple[str, bytes]:
    """Return (recovery key for the user, public key kept on the NAS)."""
    private = X25519PrivateKey.generate()
    raw = private.private_bytes(serialization.Encoding.Raw, serialization.PrivateFormat.Raw,
                                serialization.NoEncryption())
    text = base64.b32encode(raw).decode().rstrip("=")
    return "-".join(text[i:i + 4] for i in range(0, len(text), 4)), _public(private)


def _public(private: X25519PrivateKey) -> bytes:
    return private.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)


def wrap_for_recovery(public: bytes, key: bytes, account_id: str) -> bytes:
    ephemeral = X25519PrivateKey.generate()
    shared = ephemeral.exchange(X25519PublicKey.from_public_bytes(public))
    return _public(ephemeral) + seal(derive(shared, "recovery"), key, account_id)


def unwrap_with_recovery(recovery_key: str, wrapped: bytes, account_id: str) -> bytes:
    text = recovery_key.replace("-", "").replace(" ", "").upper()
    try:
        private = X25519PrivateKey.from_private_bytes(base64.b32decode(text + "=" * (-len(text) % 8)))
        shared = private.exchange(X25519PublicKey.from_public_bytes(wrapped[:32]))
    except ValueError as exc:
        raise CryptoError("invalid recovery key") from exc
    return unseal(derive(shared, "recovery"), wrapped[32:], account_id)
