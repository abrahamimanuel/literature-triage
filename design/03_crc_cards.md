# CRC cards (Class, Responsibility, Collaborator)

## 1. Class overview

| Class | Kind | Purpose |
| :--- | :--- | :--- |
| `TriageEngine` | Application facade / controller | The single entry point the UI calls. Runs every use case. |
| `ResearchTopic` | Entity | A subscribed search topic with its keywords and daily download quota |
| `ArxivPaper` | Value object | One version of an arXiv paper's metadata |
| `ReadingQueueItem` | Stateful entity | Tracks one paper through the reading lifecycle |
| `Note` | Value object | One note the researcher wrote on a paper |
| `RelevanceScorer` | Domain service | Scores papers and holds the relevance threshold |
| `BibtexExporter` | Domain service | Builds citations in BibTeX and APA format |
| `FetchSummary` | Value object | Counts what happened during one fetch |
| `ArxivGateway` | Interface (port) | What the domain needs from arXiv: search and PDF download |
| `PdfStore` | Interface (port) | What the domain needs from local storage: save and delete a PDF |

Enumerations:

* `ReadingStatus`: `DISCOVERED`, `TRIAGED`, `DOWNLOADED`, `ANNOTATED`, `ARCHIVED`
* `CitationFormat`: `BIBTEX`, `APA`
* `ArchiveReason`: `LOW_RELEVANCE`, `BY_RESEARCHER`

`BibtexExporter` keeps the name given in the project brief even though it also produces APA. The brief lists it as a required domain class.

## 2. CRC cards

### Class: `TriageEngine` (application facade / controller)

| Knows | Does | Collaborators |
| :--- | :--- | :--- |
| All topics, subscribed or not (`topics: dict[str, ResearchTopic]`, keyed by lower-case name)<br>All items (`items: dict[str, ReadingQueueItem]`, keyed by `item_id`)<br>`scorer: RelevanceScorer`<br>`exporter: BibtexExporter`<br>`arxiv: ArxivGateway`<br>`pdf_store: PdfStore` | Subscribes a topic and fetches its papers, returning a `FetchSummary`: `search_topic(query)` (`UC-01`)<br>Fetches, deduplicates, and scores papers, returning a `FetchSummary`: `refresh_topic(topic_name)` (`UC-02`, `UC-03`)<br>Edits a topic: `update_topic_keywords(topic_name, keywords)`, `set_topic_daily_limit(topic_name, limit)`, `unsubscribe_topic(topic_name)` (`UC-04`)<br>Ticks a paper: `add_to_queue(item_id)` (`UC-05`)<br>Unticks a paper and deletes its PDF: `remove_from_queue(item_id)` (`UC-06`)<br>Downloads a PDF: `download_pdf(item_id, today)` (`UC-07`)<br>Adds a note: `annotate(item_id, text, now)` (`UC-08`)<br>Exports a citation: `export_citation(item_id, citation_format)` (`UC-09`)<br>Archives a paper: `archive(item_id)` (`UC-10`)<br>Changes and reports the threshold: `set_relevance_threshold(value)`, `get_relevance_threshold()` (`UC-11`)<br>Lists views for the UI: `get_feed()`, `get_reading_queue()`, `get_archive()`, `get_subscribed_topics()`<br>Looks up one topic or item: `get_topic(topic_name)`, `get_item(item_id)`<br>Hands its full state to the save file: `get_all_topics()`, `get_all_items()` | `ResearchTopic`<br>`ArxivPaper`<br>`ReadingQueueItem`<br>`RelevanceScorer`<br>`BibtexExporter`<br>`FetchSummary`<br>`ArxivGateway`<br>`PdfStore` |

Notes:

