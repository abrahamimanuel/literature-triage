# Use case model

## 1. Actors

| Actor | Type | Description |
| :--- | :--- | :--- |
| Researcher | Primary | The only human user. Searches topics, picks papers to read, downloads PDFs, writes notes, exports citations, and archives finished papers. |
| arXiv API | Secondary (external system) | Returns paper metadata for a search query and serves PDF files. The system calls it when fetching papers (`UC-02`) and downloading PDFs (`UC-07`). |

## 2. Use case diagram (PlantUML)

```plantuml
@startuml
left to right direction
skinparam packageStyle rectangle

actor "Researcher" as Researcher
actor "arXiv API" as Arxiv <<external system>>

rectangle "Literature Triage & arXiv Digest Engine" {
  usecase "UC-01: Search and subscribe to topic" as UC01
  usecase "UC-02: Fetch and deduplicate papers" as UC02
  usecase "UC-03: Score relevance and auto-archive" as UC03
  usecase "UC-04: Manage topic subscriptions" as UC04
  usecase "UC-05: Add paper to reading queue" as UC05
  usecase "UC-06: Remove paper from reading queue" as UC06
  usecase "UC-07: Download paper PDF" as UC07
  usecase "UC-08: Annotate paper" as UC08
  usecase "UC-09: Export citation" as UC09
  usecase "UC-10: Archive paper" as UC10
  usecase "UC-11: Configure relevance threshold" as UC11
}

Researcher --> UC01
Researcher --> UC04
Researcher --> UC05
Researcher --> UC06
Researcher --> UC07
Researcher --> UC08
Researcher --> UC09
Researcher --> UC10
Researcher --> UC11

UC01 ..> UC02 : <<include>>
UC02 ..> UC04 : <<extend>>\n(Refresh topic)
UC02 ..> UC03 : <<include>>

UC02 --> Arxiv
UC07 --> Arxiv
@enduml
```

`UC-01` always fetches papers, so it includes `UC-02`. `UC-04` fetches papers only when the researcher chooses Refresh, so `UC-02` extends `UC-04` at that point. Every paper that `UC-02` adds is scored, so `UC-02` includes `UC-03`.

## 3. Detailed use case descriptions

### UC-01: Search and subscribe to topic

* Primary actor: Researcher
* Secondary actor: arXiv API
* Business rules: BR-01
* Preconditions: The application is running.
* Postconditions: The topic is in the subscription list, and its papers are fetched, deduplicated, and scored.

Main success scenario:

1. Researcher enters a search query, for example "graph neural network".
2. System normalises the query (lower case, trimmed, any run of whitespace collapsed to one space) and looks for a topic with that name. None exists, so the system creates a `ResearchTopic` whose name is the normalised query, whose keywords are the words of the normalised query, and whose daily download limit is 10. The system adds it to the subscription list.
3. System fetches and deduplicates papers for the topic (includes `UC-02`).
4. System shows the topic's `DISCOVERED` papers in the feed, highest relevance score first.

Extensions:

* 1a. The query is empty or contains only spaces: System raises `InvalidInputError`. No topic is created and nothing is fetched.
* 2a. A topic with the same name is already subscribed: System reuses it and keeps its current keywords and daily limit. The flow continues at step 3.
* 2b. A topic with the same name exists but was deleted earlier: System subscribes it again with its previous keywords and daily limit. The flow continues at step 3.
* 3a. arXiv cannot be reached: System raises `ArxivUnavailableError`. The topic stays subscribed, and no stored paper changes.

### UC-02: Fetch and deduplicate papers

* Primary actor: Researcher (through `UC-01`, or through Refresh in `UC-04`)
* Secondary actor: arXiv API
* Business rules: BR-03, BR-04, BR-15, BR-20
* Preconditions: The topic is subscribed.
* Postconditions: Every fetched paper is either stored as a new item, merged into an existing item as a newer version, or ignored. No fetched paper creates a second item for an arXiv ID or title that is already stored.

Main success scenario:

