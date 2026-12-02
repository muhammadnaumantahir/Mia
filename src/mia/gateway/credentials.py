"""OS credential-store helpers; provider secrets never enter Mia's SQLite database."""

from __future__ import annotations


class CredentialStoreUnavailable(RuntimeError):
    """The operating-system credential store is unavailable."""


class CredentialStore:
    """Store provider keys in the current user's OS credential manager.

    On Windows, the recommended keyring backend uses Windows Credential
    Manager. Install the optional credentials extra before using this API.
    """

    SERVICE_NAME = "Mia"

    def __init__(self) -> None:
        try:
            import keyring
        except ImportError as exc:
            raise CredentialStoreUnavailable(
                'Install Mia with the "credentials" extra to use OS credential storage.'
            ) from exc
        self._keyring = keyring

    def _call(self, operation, *args):
        """Run a keyring call; a missing or locked backend is 'unavailable', not a crash."""
        try:
            return operation(*args)
        except self._keyring.errors.PasswordDeleteError:
            raise
        except self._keyring.errors.KeyringError as exc:
            raise CredentialStoreUnavailable(
                "No usable OS credential store is available on this system."
            ) from exc

    def set(self, provider_id: str, secret: str) -> None:
        provider = provider_id.strip().lower()
        if not provider or not secret:
            raise ValueError("provider_id and secret are required")
        self._call(self._keyring.set_password, self.SERVICE_NAME, provider, secret)

    def get(self, provider_id: str) -> str | None:
        provider = provider_id.strip().lower()
        if not provider:
            raise ValueError("provider_id is required")
        return self._call(self._keyring.get_password, self.SERVICE_NAME, provider)

    def delete(self, provider_id: str) -> None:
        provider = provider_id.strip().lower()
        if not provider:
            raise ValueError("provider_id is required")
        try:
            self._call(self._keyring.delete_password, self.SERVICE_NAME, provider)
        except self._keyring.errors.PasswordDeleteError:
            return