* The constructor builds its own `RelevanceScorer(threshold)` and `BibtexExporter()`. It stores the given topics and items in its dictionaries, keyed by `name` and `item_id`.
* `get_feed()` returns `DISCOVERED` items, highest relevance score first, with equal scores ordered by `item_id`. `get_reading_queue()` returns `TRIAGED`, `DOWNLOADED`, and `ANNOTATED` items in queue position order (BR-08). `get_archive()` returns `ARCHIVED` items ordered by `item_id`. `get_subscribed_topics()` and `get_all_topics()` are ordered by `name`. `get_all_items()` is ordered by `item_id`.
* The engine finds duplicates with `find_duplicate(paper)` (BR-03). It first looks for an item whose `item.item_id` or `item.paper.arxiv_id` equals the fetched `paper.arxiv_id`. Only if there is none does it look for an item whose `item.paper.normalized_title()` equals the fetched `paper.normalized_title()`. It returns the first match, or `None`. The arXiv ID check comes first so that a new version with a changed title updates its item instead of creating a second item with the same `item_id`.
* In `download_pdf`, the engine runs every check before it changes anything: item checks, then the topic quota, then the arXiv download, then saving the file. Only after all of these succeed does it record the download on the topic and the item (BR-20). If `topic.remaining_downloads(today)` is 0, the engine raises `DownloadQuotaExceededError` before contacting arXiv.
* A new item's `item_id` is the arXiv ID of the first version fetched. It never changes, even when a newer paper with the same title but a different arXiv ID replaces it. After that, `item.paper.arxiv_id` and `item_id` differ, and that is expected (BR-04).
* If `pdf_store.save` raises (for example, the disk is full), `download_pdf` lets the error propagate unchanged. Nothing has been recorded on the topic or the item at that point, so no state changes.
* `remove_from_queue(item_id)` works in this order: if `item.is_in_queue()` is false it raises `InvalidStateTransitionError`; if `item.pdf_path` is not `None` it calls `pdf_store.delete(item.pdf_path)`; only then does it call `item.remove_from_queue()`. If `pdf_store.delete` raises, the error propagates unchanged and the item has not been touched (BR-09).
* Methods that depend on the date take it as a parameter (`today`, `now`), so tests can control time.
* A newly ticked item gets a queue position one higher than the highest position currently in the queue, so it always lands at the end (BR-08). The engine works this out from the items each time it is needed.
* Every method that takes a `topic_name` normalises it the same way as `ResearchTopic.from_query` before looking it up.
* `get_topic` and `get_item` raise `InvalidInputError` for an unknown name or id (BR-19). `get_topic` also finds unsubscribed topics.
* `refresh_topic`, `update_topic_keywords`, `set_topic_daily_limit`, and `unsubscribe_topic` work only on subscribed topics. For an unsubscribed topic they raise `InvalidInputError` (BR-19).

### Class: `ResearchTopic` (entity)

| Knows | Does | Collaborators |
| :--- | :--- | :--- |
| `name: str`<br>`keywords: list[str]`<br>`daily_download_limit: int` (default 10)<br>`downloads_today: int`<br>`quota_date: Optional[date]`<br>`is_subscribed: bool` | Builds a new topic from a search query, taking keywords from the query's words: `from_query(query)` (`UC-01`)<br>Replaces its keywords: `update_keywords(keywords)` (`UC-04`)<br>Changes its limit: `set_daily_limit(limit)` (`UC-04`)<br>Leaves or rejoins the subscription list: `unsubscribe()`, `resubscribe()` (`UC-04`, `UC-01`)<br>Reports how many downloads are left today, starting a new count when the date changes: `remaining_downloads(today)` (`UC-07`)<br>Counts one download, or refuses when the limit is reached: `record_download(today)` (`UC-07`) | None |

Notes:

* `from_query` normalises the query (lower case, trimmed, any run of whitespace collapsed to one space) and uses it as `name`. The keywords are the words of `name` in order, with repeats removed (BR-01).
* `update_keywords` lower-cases and trims each keyword, drops blank ones, and removes repeats while keeping the first occurrence's position. If nothing is left, it raises `InvalidInputError`.
* `update_keywords`, `set_daily_limit`, and `from_query` raise `InvalidInputError` for an empty keyword list, a limit below 1, or an empty query (BR-19).
* `remaining_downloads(today)` does not change anything. It returns `daily_download_limit` when `quota_date` is not `today`, and otherwise `max(0, daily_download_limit - downloads_today)`.
* `record_download(today)` first starts a new count if `quota_date` is not `today` (sets `downloads_today = 0` and `quota_date = today`). It then raises `DownloadQuotaExceededError` if no downloads are left (BR-10), or adds one to `downloads_today`.
* Unsubscribing keeps the topic object, because its papers still point to it and still use its quota (BR-02).

