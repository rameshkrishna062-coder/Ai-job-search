import base64
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import secrets
from typing import Any, Optional
from urllib.parse import urlencode
import uuid

from cryptography.fernet import Fernet, InvalidToken
import httpx
from sqlalchemy.orm import Session

from app.config import BASE_DIR, settings
from app.models import MonitoringLog, PortalConnection, SystemSetting


CONNECTION_STATUSES = (
    "Not Connected",
    "Connecting",
    "Connected",
    "Permission Restricted",
    "Reconnection Required",
    "Disconnected",
    "Connection Error",
)

NAUKRI_BROWSER_LOGIN_URL = "https://www.naukri.com/nlogin/login"


def _get_fernet() -> Fernet:
    raw_key = settings.token_encryption_key.strip()
    if raw_key:
        try:
            return Fernet(raw_key.encode("utf-8"))
        except Exception:
            digest = hashlib.sha256(raw_key.encode("utf-8")).digest()
            return Fernet(base64.urlsafe_b64encode(digest))

    seed = settings.auth_secret_key.strip()
    if seed:
        digest = hashlib.sha256(f"token-enc:{seed}".encode("utf-8")).digest()
        return Fernet(base64.urlsafe_b64encode(digest))

    key_file = BASE_DIR / "secrets" / ".fernet.key"
    key_file.parent.mkdir(parents=True, exist_ok=True)
    if key_file.exists():
        k = key_file.read_bytes().strip()
    else:
        k = Fernet.generate_key()
        key_file.write_bytes(k)
    return Fernet(k)


def encrypt_token_payload(payload: dict[str, Any]) -> str:
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    return _get_fernet().encrypt(raw).decode("ascii")


def decrypt_token_payload(blob: Optional[str]) -> Optional[dict[str, Any]]:
    if not blob:
        return None
    try:
        dec = _get_fernet().decrypt(blob.encode("ascii"))
        return json.loads(dec.decode("utf-8"))
    except (InvalidToken, Exception):
        return None


def _default_linkedin_permissions() -> dict[str, str]:
    return {
        "linkedin_account_authentication": "Not Granted",
        "profile_access": "Not Granted",
        "public_job_post_discovery": "Restricted",
        "linkedin_messaging": "Restricted",
        "job_application_integrations": "Restricted",
    }


def _default_naukri_permissions() -> dict[str, str]:
    return {
        "official_job_seeker_oauth_api": "Unavailable (No Public API)",
        "browser_login_handoff": "Available (User-Controlled)",
        "gmail_job_alert_ingestion": "Available with Gmail OAuth",
        "automated_background_apply": "Restricted (Manual Handoff Only)",
    }


def _log_connection_event(db: Session, source: str, status: str, message: str) -> None:
    db.add(
        MonitoringLog(
            run_id=f"CONN-{uuid.uuid4().hex[:6].upper()}",
            source=source,
            trigger_type="connection",
            status=status,
            message=message,
        )
    )
    db.commit()


