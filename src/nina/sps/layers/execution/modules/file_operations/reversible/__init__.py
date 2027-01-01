"""One-step local copy and rename plans. Never overwrite an existing file."""

from dataclasses import dataclass
import os
from pathlib import Path
import shutil


def signature(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("Choose a regular file.")
    s = path.stat()
    return s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns


def move(old, new):
    if os.name == "nt":
        old.rename(new)
    else:
        os.link(old, new)
        try:
            old.unlink()
        except OSError:
            new.unlink()
            raise


@dataclass(frozen=True)
class Change:
    kind: str
    source: Path
    destination: Path
    stamp: tuple

    @property
    def target(self):
        if self.kind == "Undo copy":
            return f"Remove Nina's copy at {self.source}"
        return f"{self.source} → {self.destination}"

    def apply(self):
        if signature(self.source) != self.stamp:
            raise ValueError("File changed. Review again.")
        if self.kind == "Undo copy":
            self.source.unlink()
            return None
        if self.destination.exists() or self.destination.is_symlink():
            raise ValueError("Destination already exists.")
        if self.kind == "Copy":
            with self.source.open("rb") as src, self.destination.open("xb") as dst:
                try:
                    shutil.copyfileobj(src, dst)
                    dst.flush()
                except OSError:
                    dst.close()
                    self.destination.unlink()
                    raise
        elif self.kind in ("Rename", "Undo rename"):
            move(self.source, self.destination)
        else:
            raise ValueError("Invalid file action.")
        if not self.kind.startswith("Undo"):
            return Change(
                "Undo " + self.kind.lower(),
                self.destination,
                self.source,
                signature(self.destination),
            )


def file_plan(kind, url, name):
    if kind not in ("Copy", "Rename") or not url.isLocalFile() or url.host():
        raise ValueError("Choose a local file.")
    source = Path(url.toLocalFile())
    stamp = signature(source)
    if not source.is_absolute() or (kind == "Copy" and stamp[2] > 64 * 1024**2):
        raise ValueError("Choose a local file up to 64 MiB to copy.")
    if (
        not name.strip()
        or name != name.strip()
        or name.endswith(".")
        or any(c in name for c in '/\\:*?"<>|')
        or not name.isprintable()
        or Path(name).is_reserved()
        or Path(name).suffix.lower() != source.suffix.lower()
    ):
        raise ValueError("Enter only a file name with the original extension.")
    return Change(kind, source, source.with_name(name), stamp)
