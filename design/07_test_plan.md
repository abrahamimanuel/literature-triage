# Acceptance and state machine test plan (`pytest`)

## 1. Test setup

All tests import only from `src/domain/`. They never touch the network or the disk. The two ports are replaced by fakes defined in `tests/fakes.py`:

* `FakeArxivGateway`: `search()` returns whatever list is stored in its `results` attribute, whatever the query, and adds one to `search_calls`. `download_pdf()` returns `b"PDF:" + arxiv_id + "v" + version` and adds one to `download_calls`. Setting `fail_search` or `fail_download` to `True` makes that method raise `ArxivUnavailableError`.
* `InMemoryPdfStore`: keeps files in a `files: dict[str, bytes]`. `save(item_id, content)` stores the bytes under `"mem/{item_id}.pdf"` and returns that path. `delete(path)` removes the entry. Setting `fail_delete` to `True` makes `delete` raise `PermissionError` and keep the entry.

Fixed dates: `D1 = date(2026, 12, 1)`, `D2 = date(2026, 12, 2)`, `NOW = datetime(2026, 12, 1, 9, 0)`.

Default topic: `search_topic("Graph Neural Network")`, which gives the topic `graph neural network` with keywords `["graph", "neural", "network"]`, a daily limit of 10, and a threshold of 20.

When a test needs an item in a given status, it gets there through public engine methods (search, then `add_to_queue`, then `download_pdf`, then `annotate`). Tests never set `status` directly.

### Fixture papers

| Name | arXiv ID | v | Title | Authors | Abstract | `updated` | Score against default keywords |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `P_GNN_V1` | 2612.00001 | 1 | Graph Neural Network Pruning | Alice Chen, Bob Rahman | We prune graph neural network layers. | 2026-11-01 | 100.0 |
| `P_GNN_V2` | 2612.00001 | 2 | Graph Neural Network Pruning | Alice Chen, Bob Rahman | We prune graph neural network layers faster. | 2026-11-20 | not rescored |
| `P_GNN_DUP` | 2612.00009 | 1 | `  graph neural NETWORK   pruning ` | Carol Diaz | Same title, other upload. | 2026-11-01 | not stored |
| `P_MID` | 2612.00005 | 1 | Graph Sampling | Dana Ito | Graph sampling for large data. | 2026-11-02 | 33.33 |
| `P_THIRD` | 2612.00007 | 1 | Graph Convolutions | Gus Ray | Graph convolutions for networks. | 2026-11-06 | 46.67 |
| `P_LOW` | 2612.00002 | 1 | Protein Folding with Transformers | Eve Park | We study protein structure. | 2026-11-03 | 0.0 |
| `P_EDGE` | 2612.00003 | 1 | Message Passing Basics | Finn Ross | A short note on graph theory. | 2026-11-04 | 20.0 (with keywords `["graph", "neural"]`) |
| `P_UNVERIFIED` | 2612.00004 | 1 | Graph Neural Network Survey | (none) | A survey of graph neural network methods. | 2026-11-05 | 100.0 |
| `P_UNVERIFIED_V2` | 2612.00004 | 2 | Graph Neural Network Survey | Gina Hart | A survey of graph neural network methods. | 2026-11-25 | not rescored |
| `P_GNN_DUP_NEW` | 2612.00010 | 1 | GRAPH NEURAL NETWORK PRUNING | Carol Diaz | Same title, newer upload. | 2026-11-25 | not rescored |
| `P_GNN_RENAMED` | 2612.00001 | 3 | Pruning Graph Neural Networks | Alice Chen, Bob Rahman | We prune graph neural network layers faster. | 2026-11-28 | not rescored |
| `P_ADAM` | 1412.6980 | 9 | Adam: A Method for Stochastic Optimization | Diederik P. Kingma, Jimmy Ba | (any) | 2017-01-30 | n/a |

