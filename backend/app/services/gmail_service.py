import base64
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
import json
import mimetypes
from pathlib import Path
from typing import Any, Optional

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build
from sqlalchemy.orm import Session

from app.config import settings
from app.database import SessionLocal
from app.models import SystemSetting
from app.services.portal_connections import decrypt_token_payload, encrypt_token_payload


GMAIL_SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.compose",
    "https://www.googleapis.com/auth/gmail.send",
]


def _get_client_config() -> Optional[dict[str, Any]]:
    raw = settings.gmail_client_secrets_json.strip()
    if raw:
        try:
            return json.loads(raw)
        except Exception:
            return None
    p = Path(settings.gmail_credentials_file)
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            return None
    return None


def has_client_secrets() -> bool:
    return _get_client_config() is not None


def _build_flow(*, state: Optional[str] = None) -> Flow:
    cfg = _get_client_config()
    if not cfg:
        raise FileNotFoundError(
            "Gmail OAuth client secrets are not configured. Set GMAIL_CLIENT_SECRETS_JSON or save "
            f"OAuth JSON to {settings.gmail_credentials_file}."
        )
    return Flow.from_client_config(
        cfg,
        scopes=GMAIL_SCOPES,
        state=state,
        redirect_uri=settings.effective_gmail_redirect_uri,
    )


def _save_gmail_token(creds: Credentials, db: Optional[Session] = None) -> None:
    token_json_str = creds.to_json()
    token_dict = json.loads(token_json_str)
    encrypted = encrypt_token_payload(token_dict)

    owns_db = db is None
    sess = db or SessionLocal()
    try:
        row = sess.query(SystemSetting).filter(SystemSetting.key == "gmail_encrypted_token").first()
        if not row:
            sess.add(SystemSetting(key="gmail_encrypted_token", value=encrypted, description="Encrypted Gmail OAuth2 token"))
        else:
            row.value = encrypted
        sess.commit()
    finally:
        if owns_db:
            sess.close()

    # Best-effort local mirror in development only (Cloud Run uses DB storage above)
    if not settings.is_production:
        try:
            token_path = Path(settings.gmail_token_file)
            token_path.parent.mkdir(parents=True, exist_ok=True)
            token_path.write_text(token_json_str, encoding="utf-8")
        except Exception:
            pass


def _load_gmail_credentials(db: Optional[Session] = None) -> Optional[Credentials]:
    owns_db = db is None
    sess = db or SessionLocal()
    try:
        row = sess.query(SystemSetting).filter(SystemSetting.key == "gmail_encrypted_token").first()
        if row and row.value:
            payload = decrypt_token_payload(row.value)
            if payload:
                return Credentials.from_authorized_user_info(payload, GMAIL_SCOPES)
    except Exception:
        pass
    finally:
        if owns_db:
            sess.close()

    token_path = Path(settings.gmail_token_file)
    if token_path.exists():
        try:
            return Credentials.from_authorized_user_file(str(token_path), GMAIL_SCOPES)
        except Exception:
            return None
    return None


def is_gmail_connected(db: Optional[Session] = None) -> bool:
    try:
        creds = _load_gmail_credentials(db)
        if not creds:
            return False
        if creds.valid:
            return True
        if creds.expired and creds.refresh_token:
            creds.refresh(Request())
            _save_gmail_token(creds, db)
            return True
    except Exception:
        return False
    return False


