"""Build allowlisted actions. Only a direct UI confirmation executes a plan."""

import os
import sys
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QProcess, QUrl
from PySide6.QtGui import QDesktopServices


@dataclass(frozen=True)
class Plan:
    kind: str
    target: str


def plan(kind, value):
    if kind in ("Calculator", "Notepad"):
        if sys.platform != "win32":
            raise ValueError("This application requires Windows.")
        filename = {"Calculator": "calc.exe", "Notepad": "notepad.exe"}[kind]
        return Plan(kind, str(Path(os.environ["SystemRoot"]) / "System32" / filename))
    if kind == "Website":
        url = QUrl(value, QUrl.StrictMode)
        if (
            url.isValid()
            and url.scheme() == "https"
            and url.host()
            and not url.userInfo()
            and not any(c in value for c in ("@", "\\", "\n", "\r"))
        ):
            return Plan(kind, bytes(url.toEncoded()).decode("ascii"))
        raise ValueError("Enter a full HTTPS URL without credentials.")
    if kind == "Folder":
        url = QUrl(value)
        if url.isLocalFile() and not url.host():
            path = Path(url.toLocalFile()).resolve(strict=True)
            if path.is_dir():
                return Plan(kind, str(path))
    raise ValueError("Choose a supported action and local folder.")


def execute(action):
    if action.kind == "Website":
        return QDesktopServices.openUrl(QUrl(action.target))
    if action.kind == "Folder":
        return QDesktopServices.openUrl(QUrl.fromLocalFile(action.target))
    if action.kind in ("Calculator", "Notepad"):
        return QProcess.startDetached(action.target, [])[0]
    return False
