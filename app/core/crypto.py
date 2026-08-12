import base64
import os

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

from .config import settings


# Derive a 32-byte key from ENCRYPTION_KEY using PBKDF2
def _get_encryption_key() -> bytes:
    key_material = settings.ENCRYPTION_KEY.encode()
    # Fixed salt for determinism; store a unique salt per user in production.
    salt = b"tradelink_salt"
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=100000,
    )
    return kdf.derive(key_material)


def encrypt(text: str) -> str:
    """Encrypt a string using AES-256-GCM."""
    if not text:
        return text

    key = _get_encryption_key()
    aesgcm = AESGCM(key)
    iv = os.urandom(12)
    ciphertext = aesgcm.encrypt(iv, text.encode(), None)
    # Combine IV + ciphertext + tag (tag is included in ciphertext from AESGCM)
    combined = iv + ciphertext
    return base64.b64encode(combined).decode()


def decrypt(encrypted_text: str) -> str:
    """Decrypt a string using AES-256-GCM."""
    if not encrypted_text:
        return encrypted_text

    key = _get_encryption_key()
    aesgcm = AESGCM(key)
    data = base64.b64decode(encrypted_text)
    iv = data[:12]
    ciphertext = data[12:]
    plaintext = aesgcm.decrypt(iv, ciphertext, None)
    return plaintext.decode()
