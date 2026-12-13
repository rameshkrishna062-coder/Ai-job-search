import base64
import hashlib
import hmac
import json
import secrets
import time
from typing import Any, Optional

from app.config import settings


PBKDF2_ITERATIONS = 310_000
SESSION_COOKIE_NAME = "ramesh_job_session"


def hash_password(password: str) -> str:
    if len(password) < 8:
        raise ValueError("Password must be at least 8 characters.")
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt.hex()}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        algo, iters_str, salt_hex, expected_hex = stored_hash.strip().split("$", 3)
        if algo != "pbkdf2_sha256":
            return False
        iters = int(iters_str)
        salt = bytes.fromhex(salt_hex)
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iters)
        return hmac.compare_digest(dk.hex(), expected_hex)
    except Exception:
        return False


def _get_signing_key() -> bytes:
    key = settings.auth_secret_key.strip()
    if not key:
        if settings.is_production:
            raise RuntimeError("AUTH_SECRET_KEY must be set in production.")
        key = "dev-only-ephemeral-secret-key"
    return key.encode("utf-8")


def create_session_token(email: str) -> str:
    payload = {
        "sub": email.lower().strip(),
        "iat": int(time.time()),
        "exp": int(time.time()) + (settings.session_ttl_hours * 3600),
    }
    payload_b64 = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode("utf-8")).decode("ascii").rstrip("=")
    sig = hmac.new(_get_signing_key(), payload_b64.encode("ascii"), hashlib.sha256).digest()
    sig_b64 = base64.urlsafe_b64encode(sig).decode("ascii").rstrip("=")
    return f"{payload_b64}.{sig_b64}"


def verify_session_token(token: Optional[str]) -> Optional[dict[str, Any]]:
    if not token or "." not in token:
        return None
    try:
        payload_b64, sig_b64 = token.split(".", 1)
        expected_sig = hmac.new(_get_signing_key(), payload_b64.encode("ascii"), hashlib.sha256).digest()
        expected_b64 = base64.urlsafe_b64encode(expected_sig).decode("ascii").rstrip("=")
        if not hmac.compare_digest(sig_b64, expected_b64):
            return None
        padded = payload_b64 + "=" * (-len(payload_b64) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8"))
        if int(payload.get("exp", 0)) < int(time.time()):
            return None
        if payload.get("sub", "").lower() != settings.dashboard_admin_email.lower().strip():
            return None
        return payload
    except Exception:
        return None
