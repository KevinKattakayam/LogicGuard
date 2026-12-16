"""Local token bootstrap with short-lived, server-side sessions.

This authenticates possession of a configured high-entropy token. It does not
establish a person's externally verified identity.
"""
from dataclasses import dataclass
from hashlib import sha256
from hmac import compare_digest
from secrets import token_urlsafe
from time import time

SESSION_SECONDS = 8 * 60 * 60


@dataclass(frozen=True)
class Principal:
    id: str
    role: str
    csrf: str
    expires_at: int


class SessionManager:
    def __init__(self, bootstrap_token: str):
        if len(bootstrap_token) < 32:
            raise ValueError('bootstrap token must contain at least 32 characters')
        self._token_digest = sha256(bootstrap_token.encode()).digest()
        self._sessions: dict[bytes, Principal] = {}
        self._failures: list[float] = []

    def login(self, supplied: str) -> tuple[str, Principal]:
        self._failures=[at for at in self._failures if time()-at<60]
        if len(self._failures)>=5:
            raise RuntimeError('login temporarily rate limited')
        if not compare_digest(self._token_digest, sha256(supplied.encode()).digest()):
            self._failures.append(time())
            raise PermissionError('invalid credentials')
        self._failures=[]
        session = token_urlsafe(32)
        principal = Principal('local-operator', 'operator', token_urlsafe(32), int(time()) + SESSION_SECONDS)
        self._sessions[sha256(session.encode()).digest()] = principal
        return session, principal

    def get(self, session: str | None) -> Principal | None:
        if not session:
            return None
        key = sha256(session.encode()).digest()
        principal = self._sessions.get(key)
        if principal and principal.expires_at > time():
            return principal
        self._sessions.pop(key, None)
        return None

    def logout(self, session: str | None) -> None:
        if session:
            self._sessions.pop(sha256(session.encode()).digest(), None)

    def expired(self) -> int:
        now = time()
        keys = [k for k, v in self._sessions.items() if v.expires_at <= now]
        for key in keys:
            del self._sessions[key]
        return len(keys)
