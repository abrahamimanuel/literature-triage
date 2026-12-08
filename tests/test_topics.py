"""Acceptance tests for topics and subscriptions (TC-01 to TC-08)."""

import pytest

from src.domain import ArxivUnavailableError, InvalidInputError, ReadingStatus, TriageEngine


def test_tc01_search_subscribes_and_fetches(gateway, pdf_store, p_gnn_v1):
    """Verifies TC-01: searching subscribes a topic and fetches its papers."""
    gateway.results = [p_gnn_v1]
    engine = TriageEngine(gateway, pdf_store)
    summary = engine.search_topic("Graph Neural Network")
    topic = engine.get_topic("graph neural network")
    assert topic.is_subscribed is True
    assert topic.keywords == ["graph", "neural", "network"]
    assert topic.daily_download_limit == 10
    assert summary.new_count == 1
    items = engine.get_all_items()
    assert len(items) == 1
    assert items[0].status is ReadingStatus.DISCOVERED
    assert items[0].relevance_score == 100.0


def test_tc02_empty_query_rejected(gateway, pdf_store):
    """Verifies TC-02: an empty search query raises InvalidInputError."""
    engine = TriageEngine(gateway, pdf_store)
    with pytest.raises(InvalidInputError):
        engine.search_topic("   ")
    assert engine.get_all_topics() == []
    assert gateway.search_calls == 0


def test_tc03_search_reuses_subscribed_topic(gateway, pdf_store, p_gnn_v1):
    """Verifies TC-03: searching an already subscribed topic reuses it."""
    gateway.results = [p_gnn_v1]
    engine = TriageEngine(gateway, pdf_store)
    engine.search_topic("Graph Neural Network")
    engine.update_topic_keywords("graph neural network", ["gnn"])
    engine.search_topic("graph neural network")
    topics = engine.get_subscribed_topics()
    assert len(topics) == 1
    assert topics[0].keywords == ["gnn"]


def test_tc04_search_resubscribes_deleted_topic(gateway, pdf_store, p_gnn_v1):
    """Verifies TC-04: searching a deleted topic subscribes it again."""
    gateway.results = [p_gnn_v1]
    engine = TriageEngine(gateway, pdf_store)
    engine.search_topic("Graph Neural Network")
    engine.set_topic_daily_limit("graph neural network", 5)
    engine.unsubscribe_topic("graph neural network")
    engine.search_topic("Graph Neural Network")
    topic = engine.get_topic("graph neural network")
    assert topic.is_subscribed is True
    assert topic.daily_download_limit == 5
    assert len(engine.get_all_topics()) == 1


def test_tc05_arxiv_failure_keeps_topic_subscribed(gateway, pdf_store):
    """Verifies TC-05: an arXiv failure still subscribes the topic and stores nothing."""
    gateway.fail_search = True
    engine = TriageEngine(gateway, pdf_store)
    with pytest.raises(ArxivUnavailableError):
        engine.search_topic("Graph Neural Network")
    topic = engine.get_topic("graph neural network")
    assert topic.is_subscribed is True
    assert engine.get_all_items() == []


def test_tc06_unsubscribe_keeps_topic_and_items(gateway, pdf_store, p_gnn_v1):
    """Verifies TC-06: unsubscribing removes the topic from subscriptions but keeps its items."""
    gateway.results = [p_gnn_v1]
    engine = TriageEngine(gateway, pdf_store)
    engine.search_topic("Graph Neural Network")
    engine.unsubscribe_topic("graph neural network")
    topic = engine.get_topic("graph neural network")
    assert topic not in engine.get_subscribed_topics()
    assert topic in engine.get_all_topics()
    items = engine.get_all_items()
    assert len(items) == 1
    assert items[0].topic is topic


def test_tc07_empty_keywords_rejected(gateway, pdf_store, p_gnn_v1):
    """Verifies TC-07: an empty keyword list raises InvalidInputError."""
    gateway.results = [p_gnn_v1]
    engine = TriageEngine(gateway, pdf_store)
    engine.search_topic("Graph Neural Network")
    with pytest.raises(InvalidInputError):
        engine.update_topic_keywords("graph neural network", [])
    assert engine.get_topic("graph neural network").keywords == ["graph", "neural", "network"]


def test_tc08_limit_below_one_rejected(gateway, pdf_store, p_gnn_v1):
    """Verifies TC-08: a daily limit below 1 raises InvalidInputError."""
    gateway.results = [p_gnn_v1]
    engine = TriageEngine(gateway, pdf_store)
    engine.search_topic("Graph Neural Network")
    with pytest.raises(InvalidInputError):
        engine.set_topic_daily_limit("graph neural network", 0)
    assert engine.get_topic("graph neural network").daily_download_limit == 10
