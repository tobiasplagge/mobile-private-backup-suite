import io

import pytest
from ibs_core import crypto

KEY = crypto.new_key()
ACCOUNT = "account"


def encrypt(data: bytes) -> tuple[bytes, crypto.Encrypted]:
    out = io.BytesIO()
    result = crypto.encrypt_stream(KEY, ACCOUNT, io.BytesIO(data), out)
    return out.getvalue(), result


def decrypt(blob: bytes, salt: str, start: int = 0, end: int | None = None, key: bytes = KEY,
            account: str = ACCOUNT) -> bytes:
    return b"".join(crypto.decrypt_range(key, account, io.BytesIO(blob), salt, start, end))


@pytest.mark.parametrize("size", [0, 1, crypto.CHUNK - 1, crypto.CHUNK, 2 * crypto.CHUNK,
                                  2 * crypto.CHUNK + 5])
def test_roundtrip_and_ranges(size: int) -> None:
    data = (b"0123456789" * (size // 10 + 1))[:size]
    blob, result = encrypt(data)
    assert result.size == size
    assert decrypt(blob, result.salt) == data
    for start, end in [(0, 1), (crypto.CHUNK - 3, crypto.CHUNK + 3), (max(size - 4, 0), size)]:
        assert decrypt(blob, result.salt, start, end) == data[start:end]


def test_manipulation_is_detected() -> None:
    data = bytes(2 * crypto.CHUNK)
    blob, result = encrypt(data)
    step = crypto.CHUNK + crypto.TAG
    head, one, two = blob[:crypto.HEADER], blob[crypto.HEADER:][:step], blob[crypto.HEADER + step:]
    flipped = bytearray(blob)
    flipped[-1] ^= 1
    other_blob, _ = encrypt(data)
    for damaged in (head + one, head + two + one, bytes(flipped), blob[:-5], head, other_blob):
        with pytest.raises(crypto.CryptoError):
            decrypt(damaged, result.salt)
    with pytest.raises(crypto.CryptoError):
        decrypt(blob, result.salt, key=crypto.new_key())
    with pytest.raises(crypto.CryptoError):
        decrypt(blob, result.salt, account="other")


def test_recovery_wrapping() -> None:
    text, public = crypto.new_recovery_pair()
    wrapped = crypto.wrap_for_recovery(public, KEY, ACCOUNT)
    assert crypto.unwrap_with_recovery(text, wrapped, ACCOUNT) == KEY
    other, _ = crypto.new_recovery_pair()
    for bad in (other, "not a key"):
        with pytest.raises(crypto.CryptoError):
            crypto.unwrap_with_recovery(bad, wrapped, ACCOUNT)