1. System asks arXiv for the 25 most recent papers that match the topic's name.
2. For each returned paper, System looks for a stored item that the paper duplicates (BR-03): first an item with the same arXiv ID, then an item with the same normalised title. No match is found.
3. System checks the paper's citation fields (BR-15), creates a `ReadingQueueItem` in `DISCOVERED` linked to the topic, and scores it (includes `UC-03`).
4. After the last paper, System reports how many papers were new, updated, ignored, and auto-archived.

Extensions:

* 1a. arXiv cannot be reached or returns an error: System raises `ArxivUnavailableError`. No stored item changes.
* 2a. The paper duplicates a stored item, and the fetched paper has a later arXiv `updated` timestamp: System replaces the item's paper metadata with the fetched version, including a changed title, checks the citation fields again, and flags the item New Version Available, unless the item is `ARCHIVED`. The item keeps its status, notes, queue position, topic, and relevance score. The flow continues with the next paper.
* 2b. The paper duplicates a stored item, and the fetched paper is the same age or older: System ignores the fetched paper. The flow continues with the next paper.
* 3a. One or more citation fields are missing or invalid: System still creates the item, but leaves `metadata_verified` false. The item can move through the reading pipeline, but its citation cannot be exported (`UC-09`).

### UC-03: Score relevance and auto-archive

* Primary actor: Researcher (through `UC-02`)
* Business rules: BR-05, BR-06
* Preconditions: A new item is in `DISCOVERED`, and its topic has at least one keyword.
* Postconditions: The item has a relevance score from 0 to 100 and is either `DISCOVERED` or `ARCHIVED`.

Main success scenario:

1. System counts how many of the topic's keywords appear in the paper's title and how many appear in its abstract, ignoring case.
2. System calculates `score = 100 × (0.6 × title_coverage + 0.4 × abstract_coverage)` and stores it on the item.
3. The score is at or above the relevance threshold, so the item stays in `DISCOVERED` and appears in the feed.

Extensions:

* 3a. The score is below the threshold: System moves the item to `ARCHIVED` and records the reason as low relevance. The item appears in the Archive view, not in the feed.

### UC-04: Manage topic subscriptions

* Primary actor: Researcher
* Business rules: BR-01, BR-02, BR-10
* Preconditions: At least one topic is subscribed.
* Postconditions: The chosen change is saved.
* Extension point: Refresh topic (`UC-02`)

Main success scenario:

1. Researcher opens the Topic Subscription Manager.
2. System lists each subscribed topic with its keywords, its daily download limit, and the number of downloads used today.
3. Researcher picks a topic and edits its keywords.
4. System replaces the topic's keywords. The new keywords are used only for papers scored from now on.

Extensions:

* 3a. Researcher chooses Refresh: System fetches new papers for the topic (`UC-02` extends here).
* 3b. Researcher changes the daily download limit: System saves the new limit. If today's downloads already reach the new limit, further downloads for this topic are blocked until tomorrow.
* 3b1. The new daily limit is less than 1: System raises `InvalidInputError`. The limit stays as it was.
* 3c. Researcher deletes the topic: System removes it from the subscription list. Papers fetched under it stay in the system and keep their link to it, so their downloads still count against its daily limit (BR-02).
* 4a. The new keyword list is empty: System raises `InvalidInputError`. The keywords stay as they were.

### UC-05: Add paper to reading queue

* Primary actor: Researcher
* Business rules: BR-07, BR-08
* Preconditions: The item is in `DISCOVERED`.
* Postconditions: The item is in `TRIAGED` at the end of the reading queue.

Main success scenario:

1. Researcher ticks the checkbox next to a paper in the feed.
2. System moves the item from `DISCOVERED` to `TRIAGED` and gives it the next queue position.
3. The paper leaves the feed and appears at the end of the reading queue.

Extensions:

* 2a. The item is not in `DISCOVERED` (for example, it is `ARCHIVED`): System raises `InvalidStateTransitionError`. The item does not change.

### UC-06: Remove paper from reading queue

* Primary actor: Researcher
* Business rules: BR-09, BR-11
* Preconditions: The item is in `TRIAGED`, `DOWNLOADED`, or `ANNOTATED`.
* Postconditions: The item is in `DISCOVERED`, has no PDF and no notes, and has no queue position. The topic's download count for today is unchanged.

Main success scenario:

