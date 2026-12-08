"""Acceptance tests for relevance scoring and the threshold (TC-13 to TC-18)."""

from datetime import datetime

import pytest

from src.domain import (
    ArchiveReason,
    ArxivPaper,
    InvalidInputError,
    ReadingStatus,
    RelevanceScorer,
    TriageEngine,
)


def test_tc13_worked_example_score():
    """Verifies TC-13: the BR-05 worked example scores 70.0."""
    paper = ArxivPaper(
        arxiv_id="2612.00999",
        version=1,
        title="Graph Neural Network Training",
        authors=["Someone Else"],
        abstract="We use message passing in a graph neural network.",
        primary_category="cs.LG",
        published=None,
        updated=datetime(2026, 11, 1),
        abs_url="https://arxiv.org/abs/2612.00999",
        pdf_url="https://arxiv.org/pdf/2612.00999",
    )
    score = RelevanceScorer().score(paper, ["graph neural network", "message passing"])
    assert score == 70.0


def test_tc14_low_relevance_auto_archived(gateway, pdf_store, p_low):
    """Verifies TC-14: a below-threshold paper is auto-archived."""
    gateway.results = [p_low]
    engine = TriageEngine(gateway, pdf_store)
    summary = engine.search_topic("Graph Neural Network")
    items = engine.get_all_items()
    assert len(items) == 1
    item = items[0]
    assert item.status is ReadingStatus.ARCHIVED
    assert item.archive_reason is ArchiveReason.LOW_RELEVANCE
    assert item.relevance_score == 0.0
    assert item in engine.get_archive()
    assert engine.get_feed() == []
    assert summary.new_count == 1
    assert summary.auto_archived_count == 1


def test_tc15_threshold_boundary_stays_discovered(gateway, pdf_store, p_edge):
    """Verifies TC-15: a score equal to the threshold is not below it."""
    gateway.results = []
    engine = TriageEngine(gateway, pdf_store)
    engine.search_topic("Graph Neural Network")
    engine.update_topic_keywords("graph neural network", ["graph", "neural"])
    gateway.results = [p_edge]
    summary = engine.refresh_topic("graph neural network")
    items = engine.get_all_items()
    assert len(items) == 1
    assert items[0].relevance_score == 20.0
    assert items[0].status is ReadingStatus.DISCOVERED
    assert summary.new_count == 1


def test_tc16_new_threshold_applies_to_new_papers(gateway, pdf_store, p_mid):
    """Verifies TC-16: a raised threshold archives only papers scored after the change."""
    gateway.results = [p_mid]
    engine = TriageEngine(gateway, pdf_store)
    engine.search_topic("Graph Neural Network")
    engine.set_relevance_threshold(50)
    assert engine.get_relevance_threshold() == 50
    new_paper = ArxivPaper(
        arxiv_id="2612.00006",
        version=1,
        title="Graph Sampling Revisited",
        authors=["Dana Ito"],
        abstract="Graph sampling for large data.",
        primary_category="cs.LG",
        published=datetime(2026, 11, 6),
        updated=datetime(2026, 11, 6),
        abs_url="https://arxiv.org/abs/2612.00006",
        pdf_url="https://arxiv.org/pdf/2612.00006",
    )
    gateway.results = [new_paper]
    engine.refresh_topic("graph neural network")
    old_item = engine.get_item("2612.00005")
    assert old_item.status is ReadingStatus.DISCOVERED
    new_item = engine.get_item("2612.00006")
    assert new_item.relevance_score == 33.33
    assert new_item.status is ReadingStatus.ARCHIVED


def test_tc17_threshold_out_of_range_rejected(gateway, pdf_store):
    """Verifies TC-17: thresholds outside 0 to 100 raise InvalidInputError."""
    engine = TriageEngine(gateway, pdf_store)
    with pytest.raises(InvalidInputError):
        engine.set_relevance_threshold(101)
    with pytest.raises(InvalidInputError):
        engine.set_relevance_threshold(-1)
    assert engine.get_relevance_threshold() == 20


def test_tc18_feed_sorted_by_score(gateway, pdf_store, p_mid, p_gnn_v1):
    """Verifies TC-18: the feed is ordered by relevance score, highest first."""
    gateway.results = [p_mid, p_gnn_v1]
    engine = TriageEngine(gateway, pdf_store)
    engine.search_topic("Graph Neural Network")
    feed = engine.get_feed()
    assert [item.paper.arxiv_id for item in feed] == ["2612.00001", "2612.00005"]