All fixture papers have `primary_category = "cs.LG"`, `abs_url = "https://arxiv.org/abs/{arxiv_id}"`, and `pdf_url = "https://arxiv.org/pdf/{arxiv_id}"`. `published` equals `updated`, except for `P_ADAM`, which was published on 2014-12-22.

## 2. Test cases

### Topics and subscriptions (UC-01, UC-04)

| Test ID | UML source | Setup (Given) | Action (When) | Expected outcome (Then) |
| :--- | :--- | :--- | :--- | :--- |
| TC-01 | `UC-01` main, BR-01 | Empty engine. Gateway returns `[P_GNN_V1]`. | `search_topic("Graph Neural Network")` | Topic `graph neural network` is subscribed with keywords `["graph", "neural", "network"]` and limit 10. Summary has `new_count == 1`. One item, `DISCOVERED`, score 100.0. |
| TC-02 | `UC-01` ext 1a, BR-19 | Empty engine | `search_topic("   ")` | Raises `InvalidInputError`. No topic exists. `search_calls == 0`. |
| TC-03 | `UC-01` ext 2a, BR-01 | Default topic, keywords changed to `["gnn"]` | `search_topic("graph neural network")` | Same topic object is reused. Keywords stay `["gnn"]`. `get_subscribed_topics()` has one entry. |
| TC-04 | `UC-01` ext 2b, BR-01 | Default topic with limit set to 5, then unsubscribed | `search_topic("Graph Neural Network")` | `is_subscribed == True`. Limit is still 5. Only one topic exists. |
| TC-05 | `UC-01` ext 3a, BR-20 | Empty engine. `fail_search = True`. | `search_topic("Graph Neural Network")` | Raises `ArxivUnavailableError`. The topic is subscribed. `get_all_items()` is empty. |
| TC-06 | `UC-04` ext 3c, BR-02 | Default topic with one item from `P_GNN_V1` | `unsubscribe_topic("graph neural network")` | Topic is not in `get_subscribed_topics()` but is in `get_all_topics()`. The item still exists and `item.topic` is that topic. |
| TC-07 | `UC-04` ext 4a, BR-19 | Default topic | `update_topic_keywords("graph neural network", [])` | Raises `InvalidInputError`. Keywords stay `["graph", "neural", "network"]`. |
| TC-08 | `UC-04` ext 3b1, BR-19 | Default topic | `set_topic_daily_limit("graph neural network", 0)` | Raises `InvalidInputError`. Limit stays 10. |

### Deduplication and versions (UC-02)

| Test ID | UML source | Setup (Given) | Action (When) | Expected outcome (Then) |
| :--- | :--- | :--- | :--- | :--- |
| TC-09 | `UC-02` ext 2b, BR-03 | Empty engine. Gateway returns `[P_GNN_V1, P_GNN_DUP]`. | `search_topic("Graph Neural Network")` | Summary has `new_count == 1` and `ignored_count == 1`. Only one item exists, holding `P_GNN_V1`. |
| TC-10 | `UC-02` ext 2a, BR-04 | Item from `P_GNN_V1` in `TRIAGED` with `queue_position == 1`. Gateway now returns `[P_GNN_V2]`. | `refresh_topic("graph neural network")` | Summary has `updated_count == 1`. `item.paper.version == 2`. `new_version_available == True`. Status is still `TRIAGED`, `queue_position == 1`, score still 100.0, `item_id` still `"2612.00001"`. |
| TC-11 | `UC-02` ext 2b, BR-04 | Item stored from `P_GNN_V2`. Gateway returns `[P_GNN_V1]`. | `refresh_topic("graph neural network")` | Summary has `ignored_count == 1`. `item.paper.version == 2`. `new_version_available == False`. |
| TC-12 | `UC-02` ext 3a, BR-15 | Empty engine. Gateway returns `[P_UNVERIFIED]`. | `search_topic("Graph Neural Network")` | One item in `DISCOVERED`. `paper.metadata_verified == False`. `paper.missing_citation_fields() == ["authors"]`. |

### Relevance scoring and threshold (UC-03, UC-11)

