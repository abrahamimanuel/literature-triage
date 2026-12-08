"""Acceptance tests for newer versions and metadata details (TC-46 to TC-50)."""

from dataclasses import replace
from datetime import datetime

from src.domain import ArxivPaper, CitationFormat, ReadingStatus, TriageEngine


def test_tc46_archived_new_version_not_flagged(gateway, pdf_store, p_gnn_v1, p_gnn_v2, d1):
    """Verifies TC-46: an archived paper gets new metadata without the flag."""
    gateway.results = [p_gnn_v1]
    engine = TriageEngine(gateway, pdf_store)
    engine.search_topic("Graph Neural Network")
    engine.add_to_queue("2612.00001")
    engine.download_pdf("2612.00001", d1)
    engine.archive("2612.00001")
    gateway.results = [p_gnn_v2]
    summary = engine.refresh_topic("graph neural network")
    assert summary.updated_count == 1
    a = engine.get_item("2612.00001")
    assert a.paper.version == 2
    assert a.new_version_available is False
    assert a.status is ReadingStatus.ARCHIVED


def test_tc47_redownload_new_version_downloaded(gateway, pdf_store, p_gnn_v1, p_gnn_v2, d1):
    """Verifies TC-47: a downloaded paper can re-download a new version."""
    gateway.results = [p_gnn_v1]
    engine = TriageEngine(gateway, pdf_store)
    engine.search_topic("Graph Neural Network")
    engine.add_to_queue("2612.00001")
    engine.download_pdf("2612.00001", d1)
    gateway.results = [p_gnn_v2]
    engine.refresh_topic("graph neural network")
    engine.download_pdf("2612.00001", d1)
    a = engine.get_item("2612.00001")
    assert a.status is ReadingStatus.DOWNLOADED
    assert a.new_version_available is False
    assert pdf_store.files["mem/2612.00001.pdf"] == b"PDF:2612.00001v2"
    assert engine.get_topic("graph neural network").remaining_downloads(d1) == 8


def test_tc48_missing_citation_fields(p_adam):
    """Verifies TC-48: missing_citation_fields checks every field in order."""
    x = ArxivPaper(
        arxiv_id="not-an-id",
        version=1,
        title="   ",
        authors=["  "],
        abstract="abstract",
        primary_category="cs.LG",
        published=None,
        updated=datetime(2026, 11, 1),
        abs_url="ftp://example.org/x",
        pdf_url="https://arxiv.org/pdf/not-an-id",
    )
    assert x.missing_citation_fields() == ["arxiv_id", "title", "authors", "published", "abs_url"]
    assert x.metadata_verified is False
    y = replace(p_adam, arxiv_id="hep-th/9901001", abs_url="http://arxiv.org/abs/hep-th/9901001")
    assert y.missing_citation_fields() == []
    assert y.metadata_verified is True


def test_tc49_unverified_becomes_verified_after_update(gateway, pdf_store, p_unverified, p_unverified_v2):
    """Verifies TC-49: a newer version can complete the metadata and allow export."""
    gateway.results = [p_unverified]
    engine = TriageEngine(gateway, pdf_store)
    engine.search_topic("Graph Neural Network")
    gateway.results = [p_unverified_v2]
    summary = engine.refresh_topic("graph neural network")
    assert summary.updated_count == 1
    item = engine.get_item("2612.00004")
    assert item.paper.metadata_verified is True
    assert item.new_version_available is True
    assert item.status is ReadingStatus.DISCOVERED
    citation = engine.export_citation("2612.00004", CitationFormat.BIBTEX)
    assert citation.startswith("@misc{hart2026graph,")


def test_tc50_new_version_with_new_arxiv_id(gateway, pdf_store, p_gnn_v1, p_gnn_dup_new):
    """Verifies TC-50: a newer version with a new arXiv id keeps the original item id."""
    gateway.results = [p_gnn_v1]
    engine = TriageEngine(gateway, pdf_store)
    engine.search_topic("Graph Neural Network")
    gateway.results = [p_gnn_dup_new]
    summary = engine.refresh_topic("graph neural network")
    assert summary.updated_count == 1
    items = engine.get_all_items()
    assert len(items) == 1
    item = items[0]
    assert item.item_id == "2612.00001"
    assert item.paper.arxiv_id == "2612.00010"
    assert item.new_version_available is True


def test_tc51_changed_title_same_arxiv_id(gateway, pdf_store, p_gnn_v1, p_gnn_renamed, d1, now):
    """Verifies TC-51: a renamed paper with the same arXiv id updates the item."""
    gateway.results = [p_gnn_v1]
    engine = TriageEngine(gateway, pdf_store)
    engine.search_topic("Graph Neural Network")
    engine.add_to_queue("2612.00001")
    engine.download_pdf("2612.00001", d1)
    engine.annotate("2612.00001", "A note.", now)
    gateway.results = [p_gnn_renamed]
    summary = engine.refresh_topic("graph neural network")
    assert summary.new_count == 0
    assert summary.updated_count == 1
    items = engine.get_all_items()
    assert len(items) == 1
    item = items[0]
    assert item.item_id == "2612.00001"
    assert item.paper.title == "Pruning Graph Neural Networks"
    assert item.paper.version == 3
    assert item.status is ReadingStatus.ANNOTATED
    assert len(item.notes) == 1
    assert item.pdf_path == "mem/2612.00001.pdf"
    assert item.new_version_available is True
    assert pdf_store.files["mem/2612.00001.pdf"] == b"PDF:2612.00001v1"