### Class: `ArxivPaper` (value object)

| Knows | Does | Collaborators |
| :--- | :--- | :--- |
| `arxiv_id: str` (without version, e.g. `1412.6980`)<br>`version: int`<br>`title: str`<br>`authors: list[str]`<br>`abstract: str`<br>`primary_category: str`<br>`published: Optional[datetime]`<br>`updated: datetime`<br>`abs_url: str`<br>`pdf_url: str` | Gives its title in normalised form for duplicate checks: `normalized_title()` (`UC-02`)<br>Says whether it is a newer version than another paper: `is_newer_than(other)` (`UC-02`)<br>Lists any citation fields that are missing or invalid: `missing_citation_fields()` (`UC-02`, `UC-09`)<br>Says whether all citation fields passed: `metadata_verified` (derived from `missing_citation_fields()`) (`UC-09`) | None |

Notes:

* An `ArxivPaper` never changes after it is created. A newer version is a new `ArxivPaper` object.
* `metadata_verified` is calculated from the paper's own fields each time it is read (BR-15).
* `missing_citation_fields()` checks these fields in this order and returns the names of the ones that fail:
  * `"arxiv_id"`: must match the new style `NNNN.NNNNN` (four digits, a dot, four or five digits) or the old style `archive/NNNNNNN` (for example `hep-th/9901001`).
  * `"title"`: must not be blank.
  * `"authors"`: must contain at least one non-blank name.
  * `"published"`: must not be `None`.
  * `"abs_url"`: must start with `https://arxiv.org/abs/` or `http://arxiv.org/abs/`.
* `normalized_title()` returns the title in lower case, trimmed, with repeated whitespace collapsed to one space (BR-03).
* `is_newer_than(other)` returns `self.updated > other.updated` (BR-04).

### Class: `ReadingQueueItem` (stateful entity)

| Knows | Does | Collaborators |
| :--- | :--- | :--- |
| `item_id: str`<br>`paper: ArxivPaper`<br>`topic: ResearchTopic`<br>`status: ReadingStatus`<br>`relevance_score: float`<br>`queue_position: Optional[int]`<br>`pdf_path: Optional[str]`<br>`notes: list[Note]`<br>`new_version_available: bool`<br>`archive_reason: Optional[ArchiveReason]` | Enforces the state machine in `05_state_diagram.puml`:<br>Archives itself for low relevance: `auto_archive()` (`UC-03`)<br>Joins the reading queue: `add_to_queue(position)` (`UC-05`)<br>Leaves the queue and drops its PDF and notes: `remove_from_queue()` (`UC-06`)<br>Checks that a download is allowed: `ensure_can_download()` (`UC-07`)<br>Records a finished download: `mark_downloaded(pdf_path)` (`UC-07`)<br>Adds a note: `add_note(note)` (`UC-08`)<br>Archives itself at the researcher's request: `archive()` (`UC-10`)<br>Takes a newer version of its paper: `apply_new_version(paper)` (`UC-02`)<br>Says whether it is in the reading queue: `is_in_queue()` | `ArxivPaper`<br>`ResearchTopic`<br>`Note` |

Notes:

* Any method called in a status that does not allow it raises `InvalidStateTransitionError` and changes nothing (BR-18).
* `ensure_can_download()` raises `DuplicateDownloadError` when the item already has a PDF and `new_version_available` is false (BR-12).
* `remove_from_queue()` clears `pdf_path`, `notes`, `queue_position`, and `new_version_available`, then returns the path of the PDF it dropped (BR-09). The engine deletes that file before calling this method, so a failed delete leaves the item unchanged.
* `apply_new_version(paper)` replaces `paper` and sets `new_version_available` to true, except in `ARCHIVED`, where it replaces `paper` and leaves the flag false. It never changes `status`, `notes`, `queue_position`, `topic`, or `relevance_score` (BR-04).
* `mark_downloaded(pdf_path)` always sets `new_version_available` to false, because the stored PDF is now the latest version.
* `archive()` sets `archive_reason` to `BY_RESEARCHER`, `queue_position` to `None`, and `new_version_available` to false. It keeps `pdf_path` and `notes` (BR-14).
* `ensure_can_download()` checks the status first. `DISCOVERED` or `ARCHIVED` raises `InvalidStateTransitionError` even if a PDF exists.

### Class: `Note` (value object)

| Knows | Does | Collaborators |
| :--- | :--- | :--- |
| `text: str`<br>`created_at: datetime` | Rejects empty text when created (`UC-08`) | None |

Notes:

* The constructor raises `InvalidInputError` when `text` is empty or contains only whitespace (BR-19). Otherwise it stores `text` exactly as given.

### Class: `RelevanceScorer` (domain service)

| Knows | Does | Collaborators |
| :--- | :--- | :--- |
| `threshold: float`<br>`DEFAULT_THRESHOLD = 20.0`<br>`TITLE_WEIGHT = 0.6`<br>`ABSTRACT_WEIGHT = 0.4` | Scores a paper against a list of keywords: `score(paper, keywords)` (`UC-03`)<br>Says whether a score falls below the threshold: `is_below_threshold(score)` (`UC-03`)<br>Changes the threshold: `set_threshold(value)` (`UC-11`) | `ArxivPaper` |

Notes:

* `score` returns `100 × (0.6 × title_coverage + 0.4 × abstract_coverage)`, where coverage is the fraction of keywords found in that field, ignoring case. A keyword is found when `keyword.lower() in text.lower()`, a plain substring check. The result is `round(value, 2)` (BR-05).
* A score equal to the threshold is not below it, so the paper stays `DISCOVERED` (BR-06).
* `set_threshold` raises `InvalidInputError` for a value outside 0 to 100 (BR-19).

### Class: `BibtexExporter` (domain service)

| Knows | Does | Collaborators |
| :--- | :--- | :--- |
| Nothing (stateless) | Exports a citation in the chosen format, refusing unverified papers: `export(paper, citation_format)` (`UC-09`)<br>Builds a BibTeX `@misc` entry: `to_bibtex(paper)` (`UC-09`)<br>Builds an APA 7th edition reference: `to_apa(paper)` (`UC-09`)<br>Builds a BibTeX key from the first author's last name, the year, and the first title word: `citation_key(paper)` (`UC-09`) | `ArxivPaper` |

Notes:

* `export` raises `UnverifiedMetadataError`, listing `paper.missing_citation_fields()`, when `paper.metadata_verified` is false (BR-16).
* Author names arrive as "Given Middle Last" (for example "Diederik P. Kingma"). The last space-separated word is the last name and every earlier word is a given name. A hyphenated surname such as "Smith-Jones" stays one word. Multi-word surnames such as "van der Berg" are not detected, so "Anna van der Berg" becomes last name "Berg". This is a known simplification.
* An APA initial is the first character of a given-name word followed by a period, so "Diederik P." gives "D. P." and "Jean-Luc" gives "J.".
* BibTeX: the output matches the `UC-09` example exactly. The first line is `@misc{<citation_key>,`. Then come the fields `title`, `author`, `year`, `eprint`, `archivePrefix`, `primaryClass`, `url`, in that order, one per line, each written as two spaces, the field name left-aligned in 13 characters (the length of `archivePrefix`), ` = {`, the value, and `}`. Every field line except the last ends with a comma. The last line is `}` on its own, with no trailing newline. Authors are written "Last, Given Middle" and joined with " and ". The year is `published.year`. `url` is `abs_url`.
* `citation_key(paper)`: the first author's last name, then `published.year` as four digits, then the first word of the title. The last name and the title word are each lower-cased, decomposed with Unicode NFKD (so "ü" becomes "u" plus an accent mark), and then stripped of every character that is not a letter from a to z. Digits and punctuation inside the name or the word are dropped. Examples: `kingma2014adam`, and "José Müller", 2026, "Über-Graphs for Learning" gives `muller2026ubergraphs`.
* APA: `{authors} ({year}). {title} (arXiv:{arxiv_id}). arXiv. https://doi.org/10.48550/arXiv.{arxiv_id}`. Each author is written "Last, G. M." using initials of the given names. One author is written alone. Two authors are joined with ", & ". Three to twenty authors are separated by ", " with ", & " before the last. With more than twenty, the first nineteen are listed, then ", . . . ", then the last author. The title is kept exactly as arXiv gives it.

