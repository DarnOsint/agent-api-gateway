"""Authentication manager for API key lifecycle management."""

from __future__ import annotations

import hashlib
import secrets
import time
from dataclasses import dataclass, field
from threading import Lock
from typing import Optional


@dataclass
class APIKey:
    """Represents a registered API key."""

    key_id: str
    key_hash: str
    name: str
    created_at: float
    expires_at: Optional[float] = None
    scopes: list[str] = field(default_factory=lambda: ["*"])
    revoked: bool = False
    metadata: dict = field(default_factory=dict)


class AuthManager:
    """Manages API key creation, validation, and revocation.

    Thread-safe API key store with support for scopes, expiration,
    and metadata.
    """

    def __init__(self) -> None:
        self._keys: dict[str, APIKey] = {}
        self._hash_to_id: dict[str, str] = {}
        self._lock = Lock()

    @staticmethod
    def _hash_key(raw_key: str) -> str:
        return hashlib.sha256(raw_key.encode()).hexdigest()

    def create_api_key(
        self,
        name: str,
        scopes: Optional[list[str]] = None,
        expires_in: Optional[float] = None,
        metadata: Optional[dict] = None,
    ) -> tuple[str, str]:
        """Create a new API key.

        Args:
            name: Human-readable name for the key.
            scopes: List of permission scopes (default: ["*"]).
            expires_in: Seconds until expiration (None = never).
            metadata: Arbitrary metadata dict.

        Returns:
            Tuple of (key_id, raw_key). The raw key is shown only once.
        """
        raw_key = f"agw_{secrets.token_urlsafe(32)}"
        key_hash = self._hash_key(raw_key)
        key_id = secrets.token_hex(8)
        now = time.time()

        api_key = APIKey(
            key_id=key_id,
            key_hash=key_hash,
            name=name,
            created_at=now,
            expires_at=now + expires_in if expires_in else None,
            scopes=scopes or ["*"],
            metadata=metadata or {},
        )

        with self._lock:
            self._keys[key_id] = api_key
            self._hash_to_id[key_hash] = key_id

        return key_id, raw_key

    def validate_key(
        self, raw_key: str, required_scope: Optional[str] = None
    ) -> tuple[bool, Optional[str], Optional[str]]:
        """Validate an API key.

        Args:
            raw_key: The raw API key string.
            required_scope: Optional scope that must be present.

        Returns:
            Tuple of (is_valid, key_id_or_none, error_message_or_none).
        """
        key_hash = self._hash_key(raw_key)

        with self._lock:
            key_id = self._hash_to_id.get(key_hash)
            if key_id is None:
                return False, None, "invalid key"

            api_key = self._keys[key_id]

            if api_key.revoked:
                return False, key_id, "key has been revoked"

            if api_key.expires_at and time.time() > api_key.expires_at:
                return False, key_id, "key has expired"

            if required_scope and required_scope not in api_key.scopes:
                if "*" not in api_key.scopes:
                    return False, key_id, f"missing scope: {required_scope}"

        return True, key_id, None

    def revoke_key(self, key_id: str) -> bool:
        """Revoke an API key by its ID.

        Returns:
            True if the key was found and revoked, False otherwise.
        """
        with self._lock:
            if key_id not in self._keys:
                return False
            self._keys[key_id].revoked = True
            return True

    def list_keys(self, include_revoked: bool = False) -> list[dict]:
        """List all API keys (without exposing hashes).

        Args:
            include_revoked: Whether to include revoked keys.

        Returns:
            List of key info dicts.
        """
        with self._lock:
            results = []
            for api_key in self._keys.values():
                if not include_revoked and api_key.revoked:
                    continue
                results.append(
                    {
                        "key_id": api_key.key_id,
                        "name": api_key.name,
                        "created_at": api_key.created_at,
                        "expires_at": api_key.expires_at,
                        "scopes": api_key.scopes,
                        "revoked": api_key.revoked,
                        "metadata": api_key.metadata,
                    }
                )
            return results
