# Problem brief: Automated Literature Triage & arXiv Digest Engine

## 1. Stakeholder interview summary

The stakeholder is a graduate researcher who follows several research topics on arXiv. The system calls this person the Researcher, and they are its only actor.

Current pain points:

* The researcher checks arXiv listings and RSS feeds by hand every morning.
* One preprint often appears several times (v1, v2, v3), so the researcher ends up reading the same paper more than once.
* There is no ranking. The researcher has to read every abstract to decide whether a paper matters.
* Nothing records which papers were picked for reading, which were downloaded, or which have notes.
* Citations are typed by hand, and downloading many PDFs in one sitting can trip arXiv's rate limits.

Goal: a domain engine with a NiceGUI desktop interface. The researcher searches arXiv by topic. The system drops duplicate papers, ranks the rest by relevance, and archives irrelevant ones on its own. Papers the researcher picks then move through a reading pipeline that ends with citation export.

## 2. System scope

In scope:

* Searching arXiv by topic. Every searched topic is added to the subscription list automatically (`UC-01`).
* Fetching papers for a topic and removing duplicates by arXiv ID or title, keeping the latest version (`UC-02`).
* Scoring each new paper's relevance and archiving papers that fall below the threshold (`UC-03`).
* Managing topic subscriptions: refreshing a topic, editing its keywords, changing its daily download limit, or deleting it (`UC-04`).
* Adding a paper to the reading queue by ticking its checkbox (`UC-05`).
* Removing a paper from the reading queue by unticking it, which deletes its PDF and notes (`UC-06`).
* Downloading a queued paper's PDF within the topic's daily limit (`UC-07`).
* Writing notes on a downloaded paper (`UC-08`).
* Exporting a paper's citation as BibTeX or APA (`UC-09`).
* Archiving a paper the researcher has finished with (`UC-10`).
* Changing the relevance threshold (`UC-11`).

Out of scope:

* Embedding-based (semantic) relevance scoring. This is deferred to a later version.
* Citation styles other than BibTeX and APA 7th edition.
* Paper sources other than arXiv, such as Semantic Scholar or IEEE Xplore.
* Scheduled or background fetching. The system fetches only when the researcher searches or refreshes a topic.
* User accounts, login, and sharing between users.
* Sync with reference managers like Zotero or Mendeley.
* Reading or analysing the text inside PDFs.

## 3. Reading lifecycle overview

Each fetched paper is wrapped in a `ReadingQueueItem`. The item's `ReadingStatus` follows the lifecycle below. The full state machine, with triggers and guards, is in `design/05_state_diagram.puml`.

| Status | Meaning | Shown in |
| :--- | :--- | :--- |
| `DISCOVERED` | Fetched, not a duplicate, and scored at or above the threshold. The researcher has not picked it yet. | Relevance-ranked feed |
| `TRIAGED` | Ticked by the researcher and waiting in the reading queue | Reading queue |
| `DOWNLOADED` | The PDF is saved locally | Reading queue |
| `ANNOTATED` | The researcher has written at least one note | Reading queue |
| `ARCHIVED` | Finished by the researcher, or archived automatically for low relevance | Archive |

## 4. Domain invariants and business rules

### Topics and fetching

BR-01 Auto-subscription. When the researcher searches a topic, the system adds it to the subscription list as a `ResearchTopic`. The topic's name is the query in lower case, trimmed, with any run of whitespace collapsed to one space, so "Graph  Neural Network " and "graph neural network" are the same topic. Searching a topic that is already subscribed reuses the existing one. Searching a topic the researcher deleted earlier subscribes it again with its previous keywords and limit. The topic's keywords start as the distinct lower-case words of the search query, and the researcher can edit them later.

BR-02 Topic deletion. The researcher can delete a subscribed topic at any time. This removes the topic from the subscription list only. Papers already fetched under that topic stay in the system and keep their link to it, so downloading them still counts against that topic's daily limit (BR-10).

### Deduplication

BR-03 Duplicate by arXiv ID or title. A fetched paper duplicates a stored item when either of these holds. The system checks them in this order:

1. The paper's arXiv ID equals the item's `item_id` or the arXiv ID of the item's current paper. Authors sometimes change the title between versions, and this check still treats the new version as the same paper.
2. The paper's title matches the title of the item's current paper after normalisation. Normalisation ignores letter case, trims leading and trailing whitespace, and collapses any run of whitespace (spaces, tabs, line breaks) into one space. Punctuation is compared as is. This check catches the same paper uploaded again under a new arXiv ID.

Different arXiv versions of the same paper count as duplicates.

