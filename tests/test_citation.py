"""Acceptance tests for citation export (TC-36 to TC-39, TC-53)."""

from dataclasses import replace
from datetime import datetime

import pytest

from src.domain import (
    BibtexExporter,
    CitationFormat,
    ReadingStatus,
    TriageEngine,
    UnverifiedMetadataError,
)

BIBTEX_ADAM = (
    "@misc{kingma2014adam,\n"
    "  title         = {Adam: A Method for Stochastic Optimization},\n"
    "  author        = {Kingma, Diederik P. and Ba, Jimmy},\n"
    "  year          = {2014},\n"
    "  eprint        = {1412.6980},\n"
    "  archivePrefix = {arXiv},\n"
    "  primaryClass  = {cs.LG},\n"
    "  url           = {https://arxiv.org/abs/1412.6980}\n"
    "}"
)

APA_ADAM = (
    "Kingma, D. P., & Ba, J. (2014). Adam: A Method for Stochastic Optimization "
    "(arXiv:1412.6980). arXiv. https://doi.org/10.48550/arXiv.1412.6980"
)


def test_tc36_bibtex_export(p_adam):
    """Verifies TC-36: BibTeX export matches the UC-09 example."""
    assert BibtexExporter().export(p_adam, CitationFormat.BIBTEX) == BIBTEX_ADAM


def test_tc37_apa_export(p_adam):
    """Verifies TC-37: APA export matches the UC-09 example."""
    assert BibtexExporter().export(p_adam, CitationFormat.APA) == APA_ADAM


def test_tc38_export_unverified_rejected(gateway, pdf_store, p_unverified):
    """Verifies TC-38: exporting an unverified paper raises UnverifiedMetadataError."""
    gateway.results = [p_unverified]
    engine = TriageEngine(gateway, pdf_store)
    engine.search_topic("Graph Neural Network")
    with pytest.raises(UnverifiedMetadataError) as exc_info:
        engine.export_citation("2612.00004", CitationFormat.BIBTEX)
    assert exc_info.value.missing_fields == ["authors"]


def test_tc39_export_archived_paper(gateway, pdf_store, p_low):
    """Verifies TC-39: export works for an archived paper."""
    gateway.results = [p_low]
    engine = TriageEngine(gateway, pdf_store)
    engine.search_topic("Graph Neural Network")
    assert engine.get_item("2612.00002").status is ReadingStatus.ARCHIVED
    expected = (
        "Park, E. (2026). Protein Folding with Transformers "
        "(arXiv:2612.00002). arXiv. https://doi.org/10.48550/arXiv.2612.00002"
    )
    assert engine.export_citation("2612.00002", CitationFormat.APA) == expected


def test_tc53_citation_key(p_adam):
    """Verifies TC-53: the citation key strips accents and non-letters."""
    z = replace(
        p_adam,
        authors=["José Müller"],
        title="Über-Graphs for Learning",
        published=datetime(2026, 1, 15),
    )
    assert BibtexExporter().citation_key(z) == "muller2026ubergraphs"
    assert BibtexExporter().citation_key(p_adam) == "kingma2014adam"
