import os
import json
import hmac
import hashlib
from typing import Any
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from dotenv import load_dotenv

load_dotenv()

ENC_KEY_HEX = os.getenv("ENC_KEY")
HMAC_KEY_HEX = os.getenv("HMAC_KEY")

if not ENC_KEY_HEX or len(ENC_KEY_HEX) != 64:
    raise RuntimeError("ENC_KEY must be set and be 32 bytes (64 hex chars)")

if not HMAC_KEY_HEX or len(HMAC_KEY_HEX) != 64:
    raise RuntimeError("HMAC_KEY must be set and be 32 bytes (64 hex chars)")

try:
    ENC_KEY = bytes.fromhex(ENC_KEY_HEX)
    HMAC_KEY = bytes.fromhex(HMAC_KEY_HEX)
except ValueError:
    raise RuntimeError("ENC_KEY or HMAC_KEY contain invalid hex data")

def encrypt_json(obj: dict) -> str:
    """
    Encrypts a dictionary using AES-GCM.
    Returns "iv_hex:ciphertext_hex".
    """
    aesgcm = AESGCM(ENC_KEY)
    iv = os.urandom(12)
    data = json.dumps(obj).encode("utf-8")
    ciphertext = aesgcm.encrypt(iv, data, None)
    return f"{iv.hex()}:{ciphertext.hex()}"

def decrypt_json(payload: str) -> dict:
    """
    Decrypts a "iv_hex:ciphertext_hex" string.
    Returns the original dictionary.
    """
    try:
        iv_hex, cipher_hex = payload.split(":")
        iv = bytes.fromhex(iv_hex)
        ciphertext = bytes.fromhex(cipher_hex)
        aesgcm = AESGCM(ENC_KEY)
        plaintext = aesgcm.decrypt(iv, ciphertext, None)
        return json.loads(plaintext.decode("utf-8"))
    except (ValueError, KeyError, json.JSONDecodeError) as e:
        raise ValueError(f"Decryption failed: {e}")

def hash_key(user_id: str, key: str) -> str:
    """
    Generates a secure HMAC-SHA256 hash for Redis keys.
    """
    msg = f"{user_id}::{key}".encode("utf-8")
    return hmac.new(HMAC_KEY, msg, hashlib.sha256).hexdigest()
