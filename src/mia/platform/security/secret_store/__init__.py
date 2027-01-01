"""Only native credential vaults are eligible. Never write a plaintext fallback."""
import sys
from fastapi import HTTPException

SERVICE = "Mia.ModelGateway"

def backend():
    if sys.platform == "win32":
        from keyring.backends.Windows import WinVaultKeyring as Vault
    elif sys.platform == "darwin":
        from keyring.backends.macOS import Keyring as Vault
    elif sys.platform.startswith("linux"):
        from keyring.backends.SecretService import Keyring as Vault
    else:
        raise RuntimeError()
    return Vault()

def vault(provider, action="get", value=None):
    try:
        store = backend()
        if action == "save":
            store.set_password(SERVICE, provider, value)
        elif action == "delete":
            store.delete_password(SERVICE, provider)
        else:
            return store.get_password(SERVICE, provider)
    except Exception:
        raise HTTPException(503, "Unlock or configure the system credential vault.") from None
