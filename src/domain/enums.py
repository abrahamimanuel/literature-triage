"""The enumerations of the domain model."""

from enum import Enum, auto


class ReadingStatus(Enum):
    """Where a paper sits in the reading lifecycle."""

    DISCOVERED = auto()
    TRIAGED = auto()
    DOWNLOADED = auto()
    ANNOTATED = auto()
    ARCHIVED = auto()


class CitationFormat(Enum):
    """A supported citation export format."""

    BIBTEX = auto()
    APA = auto()


class ArchiveReason(Enum):
    """Why a paper ended up in the archive."""

    LOW_RELEVANCE = auto()
    BY_RESEARCHER = auto()
