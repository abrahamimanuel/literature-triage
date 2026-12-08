"""Local PDF storage under data/pdfs."""

import os
import tempfile

from src.domain import PdfStore


class LocalPdfStore(PdfStore):
    """A PdfStore that writes files under a local folder. Implements UC-07."""

    def __init__(self, root: str = "data/pdfs") -> None:
        self._root = root

    def save(self, item_id: str, content: bytes) -> str:
        """Save PDF bytes for an item and return the file path. Implements UC-07."""
        os.makedirs(self._root, exist_ok=True)
        safe_id = item_id.replace("/", "_")
        path = os.path.join(self._root, f"{safe_id}.pdf")
        fd, temp_path = tempfile.mkstemp(dir=self._root, prefix=f"{safe_id}-", suffix=".tmp")
        try:
            with os.fdopen(fd, "wb") as file:
                file.write(content)
            os.replace(temp_path, path)
        except BaseException:
            if os.path.exists(temp_path):
                os.remove(temp_path)
            raise
        return path

    def delete(self, pdf_path: str) -> None:
        """Delete a stored PDF, ignoring a file that is already gone. Implements UC-06."""
        try:
            os.remove(pdf_path)
        except FileNotFoundError:
            pass