def get_gmail_status(db: Optional[Session] = None) -> dict[str, Any]:
    creds_present = has_client_secrets()
    connected = is_gmail_connected(db)
    account_email = None
    if connected:
        try:
            service = _get_gmail_service(db)
            prof = service.users().getProfile(userId="me").execute()
            account_email = prof.get("emailAddress")
        except Exception:
            pass

    try:
        redirect_uri = settings.effective_gmail_redirect_uri
        redirect_error = None
    except ValueError as exc:
        redirect_uri = settings.gmail_oauth_redirect_uri
        redirect_error = str(exc)

    setup_steps = (
        "1. Create OAuth 2.0 Web Client credentials in Google Cloud Console with redirect URI "
        f"{redirect_uri}. "
        + (
            "2. Store the JSON as Secret Manager / env GMAIL_CLIENT_SECRETS_JSON on Cloud Run. "
            if settings.is_production
            else f"2. Save the downloaded JSON file to {settings.gmail_credentials_file}. "
        )
        + "3. Click 'Connect Gmail' in Settings to authorize."
    )

    return {
        "client_secrets_present": creds_present,
        "client_secrets_source": "env_secret" if settings.gmail_client_secrets_json.strip() else ("local_file" if creds_present else "missing"),
        "client_secrets_path": settings.gmail_credentials_file,
        "connected": connected,
        "account_email": account_email,
        "redirect_uri": redirect_uri,
        "local_redirect_uri": settings.gmail_oauth_redirect_uri,
        "production_redirect_uri": (
            settings.gmail_oauth_redirect_uri_prod.strip()
            or (f"{settings.public_base_url.rstrip('/')}/api/gmail/oauth/callback" if settings.public_base_url.startswith("https://") else "Set PUBLIC_BASE_URL=https://... after Cloud Run deploy")
        ),
        "redirect_error": redirect_error,
        "setup_instructions": setup_steps if not creds_present else redirect_error,
    }


def start_gmail_oauth(db: Optional[Session] = None) -> str:
    flow = _build_flow()
    auth_url, state = flow.authorization_url(
        access_type="offline",
        include_granted_scopes="true",
        prompt="consent",
    )
    state_payload = json.dumps({
        "state": state,
        "code_verifier": getattr(flow, "code_verifier", None),
        "expires_at": (datetime.now(timezone.utc) + timedelta(minutes=10)).isoformat(),
    })
    owns_db = db is None
    sess = db or SessionLocal()
    try:
        row = sess.query(SystemSetting).filter(SystemSetting.key == "gmail_oauth_state").first()
        if not row:
            sess.add(SystemSetting(key="gmail_oauth_state", value=state_payload, description="Single-use Gmail OAuth2 CSRF state"))
        else:
            row.value = state_payload
        sess.commit()
    finally:
        if owns_db:
            sess.close()
    return auth_url


def finish_gmail_oauth(state: str, code: str, db: Optional[Session] = None) -> dict[str, Any]:
    flow = _build_flow(state=state)
    owns_db = db is None
    sess = db or SessionLocal()
    try:
        row = sess.query(SystemSetting).filter(SystemSetting.key == "gmail_oauth_state").first()
        if row and row.value:
            try:
                saved = json.loads(row.value)
                exp = datetime.fromisoformat(saved["expires_at"])
                if saved.get("state") == state and exp > datetime.now(timezone.utc) and saved.get("code_verifier"):
                    flow.code_verifier = saved["code_verifier"]
            except Exception:
                pass
            row.value = ""
            sess.commit()
        flow.fetch_token(code=code)
        _save_gmail_token(flow.credentials, sess)
        return get_gmail_status(sess)
    finally:
        if owns_db:
            sess.close()


def _get_gmail_service(db: Optional[Session] = None):
    creds = _load_gmail_credentials(db)
    if not creds:
        raise RuntimeError("Gmail is not connected. Authorize via Settings -> Gmail OAuth first.")
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
        _save_gmail_token(creds, db)
    if not creds.valid:
        raise RuntimeError("Gmail OAuth token is invalid or expired. Please reconnect Gmail OAuth.")
    return build("gmail", "v1", credentials=creds, cache_discovery=False)


def _decode_b64url(data: str) -> str:
    padded = data + "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(padded.encode("utf-8")).decode("utf-8", errors="replace")


def _extract_bodies(payload: dict[str, Any]) -> tuple[str, str]:
    html_parts: list[str] = []
    text_parts: list[str] = []

    def walk(part: dict[str, Any]) -> None:
        mime = part.get("mimeType", "")
        body_data = (part.get("body") or {}).get("data")
        if body_data:
            decoded = _decode_b64url(body_data)
            if mime == "text/html":
                html_parts.append(decoded)
            elif mime == "text/plain":
                text_parts.append(decoded)
        for sub in part.get("parts") or []:
            walk(sub)

    walk(payload)
    return "\n".join(html_parts), "\n".join(text_parts)


