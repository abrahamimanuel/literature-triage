"""The public domain API."""

from .enums import ArchiveReason, CitationFormat, ReadingStatus
from .engine import FetchSummary, TriageEngine
from .exceptions import (
    ArxivUnavailableError,
    DownloadQuotaExceededError,
    DuplicateDownloadError,
    InvalidInputError,
    InvalidStateTransitionError,
    TriageError,
    UnverifiedMetadataError,
)
from .exporter import BibtexExporter
from .item import Note, ReadingQueueItem
from .paper import ArxivPaper
from .ports import ArxivGateway, PdfStore
from .scorer import RelevanceScorer
from .topic import ResearchTopic

__all__ = [
    "ArchiveReason",
    "CitationFormat",
    "ReadingStatus",
    "FetchSummary",
    "TriageEngine",
    "ArxivUnavailableError",
    "DownloadQuotaExceededError",
    "DuplicateDownloadError",
    "InvalidInputError",
    "InvalidStateTransitionError",
    "TriageError",
    "UnverifiedMetadataError",
    "BibtexExporter",
    "Note",
    "ReadingQueueItem",
    "ArxivPaper",
    "ArxivGateway",
    "PdfStore",
    "RelevanceScorer",
    "ResearchTopic",
]
