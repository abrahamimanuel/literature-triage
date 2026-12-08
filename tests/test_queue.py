"""Acceptance tests for the reading queue (TC-19 to TC-24, TC-54)."""

import pytest

from src.domain import InvalidStateTransitionError, ReadingStatus, TriageEngine


def test_tc19_queue_order_is_add_order(gateway, pdf_store, p_gnn_v1, p_mid):
    """Verifies TC-19: the queue keeps add order, not score order."""
    gateway.results = [p_gnn_v1, p_mid]
    engine = TriageEngine(gateway, pdf_store)
    engine.search_topic("Graph Neural Network")
    engine.add_to_queue("2612.00005")
    engine.add_to_queue("2612.00001")
    queue = engine.get_reading_queue()
    assert [item.paper.arxiv_id for item in queue] == ["2612.00005", "2612.00001"]
    for item in queue:
        assert item.status is ReadingStatus.TRIAGED
    assert engine.get_feed() == []


def test_tc20_cannot_tick_archived(gateway, pdf_store, p_low):
    """Verifies TC-20: an archived paper cannot be added to the queue."""
    gateway.results = [p_low]
    engine = TriageEngine(gateway, pdf_store)
    engine.search_topic("Graph Neural Network")
    with pytest.raises(InvalidStateTransitionError):
        engine.add_to_queue("2612.00002")
    assert engine.get_item("2612.00002").status is ReadingStatus.ARCHIVED


def test_tc21_remove_then_readd_goes_to_end(gateway, pdf_store, p_gnn_v1, p_mid):
    """Verifies TC-21: removing then re-adding a paper puts it at the queue's end."""
    gateway.results = [p_gnn_v1, p_mid]
    engine = TriageEngine(gateway, pdf_store)
    engine.search_topic("Graph Neural Network")
    engine.add_to_queue("2612.00001")
    engine.add_to_queue("2612.00005")
    engine.remove_from_queue("2612.00001")
    a = engine.get_item("2612.00001")
    assert a.status is ReadingStatus.DISCOVERED
    assert a.queue_position is None
    assert a in engine.get_feed()
    engine.add_to_queue("2612.00001")
    queue = engine.get_reading_queue()
    assert [item.paper.arxiv_id for item in queue] == ["2612.00005", "2612.00001"]


def test_tc22_remove_annotated_deletes_pdf_and_notes(gateway, pdf_store, p_gnn_v1, d1, now):
    """Verifies TC-22: removing an annotated paper deletes its PDF and notes without refund."""
    gateway.results = [p_gnn_v1]
    engine = TriageEngine(gateway, pdf_store)
    engine.search_topic("Graph Neural Network")
    engine.add_to_queue("2612.00001")
    engine.download_pdf("2612.00001", d1)
    engine.annotate("2612.00001", "First note.", now)
    engine.annotate("2612.00001", "Second note.", now)
    engine.remove_from_queue("2612.00001")
    a = engine.get_item("2612.00001")
    assert a.status is ReadingStatus.DISCOVERED
    assert a.pdf_path is None
    assert a.notes == []
    assert "mem/2612.00001.pdf" not in pdf_store.files
    assert engine.get_topic("graph neural network").remaining_downloads(d1) == 9


def test_tc23_remove_downloaded_clears_new_version_flag(gateway, pdf_store, p_gnn_v1, p_gnn_v2, d1):
    """Verifies TC-23: removing a downloaded paper clears its new-version flag."""
    gateway.results = [p_gnn_v1]
    engine = TriageEngine(gateway, pdf_store)
    engine.search_topic("Graph Neural Network")
    engine.add_to_queue("2612.00001")
    engine.download_pdf("2612.00001", d1)
    gateway.results = [p_gnn_v2]
    engine.refresh_topic("graph neural network")
    engine.remove_from_queue("2612.00001")
    a = engine.get_item("2612.00001")
    assert a.status is ReadingStatus.DISCOVERED
    assert a.pdf_path is None
    assert a.new_version_available is False
    assert "mem/2612.00001.pdf" not in pdf_store.files


def test_tc24_cannot_remove_discovered(gateway, pdf_store, p_gnn_v1):
    """Verifies TC-24: a discovered paper cannot be removed from the queue."""
    gateway.results = [p_gnn_v1]
    engine = TriageEngine(gateway, pdf_store)
    engine.search_topic("Graph Neural Network")
    a = engine.get_item("2612.00001")
    with pytest.raises(InvalidStateTransitionError):
        engine.remove_from_queue("2612.00001")
    assert a.status is ReadingStatus.DISCOVERED
    assert a.queue_position is None
    assert a.pdf_path is None


def test_tc54_failed_delete_leaves_item_unchanged(gateway, pdf_store, p_gnn_v1, d1, now):
    """Verifies TC-54: a failed PDF delete leaves the item untouched."""
    gateway.results = [p_gnn_v1]
    engine = TriageEngine(gateway, pdf_store)
    engine.search_topic("Graph Neural Network")
    engine.add_to_queue("2612.00001")
    engine.download_pdf("2612.00001", d1)
    engine.annotate("2612.00001", "A note.", now)
    pdf_store.fail_delete = True
    with pytest.raises(PermissionError):
        engine.remove_from_queue("2612.00001")
    a = engine.get_item("2612.00001")
    assert a.status is ReadingStatus.ANNOTATED
    assert len(a.notes) == 1
    assert a.queue_position == 1
    assert a.pdf_path == "mem/2612.00001.pdf"
    assert "mem/2612.00001.pdf" in pdf_store.files
    assert a in engine.get_reading_queue()
    assert a not in engine.get_feed()
