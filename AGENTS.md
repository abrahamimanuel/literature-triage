# Architectural and modeling contract

This repository implements the Literature Triage & arXiv Digest Engine. The design in `design/` is the source of truth. Code follows the design, never the other way round.

## Rules

### 1. Strict UML compliance

Implement the domain layer in `src/domain/` using exactly the class names, attributes, visibility, method signatures, relationships, and enumerations in `design/04_class_diagram.puml`. Map the UML notation to Python as follows:

* `-name` (private) becomes `_name`.
* `/name` (derived) becomes a read-only `@property`.
* `<<frozen>>` becomes `@dataclass(frozen=True)`.
* `<<port>>` interfaces become `abc.ABC` subclasses with `@abstractmethod` methods.
* `{static}` constants become class attributes, and `{static}` methods become `@staticmethod` or `@classmethod`.
* `<<create>> ClassName(...)` is the constructor. Use exactly those parameter names, order, and defaults. A `None` default for a list means "start with an empty list".
* Enumerations become `enum.Enum` subclasses.
* The notes in `design/03_crc_cards.md` give the exact behaviour of each method. Treat them as part of the specification.

### 2. No unmodeled domain classes

Do not invent, rename, merge, or split domain classes. If the diagrams are ambiguous, contradict each other, or lack something the code needs, stop and report the problem before writing code. Private helper functions inside a module are fine. New public classes are not.

### 3. State machine enforcement

Enforce every state, trigger, and `[guard]` in `design/05_state_diagram.puml` inside `ReadingQueueItem`. An illegal call raises `InvalidStateTransitionError` and leaves every attribute of the item unchanged. `ARCHIVED` has no outgoing transitions.

### 4. Business invariants

Enforce business rules BR-01 to BR-20 from `design/01_problem_brief.md` with these domain exceptions, all subclasses of `TriageError`: `InvalidStateTransitionError`, `DownloadQuotaExceededError`, `DuplicateDownloadError`, `UnverifiedMetadataError`, `InvalidInputError`, `ArxivUnavailableError`. When an operation fails, nothing it touched may change (BR-20). Follow the check order in `design/06_sequence_diagrams.puml`.

### 5. Pure domain, ports for I/O

Code in `src/domain/` must not do network calls, file reads or writes, or UI work, and must not import `httpx`, `nicegui`, or `json`. It must not call `date.today()` or `datetime.now()`; dates come in as method parameters. The domain reaches the outside world only through the `ArxivGateway` and `PdfStore` ports. Their real implementations live in `src/infrastructure/`:

* `ArxivHttpGateway` calls `https://export.arxiv.org/api/query` with `httpx` and waits at least `min_interval_seconds` between requests. Any network, HTTP, or parsing error becomes `ArxivUnavailableError`.
  * `search` sends the query words as `all:word1 AND all:word2 ...`, asks for `max_results`, and sorts by `submittedDate`, newest first.
  * The Atom feed is parsed with the standard library. An entry `id` of `http://arxiv.org/abs/1412.6980v9` gives `arxiv_id = "1412.6980"` and `version = 9`. An old-style `id` of `http://arxiv.org/abs/hep-th/9901001v2` gives `arxiv_id = "hep-th/9901001"` and `version = 2`. `abs_url` is `https://arxiv.org/abs/{arxiv_id}`. `pdf_url` is the link with `title="pdf"`. `primary_category` comes from `arxiv:primary_category`. Whitespace in titles and abstracts is collapsed to single spaces.
  * `download_pdf` fetches `pdf_url` and follows redirects.
* `LocalPdfStore`: saves PDFs as `data/pdfs/{item_id}.pdf`, with any `/` in the item id replaced by `_` (so `hep-th/9901001` becomes `data/pdfs/hep-th_9901001.pdf`). Deleting a file that is already gone is not an error.
* `JsonStateStore`: saves topics, items, and the threshold to `data/store.json` by writing a temporary file and renaming it, and rebuilds a `TriageEngine` from that file at startup.

