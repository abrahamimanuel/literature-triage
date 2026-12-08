"""The reading queue item and the notes written on it."""

from dataclasses import dataclass
from datetime import datetime
from typing import Optional

from .enums import ArchiveReason, ReadingStatus
from .exceptions import DuplicateDownloadError, InvalidInputError, InvalidStateTransitionError
from .paper import ArxivPaper
from .topic import ResearchTopic


@dataclass(frozen=True)
class Note:
    """One note the researcher wrote on a paper. Implements UC-08."""

    text: str
    created_at: datetime

    def __post_init__(self) -> None:
        if not self.text.strip():
            raise InvalidInputError("A note cannot be empty.")


class ReadingQueueItem:
    """Tracks one paper through the reading lifecycle. Implements UC-05."""

    def __init__(
        self,
        item_id: str,
        paper: ArxivPaper,
        topic: ResearchTopic,
        relevance_score: float,
        status: ReadingStatus = ReadingStatus.DISCOVERED,
        queue_position: Optional[int] = None,
        pdf_path: Optional[str] = None,
        notes: Optional[list[Note]] = None,
        new_version_available: bool = False,
        archive_reason: Optional[ArchiveReason] = None,
    ) -> None:
        self.item_id = item_id
        self.paper = paper
        self.topic = topic
        self.relevance_score = relevance_score
        self.status = status
        self.queue_position = queue_position
        self.pdf_path = pdf_path
        self.notes = list(notes) if notes is not None else []
        self.new_version_available = new_version_available
        self.archive_reason = archive_reason

    def auto_archive(self) -> None:
        """Archive this item for low relevance. Implements UC-03."""
        if self.status is not ReadingStatus.DISCOVERED:
            raise InvalidStateTransitionError("Only a discovered paper can be archived automatically.")
        self.status = ReadingStatus.ARCHIVED
        self.archive_reason = ArchiveReason.LOW_RELEVANCE

    def add_to_queue(self, position: int) -> None:
        """Move this item from discovered to triaged with a queue position. Implements UC-05."""
        if self.status is not ReadingStatus.DISCOVERED:
            raise InvalidStateTransitionError("Only a discovered paper can be added to the reading queue.")
        self.status = ReadingStatus.TRIAGED
        self.queue_position = position

    def remove_from_queue(self) -> Optional[str]:
        """Move this item back to discovered, dropping its PDF, notes, and queue position. Implements UC-06."""
        if self.status not in (ReadingStatus.TRIAGED, ReadingStatus.DOWNLOADED, ReadingStatus.ANNOTATED):
            raise InvalidStateTransitionError("This paper is not in the reading queue.")
        old_pdf_path = self.pdf_path
        self.pdf_path = None
        self.notes = []
        self.queue_position = None
        self.new_version_available = False
        self.status = ReadingStatus.DISCOVERED
        return old_pdf_path

    def ensure_can_download(self) -> None:
        """Check that a download is allowed in this status. Implements UC-07."""
        if self.status in (ReadingStatus.DISCOVERED, ReadingStatus.ARCHIVED):
            raise InvalidStateTransitionError("Only a paper in the reading queue can be downloaded.")
        if self.pdf_path is not None and not self.new_version_available:
            raise DuplicateDownloadError("This paper's PDF is already downloaded. It can be downloaded again only when arXiv has a newer version.")

    def mark_downloaded(self, pdf_path: str) -> None:
        """Record a finished download. Implements UC-07."""
        if self.status in (ReadingStatus.DISCOVERED, ReadingStatus.ARCHIVED):
            raise InvalidStateTransitionError("Only a paper in the reading queue can be downloaded.")
        if self.pdf_path is not None and not self.new_version_available:
            raise DuplicateDownloadError("This paper's PDF is already downloaded. It can be downloaded again only when arXiv has a newer version.")
        self.pdf_path = pdf_path
        self.new_version_available = False
        if self.status is ReadingStatus.TRIAGED:
            self.status = ReadingStatus.DOWNLOADED

    def add_note(self, note: Note) -> None:
        """Add a note, moving a downloaded paper to annotated. Implements UC-08."""
        if self.status not in (ReadingStatus.DOWNLOADED, ReadingStatus.ANNOTATED):
            raise InvalidStateTransitionError("Download the PDF before adding a note.")
        self.notes.append(note)
        self.status = ReadingStatus.ANNOTATED

    def archive(self) -> None:
        """Archive this paper at the researcher's request. Implements UC-10."""
        if self.status not in (ReadingStatus.DOWNLOADED, ReadingStatus.ANNOTATED):
            raise InvalidStateTransitionError("Download the PDF before archiving this paper.")
        self.status = ReadingStatus.ARCHIVED
        self.archive_reason = ArchiveReason.BY_RESEARCHER
        self.queue_position = None
        self.new_version_available = False

    def apply_new_version(self, paper: ArxivPaper) -> None:
        """Replace the paper with a newer version and flag it, unless the item is archived. Implements UC-02."""
        self.paper = paper
        if self.status is not ReadingStatus.ARCHIVED:
            self.new_version_available = True

    def is_in_queue(self) -> bool:
        """Whether this item is in the reading queue. Implements UC-05."""
        return self.status in (ReadingStatus.TRIAGED, ReadingStatus.DOWNLOADED, ReadingStatus.ANNOTATED)