1. Researcher unticks the checkbox next to a paper in the reading queue.
2. The item is `DOWNLOADED` or `ANNOTATED`, so the interface warns that the PDF and notes will be deleted and that this cannot be undone, and asks the researcher to confirm.
3. Researcher confirms.
4. System deletes the item's PDF and notes, clears its queue position and its New Version Available flag, and moves it to `DISCOVERED`.
5. The paper leaves the reading queue and returns to the feed, ranked by its relevance score.

Extensions:

* 2a. The item is `TRIAGED`: There is no PDF or note to lose, so the interface skips the warning. The flow continues at step 4.
* 3a. Researcher cancels: Nothing changes, and the checkbox stays ticked.
* 4a. The item is not in `TRIAGED`, `DOWNLOADED`, or `ANNOTATED`: System raises `InvalidStateTransitionError`. The item does not change.
* 4b. The PDF file cannot be deleted, for example because it is open in another program: System lets the file error through. The item keeps its status, PDF, notes, and queue position, and the interface shows the error.

### UC-07: Download paper PDF

* Primary actor: Researcher
* Secondary actor: arXiv API
* Business rules: BR-10, BR-11, BR-12, BR-20
* Preconditions: The item is in the reading queue.
* Postconditions: The PDF is saved locally, the item is `DOWNLOADED`, and the topic's download count for today has gone up by one.

Main success scenario:

1. Researcher clicks Download on a paper in the reading queue.
2. System checks that the item is `TRIAGED` and has no stored PDF.
3. System checks that the item's topic has downloads left today.
4. System downloads the PDF from arXiv, saves it locally, records its path on the item, adds one to the topic's download count for today, and moves the item to `DOWNLOADED`.
5. The interface shows an Open PDF link on the paper. The link opens the saved PDF in a new browser tab, both in the reading queue and later in the Archive.

Extensions:

* 2a. The item already has a PDF and is not flagged New Version Available: System raises `DuplicateDownloadError`. Nothing is downloaded.
* 2b. The item already has a PDF and is flagged New Version Available: The flow continues at step 3. In step 4 the system replaces the old PDF, clears the flag, and keeps the item's current status.
* 2c. The item is `DISCOVERED` or `ARCHIVED`: System raises `InvalidStateTransitionError`. Nothing is downloaded.
* 3a. The topic has reached its daily limit: System raises `DownloadQuotaExceededError`. Nothing is downloaded, and the count does not change.
* 4a. arXiv cannot be reached or the file transfer fails: System raises `ArxivUnavailableError`. The item's status and the topic's count do not change.

### UC-08: Annotate paper

* Primary actor: Researcher
* Business rules: BR-13
* Preconditions: The item is in `DOWNLOADED` or `ANNOTATED`.
* Postconditions: The note is stored on the item, and the item is `ANNOTATED`.

Main success scenario:

1. Researcher writes a note on a downloaded paper and saves it.
2. System adds the note to the item with the current date and time.
3. The item was `DOWNLOADED`, so System moves it to `ANNOTATED`.

Extensions:

* 1a. The note is empty or contains only spaces: System raises `InvalidInputError`. Nothing is saved.
* 2a. The item is not `DOWNLOADED` or `ANNOTATED`: System raises `InvalidStateTransitionError`. Nothing is saved.
* 3a. The item was already `ANNOTATED`: The note is added and the status stays the same.

### UC-09: Export citation

* Primary actor: Researcher
* Business rules: BR-15, BR-16, BR-17
* Preconditions: The item exists. It can be in any status.
* Postconditions: The researcher has the citation text. The item does not change.

Main success scenario:

1. Researcher clicks Export on a paper and picks BibTeX or APA.
2. System checks that the paper's `metadata_verified` is true.
3. System builds the citation in the chosen format and shows it with a Copy button and a Save to file button (`.bib` for BibTeX, `.txt` for APA).

Extensions:

* 2a. `metadata_verified` is false: System raises `UnverifiedMetadataError`, which lists the missing or invalid fields. Nothing is exported. The interface shows the export buttons as disabled, with the missing fields as a tooltip.

Example output for arXiv paper 1412.6980. The BibTeX key is the first author's last name, the year, and the first word of the title, all in lower case. The title is kept exactly as arXiv gives it.

