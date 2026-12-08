"""The ports the domain uses to reach arXiv and local PDF storage."""

import abc

from .paper import ArxivPaper


class ArxivGateway(abc.ABC):
    """What the domain needs from arXiv: search and PDF download. Implements UC-02 and UC-07."""

    @abc.abstractmethod
    def search(self, query: str, max_results: int) -> list[ArxivPaper]:
        """Return the most recent papers matching a query. Implements UC-02."""

    @abc.abstractmethod
    def download_pdf(self, paper: ArxivPaper) -> bytes:
        """Return the PDF bytes of a paper. Implements UC-07."""


class PdfStore(abc.ABC):
    """What the domain needs from local storage: save and delete a PDF. Implements UC-06 and UC-07."""

    @abc.abstractmethod
    def save(self, item_id: str, content: bytes) -> str:
        """Save PDF bytes for an item and return the file path. Implements UC-07."""

    @abc.abstractmethod
    def delete(self, pdf_path: str) -> None:
        """Delete a stored PDF. Implements UC-06."""