BR-04 Latest version wins. When a fetched paper duplicates a stored one, the system compares their arXiv `updated` timestamps.

* If the fetched paper is newer, the system replaces the stored item's paper metadata with it and flags the item New Version Available. The item keeps its `ReadingStatus`, notes, queue position, and relevance score. The system does not score the new version again.
* An `ARCHIVED` item also gets the newer metadata, so its citation stays current, but it is not flagged. Archived items cannot be downloaded again, so the flag would have nothing to offer.
* If the fetched paper is the same age or older, the system ignores it.

The system never creates a second `ReadingQueueItem` for a paper that BR-03 treats as a duplicate. The item keeps the `item_id` it was created with, even when the newer paper has a different arXiv ID.

### Relevance scoring

BR-05 Relevance score. Each newly fetched paper gets a score from 0 to 100 against its topic's keywords. A match in the title counts more than a match in the abstract:

`score = 100 × (0.6 × title_coverage + 0.4 × abstract_coverage)`

`title_coverage` is the fraction of the topic's keywords that appear in the paper's title, ignoring case. `abstract_coverage` is the same fraction for the abstract. A keyword counts as found if it appears anywhere in the text as a plain case-insensitive substring. So "network" also matches "networks", and "graph" also matches "paragraph". This is a deliberate simplification. The score is rounded to 2 decimal places.

Example: a topic has the keywords "graph neural network" and "message passing". A paper's title contains only "graph neural network", and its abstract contains both. Its score is 100 × (0.6 × 0.5 + 0.4 × 1.0) = 70.

BR-06 Auto-archive threshold. If a newly fetched paper scores below the relevance threshold, the system moves it from `DISCOVERED` to `ARCHIVED` automatically and records the reason as low relevance, so the Archive view can tell these papers apart from ones the researcher archived. The threshold starts at 20, and the researcher can set it to any value from 0 to 100 at any time (`UC-11`). A new threshold applies only to papers scored after the change. The system does not re-check existing items.

### Reading queue

BR-07 Manual queue entry. A paper enters the reading queue only when the researcher ticks its checkbox (`DISCOVERED → TRIAGED`). A high score never puts a paper in the queue by itself.

BR-08 Queue order. The reading queue lists items in the order the researcher added them, oldest first. Relevance score does not affect the order. If the researcher unticks an item and ticks it again, it goes to the end of the queue.

BR-09 Queue removal. Unticking a paper in `TRIAGED`, `DOWNLOADED`, or `ANNOTATED` sends it back to `DISCOVERED`, permanently deletes its downloaded PDF and all of its notes, and clears its New Version Available flag. Before unticking a `DOWNLOADED` or `ANNOTATED` item, the interface warns the researcher that the deletion cannot be undone and asks them to confirm. The system deletes the PDF file before it changes the item. If the file cannot be deleted (for example, because it is open in another program), the error is reported and the item does not change.

### Downloading

BR-10 Daily download quota. Each `ResearchTopic` has a daily download limit. It starts at 10 PDFs per calendar day, and the researcher can change it for each topic (minimum 1). A download counts against the topic the paper was fetched under. If that topic has reached its limit, the system raises `DownloadQuotaExceededError` and downloads nothing. The count resets at the start of each calendar day.

BR-11 No refund. When queue removal (BR-09) deletes a PDF, the download still counts toward that day's limit. Downloading the paper again later counts as a new download.

BR-12 No duplicate download. The researcher can download a PDF only for a `TRIAGED` item that has no stored PDF. A download attempt on an item that already has a PDF raises `DuplicateDownloadError`. The one exception is an item flagged New Version Available: the researcher may download the new version, which replaces the old PDF, clears the flag, and counts toward the daily limit.

### Annotation and archiving

BR-13 Annotation. The researcher can write notes only on a paper whose PDF is downloaded (`DOWNLOADED` or `ANNOTATED`). The first note moves the item to `ANNOTATED`. Later notes are added without changing its status.

BR-14 Archiving. The researcher can archive a paper in `DOWNLOADED` or `ANNOTATED`. A note is not required first. The interface asks the researcher to confirm before archiving, and the system records the reason as archived by the researcher. Archiving clears the New Version Available flag, because an archived paper cannot be downloaded again (BR-04). `ARCHIVED` is a final status: archived papers keep their PDF and notes, cannot be ticked back into the queue, and can still have their citation exported.

### Citation export

BR-15 Automatic metadata verification. Whenever the system fetches a paper, or updates a stored paper to a newer version (BR-04), it checks that these citation fields are present and valid: arXiv ID, title, at least one author, publication date (`published`), and arXiv URL. If every field passes, the system marks the paper `metadata_verified`. The researcher does not have to do anything.