| Test ID | UML source | Setup (Given) | Action (When) | Expected outcome (Then) |
| :--- | :--- | :--- | :--- | :--- |
| TC-13 | `UC-03` step 2, BR-05 | A paper titled "Graph Neural Network Training" with abstract "We use message passing in a graph neural network." | `RelevanceScorer().score(paper, ["graph neural network", "message passing"])` | Returns `70.0`, the worked example in BR-05. |
| TC-14 | `UC-03` ext 3a, BR-06 | Empty engine. Gateway returns `[P_LOW]`. | `search_topic("Graph Neural Network")` | Item is `ARCHIVED` with `archive_reason == LOW_RELEVANCE` and score 0.0. It is in `get_archive()`, not in `get_feed()`. Summary has `new_count == 1` and `auto_archived_count == 1`. |
| TC-15 | `UC-03` step 3, BR-06 boundary | Default topic with keywords changed to `["graph", "neural"]`. Gateway returns `[P_EDGE]`. | `refresh_topic("graph neural network")` | Score is exactly 20.0, which equals the threshold, so the item stays `DISCOVERED`. |
| TC-16 | `UC-11` main, BR-06 | Default topic. Item from `P_MID` (33.33) is `DISCOVERED`. | `set_relevance_threshold(50)`, then gateway returns a copy of `P_MID` with ID 2612.00006 and title "Graph Sampling Revisited", then `refresh_topic(...)` | `get_relevance_threshold() == 50`. The old item stays `DISCOVERED`. The new item (score 33.33) is `ARCHIVED`. |
| TC-17 | `UC-11` ext 2a, BR-19 | Default engine | `set_relevance_threshold(101)`, then `set_relevance_threshold(-1)` | Both raise `InvalidInputError`. `get_relevance_threshold()` stays 20. |
| TC-18 | `UC-01` step 4, BR-05 | Gateway returns `[P_MID, P_GNN_V1]` | `search_topic(...)`, then `get_feed()` | Feed order is `P_GNN_V1` item (100.0) then `P_MID` item (33.33). |

### Reading queue (UC-05, UC-06)

| Test ID | UML source | Setup (Given) | Action (When) | Expected outcome (Then) |
| :--- | :--- | :--- | :--- | :--- |
| TC-19 | `UC-05` main, BR-07, BR-08 | Items A (`P_GNN_V1`) and B (`P_MID`) are `DISCOVERED` | `add_to_queue(B)`, then `add_to_queue(A)` | Both are `TRIAGED`. `get_reading_queue()` returns `[B, A]`, not score order. Neither is in `get_feed()`. |
| TC-20 | `UC-05` ext 2a, BR-18 | Item from `P_LOW` is `ARCHIVED` (low relevance) | `add_to_queue(item_id)` | Raises `InvalidStateTransitionError`. Status stays `ARCHIVED`. |
| TC-21 | `UC-06` ext 2a, BR-08, BR-09 | Queue is `[A, B]`, both `TRIAGED` | `remove_from_queue(A)`, then `add_to_queue(A)` | After removal, A is `DISCOVERED` with `queue_position is None` and is back in `get_feed()`. After re-adding, the queue is `[B, A]`. |
| TC-22 | `UC-06` main, BR-09, BR-11 | Item A is `ANNOTATED` with a PDF and 2 notes, downloaded on D1 | `remove_from_queue(A)` | A is `DISCOVERED`. `pdf_path is None`. `notes == []`. The PDF is gone from `InMemoryPdfStore.files`. `topic.remaining_downloads(D1) == 9` (no refund). |
| TC-23 | `UC-06` main, BR-09 | Item A is `DOWNLOADED` (no notes). A refresh then returns `P_GNN_V2`, so `new_version_available == True`. | `remove_from_queue(A)` | A is `DISCOVERED`. `pdf_path is None`. `new_version_available == False`. The PDF is gone from the store. |
| TC-24 | `UC-06` ext 4a, BR-18 | Item A is `DISCOVERED` | `remove_from_queue(A)` | Raises `InvalidStateTransitionError`. A is unchanged. |

