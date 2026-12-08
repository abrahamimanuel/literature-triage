"""Acceptance tests for deduplication and versions (TC-09 to TC-12)."""

from src.domain import ReadingStatus, TriageEngine


def test_tc09_duplicate_by_title_ignored(gateway, pdf_store, p_gnn_v1, p_gnn_dup):
    """Verifies TC-09: a same-title paper is ignored as a duplicate."""
    gateway.results = [p_gnn_v1, p_gnn_dup]
    engine = TriageEngine(gateway, pdf_store)
    summary = engine.search_topic("Graph Neural Network")
    assert summary.new_count == 1
    assert summary.ignored_count == 1
    items = engine.get_all_items()
    assert len(items) == 1
    assert items[0].paper.arxiv_id == "2612.00001"


def test_tc10_newer_version_updates_item(gateway, pdf_store, p_gnn_v1, p_gnn_v2):
    """Verifies TC-10: a newer version replaces the paper and flags it."""
    gateway.results = [p_gnn_v1]
    engine = TriageEngine(gateway, pdf_store)
    engine.search_topic("Graph Neural Network")
    engine.add_to_queue("2612.00001")
    gateway.results = [p_gnn_v2]
    summary = engine.refresh_topic("graph neural network")
    assert summary.updated_count == 1
    item = engine.get_item("2612.00001")
    assert item.paper.version == 2
    assert item.new_version_available is True
    assert item.status is ReadingStatus.TRIAGED
    assert item.queue_position == 1
    assert item.relevance_score == 100.0
    assert item.item_id == "2612.00001"


def test_tc11_older_version_ignored(gateway, pdf_store, p_gnn_v2, p_gnn_v1):
    """Verifies TC-11: an older version is ignored."""
    gateway.results = [p_gnn_v2]
    engine = TriageEngine(gateway, pdf_store)
    engine.search_topic("Graph Neural Network")
    gateway.results = [p_gnn_v1]
    summary = engine.refresh_topic("graph neural network")
    assert summary.ignored_count == 1
    item = engine.get_item("2612.00001")
    assert item.paper.version == 2
    assert item.new_version_available is False


def test_tc12_unverified_metadata(gateway, pdf_store, p_unverified):
    """Verifies TC-12: a paper with missing fields is stored unverified."""
    gateway.results = [p_unverified]
    engine = TriageEngine(gateway, pdf_store)
    engine.search_topic("Graph Neural Network")
    items = engine.get_all_items()
    assert len(items) == 1
    assert items[0].status is ReadingStatus.DISCOVERED
    assert items[0].paper.metadata_verified is False
    assert items[0].paper.missing_citation_fields() == ["authors"]