BR-16 Export guard. A citation can be exported in any `ReadingStatus`, but only when the paper's `metadata_verified` is true. Otherwise the system raises `UnverifiedMetadataError`, which lists the missing or invalid fields.

BR-17 Citation formats. The system supports two formats: BibTeX (a `@misc` entry with the fields `title`, `author`, `year`, `eprint`, `archivePrefix`, `primaryClass`, and `url`) and APA 7th edition (preprint reference). Both use the year of the paper's first arXiv submission (`published`).

### State integrity and errors

BR-18 Illegal transitions. If the researcher tries an action that the item's current `ReadingStatus` does not allow, such as annotating a `TRIAGED` item or ticking an `ARCHIVED` one, the system raises `InvalidStateTransitionError` and leaves the item unchanged.

BR-19 Input validation. The system rejects an empty search query, an empty keyword list, an empty note, a daily limit below 1, a threshold outside 0 to 100, a topic name or paper id that does not exist, and a refresh, keyword change, limit change, or deletion aimed at a topic that is not subscribed. In each case it raises `InvalidInputError` and keeps the previous value.

BR-20 arXiv failures. If arXiv cannot be reached or returns an error while fetching papers or downloading a PDF, the system raises `ArxivUnavailableError`. No stored item, status, or download count changes.

## 5. Configuration defaults

| Setting | Default | Who can change it | Allowed values |
| :--- | :--- | :--- | :--- |
| Relevance threshold | 20 | Researcher, in Settings (`UC-11`) | 0 to 100 |
| Daily download limit | 10 per topic | Researcher, per topic (`UC-04`) | 1 or more |
| Max results per arXiv search | 25 | Fixed in code | n/a |
| Scoring weights (title / abstract) | 0.6 / 0.4 | Fixed in code | n/a |

## 6. Interview decisions log

| # | Question | Stakeholder answer | Resulting rules |
| :--- | :--- | :--- | :--- |
| 1 | Which citation format? | BibTeX, plus at most one other style | BR-17 (BibTeX and APA) |
| 2 | How should relevance be scored? | Title, keywords, abstract, or embedding if possible. In a follow-up, the stakeholder dropped keywords and kept title and abstract. Embedding is left for later. | BR-05 |
| 3 | How should the reading queue be sorted? | Sequentially, in processing order | BR-08 |
| 4 | What puts a paper in the reading queue? | A checkbox the researcher ticks | BR-07 |
| 5 | Is the same title in a different version a duplicate? | Yes. Keep the latest version automatically. | BR-03, BR-04 |
| 6 | How should daily downloads be limited? | A static limit the researcher can adjust | BR-10 |
| 7 | What is the Topic Subscription Manager? | A list filled automatically by searched topics. The researcher can delete entries. | BR-01, BR-02 |
| F1 | Can a paper leave the reading queue? | Yes, from any queue status. Its PDF and notes are deleted after a warning that this cannot be undone. The download is not refunded. | BR-09, BR-11 |
| F2 | How is metadata verified? | Automatically, by checking the required fields | BR-15, BR-16 |
| F3 | What happens when a stored paper gets a newer version? | Update the existing item and flag it New Version Available. Downloading the new version is allowed. | BR-04, BR-12 |
| F4 | Can a downloaded paper be archived without notes? | Yes, after the researcher confirms | BR-14 |
| F5 | Can the relevance threshold be changed? | Yes, at any time | BR-06 |
| F6 | Is a new version with a changed title but the same arXiv ID a duplicate? | Yes. The same arXiv ID always means the same paper. | BR-03 |
| F7 | Does an archived paper keep the New Version Available flag? | No. Archiving clears it. | BR-14 |
| F8 | Can an archived paper be restored? | No. Archiving stays final, and the confirmation says it cannot be undone. | BR-14 |

## 7. Target tech stack and architecture

* Domain and tests: Python 3.11+ with `pytest`. Domain classes in `src/domain/` are strictly typed and contain no file, network, or UI code.
* Infrastructure (`src/infrastructure/`): an arXiv API client built on `httpx` that sends at most one request every 3 seconds, a JSON store at `data/store.json` that is written atomically, and PDF storage under `data/pdfs/`. The domain reaches these only through interfaces defined in `design/04_class_diagram.puml`.
* User interface (`src/ui/`): NiceGUI with four views: Topic Subscription Manager, Relevance-Ranked Paper Feed, Reading Queue and Status Board, and Archive. Each paper has one-click buttons for PDF download and for BibTeX or APA export. The UI holds no business rules.
