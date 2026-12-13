import getpass
from app.services.auth_service import hash_password


if __name__ == "__main__":
    print("Generate PBKDF2-SHA256 password hash for DASHBOARD_PASSWORD_HASH")
    pw = getpass.getpass("Enter dashboard password (min 8 chars): ")
    pw2 = getpass.getpass("Confirm password: ")
    if pw != pw2:
        raise SystemExit("Passwords do not match.")
    print("\nAdd this to your secret manager / Cloud Run env (never commit to Git):\n")
    print(f"DASHBOARD_PASSWORD_HASH={hash_password(pw)}")
