"""In-memory fakes for the two domain ports, used by every test."""

from src.domain import ArxivGateway, ArxivPaper, ArxivUnavailableError, PdfStore


class FakeArxivGateway(ArxivGateway):
    """A gateway that serves canned results and records its calls."""

    def __init__(self) -> None:
        self.results: list[ArxivPaper] = []
        self.search_calls = 0
        self.download_calls = 0
        self.fail_search = False
        self.fail_download = False

    def search(self, query: str, max_results: int) -> list[ArxivPaper]:
        self.search_calls += 1
        if self.fail_search:
            raise ArxivUnavailableError("arXiv could not be reached.")
        return self.results

    def download_pdf(self, paper: ArxivPaper) -> bytes:
        self.download_calls += 1
        if self.fail_download:
            raise ArxivUnavailableError("arXiv could not be reached.")
        return f"PDF:{paper.arxiv_id}v{paper.version}".encode()


class InMemoryPdfStore(PdfStore):
    """A PDF store that keeps files in a dict."""

    def __init__(self) -> None:
        self.files: dict[str, bytes] = {}
        self.fail_delete = False

    def save(self, item_id: str, content: bytes) -> str:
        path = f"mem/{item_id}.pdf"
        self.files[path] = content
        return path

    def delete(self, pdf_path: str) -> None:
        if self.fail_delete:
            raise PermissionError(f"Cannot delete '{pdf_path}'.")
        self.files.pop(pdf_path, None)
