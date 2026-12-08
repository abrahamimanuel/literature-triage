"""The application facade the UI calls."""

from dataclasses import dataclass
from datetime import date, datetime
from typing import Optional

from .enums import CitationFormat, ReadingStatus
from .exceptions import DownloadQuotaExceededError, InvalidInputError, InvalidStateTransitionError
from .exporter import BibtexExporter
from .item import Note, ReadingQueueItem
from .paper import ArxivPaper
from .ports import ArxivGateway, PdfStore
from .scorer import RelevanceScorer
from .topic import ResearchTopic, _normalize, _quota_exceeded_message


def _subscribed_topic(topics: dict[str, ResearchTopic], topic_name: str) -> ResearchTopic:
    name = _normalize(topic_name)
    topic = topics.get(name)
    if topic is None:
        raise InvalidInputError(f"No topic named '{name}'.")
    if not topic.is_subscribed:
        raise InvalidInputError(f"Topic '{topic.name}' is not subscribed. Search for it again to subscribe.")
    return topic


@dataclass(frozen=True)
class FetchSummary:
    """Counts what happened during one fetch. Implements UC-02."""

    topic_name: str
    new_count: int
    updated_count: int
    ignored_count: int
    auto_archived_count: int


class TriageEngine:
    """The single entry point the UI calls. Runs every use case. Implements UC-01 through UC-11."""

    MAX_RESULTS = 25

    def __init__(
        self,
        arxiv: ArxivGateway,
        pdf_store: PdfStore,
        topics: Optional[list[ResearchTopic]] = None,
        items: Optional[list[ReadingQueueItem]] = None,
        threshold: float = 20.0,
    ) -> None:
        self._arxiv = arxiv
        self._pdf_store = pdf_store
        self._scorer = RelevanceScorer(threshold)
        self._exporter = BibtexExporter()
        self._topics = {topic.name: topic for topic in (topics or [])}
        self._items = {item.item_id: item for item in (items or [])}

    def search_topic(self, query: str) -> FetchSummary:
        """Subscribe to a topic and fetch its papers. Implements UC-01."""
        candidate = ResearchTopic.from_query(query)
        existing = self._topics.get(candidate.name)
        if existing is None:
            topic = candidate
            self._topics[topic.name] = topic
        elif existing.is_subscribed:
            topic = existing
        else:
            existing.resubscribe()
            topic = existing
        return self._fetch_papers(topic)

    def refresh_topic(self, topic_name: str) -> FetchSummary:
        """Fetch new papers for a subscribed topic. Implements UC-02."""
        topic = _subscribed_topic(self._topics, topic_name)
        return self._fetch_papers(topic)

    def update_topic_keywords(self, topic_name: str, keywords: list[str]) -> None:
        """Replace a topic's keywords. Implements UC-04."""
        topic = _subscribed_topic(self._topics, topic_name)
        topic.update_keywords(keywords)

    def set_topic_daily_limit(self, topic_name: str, limit: int) -> None:
        """Change a topic's daily download limit. Implements UC-04."""
        topic = _subscribed_topic(self._topics, topic_name)
        topic.set_daily_limit(limit)

    def unsubscribe_topic(self, topic_name: str) -> None:
        """Remove a topic from the subscription list. Implements UC-04."""
        topic = _subscribed_topic(self._topics, topic_name)
        topic.unsubscribe()

    def add_to_queue(self, item_id: str) -> None:
        """Tick a paper into the reading queue. Implements UC-05."""
        item = self.get_item(item_id)
        item.add_to_queue(self._next_queue_position())

    def remove_from_queue(self, item_id: str) -> None:
        """Untick a paper and delete its PDF. Implements UC-06."""
        item = self.get_item(item_id)
        if not item.is_in_queue():
            raise InvalidStateTransitionError("This paper is not in the reading queue.")
        if item.pdf_path is not None:
            self._pdf_store.delete(item.pdf_path)
        item.remove_from_queue()

    def download_pdf(self, item_id: str, today: date) -> None:
        """Download a queued paper's PDF within the topic's daily limit. Implements UC-07."""
        item = self.get_item(item_id)
        item.ensure_can_download()
        topic = item.topic
        if topic.remaining_downloads(today) == 0:
            raise DownloadQuotaExceededError(_quota_exceeded_message(topic))
        content = self._arxiv.download_pdf(item.paper)
        pdf_path = self._pdf_store.save(item.item_id, content)
        topic.record_download(today)
        item.mark_downloaded(pdf_path)

    def annotate(self, item_id: str, text: str, now: datetime) -> None:
        """Add a note to a downloaded paper. Implements UC-08."""
        item = self.get_item(item_id)
        note = Note(text, now)
        item.add_note(note)

    def export_citation(self, item_id: str, citation_format: CitationFormat) -> str:
        """Export a paper's citation. Implements UC-09."""
        item = self.get_item(item_id)
        return self._exporter.export(item.paper, citation_format)

    def archive(self, item_id: str) -> None:
        """Archive a paper the researcher has finished with. Implements UC-10."""
        item = self.get_item(item_id)
        item.archive()

    def set_relevance_threshold(self, value: float) -> None:
        """Change the relevance threshold. Implements UC-11."""
        self._scorer.set_threshold(value)

    def get_relevance_threshold(self) -> float:
        """Return the relevance threshold. Implements UC-11."""
        return self._scorer.threshold

    def get_feed(self) -> list[ReadingQueueItem]:
        """Return discovered papers, highest relevance score first. Implements UC-01."""
        items = [item for item in self._items.values() if item.status is ReadingStatus.DISCOVERED]
        return sorted(items, key=lambda item: (-item.relevance_score, item.item_id))

    def get_reading_queue(self) -> list[ReadingQueueItem]:
        """Return the reading queue in queue position order. Implements UC-05."""
        items = [item for item in self._items.values() if item.is_in_queue()]
        return sorted(items, key=lambda item: item.queue_position)

    def get_archive(self) -> list[ReadingQueueItem]:
        """Return archived papers ordered by item id. Implements UC-10."""
        items = [item for item in self._items.values() if item.status is ReadingStatus.ARCHIVED]
        return sorted(items, key=lambda item: item.item_id)

    def get_subscribed_topics(self) -> list[ResearchTopic]:
        """Return subscribed topics ordered by name. Implements UC-04."""
        topics = [topic for topic in self._topics.values() if topic.is_subscribed]
        return sorted(topics, key=lambda topic: topic.name)

    def get_all_topics(self) -> list[ResearchTopic]:
        """Return every topic ordered by name. Implements UC-04."""
        return sorted(self._topics.values(), key=lambda topic: topic.name)

    def get_all_items(self) -> list[ReadingQueueItem]:
        """Return every item ordered by item id. Implements UC-02."""
        return sorted(self._items.values(), key=lambda item: item.item_id)

    def get_topic(self, topic_name: str) -> ResearchTopic:
        """Return one topic by name, subscribed or not. Implements UC-04."""
        name = _normalize(topic_name)
        topic = self._topics.get(name)
        if topic is None:
            raise InvalidInputError(f"No topic named '{name}'.")
        return topic

    def get_item(self, item_id: str) -> ReadingQueueItem:
        """Return one item by id. Implements UC-05."""
        item = self._items.get(item_id)
        if item is None:
            raise InvalidInputError(f"No paper with id '{item_id}'.")
        return item

    def _fetch_papers(self, topic: ResearchTopic) -> FetchSummary:
        new_count = 0
        updated_count = 0
        ignored_count = 0
        auto_archived_count = 0
        for paper in self._arxiv.search(topic.name, self.MAX_RESULTS):
            existing = self._find_duplicate(paper)
            if existing is None:
                score = self._scorer.score(paper, topic.keywords)
                item = ReadingQueueItem(paper.arxiv_id, paper, topic, score)
                self._items[item.item_id] = item
                new_count += 1
                if self._scorer.is_below_threshold(score):
                    item.auto_archive()
                    auto_archived_count += 1
            elif paper.is_newer_than(existing.paper):
                existing.apply_new_version(paper)
                updated_count += 1
            else:
                ignored_count += 1
        return FetchSummary(topic.name, new_count, updated_count, ignored_count, auto_archived_count)

    def _find_duplicate(self, paper: ArxivPaper) -> Optional[ReadingQueueItem]:
        for item in self._items.values():
            if item.item_id == paper.arxiv_id or item.paper.arxiv_id == paper.arxiv_id:
                return item
        for item in self._items.values():
            if item.paper.normalized_title() == paper.normalized_title():
                return item
        return None

    def _next_queue_position(self) -> int:
        positions = [item.queue_position for item in self._items.values() if item.queue_position is not None]
        return max(positions) + 1 if positions else 1