### Downloading (UC-07)

| Test ID | UML source | Setup (Given) | Action (When) | Expected outcome (Then) |
| :--- | :--- | :--- | :--- | :--- |
| TC-25 | `UC-07` main | Item A is `TRIAGED` | `download_pdf(A, D1)` | A is `DOWNLOADED`. `pdf_path == "mem/2612.00001.pdf"`. The store holds `b"PDF:2612.00001v1"`. `topic.remaining_downloads(D1) == 9`. |
| TC-26 | `UC-07` ext 2a, BR-12 | Item A is `DOWNLOADED` on D1, no new version | `download_pdf(A, D1)` | Raises `DuplicateDownloadError`. `download_calls` stays 1. `remaining_downloads(D1)` stays 9. |
| TC-27 | `UC-07` ext 2b, BR-12 | Item A is `ANNOTATED`, then a refresh returns `P_GNN_V2`, so `new_version_available == True` | `download_pdf(A, D1)` | A stays `ANNOTATED`, keeps its notes, and `new_version_available == False`. The store now holds `b"PDF:2612.00001v2"` at the same path. `remaining_downloads(D1) == 8`. |
| TC-28 | `UC-07` ext 2c, BR-18 | Item A is `DISCOVERED` | `download_pdf(A, D1)` | Raises `InvalidStateTransitionError`. `download_calls == 0`. |
| TC-29 | `UC-07` ext 3a, BR-10 | Gateway returns `[P_GNN_V1, P_MID, P_THIRD]`, giving items A, B, and C. Topic limit set to 2. A and B downloaded on D1. C is `TRIAGED`. | `download_pdf(C, D1)` | Raises `DownloadQuotaExceededError`. C stays `TRIAGED`. `download_calls` stays 2, so arXiv was not contacted. |
| TC-30 | BR-10 daily reset | Same as TC-29 | `download_pdf(C, D2)` | Succeeds. C is `DOWNLOADED`. `topic.downloads_today == 1` and `topic.quota_date == D2`. |
| TC-31 | `UC-07` ext 4a, BR-20 | Item A is `TRIAGED`. `fail_download = True`. | `download_pdf(A, D1)` | Raises `ArxivUnavailableError`. A stays `TRIAGED` with `pdf_path is None`. `remaining_downloads(D1) == 10`. The store is empty. |
| TC-32 | BR-02, BR-10 | Item A is `TRIAGED`, then its topic is unsubscribed | `download_pdf(A, D1)` | Succeeds. The unsubscribed topic's `remaining_downloads(D1) == 9`. |

### Annotation (UC-08)

| Test ID | UML source | Setup (Given) | Action (When) | Expected outcome (Then) |
| :--- | :--- | :--- | :--- | :--- |
| TC-33 | `UC-08` main and ext 3a, BR-13 | Item A is `DOWNLOADED` | `annotate(A, "Uses magnitude pruning.", NOW)`, then `annotate(A, "Compare with Lottery Ticket.", NOW)` | After the first call A is `ANNOTATED` with one note whose `created_at == NOW`. After the second, A is still `ANNOTATED` with two notes in order. |
| TC-34 | `UC-08` ext 1a, BR-19 | Item A is `DOWNLOADED` | `annotate(A, "   ", NOW)` | Raises `InvalidInputError`. A stays `DOWNLOADED` with no notes. |
| TC-35 | `UC-08` ext 2a, BR-18 | Item A is `TRIAGED` | `annotate(A, "Too early.", NOW)` | Raises `InvalidStateTransitionError`. A stays `TRIAGED` with no notes. |

### Citation export (UC-09)

