"""Acceptance tests for downloading (TC-25 to TC-32)."""

import pytest

from src.domain import (
    ArxivUnavailableError,
    DownloadQuotaExceededError,
    DuplicateDownloadError,
    InvalidStateTransitionError,
    ReadingStatus,
    TriageEngine,
)


def test_tc25_download_triaged(gateway, pdf_store, p_gnn_v1, d1):
    """Verifies TC-25: downloading a triaged paper saves its PDF."""
    gateway.results = [p_gnn_v1]
    engine = TriageEngine(gateway, pdf_store)
    engine.search_topic("Graph Neural Network")
    engine.add_to_queue("2612.00001")
    engine.download_pdf("2612.00001", d1)
    a = engine.get_item("2612.00001")
    assert a.status is ReadingStatus.DOWNLOADED
    assert a.pdf_path == "mem/2612.00001.pdf"
    assert pdf_store.files["mem/2612.00001.pdf"] == b"PDF:2612.00001v1"
    assert engine.get_topic("graph neural network").remaining_downloads(d1) == 9


def test_tc26_duplicate_download_rejected(gateway, pdf_store, p_gnn_v1, d1):
    """Verifies TC-26: re-downloading without a new version is rejected."""
    gateway.results = [p_gnn_v1]
    engine = TriageEngine(gateway, pdf_store)
    engine.search_topic("Graph Neural Network")
    engine.add_to_queue("2612.00001")
    engine.download_pdf("2612.00001", d1)
    with pytest.raises(DuplicateDownloadError):
        engine.download_pdf("2612.00001", d1)
    assert gateway.download_calls == 1
    assert engine.get_topic("graph neural network").remaining_downloads(d1) == 9


def test_tc27_redownload_new_version_annotated(gateway, pdf_store, p_gnn_v1, p_gnn_v2, d1, now):
    """Verifies TC-27: an annotated paper can download a new version."""
    gateway.results = [p_gnn_v1]
    engine = TriageEngine(gateway, pdf_store)
    engine.search_topic("Graph Neural Network")
    engine.add_to_queue("2612.00001")
    engine.download_pdf("2612.00001", d1)
    engine.annotate("2612.00001", "A note.", now)
    gateway.results = [p_gnn_v2]
    engine.refresh_topic("graph neural network")
    engine.download_pdf("2612.00001", d1)
    a = engine.get_item("2612.00001")
    assert a.status is ReadingStatus.ANNOTATED
    assert len(a.notes) == 1
    assert a.new_version_available is False
    assert pdf_store.files["mem/2612.00001.pdf"] == b"PDF:2612.00001v2"
    assert engine.get_topic("graph neural network").remaining_downloads(d1) == 8


def test_tc28_cannot_download_discovered(gateway, pdf_store, p_gnn_v1, d1):
    """Verifies TC-28: a discovered paper cannot be downloaded."""
    gateway.results = [p_gnn_v1]
    engine = TriageEngine(gateway, pdf_store)
    engine.search_topic("Graph Neural Network")
    with pytest.raises(InvalidStateTransitionError):
        engine.download_pdf("2612.00001", d1)
    assert gateway.download_calls == 0


def test_tc29_daily_limit_exceeded(gateway, pdf_store, p_gnn_v1, p_mid, p_third, d1):
    """Verifies TC-29: exceeding the daily limit blocks the download."""
    gateway.results = [p_gnn_v1, p_mid, p_third]
    engine = TriageEngine(gateway, pdf_store)
    engine.search_topic("Graph Neural Network")
    engine.set_topic_daily_limit("graph neural network", 2)
    engine.add_to_queue("2612.00001")
    engine.add_to_queue("2612.00005")
    engine.add_to_queue("2612.00007")
    engine.download_pdf("2612.00001", d1)
    engine.download_pdf("2612.00005", d1)
    with pytest.raises(DownloadQuotaExceededError):
        engine.download_pdf("2612.00007", d1)
    assert engine.get_item("2612.00007").status is ReadingStatus.TRIAGED
    assert gateway.download_calls == 2


def test_tc30_daily_limit_resets_next_day(gateway, pdf_store, p_gnn_v1, p_mid, p_third, d1, d2):
    """Verifies TC-30: the daily limit resets on the next calendar day."""
    gateway.results = [p_gnn_v1, p_mid, p_third]
    engine = TriageEngine(gateway, pdf_store)
    engine.search_topic("Graph Neural Network")
    engine.set_topic_daily_limit("graph neural network", 2)
    engine.add_to_queue("2612.00001")
    engine.add_to_queue("2612.00005")
    engine.add_to_queue("2612.00007")
    engine.download_pdf("2612.00001", d1)
    engine.download_pdf("2612.00005", d1)
    engine.download_pdf("2612.00007", d2)
    assert engine.get_item("2612.00007").status is ReadingStatus.DOWNLOADED
    topic = engine.get_topic("graph neural network")
    assert topic.downloads_today == 1
    assert topic.quota_date == d2


def test_tc31_download_failure_changes_nothing(gateway, pdf_store, p_gnn_v1, d1):
    """Verifies TC-31: a download failure leaves the item and quota unchanged."""
    gateway.results = [p_gnn_v1]
    engine = TriageEngine(gateway, pdf_store)
    engine.search_topic("Graph Neural Network")
    engine.add_to_queue("2612.00001")
    gateway.fail_download = True
    with pytest.raises(ArxivUnavailableError):
        engine.download_pdf("2612.00001", d1)
    a = engine.get_item("2612.00001")
    assert a.status is ReadingStatus.TRIAGED
    assert a.pdf_path is None
    assert engine.get_topic("graph neural network").remaining_downloads(d1) == 10
    assert pdf_store.files == {}


def test_tc32_download_after_unsubscribe(gateway, pdf_store, p_gnn_v1, d1):
    """Verifies TC-32: downloading still counts against an unsubscribed topic."""
    gateway.results = [p_gnn_v1]
    engine = TriageEngine(gateway, pdf_store)
    engine.search_topic("Graph Neural Network")
    engine.add_to_queue("2612.00001")
    engine.unsubscribe_topic("graph neural network")
    engine.download_pdf("2612.00001", d1)
    assert engine.get_item("2612.00001").status is ReadingStatus.DOWNLOADED
    assert engine.get_topic("graph neural network").remaining_downloads(d1) == 9