def ensure_portal_connections(db: Session) -> list[PortalConnection]:
    defaults = [
        {
            "portal_code": "linkedin",
            "display_name": "LinkedIn Account (Official OAuth 2.0)",
            "connection_status": "Not Connected",
            "auth_method": "Official LinkedIn OAuth 2.0 (No Plaintext Password)",
            "permissions": ["openid", "profile", "email"],
            "permission_details": _default_linkedin_permissions(),
            "limitations_note": (
                "Basic LinkedIn OAuth grants identity & profile verification only. It does NOT grant access to "
                "all job listings, arbitrary member posts, private profiles, or personal 1:1 DM sending. "
                "Restricted permissions are explicitly marked Restricted."
            ),
            "health_status": "standby",
        },
        {
            "portal_code": "naukri",
            "display_name": "Naukri Account Connection",
            "connection_status": "Not Connected",
            "auth_method": "User-Controlled Browser Handoff & Authorised Gmail Alerts (No Password Stored)",
            "permissions": ["browser_handoff", "gmail_job_alerts", "manual_apply_tracking"],
            "permission_details": _default_naukri_permissions(),
            "limitations_note": (
                "Naukri does not provide a public job-seeker OAuth or consumer auto-apply API. "
                "Never stores your Naukri password; opens a user-controlled login handoff in your browser "
                "and uses authorised Gmail Job Alert ingestion."
            ),
            "health_status": "standby",
        },
        {
            "portal_code": "company_careers",
            "display_name": "Company Career Websites & ATS Assistant",
            "connection_status": "Connected",
            "auth_method": "Public ATS Job Board APIs (Greenhouse / Lever / Ashby) + Assisted Form Prep",
            "permissions": ["vacancy_check", "field_extraction", "resume_prep", "permitted_ats_submit"],
            "permission_details": {
                "public_ats_boards": "Granted",
                "vacancy_status_check": "Granted",
                "assisted_form_prep": "Granted (Individual Approval Required)",
            },
            "limitations_note": (
                "Pauses automatically and requests your participation if CAPTCHA, OTP, login wall, or unsupported fields appear."
            ),
            "health_status": "standby",
        },
    ]

    out: list[PortalConnection] = []
    for item in defaults:
        row = db.query(PortalConnection).filter(PortalConnection.portal_code == item["portal_code"]).first()
        if not row:
            row = PortalConnection(
                portal_code=item["portal_code"],
                display_name=item["display_name"],
                connection_status=item["connection_status"],
                auth_method=item["auth_method"],
                permissions_json=json.dumps(item["permissions"]),
                permission_details_json=json.dumps(item["permission_details"]),
                limitations_note=item["limitations_note"],
                health_status=item["health_status"],
            )
            db.add(row)
            db.commit()
            db.refresh(row)
        out.append(row)
    return out


def _effective_redirect_uri(portal: str) -> str:
    if portal == "linkedin":
        return settings.effective_linkedin_redirect_uri
    return ""


def serialize_portal_connection(row: PortalConnection, db: Session | None = None) -> dict[str, Any]:
    status = row.connection_status
    if status not in CONNECTION_STATUSES:
        # Map legacy snake_case values cleanly
        legacy_map = {
            "not_connected": "Not Connected",
            "connected": "Connected",
            "limited_permissions": "Permission Restricted",
            "ready_standby": "Connected",
        }
        status = legacy_map.get(status, "Not Connected")

    now = datetime.now(timezone.utc)
    reconnection_required = False
    if row.token_expires_at:
        exp = row.token_expires_at if row.token_expires_at.tzinfo else row.token_expires_at.replace(tzinfo=timezone.utc)
        if exp <= now and status in ("Connected", "Permission Restricted"):
            status = "Reconnection Required"
            reconnection_required = True
            if db is not None:
                row.connection_status = "Reconnection Required"
                db.commit()

    perm_details = json.loads(row.permission_details_json or "{}")
    if not perm_details:
        perm_details = _default_linkedin_permissions() if row.portal_code == "linkedin" else _default_naukri_permissions()

    has_dm_permission = perm_details.get("linkedin_messaging") == "Granted"

    try:
        effective_redirect = _effective_redirect_uri(row.portal_code)
    except ValueError:
        effective_redirect = settings.linkedin_oauth_redirect_uri if row.portal_code == "linkedin" else ""

    return {
        "portal_code": row.portal_code,
        "display_name": row.display_name,
        "connection_status": status,
        "auth_method": row.auth_method,
        "account_label": row.account_label,
        "account_email": row.account_email,
        "permissions": json.loads(row.permissions_json or "[]"),
        "permission_details": perm_details,
        "dm_sending_permitted": has_dm_permission,
        "oauth_configured": bool(settings.linkedin_client_id and settings.linkedin_client_secret)
        if row.portal_code == "linkedin"
        else True,
        "redirect_uri": effective_redirect,
        "local_redirect_uri": settings.linkedin_oauth_redirect_uri if row.portal_code == "linkedin" else "",
        "production_redirect_uri": (
            (
                settings.linkedin_oauth_redirect_uri_prod.strip()
                or (
                    f"{settings.public_base_url.rstrip('/')}/api/connections/linkedin/oauth/callback"
                    if settings.public_base_url.startswith("https://")
                    else "Set PUBLIC_BASE_URL=https://... after Cloud Run deploy"
                )
            )
            if row.portal_code == "linkedin"
            else ""
        ),
        "token_present": bool(row.encrypted_token_blob),
        "token_expires_at": row.token_expires_at.isoformat() if row.token_expires_at else None,
        "reconnection_required": reconnection_required,
        "last_checked_at": row.last_checked_at.isoformat() if row.last_checked_at else None,
        "last_connected_at": row.last_connected_at.isoformat() if row.last_connected_at else None,
        "error_message": row.error_message,
        "limitations_note": row.limitations_note,
        "health_status": row.health_status,
        "browser_handoff_url": NAUKRI_BROWSER_LOGIN_URL if row.portal_code == "naukri" else None,
    }


