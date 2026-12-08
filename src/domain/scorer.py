"""The relevance scoring service."""

from .exceptions import InvalidInputError
from .paper import ArxivPaper


class RelevanceScorer:
    """Scores papers against a topic's keywords and holds the threshold. Implements UC-03."""

    TITLE_WEIGHT = 0.6
    ABSTRACT_WEIGHT = 0.4
    DEFAULT_THRESHOLD = 20.0

    def __init__(self, threshold: float = 20.0) -> None:
        self.threshold = threshold

    def score(self, paper: ArxivPaper, keywords: list[str]) -> float:
        """Score a paper from 0 to 100 against a keyword list. Implements BR-05."""
        if not keywords:
            return 0.0
        title_coverage = self._coverage(paper.title, keywords)
        abstract_coverage = self._coverage(paper.abstract, keywords)
        value = 100 * (self.TITLE_WEIGHT * title_coverage + self.ABSTRACT_WEIGHT * abstract_coverage)
        return round(value, 2)

    def is_below_threshold(self, score: float) -> bool:
        """Whether a score falls below the threshold. Implements BR-06."""
        return score < self.threshold

    def set_threshold(self, value: float) -> None:
        """Change the relevance threshold. Implements UC-11."""
        if value < 0 or value > 100:
            raise InvalidInputError("The relevance threshold must be between 0 and 100.")
        self.threshold = value

    @staticmethod
    def _coverage(text: str, keywords: list[str]) -> float:
        found = sum(1 for keyword in keywords if keyword.lower() in text.lower())
        return found / len(keywords)
