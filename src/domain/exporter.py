"""The citation export service."""

import unicodedata

from .enums import CitationFormat
from .exceptions import UnverifiedMetadataError
from .paper import ArxivPaper


def _key_part(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return "".join(char for char in decomposed if "a" <= char <= "z")


class BibtexExporter:
    """Builds BibTeX and APA citations. Implements UC-09."""

    def export(self, paper: ArxivPaper, citation_format: CitationFormat) -> str:
        """Export a citation in the chosen format, refusing unverified papers. Implements UC-09."""
        if not paper.metadata_verified:
            raise UnverifiedMetadataError(paper.missing_citation_fields())
        if citation_format is CitationFormat.BIBTEX:
            return self.to_bibtex(paper)
        return self.to_apa(paper)

    def to_bibtex(self, paper: ArxivPaper) -> str:
        """Build a BibTeX @misc entry. Implements BR-17."""
        lines = [f"@misc{{{self.citation_key(paper)},"]
        fields = [
            ("title", paper.title),
            ("author", " and ".join(self._bibtex_author(author) for author in paper.authors)),
            ("year", str(paper.published.year)),
            ("eprint", paper.arxiv_id),
            ("archivePrefix", "arXiv"),
            ("primaryClass", paper.primary_category),
            ("url", paper.abs_url),
        ]
        for index, (field, value) in enumerate(fields):
            comma = "," if index < len(fields) - 1 else ""
            lines.append(f"  {field:<13} = {{{value}}}{comma}")
        lines.append("}")
        return "\n".join(lines)

    def to_apa(self, paper: ArxivPaper) -> str:
        """Build an APA 7th edition reference. Implements BR-17."""
        authors = self._apa_authors(paper.authors)
        return (
            f"{authors} ({paper.published.year}). {paper.title} "
            f"(arXiv:{paper.arxiv_id}). arXiv. https://doi.org/10.48550/arXiv.{paper.arxiv_id}"
        )

    def citation_key(self, paper: ArxivPaper) -> str:
        """Build the BibTeX key from the first author, year, and first title word. Implements UC-09."""
        last_name = paper.authors[0].split()[-1]
        first_word = paper.title.split()[0]
        return f"{_key_part(last_name)}{paper.published.year}{_key_part(first_word)}"

    def _bibtex_author(self, full_name: str) -> str:
        parts = full_name.split()
        given = " ".join(parts[:-1])
        if not given:
            return parts[-1]
        return f"{parts[-1]}, {given}"

    def _apa_author(self, full_name: str) -> str:
        parts = full_name.split()
        last = parts[-1]
        given = parts[:-1]
        if not given:
            return last
        initials = " ".join(f"{word[0]}." for word in given)
        return f"{last}, {initials}"

    def _apa_authors(self, authors: list[str]) -> str:
        formatted = [self._apa_author(author) for author in authors]
        if len(formatted) == 1:
            return formatted[0]
        if len(formatted) == 2:
            return f"{formatted[0]}, & {formatted[1]}"
        if len(formatted) <= 20:
            return ", ".join(formatted[:-1]) + ", & " + formatted[-1]
        return ", ".join(formatted[:19]) + ", . . . " + formatted[-1]