def start_linkedin_oauth(db: Session) -> str:
    ensure_portal_connections(db)
    if not settings.linkedin_client_id.strip() or not settings.linkedin_client_secret.strip():
        raise ValueError(
            "LinkedIn Developer App credentials (LINKEDIN_CLIENT_ID / LINKEDIN_CLIENT_SECRET) are not configured on the server."
        )

    state = secrets.token_urlsafe(24)
    exp = (datetime.now(timezone.utc) + timedelta(minutes=10)).isoformat()
    state_obj = json.dumps({"state": state, "expires_at": exp})

    row_set = db.query(SystemSetting).filter(SystemSetting.key == "linkedin_oauth_state").first()
    if not row_set:
        db.add(SystemSetting(key="linkedin_oauth_state", value=state_obj, description="Single-use LinkedIn OAuth CSRF state"))
    else:
        row_set.value = state_obj

    conn = db.query(PortalConnection).filter(PortalConnection.portal_code == "linkedin").first()
    if conn:
        conn.connection_status = "Connecting"
        conn.error_message = None
        conn.last_checked_at = datetime.now(timezone.utc)
    db.commit()

    params = urlencode({
        "response_type": "code",
        "client_id": settings.linkedin_client_id.strip(),
        "redirect_uri": _effective_redirect_uri("linkedin"),
        "state": state,
        "scope": "openid profile email",
    })
    _log_connection_event(db, "LinkedIn", "success", "Started official LinkedIn OAuth 2.0 flow.")
    return f"https://www.linkedin.com/oauth/v2/authorization?{params}"


