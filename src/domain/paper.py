"""The frozen value object for one version of an arXiv paper."""

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

_NEW_ID = re.compile(r"^\d{4}\.\d{4,5}$")
_OLD_ID = re.compile(r"^[A-Za-z][A-Za-z-]*/\d{7}$")


@dataclass(frozen=True)
class ArxivPaper:
    """One version of an arXiv paper's metadata. Implements UC-02."""

    arxiv_id: str
    version: int
    title: str
    authors: list[str]
    abstract: str
    primary_category: str
    published: Optional[datetime]
    updated: datetime
    abs_url: str
    pdf_url: str

    @property
    def metadata_verified(self) -> bool:
        """Whether every citation field passed. Implements BR-15."""
        return not self.missing_citation_fields()

    def normalized_title(self) -> str:
        """The title in lower case with whitespace collapsed, for duplicate checks. Implements BR-03."""
        return " ".join(self.title.split()).lower()

    def is_newer_than(self, other: "ArxivPaper") -> bool:
        """Whether this paper's updated timestamp is later than the other's. Implements BR-04."""
        return self.updated > other.updated

    def missing_citation_fields(self) -> list[str]:
        """The citation fields that are missing or invalid, in check order. Implements BR-15."""
        missing: list[str] = []
        if not (_NEW_ID.match(self.arxiv_id) or _OLD_ID.match(self.arxiv_id)):
            missing.append("arxiv_id")
        if not self.title.strip():
            missing.append("title")
        if not any(name.strip() for name in self.authors):
            missing.append("authors")
        if self.published is None:
            missing.append("published")
        if not (
            self.abs_url.startswith("https://arxiv.org/abs/")
            or self.abs_url.startswith("http://arxiv.org/abs/")
        ):
            missing.append("abs_url")
        return missing