### 6. UI autonomy and decoupling

Build a NiceGUI interface in `src/ui/` that lets the researcher run every use case in `design/02_use_cases.md`. It has four views: Topic Subscription Manager, Relevance-Ranked Paper Feed, Reading Queue and Status Board, and Archive, plus a Settings dialog for the threshold. The UI:

* contains no business rules and calls only public `TriageEngine` methods;
* passes `date.today()` and `datetime.now()` into engine methods that need them;
* shows a confirmation dialog before `remove_from_queue` on a `DOWNLOADED` or `ANNOTATED` item, with the text "The PDF and all notes for this paper will be deleted. This cannot be undone.", and before `archive`;
* catches `TriageError`, and `OSError` from saving or deleting files, shows the message with `ui.notify`, and does not crash;
* disables the export buttons when `paper.metadata_verified` is false and lists the missing fields in a tooltip;
* shows an Open PDF link on every queue and archive card whose item has a `pdf_path`, which opens the saved file in a new browser tab (`UC-07` step 5);
* calls `JsonStateStore.save` after every action that changes state.

### 7. Traceability

Every domain class, public method, and test function has a docstring that names what it implements or verifies, for example `Implements UC-07.`, `Enforces BR-12.`, or `Verifies TC-27.`

### 8. Test isolation

`tests/` imports only from `src/domain/` and from `tests/fakes.py`, which holds `FakeArxivGateway` and `InMemoryPdfStore` exactly as described in `design/07_test_plan.md`. Write one test function for each test case TC-01 to TC-54, named `test_tc01_...` to `test_tc54_...`, using the fixture papers and dates from the test plan. Tests reach a status only through public engine methods.

### 9. Writing style

Code, comments, docstrings, UI labels, and error messages should read like a careful person wrote them, not a code generator.

* Docstrings are short. One sentence says what the method does, then the traceability tag. Add more only when the behaviour is not obvious from the name and signature.
* Comments explain why, never what. Do not write a comment that repeats the next line of code (`# increment the counter`). Most functions need no comments at all.
* No banner or divider comments (`# ===== Helpers =====`), no emojis, and no "Note:" or "Important:" prefixes.
* No filler words such as "ensure", "leverage", "utilize", "robust", "seamless", "comprehensive", "facilitate", or "streamline". Say what the code does in plain words.
* Error messages say what went wrong and what to do, in one or two plain sentences, for example "Daily download limit reached for 'graph neural network' (10 of 10). Try again tomorrow."
* Names come from the design. Do not add vague helpers named `process_data`, `handle_item`, or `manager`.
* Do not use em dashes or en dashes anywhere.

## Layout

```text
src/domain/
  __init__.py        re-exports every public domain name
  enums.py           ReadingStatus, CitationFormat, ArchiveReason
  exceptions.py      TriageError and its six subclasses
  paper.py           ArxivPaper
  topic.py           ResearchTopic
  item.py            ReadingQueueItem, Note
  scorer.py          RelevanceScorer
  exporter.py        BibtexExporter
  ports.py           ArxivGateway, PdfStore
  engine.py          TriageEngine, FetchSummary
src/infrastructure/
  arxiv_http.py      ArxivHttpGateway
  pdf_store.py       LocalPdfStore
  json_store.py      JsonStateStore
src/ui/
  main.py            NiceGUI entry point
tests/
  fakes.py           FakeArxivGateway, InMemoryPdfStore
  test_*.py          TC-01 to TC-54
```

## Commands

* Set up: `python -m venv .venv`, then `.venv/Scripts/python -m pip install -r requirements.txt` (Windows) or `.venv/bin/python -m pip install -r requirements.txt`.
* Run tests: `python -m pytest`
* Run the app: `python -m src.ui.main`

## Do not edit

* `requirements/`: the original assignment and interview notes.
* `design/`: change it only when the user asks. If code and design disagree, report it instead of quietly changing either one.
