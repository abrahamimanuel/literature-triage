"""The enumerations of the domain model."""

from enum import Enum, auto


class ReadingStatus(Enum):
    """Where a paper sits in the reading lifecycle. Implements the states in design/05_state_diagram.puml."""

    DISCOVERED = auto()
    TRIAGED = auto()
    DOWNLOADED = auto()
    ANNOTATED = auto()
    ARCHIVED = auto()


class CitationFormat(Enum):
    """A supported citation export format. Implements BR-17."""

    BIBTEX = auto()
    APA = auto()


class ArchiveReason(Enum):
    """Why a paper ended up in the archive. Implements BR-06 and BR-14."""

    LOW_RELEVANCE = auto()
    BY_RESEARCHER = auto()