def fetch_job_alert_emails(query: str, max_results: int = 10, db: Optional[Session] = None) -> list[dict[str, Any]]:
    if not is_gmail_connected(db):
        return []
    service = _get_gmail_service(db)
    res = service.users().messages().list(userId="me", q=query, maxResults=max_results).execute()
    items = []
    for m in res.get("messages") or []:
        full = service.users().messages().get(userId="me", id=m["id"], format="full").execute()
        headers = {h["name"].lower(): h["value"] for h in (full.get("payload") or {}).get("headers", [])}
        html_body, text_body = _extract_bodies(full.get("payload") or {})
        items.append({
            "id": m["id"],
            "thread_id": full.get("threadId"),
            "subject": headers.get("subject", ""),
            "from": headers.get("from", ""),
            "date": headers.get("date", ""),
            "html_body": html_body,
            "text_body": text_body,
        })
    return items


def check_recruiter_replies(db: Optional[Session] = None) -> list[dict[str, Any]]:
    """Fetch recent inbox replies referencing UI/UX, Product Designer, or Ramesh's applications."""
    if not is_gmail_connected(db):
        return []
    return fetch_job_alert_emails(
        query='in:inbox -from:me (interview OR "UI/UX" OR "Product Designer" OR application) newer_than:14d',
        max_results=15,
        db=db,
    )


def _build_mime_message(
    to_email: str,
    subject: str,
    body: str,
    attachment_path: Optional[str] = None,
    attachment_bytes: Optional[bytes] = None,
    attachment_filename: Optional[str] = None,
) -> dict[str, str]:
    msg = EmailMessage()
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(body)

    if attachment_bytes and attachment_filename:
        ctype, _ = mimetypes.guess_type(attachment_filename)
        maintype, subtype = (ctype or "application/pdf").split("/", 1)
        msg.add_attachment(attachment_bytes, maintype=maintype, subtype=subtype, filename=attachment_filename)
    elif attachment_path:
        p = Path(attachment_path)
        if p.exists() and p.is_file():
            ctype, _ = mimetypes.guess_type(str(p))
            maintype, subtype = (ctype or "application/pdf").split("/", 1)
            msg.add_attachment(p.read_bytes(), maintype=maintype, subtype=subtype, filename=p.name)

    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode("utf-8")
    return {"raw": raw}


def create_gmail_draft(
    *,
    to_email: str,
    subject: str,
    body: str,
    attachment_path: Optional[str] = None,
    attachment_bytes: Optional[bytes] = None,
    attachment_filename: Optional[str] = None,
    db: Optional[Session] = None,
) -> str:
    if not to_email or "@" not in to_email:
        raise ValueError("A valid, verified recruiter/HR email address is required before creating a Gmail draft.")
    service = _get_gmail_service(db)
    mime = _build_mime_message(
        to_email=to_email,
        subject=subject,
        body=body,
        attachment_path=attachment_path,
        attachment_bytes=attachment_bytes,
        attachment_filename=attachment_filename,
    )
    draft = service.users().drafts().create(userId="me", body={"message": mime}).execute()
    return draft["id"]


def send_approved_gmail(
    *,
    to_email: str,
    subject: str,
    body: str,
    approval_confirmed: bool,
    gmail_draft_id: Optional[str] = None,
    attachment_path: Optional[str] = None,
    attachment_bytes: Optional[bytes] = None,
    attachment_filename: Optional[str] = None,
    db: Optional[Session] = None,
) -> str:
    if not approval_confirmed:
        raise PermissionError("Explicit user approval is required before sending any HR email.")
    if not to_email or "@" not in to_email:
        raise ValueError("Cannot send email without a verified recruiter/HR email address.")
    service = _get_gmail_service(db)
    if gmail_draft_id:
        try:
            sent = service.users().drafts().send(userId="me", body={"id": gmail_draft_id}).execute()
            return sent["id"]
        except Exception:
            pass
    mime = _build_mime_message(
        to_email=to_email,
        subject=subject,
        body=body,
        attachment_path=attachment_path,
        attachment_bytes=attachment_bytes,
        attachment_filename=attachment_filename,
    )
    sent = service.users().messages().send(userId="me", body=mime).execute()
    return sent["id"]
