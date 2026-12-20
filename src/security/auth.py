from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import threading
import time
from pathlib import Path

from storage.local import locked_path, read_json, write_json


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


ROLES = ("admin", "user")
MAX_FAILURES = 5
LOCKOUT_SECONDS = 15 * 60

# Failed logins per account, kept in memory: a restart clears the counters,
# which only shortens a lockout.
_failures: dict[str, list[float]] = {}
_failures_lock = threading.Lock()


class AuthService:
    """Local password store and short-lived HS256 bearer tokens.

    The first account created becomes the administrator. Afterwards, accounts
    are created by an administrator unless open registration is enabled.
    Roles and deactivation are read from the store on every request, so a
    change applies at once to existing sessions.
    """

    def __init__(self, users_path: str | Path, secret: str, token_ttl_seconds: int = 86400) -> None:
        self.users_path = Path(users_path)
        self.secret = secret.encode("utf-8")
        self.token_ttl_seconds = token_ttl_seconds

    def _users(self) -> dict:
        value = read_json(self.users_path, {})
        return value if isinstance(value, dict) else {}

    @staticmethod
    def _password_hash(password: str, salt: bytes) -> bytes:
        return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 310_000)

    def has_users(self) -> bool:
        return bool(self._users())

    def register(self, username: str, password: str, role: str | None = None) -> str:
        """Create an account; returns its role (the first account is admin)."""
        username = username.strip().casefold()
        if not 3 <= len(username) <= 80 or not username.replace("_", "").replace("-", "").isalnum():
            raise ValueError("Nom d’utilisateur invalide.")
        _check_password(password)
        if role is not None and role not in ROLES:
            raise ValueError("Rôle inconnu.")
        with locked_path(self.users_path):
            users = self._users()
            if username in users:
                raise ValueError("Ce nom d’utilisateur existe déjà.")
            assigned_role = "admin" if not users else (role or "user")
            salt = secrets.token_bytes(16)
            users[username] = {"salt": _b64(salt), "password_hash": _b64(self._password_hash(password, salt)),
                               "role": assigned_role, "disabled": False, "created_at": int(time.time())}
            write_json(self.users_path, users)
            return assigned_role

    def list_users(self) -> list[dict]:
        return [{"username": name, "role": record.get("role", "user"), "disabled": bool(record.get("disabled")),
                 "created_at": record.get("created_at")} for name, record in sorted(self._users().items())]

    def update_user(self, username: str, *, role: str | None = None, disabled: bool | None = None,
                    password: str | None = None, acting: str = "") -> dict:
        if role is not None and role not in ROLES:
            raise ValueError("Rôle inconnu.")
        if password is not None:
            _check_password(password)
        with locked_path(self.users_path):
            users = self._users()
            record = users.get(username)
            if record is None:
                raise KeyError(username)
            new_role = role or record.get("role", "user")
            new_disabled = record.get("disabled", False) if disabled is None else disabled
            if record.get("role") == "admin" and (new_role != "admin" or new_disabled):
                active_admins = [n for n, r in users.items() if r.get("role") == "admin" and not r.get("disabled")]
                if active_admins == [username]:
                    raise ValueError("Il faut garder au moins un administrateur actif.")
            if username == acting and new_disabled:
                raise ValueError("Un administrateur ne peut pas désactiver son propre compte.")
            record["role"], record["disabled"] = new_role, bool(new_disabled)
            if password is not None:
                salt = secrets.token_bytes(16)
                record["salt"], record["password_hash"] = _b64(salt), _b64(self._password_hash(password, salt))
            write_json(self.users_path, users)
            result = {"username": username, "role": record["role"], "disabled": record["disabled"]}
        with _failures_lock:
            _failures.pop(username, None)
        return result

    def role(self, username: str) -> str:
        return self._users().get(username, {}).get("role", "user")

    def login(self, username: str, password: str) -> str:
        username = username.strip().casefold()
        now_f = time.time()
        with _failures_lock:
            recent = [t for t in _failures.get(username, []) if now_f - t < LOCKOUT_SECONDS]
            _failures[username] = recent
        if len(recent) >= MAX_FAILURES:
            raise PermissionError("Trop de tentatives : compte bloqué 15 minutes.")
        record = self._users().get(username)
        valid = False
        if record:
            salt = base64.urlsafe_b64decode(record["salt"] + "==")
            expected = base64.urlsafe_b64decode(record["password_hash"] + "==")
            valid = hmac.compare_digest(self._password_hash(password, salt), expected)
        if not valid:
            with _failures_lock:
                _failures.setdefault(username, []).append(now_f)
            raise ValueError("Identifiants incorrects.")
        if record.get("disabled"):
            raise PermissionError("Ce compte est désactivé.")
        with _failures_lock:
            _failures.pop(username, None)
        now = int(time.time())
        header = _b64(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
        body = _b64(json.dumps({"sub": username, "role": record.get("role", "user"), "iat": now, "exp": now + self.token_ttl_seconds}, separators=(",", ":")).encode())
        signing = f"{header}.{body}".encode()
        signature = _b64(hmac.new(self.secret, signing, hashlib.sha256).digest())
        return f"{header}.{body}.{signature}"

    def verify(self, token: str) -> str:
        try:
            header, body, signature = token.split(".")
            signing = f"{header}.{body}".encode()
            expected = _b64(hmac.new(self.secret, signing, hashlib.sha256).digest())
            if not hmac.compare_digest(signature, expected):
                raise ValueError
            payload = json.loads(base64.urlsafe_b64decode(body + "=="))
            record = self._users().get(payload["sub"])
            if int(payload["exp"]) <= int(time.time()) or not record or record.get("disabled"):
                raise ValueError
            return str(payload["sub"])
        except (ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
            raise ValueError("Session invalide ou expirée.") from exc


def _check_password(password: str) -> None:
    if len(password) < 12 or len(password) > 256:
        raise ValueError("Le mot de passe doit contenir entre 12 et 256 caractères.")
