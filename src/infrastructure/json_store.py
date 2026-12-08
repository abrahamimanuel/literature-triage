"""Atomic JSON persistence for the engine's state."""

import json
import os
import tempfile
from datetime import date, datetime

from src.domain import (
    ArchiveReason,
    ArxivGateway,
    ArxivPaper,
    Note,
    PdfStore,
    ReadingQueueItem,
    ReadingStatus,
    ResearchTopic,
    TriageEngine,
)


def _topic_to_dict(topic: ResearchTopic) -> dict:
    return {
        "name": topic.name,
        "keywords": list(topic.keywords),
        "daily_download_limit": topic.daily_download_limit,
        "downloads_today": topic.downloads_today,
        "quota_date": topic.quota_date.isoformat() if topic.quota_date is not None else None,
        "is_subscribed": topic.is_subscribed,
    }


def _topic_from_dict(data: dict) -> ResearchTopic:
    return ResearchTopic(
        name=data["name"],
        keywords=data["keywords"],
        daily_download_limit=data["daily_download_limit"],
        downloads_today=data["downloads_today"],
        quota_date=date.fromisoformat(data["quota_date"]) if data["quota_date"] is not None else None,
        is_subscribed=data["is_subscribed"],
    )


def _paper_to_dict(paper: ArxivPaper) -> dict:
    return {
        "arxiv_id": paper.arxiv_id,
        "version": paper.version,
        "title": paper.title,
        "authors": list(paper.authors),
        "abstract": paper.abstract,
        "primary_category": paper.primary_category,
        "published": paper.published.isoformat() if paper.published is not None else None,
        "updated": paper.updated.isoformat(),
        "abs_url": paper.abs_url,
        "pdf_url": paper.pdf_url,
    }


def _paper_from_dict(data: dict) -> ArxivPaper:
    return ArxivPaper(
        arxiv_id=data["arxiv_id"],
        version=data["version"],
        title=data["title"],
        authors=list(data["authors"]),
        abstract=data["abstract"],
        primary_category=data["primary_category"],
        published=datetime.fromisoformat(data["published"]) if data["published"] is not None else None,
        updated=datetime.fromisoformat(data["updated"]),
        abs_url=data["abs_url"],
        pdf_url=data["pdf_url"],
    )


def _note_to_dict(note: Note) -> dict:
    return {"text": note.text, "created_at": note.created_at.isoformat()}


def _note_from_dict(data: dict) -> Note:
    return Note(text=data["text"], created_at=datetime.fromisoformat(data["created_at"]))


def _item_to_dict(item: ReadingQueueItem) -> dict:
    return {
        "item_id": item.item_id,
        "topic": item.topic.name,
        "relevance_score": item.relevance_score,
        "status": item.status.name,
        "queue_position": item.queue_position,
        "pdf_path": item.pdf_path,
        "new_version_available": item.new_version_available,
        "archive_reason": item.archive_reason.name if item.archive_reason is not None else None,
        "notes": [_note_to_dict(note) for note in item.notes],
        "paper": _paper_to_dict(item.paper),
    }


def _item_from_dict(data: dict, topics_by_name: dict[str, ResearchTopic]) -> ReadingQueueItem:
    topic = topics_by_name.get(data["topic"])
    if topic is None:
        raise ValueError(f"item '{data['item_id']}' refers to unknown topic '{data['topic']}'")
    return ReadingQueueItem(
        item_id=data["item_id"],
        paper=_paper_from_dict(data["paper"]),
        topic=topic,
        relevance_score=data["relevance_score"],
        status=ReadingStatus[data["status"]],
        queue_position=data["queue_position"],
        pdf_path=data["pdf_path"],
        notes=[_note_from_dict(note) for note in data["notes"]],
        new_version_available=data["new_version_available"],
        archive_reason=ArchiveReason[data["archive_reason"]] if data["archive_reason"] is not None else None,
    )


class JsonStateStore:
    """Loads and saves the engine's topics, items, and threshold. Implements the JSON store in design/01_problem_brief.md section 7."""

    def __init__(self, path: str = "data/store.json") -> None:
        self._path = path

    def load(self, arxiv: ArxivGateway, pdf_store: PdfStore) -> TriageEngine:
        """Rebuild an engine from the saved file, or start empty."""
        try:
            with open(self._path, "r", encoding="utf-8") as file:
                data = json.load(file)
        except FileNotFoundError:
            return TriageEngine(arxiv, pdf_store)
        except (OSError, ValueError) as error:
            raise ValueError(f"Could not read the saved data in '{self._path}' ({error}). Fix the file, or move it somewhere else to start with an empty library.") from error
        try:
            return self._rebuild(data, arxiv, pdf_store)
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError(f"Could not read the saved data in '{self._path}' ({error}). Fix the file, or move it somewhere else to start with an empty library.") from error

    def save(self, engine: TriageEngine) -> None:
        """Write the engine's state atomically to the saved file."""
        data = {
            "threshold": engine.get_relevance_threshold(),
            "topics": [_topic_to_dict(topic) for topic in engine.get_all_topics()],
            "items": [_item_to_dict(item) for item in engine.get_all_items()],
        }
        folder = os.path.dirname(self._path) or "."
        os.makedirs(folder, exist_ok=True)
        fd, temp_path = tempfile.mkstemp(dir=folder, prefix="store-", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as file:
                json.dump(data, file, indent=2)
            os.replace(temp_path, self._path)
        except BaseException:
            if os.path.exists(temp_path):
                os.remove(temp_path)
            raise

    def _rebuild(self, data: dict, arxiv: ArxivGateway, pdf_store: PdfStore) -> TriageEngine:
        topics = [_topic_from_dict(topic) for topic in data.get("topics", [])]
        topics_by_name = {topic.name: topic for topic in topics}
        items = [_item_from_dict(item, topics_by_name) for item in data.get("items", [])]
        return TriageEngine(
            arxiv,
            pdf_store,
            topics=topics,
            items=items,
            threshold=data.get("threshold", 20.0),
        )
