"""Page-scoped PDF extraction and image region selection."""

from pathlib import Path

from PySide6.QtCore import QByteArray, QSize
from PySide6.QtGui import QImage
from PySide6.QtPdf import QPdfDocument

from .. import preview_image


def open_pdf(url):
    if not url.isLocalFile() or url.host():
        raise ValueError("Choose a local PDF.")
    path = Path(url.toLocalFile())
    if not path.is_file() or path.stat().st_size > 32 * 1024**2:
        raise ValueError("Choose a PDF up to 32 MiB.")
    doc = QPdfDocument(None)
    if doc.load(str(path)) != QPdfDocument.Error.None_ or not doc.pageCount():
        doc.close()
        raise ValueError("Cannot open this PDF. Check for encryption or damage.")
    return doc


def page_snapshot(doc, number):
    if not 1 <= number <= doc.pageCount():
        raise ValueError("Choose a valid page.")
    index = number - 1
    size = doc.pagePointSize(index)
    if size.isEmpty():
        raise ValueError("Invalid page size.")
    scale = 1280 / max(size.width(), size.height())
    image = doc.render(
        index, QSize(max(1, round(size.width() * scale)), max(1, round(size.height() * scale)))
    )
    text = doc.getAllText(index).text().strip()
    if len(text) > 32000:
        text = text[:32000] + "\n[Page text truncated]"
    return text, preview_image(image)


def crop(encoded, x, y, width, height):
    source = QImage.fromData(QByteArray.fromBase64(encoded.encode("ascii")))
    if source.isNull() or not (
        0 <= x < 1
        and 0 <= y < 1
        and width > 0
        and height > 0
        and x + width <= 1.000001
        and y + height <= 1.000001
    ):
        raise ValueError("Select a region inside the preview.")
    w, h = source.width(), source.height()
    if width * w < 3 or height * h < 3:
        raise ValueError("Select a larger area.")
    return preview_image(source.copy(int(x * w), int(y * h), int(width * w), int(height * h)))