| Test ID | UML source | Setup (Given) | Action (When) | Expected outcome (Then) |
| :--- | :--- | :--- | :--- | :--- |
| TC-36 | `UC-09` main, BR-17 | `P_ADAM` | `BibtexExporter().export(P_ADAM, BIBTEX)` | Returns exactly the BibTeX entry shown in `UC-09`, with key `kingma2014adam`. |
| TC-37 | `UC-09` main, BR-17 | `P_ADAM` | `BibtexExporter().export(P_ADAM, APA)` | Returns exactly: `Kingma, D. P., & Ba, J. (2014). Adam: A Method for Stochastic Optimization (arXiv:1412.6980). arXiv. https://doi.org/10.48550/arXiv.1412.6980` |
| TC-38 | `UC-09` ext 2a, BR-16 | Item from `P_UNVERIFIED` | `export_citation(item_id, BIBTEX)` | Raises `UnverifiedMetadataError` with `missing_fields == ["authors"]`. |
| TC-39 | BR-14, BR-16 | Item from `P_LOW` is `ARCHIVED` (verified metadata) | `export_citation(item_id, APA)` | Returns the APA text. Export works in `ARCHIVED`. |

### Archiving and final state (UC-10)

| Test ID | UML source | Setup (Given) | Action (When) | Expected outcome (Then) |
| :--- | :--- | :--- | :--- | :--- |
| TC-40 | `UC-10` main, BR-14 | Item A is `DOWNLOADED` (no notes) | `archive(A)` | A is `ARCHIVED` with `archive_reason == BY_RESEARCHER` and `queue_position is None`. `pdf_path` is kept and the file is still in the store. A is in `get_archive()`, not in `get_reading_queue()`. |
| TC-41 | `UC-10` main, BR-14 | Item A is `ANNOTATED` with 2 notes | `archive(A)` | A is `ARCHIVED`. Both notes are kept. |
| TC-42 | `UC-10` ext 4a, BR-18 | Item A is `TRIAGED` | `archive(A)` | Raises `InvalidStateTransitionError`. A stays `TRIAGED`. |
| TC-43 | `05_state_diagram` final state, BR-14, BR-18 | Item A is `ARCHIVED` by the researcher | Call `add_to_queue(A)`, `remove_from_queue(A)`, `annotate(A, "x", NOW)`, `archive(A)`, and `download_pdf(A, D1)` one at a time | Each raises `InvalidStateTransitionError`. A stays `ARCHIVED` with its PDF. |

### Lookup errors

| Test ID | UML source | Setup (Given) | Action (When) | Expected outcome (Then) |
| :--- | :--- | :--- | :--- | :--- |
| TC-44 | BR-19 | Default engine | `get_item("9999.99999")` and `get_topic("no such topic")` | Both raise `InvalidInputError`. |
| TC-45 | `UC-04`, BR-19 | Default topic with limit 10, then unsubscribed | Call `refresh_topic(...)`, `update_topic_keywords(..., ["gnn"])`, `set_topic_daily_limit(..., 5)`, and `unsubscribe_topic(...)` one at a time | Each raises `InvalidInputError`. `search_calls` stays 1 (only the setup search). Keywords stay `["graph", "neural", "network"]` and the limit stays 10. |

### Newer version of an archived paper

| Test ID | UML source | Setup (Given) | Action (When) | Expected outcome (Then) |
| :--- | :--- | :--- | :--- | :--- |
| TC-46 | `UC-02` ext 2a, BR-04, `05_state_diagram` internal transition in `ARCHIVED` | Item A from `P_GNN_V1` is `DOWNLOADED`, then archived by the researcher. Gateway now returns `[P_GNN_V2]`. | `refresh_topic("graph neural network")` | Summary has `updated_count == 1`. `A.paper.version == 2`. `A.new_version_available == False`. A stays `ARCHIVED`. |

### Re-downloading a new version without notes

