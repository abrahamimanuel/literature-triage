"""The domain's exception hierarchy."""


class TriageError(Exception):
    """Base class for every domain error, so the UI can catch them in one place. Implements the exception hierarchy in design/03_crc_cards.md."""


class InvalidStateTransitionError(TriageError):
    """Raised when an action is not allowed in the item's current status. Enforces BR-18."""


class DownloadQuotaExceededError(TriageError):
    """Raised when a topic has used all of today's downloads. Enforces BR-10."""


class DuplicateDownloadError(TriageError):
    """Raised when a paper already has a PDF and no newer version. Enforces BR-12."""


class UnverifiedMetadataError(TriageError):
    """Raised when a citation is exported for an unverified paper. Enforces BR-16."""

    def __init__(self, missing_fields: list[str]) -> None:
        self.missing_fields = list(missing_fields)
        message = "Citation cannot be exported. Missing or invalid fields: " + ", ".join(self.missing_fields)
        super().__init__(message)


class InvalidInputError(TriageError):
    """Raised when an input is empty or out of range. Enforces BR-19."""


class ArxivUnavailableError(TriageError):
    """Raised when arXiv cannot be reached or returns an error. Enforces BR-20."""