### Class: `FetchSummary` (value object)

| Knows | Does | Collaborators |
| :--- | :--- | :--- |
| `topic_name: str`<br>`new_count: int`<br>`updated_count: int`<br>`ignored_count: int`<br>`auto_archived_count: int` | Reports the result of one fetch to the UI (`UC-01`, `UC-02`) | None |

Notes:

* `topic_name` is the topic's normalised `name`.
* `new_count` counts every item created in the fetch, including ones archived for low relevance. `auto_archived_count` is the part of `new_count` that was archived. So `new_count + updated_count + ignored_count` equals the number of papers arXiv returned.

### Interface: `ArxivGateway` (port)

| Knows | Does | Collaborators |
| :--- | :--- | :--- |
| Nothing | Returns the most recent papers matching a query: `search(query, max_results)` (`UC-02`)<br>Returns the PDF bytes of a paper: `download_pdf(paper)` (`UC-07`) | `ArxivPaper` |

Notes:

* Both methods raise `ArxivUnavailableError` when arXiv cannot be reached or returns an error (BR-20).
* Tests use an in-memory fake. The real HTTP client lives in `src/infrastructure/`.

### Interface: `PdfStore` (port)

| Knows | Does | Collaborators |
| :--- | :--- | :--- |
| Nothing | Saves PDF bytes for an item and returns the file path: `save(item_id, content)` (`UC-07`)<br>Deletes a stored PDF: `delete(pdf_path)` (`UC-06`) | None |

Notes:

* Tests use an in-memory fake. The real file storage lives in `src/infrastructure/`.

## 3. Domain exceptions

All domain exceptions inherit from `TriageError`, so the UI can catch them in one place and show the message.

| Exception | Raised by | Business rule |
| :--- | :--- | :--- |
| `InvalidStateTransitionError` | `TriageEngine.remove_from_queue` (checks `is_in_queue()` before deleting the PDF), `ReadingQueueItem` | BR-18 |
| `DownloadQuotaExceededError` | `TriageEngine.download_pdf` (checks before downloading), `ResearchTopic.record_download` (safety check) | BR-10 |
| `DuplicateDownloadError` | `ReadingQueueItem.ensure_can_download` | BR-12 |
| `UnverifiedMetadataError` | `BibtexExporter.export` | BR-16 |
| `InvalidInputError` | `ResearchTopic`, `Note`, `RelevanceScorer`, `TriageEngine` | BR-19 |
| `ArxivUnavailableError` | `ArxivGateway` implementations | BR-20 |

## 4. Classes outside the domain

These classes are not domain classes, so they have no CRC card. They are listed here so the architecture is complete.

| Class | Layer | Role |
| :--- | :--- | :--- |
| `ArxivHttpGateway` | `src/infrastructure/` | Implements `ArxivGateway` with `httpx` against the arXiv API, waiting at least 3 seconds between requests |
| `LocalPdfStore` | `src/infrastructure/` | Implements `PdfStore` with files under `data/pdfs/`, named after the item id with any `/` replaced by `_` |
| `JsonStateStore` | `src/infrastructure/` | Loads the engine's topics, items, and threshold from `data/store.json` at startup and saves them after every change, writing to a temporary file first and then renaming it |
| NiceGUI pages | `src/ui/` | Call `TriageEngine` methods and show the results. They hold no business rules. |