| Test ID | UML source | Setup (Given) | Action (When) | Expected outcome (Then) |
| :--- | :--- | :--- | :--- | :--- |
| TC-47 | `UC-07` ext 2b, BR-12, `05_state_diagram` `DOWNLOADED -> DOWNLOADED` | Item A is `DOWNLOADED` on D1 (no notes). A refresh returns `P_GNN_V2`, so `new_version_available == True`. | `download_pdf(A, D1)` | A stays `DOWNLOADED` and `new_version_available == False`. The store holds `b"PDF:2612.00001v2"` at `mem/2612.00001.pdf`. `remaining_downloads(D1) == 8`. |

### Metadata verification details and title-only duplicates

| Test ID | UML source | Setup (Given) | Action (When) | Expected outcome (Then) |
| :--- | :--- | :--- | :--- | :--- |
| TC-48 | BR-15, `ArxivPaper.missing_citation_fields` | Paper X built directly with `arxiv_id = "not-an-id"`, `title = "   "`, `authors = ["  "]`, `published = None`, `abs_url = "ftp://example.org/x"`, other fields valid. Paper Y is `P_ADAM` with `arxiv_id = "hep-th/9901001"` and `abs_url = "http://arxiv.org/abs/hep-th/9901001"`. | `X.missing_citation_fields()` and `Y.missing_citation_fields()` | X returns `["arxiv_id", "title", "authors", "published", "abs_url"]` in that order and `X.metadata_verified == False`. Y returns `[]` and `Y.metadata_verified == True`. |
| TC-49 | `UC-02` ext 2a, BR-04, BR-15 | Gateway returns `[P_UNVERIFIED]`, then `search_topic("Graph Neural Network")`. The item is `DISCOVERED` and unverified. Gateway now returns `[P_UNVERIFIED_V2]`. | `refresh_topic("graph neural network")`, then `export_citation("2612.00004", BIBTEX)` | Summary has `updated_count == 1`. `paper.metadata_verified == True`. `new_version_available == True`. Status stays `DISCOVERED`. The export succeeds and starts with `@misc{hart2026graph,`. |
| TC-50 | `UC-02` ext 2a, BR-03, BR-04 | Item from `P_GNN_V1` is `DISCOVERED`. Gateway now returns `[P_GNN_DUP_NEW]`, which has the same title in capitals, a different arXiv ID, and a later `updated`. | `refresh_topic("graph neural network")` | Summary has `updated_count == 1`. `get_all_items()` still has one item. Its `item_id` is still `"2612.00001"`, its `paper.arxiv_id` is `"2612.00010"`, and `new_version_available == True`. |

### Changed titles, archiving a flagged paper, and citation keys

| Test ID | UML source | Setup (Given) | Action (When) | Expected outcome (Then) |
| :--- | :--- | :--- | :--- | :--- |
| TC-51 | `UC-02` ext 2a, BR-03, BR-04 | Item A from `P_GNN_V1` is `ANNOTATED` with one note, and its PDF was downloaded on D1. Gateway now returns `[P_GNN_RENAMED]`, which has the same arXiv ID, a new title, and a later `updated`. | `refresh_topic("graph neural network")` | Summary has `new_count == 0` and `updated_count == 1`. `get_all_items()` still has one item, with `item_id == "2612.00001"`. Its `paper.title == "Pruning Graph Neural Networks"` and `paper.version == 3`. It stays `ANNOTATED` with its one note, `pdf_path == "mem/2612.00001.pdf"`, and `new_version_available == True`. The store still holds `b"PDF:2612.00001v1"`. |
| TC-52 | `UC-10` main, BR-14, `05_state_diagram` `DOWNLOADED -> ARCHIVED` | Item A is `DOWNLOADED` on D1. A refresh returns `P_GNN_V2`, so `new_version_available == True`. | `archive(A)` | A is `ARCHIVED` with `new_version_available == False`. `pdf_path` is kept and the file is still in the store. |
| TC-53 | `UC-09`, BR-17, `BibtexExporter.citation_key` | Paper Z is `P_ADAM` with `authors = ["José Müller"]`, `title = "Über-Graphs for Learning"`, and `published = datetime(2026, 1, 15)`. | `BibtexExporter().citation_key(Z)` and `BibtexExporter().citation_key(P_ADAM)` | Returns `"muller2026ubergraphs"` for Z and `"kingma2014adam"` for `P_ADAM`. |