async def finish_linkedin_oauth(
    db: Session,
    *,
    state: str,
    code: Optional[str] = None,
    error: Optional[str] = None,
    error_description: Optional[str] = None,
    mock_transport: Any = None,
) -> dict[str, Any]:
    ensure_portal_connections(db)
    conn = db.query(PortalConnection).filter(PortalConnection.portal_code == "linkedin").first()
    now = datetime.now(timezone.utc)

    # Validate single-use CSRF state
    state_row = db.query(SystemSetting).filter(SystemSetting.key == "linkedin_oauth_state").first()
    valid_state = False
    if state_row and state_row.value:
        try:
            saved = json.loads(state_row.value)
            exp = datetime.fromisoformat(saved["expires_at"])
            if secrets.compare_digest(saved.get("state", ""), state or "") and exp > now:
                valid_state = True
        except Exception:
            valid_state = False
        # Single-use: consume state immediately
        state_row.value = ""
        db.commit()

    if not valid_state:
        if conn:
            conn.connection_status = "Connection Error"
            conn.error_message = "Invalid or expired OAuth state parameter."
            conn.last_checked_at = now
            db.commit()
        _log_connection_event(db, "LinkedIn", "failed", "LinkedIn OAuth rejected: invalid or expired state.")
        raise ValueError("Invalid or expired LinkedIn OAuth state.")

    if error or not code:
        msg = f"LinkedIn OAuth denied/failed: {error or 'missing code'} {error_description or ''}".strip()
        if conn:
            conn.connection_status = "Connection Error"
            conn.error_message = msg
            conn.last_checked_at = now
            db.commit()
        _log_connection_event(db, "LinkedIn", "failed", msg)
        raise ValueError(msg)

    try:
        async with httpx.AsyncClient(timeout=15.0, transport=mock_transport) as client:
            resp = await client.post(
                "https://www.linkedin.com/oauth/v2/accessToken",
                data={
                    "grant_type": "authorization_code",
                    "code": code,
                    "redirect_uri": _effective_redirect_uri("linkedin"),
                    "client_id": settings.linkedin_client_id.strip() or "mock-client-id",
                    "client_secret": settings.linkedin_client_secret.strip() or "mock-client-secret",
                },
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            )
            resp.raise_for_status()
            tok = resp.json()

            profile_resp = await client.get(
                "https://api.linkedin.com/v2/userinfo",
                headers={"Authorization": f"Bearer {tok.get('access_token')}"},
            )
            account_name = None
            account_email = None
            if profile_resp.status_code == 200:
                info = profile_resp.json()
                account_name = info.get("name") or f"{info.get('given_name', '')} {info.get('family_name', '')}".strip() or None
                account_email = info.get("email")
    except Exception as exc:
        if conn:
            conn.connection_status = "Connection Error"
            conn.error_message = str(exc)
            conn.last_checked_at = now
            db.commit()
        _log_connection_event(db, "LinkedIn", "failed", f"LinkedIn OAuth token exchange failed: {exc}")
        raise ValueError(f"LinkedIn token exchange failed: {exc}")

    scopes = [s.strip() for s in str(tok.get("scope", "openid profile email")).replace(",", " ").split() if s.strip()]
    has_auth = "openid" in scopes or bool(tok.get("access_token"))
    has_profile = "profile" in scopes or "r_liteprofile" in scopes or bool(account_name)
    has_messaging = "messages" in scopes or "w_member_social" in scopes
    has_job_apply = "r_jobs_apply" in scopes

    perm_details = {
        "linkedin_account_authentication": "Granted" if has_auth else "Not Granted",
        "profile_access": "Granted" if has_profile else "Not Granted",
        "public_job_post_discovery": "Restricted",
        "linkedin_messaging": "Granted" if has_messaging else "Restricted",
        "job_application_integrations": "Granted" if has_job_apply else "Restricted",
    }

    expires_in = int(tok.get("expires_in") or 5184000)  # LinkedIn default ~60 days
    expires_at = now + timedelta(seconds=expires_in)

    # Encrypt access token at rest inside DB (never plaintext!)
    encrypted_blob = encrypt_token_payload(tok)

    overall_status = "Connected" if (has_messaging and has_job_apply) else "Permission Restricted"
    if conn:
        conn.connection_status = overall_status
        conn.account_label = account_name or "LinkedIn Account"
        conn.account_email = account_email
        conn.permissions_json = json.dumps(scopes)
        conn.permission_details_json = json.dumps(perm_details)
        conn.encrypted_token_blob = encrypted_blob
        conn.token_expires_at = expires_at
        conn.last_connected_at = now
        conn.last_checked_at = now
        conn.error_message = None
        conn.health_status = "healthy"
        db.commit()
        db.refresh(conn)

    _log_connection_event(
        db,
        "LinkedIn",
        "success",
        f"LinkedIn OAuth verified ({account_email or account_name or 'Authorized'}). Status: {overall_status}.",
    )
    return serialize_portal_connection(conn, db)


async def disconnect_linkedin(db: Session, mock_transport: Any = None) -> dict[str, Any]:
    ensure_portal_connections(db)
    conn = db.query(PortalConnection).filter(PortalConnection.portal_code == "linkedin").first()
    now = datetime.now(timezone.utc)
    revoked_remote = False

    if conn and conn.encrypted_token_blob:
        tok = decrypt_token_payload(conn.encrypted_token_blob)
        if tok and tok.get("access_token") and settings.linkedin_client_id and settings.linkedin_client_secret:
            try:
                async with httpx.AsyncClient(timeout=8.0, transport=mock_transport) as client:
                    r = await client.post(
                        "https://www.linkedin.com/oauth/v2/revoke",
                        data={
                            "client_id": settings.linkedin_client_id.strip(),
                            "client_secret": settings.linkedin_client_secret.strip(),
                            "token": tok["access_token"],
                        },
                        headers={"Content-Type": "application/x-www-form-urlencoded"},
                    )
                    revoked_remote = r.status_code < 400
            except Exception:
                pass

    legacy_file = Path(settings.linkedin_token_file)
    if legacy_file.exists():
        legacy_file.unlink(missing_ok=True)

    if conn:
        conn.connection_status = "Disconnected"
        conn.account_label = None
        conn.account_email = None
        conn.encrypted_token_blob = None
        conn.token_expires_at = None
        conn.permission_details_json = json.dumps(_default_linkedin_permissions())
        conn.error_message = None
        conn.health_status = "disconnected"
        conn.last_checked_at = now
        db.commit()
        db.refresh(conn)

    _log_connection_event(
        db,
        "LinkedIn",
        "success",
        f"LinkedIn account disconnected and encrypted tokens cleared (remote_revoked={revoked_remote}).",
    )
    return serialize_portal_connection(conn, db)


