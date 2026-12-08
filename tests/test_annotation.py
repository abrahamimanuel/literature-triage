"""Acceptance tests for annotation (TC-33 to TC-35)."""

import pytest

from src.domain import InvalidInputError, InvalidStateTransitionError, ReadingStatus, TriageEngine


def test_tc33_annotate_downloaded(gateway, pdf_store, p_gnn_v1, d1, now):
    """Verifies TC-33: annotating a downloaded paper moves it to annotated."""
    gateway.results = [p_gnn_v1]
    engine = TriageEngine(gateway, pdf_store)
    engine.search_topic("Graph Neural Network")
    engine.add_to_queue("2612.00001")
    engine.download_pdf("2612.00001", d1)
    engine.annotate("2612.00001", "Uses magnitude pruning.", now)
    a = engine.get_item("2612.00001")
    assert a.status is ReadingStatus.ANNOTATED
    assert len(a.notes) == 1
    assert a.notes[0].created_at == now
    engine.annotate("2612.00001", "Compare with Lottery Ticket.", now)
    assert a.status is ReadingStatus.ANNOTATED
    assert [note.text for note in a.notes] == ["Uses magnitude pruning.", "Compare with Lottery Ticket."]


def test_tc34_empty_note_rejected(gateway, pdf_store, p_gnn_v1, d1, now):
    """Verifies TC-34: an empty note raises InvalidInputError."""
    gateway.results = [p_gnn_v1]
    engine = TriageEngine(gateway, pdf_store)
    engine.search_topic("Graph Neural Network")
    engine.add_to_queue("2612.00001")
    engine.download_pdf("2612.00001", d1)
    with pytest.raises(InvalidInputError):
        engine.annotate("2612.00001", "   ", now)
    a = engine.get_item("2612.00001")
    assert a.status is ReadingStatus.DOWNLOADED
    assert a.notes == []


def test_tc35_cannot_annotate_triaged(gateway, pdf_store, p_gnn_v1, now):
    """Verifies TC-35: a triaged paper cannot be annotated."""
    gateway.results = [p_gnn_v1]
    engine = TriageEngine(gateway, pdf_store)
    engine.search_topic("Graph Neural Network")
    engine.add_to_queue("2612.00001")
    with pytest.raises(InvalidStateTransitionError):
        engine.annotate("2612.00001", "Too early.", now)
    a = engine.get_item("2612.00001")
    assert a.status is ReadingStatus.TRIAGED
    assert a.notes == []
