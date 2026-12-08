"""Acceptance tests for lookup errors (TC-44 and TC-45)."""

import pytest

from src.domain import InvalidInputError, TriageEngine


def test_tc44_unknown_item_and_topic(gateway, pdf_store, p_gnn_v1):
    """Verifies TC-44: unknown ids and names raise InvalidInputError."""
    gateway.results = [p_gnn_v1]
    engine = TriageEngine(gateway, pdf_store)
    engine.search_topic("Graph Neural Network")
    with pytest.raises(InvalidInputError):
        engine.get_item("9999.99999")
    with pytest.raises(InvalidInputError):
        engine.get_topic("no such topic")


def test_tc45_operations_on_unsubscribed_topic(gateway, pdf_store, p_gnn_v1):
    """Verifies TC-45: subscribed-only operations reject an unsubscribed topic."""
    gateway.results = [p_gnn_v1]
    engine = TriageEngine(gateway, pdf_store)
    engine.search_topic("Graph Neural Network")
    engine.unsubscribe_topic("graph neural network")
    with pytest.raises(InvalidInputError):
        engine.refresh_topic("graph neural network")
    with pytest.raises(InvalidInputError):
        engine.update_topic_keywords("graph neural network", ["gnn"])
    with pytest.raises(InvalidInputError):
        engine.set_topic_daily_limit("graph neural network", 5)
    with pytest.raises(InvalidInputError):
        engine.unsubscribe_topic("graph neural network")
    assert gateway.search_calls == 1
    topic = engine.get_topic("graph neural network")
    assert topic.keywords == ["graph", "neural", "network"]
    assert topic.daily_download_limit == 10