def start_naukri_browser_handoff(db: Session) -> dict[str, Any]:
    ensure_portal_connections(db)
    conn = db.query(PortalConnection).filter(PortalConnection.portal_code == "naukri").first()
    now = datetime.now(timezone.utc)
    if conn:
        conn.connection_status = "Connecting"
        conn.last_checked_at = now
        conn.error_message = None
        db.commit()
        db.refresh(conn)
    _log_connection_event(
        db,
        "Naukri",
        "success",
        "Opened user-controlled Naukri browser login handoff (no password stored or automated login).",
    )
    return {
        "login_url": NAUKRI_BROWSER_LOGIN_URL,
        "connection": serialize_portal_connection(conn, db),
    }


def confirm_naukri_handoff(
    db: Session,
    *,
    account_label: Optional[str] = None,
    account_email: Optional[str] = None,
    api_token: Optional[str] = None,
) -> dict[str, Any]:
    ensure_portal_connections(db)
    conn = db.query(PortalConnection).filter(PortalConnection.portal_code == "naukri").first()
    now = datetime.now(timezone.utc)
    if not conn:
        raise ValueError("Naukri connection record missing.")

    has_partner_token = bool(api_token and api_token.strip())
    if has_partner_token:
        conn.encrypted_token_blob = encrypt_token_payload({"api_token": api_token.strip()})
        conn.connection_status = "Connected"
        conn.permissions_json = json.dumps(["partner_api_token", "job_alert_ingestion", "application_tracking"])
        conn.permission_details_json = json.dumps({
            "official_partner_token": "Granted",
            "browser_login_handoff": "Available",
            "gmail_job_alert_ingestion": "Available with Gmail OAuth",
        })
    else:
        conn.connection_status = "Permission Restricted"
        conn.permissions_json = json.dumps(["browser_handoff", "gmail_job_alerts", "manual_apply_tracking"])
        conn.permission_details_json = json.dumps({
            **_default_naukri_permissions(),
            "browser_login_handoff": "User Session Confirmed",
        })

    conn.account_label = (account_label or "").strip() or "Naukri Browser Session (User-Controlled)"
    conn.account_email = (account_email or "").strip() or None
    conn.health_status = "standby"
    conn.error_message = None
    conn.last_connected_at = now
    conn.last_checked_at = now
    db.commit()
    db.refresh(conn)

    _log_connection_event(
        db,
        "Naukri",
        "success",
        f"Naukri connection verified ({conn.connection_status}; email={conn.account_email or 'not provided'}).",
    )
    return serialize_portal_connection(conn, db)


def disconnect_naukri(db: Session) -> dict[str, Any]:
    ensure_portal_connections(db)
    conn = db.query(PortalConnection).filter(PortalConnection.portal_code == "naukri").first()
    now = datetime.now(timezone.utc)
    if conn:
        conn.connection_status = "Disconnected"
        conn.account_label = None
        conn.account_email = None
        conn.encrypted_token_blob = None
        conn.token_expires_at = None
        conn.permission_details_json = json.dumps(_default_naukri_permissions())
        conn.error_message = None
        conn.health_status = "disconnected"
        conn.last_checked_at = now
        db.commit()
        db.refresh(conn)
    _log_connection_event(db, "Naukri", "success", "Naukri connection disconnected and cleared.")
    return serialize_portal_connection(conn, db)
