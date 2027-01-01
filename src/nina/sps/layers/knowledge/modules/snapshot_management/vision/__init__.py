"""Create bounded local previews without persisting copies."""

from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice, Qt
from PySide6.QtGui import QImageReader


def preview_image(image):
    if image.isNull():
        raise ValueError("Cannot read the image or screen.")
    if max(image.width(), image.height()) > 1280:
        image = image.scaled(1280, 1280, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    buffer = QBuffer()
    buffer.open(QIODevice.WriteOnly)
    if not image.save(buffer, "JPEG", 85):
        raise ValueError("Image conversion failed.")
    return bytes(buffer.data().toBase64()).decode("ascii")


def read_snapshot(url):
    if not url.isLocalFile() or url.host():
        raise ValueError("Choose a local file.")
    path = Path(url.toLocalFile())
    if not path.is_file() or path.stat().st_size > 12 * 1024 * 1024:
        raise ValueError("Choose a local file up to 12 MiB.")
    extension = path.suffix.lower()
    if extension in (".txt", ".md", ".csv", ".py"):
        with path.open("rb") as file:
            data = file.read(32001)
        if len(data) > 32000 or not data.strip():
            raise ValueError("Choose non-empty UTF-8 text up to 32 KB.")
        return data.decode("utf-8-sig"), ""
    if extension not in (".png", ".jpg", ".jpeg"):
        raise ValueError("Choose PNG, JPEG or UTF-8 text.")
    reader = QImageReader(str(path))
    reader.setAutoTransform(True)
    size = reader.size()
    if not size.isValid() or size.width() * size.height() > 24000000:
        raise ValueError("Choose a readable image up to 24 megapixels.")
    return "", preview_image(reader.read())