```bibtex
@misc{kingma2014adam,
  title         = {Adam: A Method for Stochastic Optimization},
  author        = {Kingma, Diederik P. and Ba, Jimmy},
  year          = {2014},
  eprint        = {1412.6980},
  archivePrefix = {arXiv},
  primaryClass  = {cs.LG},
  url           = {https://arxiv.org/abs/1412.6980}
}
```

```text
Kingma, D. P., & Ba, J. (2014). Adam: A Method for Stochastic Optimization (arXiv:1412.6980). arXiv. https://doi.org/10.48550/arXiv.1412.6980
```

### UC-10: Archive paper

* Primary actor: Researcher
* Business rules: BR-14
* Preconditions: The item is in `DOWNLOADED` or `ANNOTATED`.
* Postconditions: The item is `ARCHIVED`, is no longer in the reading queue, still has its PDF and notes, and is not flagged New Version Available.

Main success scenario:

1. Researcher clicks Archive on a paper in the reading queue.
2. The interface asks the researcher to confirm and says that archiving cannot be undone.
3. Researcher confirms.
4. System moves the item to `ARCHIVED`, records the reason as archived by the researcher, and clears the New Version Available flag. The PDF and notes stay.
5. The paper leaves the reading queue and appears in the Archive view.

Extensions:

* 3a. Researcher cancels: Nothing changes.
* 4a. The item is not `DOWNLOADED` or `ANNOTATED`: System raises `InvalidStateTransitionError`. The item does not change.

### UC-11: Configure relevance threshold

* Primary actor: Researcher
* Business rules: BR-06
* Preconditions: None.
* Postconditions: The new threshold is saved and applies to papers scored from now on.

Main success scenario:

1. Researcher opens Settings and enters a new relevance threshold.
2. System checks that the value is a number from 0 to 100.
3. System saves the threshold. Papers already stored keep their status.

Extensions:

* 2a. The value is outside 0 to 100 or is not a number: System raises `InvalidInputError`. The threshold stays as it was.

## 4. Exceptions raised by use cases

| Exception | Raised when | Use cases | Business rules |
| :--- | :--- | :--- | :--- |
| `InvalidStateTransitionError` | An action is not allowed in the item's current status | UC-05, UC-06, UC-07, UC-08, UC-10 | BR-18 |
| `DownloadQuotaExceededError` | The topic has used all of today's downloads | UC-07 | BR-10 |
| `DuplicateDownloadError` | The item already has a PDF and no newer version | UC-07 | BR-12 |
| `UnverifiedMetadataError` | Export is attempted while `metadata_verified` is false | UC-09 | BR-16 |
| `InvalidInputError` | A query, keyword list, note, limit, or threshold is empty or out of range | UC-01, UC-04, UC-08, UC-11 | BR-19 |
| `ArxivUnavailableError` | arXiv cannot be reached or returns an error | UC-01, UC-02, UC-07 | BR-20 |

## 5. Traceability: business rules to use cases

| Rule | Use cases |
| :--- | :--- |
| BR-01 Auto-subscription | UC-01, UC-04 |
| BR-02 Topic deletion | UC-04 |
| BR-03 Duplicate by arXiv ID or title | UC-02 |
| BR-04 Latest version wins | UC-02 |
| BR-05 Relevance score | UC-03 |
| BR-06 Auto-archive threshold | UC-03, UC-11 |
| BR-07 Manual queue entry | UC-05 |
| BR-08 Queue order | UC-05 |
| BR-09 Queue removal | UC-06 |
| BR-10 Daily download quota | UC-04, UC-07 |
| BR-11 No refund | UC-06, UC-07 |
| BR-12 No duplicate download | UC-07 |
| BR-13 Annotation | UC-08 |
| BR-14 Archiving | UC-10 |
| BR-15 Automatic metadata verification | UC-02, UC-09 |
| BR-16 Export guard | UC-09 |
| BR-17 Citation formats | UC-09 |
| BR-18 Illegal transitions | UC-05, UC-06, UC-07, UC-08, UC-10 |
| BR-19 Input validation | UC-01, UC-04, UC-08, UC-11 |
| BR-20 arXiv failures | UC-01, UC-02, UC-07 |