### A PDF that cannot be deleted

| Test ID | UML source | Setup (Given) | Action (When) | Expected outcome (Then) |
| :--- | :--- | :--- | :--- | :--- |
| TC-54 | `UC-06` ext 4b, BR-09 | Item A is `ANNOTATED` with one note, PDF downloaded on D1, `queue_position == 1`. `pdf_store.fail_delete = True`. | `remove_from_queue(A)` | Raises `PermissionError`. A stays `ANNOTATED` with its one note, `queue_position == 1`, and `pdf_path == "mem/2612.00001.pdf"`. The file is still in the store. A is in `get_reading_queue()`, not in `get_feed()`. |

## 3. Coverage

### Business rules

| Rule | Test cases |
| :--- | :--- |
| BR-01 Auto-subscription | TC-01, TC-03, TC-04 |
| BR-02 Topic deletion | TC-06, TC-32 |
| BR-03 Duplicate by arXiv ID or title | TC-09, TC-50, TC-51 |
| BR-04 Latest version wins | TC-10, TC-11, TC-46, TC-49, TC-50, TC-51 |
| BR-05 Relevance score | TC-01, TC-13, TC-18 |
| BR-06 Auto-archive threshold | TC-14, TC-15, TC-16 |
| BR-07 Manual queue entry | TC-19 |
| BR-08 Queue order | TC-19, TC-21 |
| BR-09 Queue removal | TC-21, TC-22, TC-23, TC-54 |
| BR-10 Daily download quota | TC-29, TC-30, TC-32 |
| BR-11 No refund | TC-22 |
| BR-12 No duplicate download | TC-26, TC-27, TC-47 |
| BR-13 Annotation | TC-33 |
| BR-14 Archiving | TC-39, TC-40, TC-41, TC-43, TC-52 |
| BR-15 Automatic metadata verification | TC-12, TC-48, TC-49 |
| BR-16 Export guard | TC-38, TC-39 |
| BR-17 Citation formats | TC-36, TC-37, TC-53 |
| BR-18 Illegal transitions | TC-20, TC-24, TC-28, TC-35, TC-42, TC-43 |
| BR-19 Input validation | TC-02, TC-07, TC-08, TC-17, TC-34, TC-44, TC-45 |
| BR-20 arXiv failures | TC-05, TC-31 |

### State transitions (`05_state_diagram.puml`)

| Transition | Test cases |
| :--- | :--- |
| `[*] -> DISCOVERED` | TC-01 |
| `DISCOVERED -> ARCHIVED` (auto_archive) | TC-14 |
| `DISCOVERED -> TRIAGED` | TC-19 |
| `TRIAGED -> DISCOVERED` | TC-21 |
| `DOWNLOADED -> DISCOVERED` | TC-23 |
| `ANNOTATED -> DISCOVERED` | TC-22 |
| `TRIAGED -> DOWNLOADED` | TC-25 |
| `ANNOTATED -> ANNOTATED` (mark_downloaded, new version) | TC-27 |
| `DOWNLOADED -> DOWNLOADED` (mark_downloaded, new version) | TC-47 |
| `DOWNLOADED -> ANNOTATED` | TC-33 |
| `ANNOTATED -> ANNOTATED` (add_note) | TC-33 |
| `DOWNLOADED -> ARCHIVED` | TC-40, TC-52 |
| `ANNOTATED -> ARCHIVED` | TC-41 |
| `apply_new_version` (internal, sets the flag) | TC-10 (`TRIAGED`), TC-27 and TC-51 (`ANNOTATED`), TC-47 (`DOWNLOADED`), TC-49 and TC-50 (`DISCOVERED`) |
| `apply_new_version` (internal in `ARCHIVED`, no flag) | TC-46 |
| Illegal calls | TC-20, TC-24, TC-26, TC-28, TC-35, TC-42, TC-43 |

