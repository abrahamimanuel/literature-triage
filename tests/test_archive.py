"""Acceptance tests for archiving and the final state (TC-40 to TC-43, TC-52)."""

import pytest

from src.domain import ArchiveReason, InvalidStateTransitionError, ReadingStatus, TriageEngine


def test_tc40_archive_downloaded(gateway, pdf_store, p_gnn_v1, d1):
    """Verifies TC-40: archiving a downloaded paper keeps its PDF."""
    gateway.results = [p_gnn_v1]
    engine = TriageEngine(gateway, pdf_store)
    engine.search_topic("Graph Neural Network")
    engine.add_to_queue("2612.00001")
    engine.download_pdf("2612.00001", d1)
    engine.archive("2612.00001")
    a = engine.get_item("2612.00001")
    assert a.status is ReadingStatus.ARCHIVED
    assert a.archive_reason is ArchiveReason.BY_RESEARCHER
    assert a.queue_position is None
    assert a.pdf_path == "mem/2612.00001.pdf"
    assert "mem/2612.00001.pdf" in pdf_store.files
    assert a in engine.get_archive()
    assert a not in engine.get_reading_queue()


def test_tc41_archive_annotated_keeps_notes(gateway, pdf_store, p_gnn_v1, d1, now):
    """Verifies TC-41: archiving an annotated paper keeps its notes."""
    gateway.results = [p_gnn_v1]
    engine = TriageEngine(gateway, pdf_store)
    engine.search_topic("Graph Neural Network")
    engine.add_to_queue("2612.00001")
    engine.download_pdf("2612.00001", d1)
    engine.annotate("2612.00001", "One.", now)
    engine.annotate("2612.00001", "Two.", now)
    engine.archive("2612.00001")
    a = engine.get_item("2612.00001")
    assert a.status is ReadingStatus.ARCHIVED
    assert len(a.notes) == 2


def test_tc42_cannot_archive_triaged(gateway, pdf_store, p_gnn_v1):
    """Verifies TC-42: a triaged paper cannot be archived."""
    gateway.results = [p_gnn_v1]
    engine = TriageEngine(gateway, pdf_store)
    engine.search_topic("Graph Neural Network")
    engine.add_to_queue("2612.00001")
    with pytest.raises(InvalidStateTransitionError):
        engine.archive("2612.00001")
    assert engine.get_item("2612.00001").status is ReadingStatus.TRIAGED


def test_tc43_archived_is_final(gateway, pdf_store, p_gnn_v1, d1, now):
    """Verifies TC-43: an archived paper rejects every further transition."""
    gateway.results = [p_gnn_v1]
    engine = TriageEngine(gateway, pdf_store)
    engine.search_topic("Graph Neural Network")
    engine.add_to_queue("2612.00001")
    engine.download_pdf("2612.00001", d1)
    engine.archive("2612.00001")
    actions = [
        lambda: engine.add_to_queue("2612.00001"),
        lambda: engine.remove_from_queue("2612.00001"),
        lambda: engine.annotate("2612.00001", "x", now),
        lambda: engine.archive("2612.00001"),
        lambda: engine.download_pdf("2612.00001", d1),
    ]
    for action in actions:
        with pytest.raises(InvalidStateTransitionError):
            action()
    a = engine.get_item("2612.00001")
    assert a.status is ReadingStatus.ARCHIVED
    assert a.pdf_path == "mem/2612.00001.pdf"


def test_tc52_archive_clears_new_version_flag(gateway, pdf_store, p_gnn_v1, p_gnn_v2, d1):
    """Verifies TC-52: archiving a flagged paper clears the new-version flag."""
    gateway.results = [p_gnn_v1]
    engine = TriageEngine(gateway, pdf_store)
    engine.search_topic("Graph Neural Network")
    engine.add_to_queue("2612.00001")
    engine.download_pdf("2612.00001", d1)
    gateway.results = [p_gnn_v2]
    engine.refresh_topic("graph neural network")
    engine.archive("2612.00001")
    a = engine.get_item("2612.00001")
    assert a.status is ReadingStatus.ARCHIVED
    assert a.new_version_available is False
    assert a.pdf_path == "mem/2612.00001.pdf"
    assert "mem/2612.00001.pdf" in pdf_store.files
