"""Shared fixtures for the acceptance tests."""

from datetime import date, datetime

import pytest

from src.domain import ArxivPaper
from tests.fakes import FakeArxivGateway, InMemoryPdfStore


def _paper(arxiv_id, version, title, authors, abstract, updated, published=None):
    if published is None:
        published = updated
    return ArxivPaper(
        arxiv_id=arxiv_id,
        version=version,
        title=title,
        authors=list(authors),
        abstract=abstract,
        primary_category="cs.LG",
        published=published,
        updated=updated,
        abs_url=f"https://arxiv.org/abs/{arxiv_id}",
        pdf_url=f"https://arxiv.org/pdf/{arxiv_id}",
    )


@pytest.fixture
def d1():
    return date(2026, 12, 1)


@pytest.fixture
def d2():
    return date(2026, 12, 2)


@pytest.fixture
def now():
    return datetime(2026, 12, 1, 9, 0)


@pytest.fixture
def gateway():
    return FakeArxivGateway()


@pytest.fixture
def pdf_store():
    return InMemoryPdfStore()


@pytest.fixture
def p_gnn_v1():
    return _paper(
        "2612.00001", 1, "Graph Neural Network Pruning",
        ["Alice Chen", "Bob Rahman"], "We prune graph neural network layers.",
        datetime(2026, 11, 1),
    )


@pytest.fixture
def p_gnn_v2():
    return _paper(
        "2612.00001", 2, "Graph Neural Network Pruning",
        ["Alice Chen", "Bob Rahman"], "We prune graph neural network layers faster.",
        datetime(2026, 11, 20),
    )


@pytest.fixture
def p_gnn_dup():
    return _paper(
        "2612.00009", 1, "  graph neural NETWORK   pruning ",
        ["Carol Diaz"], "Same title, other upload.",
        datetime(2026, 11, 1),
    )


@pytest.fixture
def p_mid():
    return _paper(
        "2612.00005", 1, "Graph Sampling",
        ["Dana Ito"], "Graph sampling for large data.",
        datetime(2026, 11, 2),
    )


@pytest.fixture
def p_low():
    return _paper(
        "2612.00002", 1, "Protein Folding with Transformers",
        ["Eve Park"], "We study protein structure.",
        datetime(2026, 11, 3),
    )


@pytest.fixture
def p_edge():
    return _paper(
        "2612.00003", 1, "Message Passing Basics",
        ["Finn Ross"], "A short note on graph theory.",
        datetime(2026, 11, 4),
    )


@pytest.fixture
def p_unverified():
    return _paper(
        "2612.00004", 1, "Graph Neural Network Survey",
        [], "A survey of graph neural network methods.",
        datetime(2026, 11, 5),
    )


@pytest.fixture
def p_unverified_v2():
    return _paper(
        "2612.00004", 2, "Graph Neural Network Survey",
        ["Gina Hart"], "A survey of graph neural network methods.",
        datetime(2026, 11, 25),
    )


@pytest.fixture
def p_gnn_dup_new():
    return _paper(
        "2612.00010", 1, "GRAPH NEURAL NETWORK PRUNING",
        ["Carol Diaz"], "Same title, newer upload.",
        datetime(2026, 11, 25),
    )


@pytest.fixture
def p_gnn_renamed():
    return _paper(
        "2612.00001", 3, "Pruning Graph Neural Networks",
        ["Alice Chen", "Bob Rahman"], "We prune graph neural network layers faster.",
        datetime(2026, 11, 28),
    )


@pytest.fixture
def p_adam():
    return _paper(
        "1412.6980", 9, "Adam: A Method for Stochastic Optimization",
        ["Diederik P. Kingma", "Jimmy Ba"], "A method for stochastic optimization.",
        datetime(2017, 1, 30), published=datetime(2014, 12, 22),
    )


@pytest.fixture
def p_third():
    return _paper(
        "2612.00007", 1, "Graph Convolutions",
        ["Gus Ray"], "Graph convolutions for networks.",
        datetime(2026, 11, 6),
    )
