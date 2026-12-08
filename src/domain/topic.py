"""The subscribed search topic entity."""

from datetime import date
from typing import Optional

from .exceptions import DownloadQuotaExceededError, InvalidInputError


def _normalize(text: str) -> str:
    """Lower-case text and collapse every run of whitespace to one space."""
    return " ".join(text.split()).lower()


def _dedupe(words: list[str]) -> list[str]:
    """Return the words with repeats removed, keeping the first occurrence."""
    seen: set[str] = set()
    result: list[str] = []
    for word in words:
        if word not in seen:
            seen.add(word)
            result.append(word)
    return result


def _quota_exceeded_message(topic: "ResearchTopic") -> str:
    return (
        f"Daily download limit reached for '{topic.name}' "
        f"({topic.daily_download_limit} of {topic.daily_download_limit}). Try again tomorrow."
    )


class ResearchTopic:
    """A subscribed search topic with its keywords and daily download quota. Implements UC-04."""

    DEFAULT_DAILY_LIMIT = 10

    def __init__(
        self,
        name: str,
        keywords: list[str],
        daily_download_limit: int = 10,
        downloads_today: int = 0,
        quota_date: Optional[date] = None,
        is_subscribed: bool = True,
    ) -> None:
        self.name = name
        self.keywords = list(keywords)
        self.daily_download_limit = daily_download_limit
        self.downloads_today = downloads_today
        self.quota_date = quota_date
        self.is_subscribed = is_subscribed

    @staticmethod
    def from_query(query: str) -> "ResearchTopic":
        """Build a topic from a search query, taking keywords from the query's words. Implements UC-01."""
        name = _normalize(query)
        if not name:
            raise InvalidInputError("The search query cannot be empty.")
        return ResearchTopic(name=name, keywords=_dedupe(name.split()))

    def update_keywords(self, keywords: list[str]) -> None:
        """Replace the keywords, keeping trimmed lower-case non-blank entries. Implements UC-04."""
        cleaned = _dedupe([keyword.strip().lower() for keyword in keywords if keyword.strip()])
        if not cleaned:
            raise InvalidInputError("The keyword list cannot be empty.")
        self.keywords = cleaned

    def set_daily_limit(self, limit: int) -> None:
        """Change the daily download limit. Implements UC-04."""
        if limit < 1:
            raise InvalidInputError("The daily download limit must be at least 1.")
        self.daily_download_limit = limit

    def unsubscribe(self) -> None:
        """Remove this topic from the subscription list. Implements UC-04."""
        self.is_subscribed = False

    def resubscribe(self) -> None:
        """Put this topic back in the subscription list. Implements UC-01."""
        self.is_subscribed = True

    def remaining_downloads(self, today: date) -> int:
        """How many downloads are left today. Implements UC-07."""
        if self.quota_date != today:
            return self.daily_download_limit
        return max(0, self.daily_download_limit - self.downloads_today)

    def record_download(self, today: date) -> None:
        """Count one download, or refuse when the daily limit is reached. Implements UC-07."""
        if self.quota_date != today:
            self.downloads_today = 0
            self.quota_date = today
        if self.downloads_today >= self.daily_download_limit:
            raise DownloadQuotaExceededError(_quota_exceeded_message(self))
        self.downloads_today += 1
