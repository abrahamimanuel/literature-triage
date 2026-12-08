# Literature Triage & arXiv Digest Engine

A small desktop web app for a researcher who follows several arXiv topics. You search a topic, the app fetches the newest papers, scores each one against the topic's keywords, and hides the ones that score too low. You tick the papers worth reading into a reading queue, download their PDFs (within a daily limit per topic), write notes, export a BibTeX or APA citation, and archive a paper when you are done with it.

This is the final project for the System Analysis course (Project 1). The design in [design/](design/) came first, and the code was generated from it with OpenCode. The design is the source of truth: when the code and the design disagreed, the design was fixed first (with a recorded decision), then the code was rebuilt.

![Reading queue](docs/screenshots/03_queue.png)

## Running it

You need Python 3.11 or newer and an internet connection (the app talks to the public arXiv API).

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt   # Windows
.venv/bin/python -m pip install -r requirements.txt       # macOS and Linux
```

Start the app from the project folder, then open http://localhost:8080:

```bash
.venv/Scripts/python -m src.ui.main
```

Run the tests:

```bash
.venv/Scripts/python -m pytest
```

All 54 tests should pass. They use fake arXiv and PDF stores, so they need no network.

The app keeps its state in `data/store.json` and saves downloaded PDFs in `data/pdfs/`. Delete the `data/` folder to start over.

## What you can do

The interface has four tabs and a Settings dialog. Each action maps to one use case in [design/02_use_cases.md](design/02_use_cases.md).

| Use case | Where | What happens |
| :--- | :--- | :--- |
| UC-01 Search and subscribe to topic | Topic Subscription Manager | Searching a query subscribes to it as a topic and fetches up to 25 of the newest papers. |
| UC-02 Fetch and deduplicate papers | Topic Subscription Manager, Refresh | Fetches again. A paper already stored (same arXiv ID, or same title) is updated only if the new copy is a newer version. |
| UC-03 Score relevance and auto-archive | Automatic | Each new paper gets a score from 0 to 100. Papers below the threshold go straight to the Archive. |
| UC-04 Manage topic subscriptions | Topic Subscription Manager | Change keywords or the daily download limit, or delete a topic. |
| UC-05 Add paper to reading queue | Relevance-Ranked Paper Feed | Tick "Add to reading queue". |
| UC-06 Remove paper from reading queue | Reading Queue and Status Board | Untick "In queue". If the paper has a PDF or notes, the app asks first, because both are deleted. |
| UC-07 Download paper PDF | Reading Queue and Status Board | Downloads the PDF from arXiv and shows an Open PDF link. |
| UC-08 Annotate paper | Reading Queue and Status Board | Add a dated note to a downloaded paper. |
| UC-09 Export citation | Any card | BibTeX or APA, shown in a dialog you can copy or save. |
| UC-10 Archive paper | Reading Queue and Status Board | Moves a downloaded or annotated paper to the Archive, after a confirmation. Archiving cannot be undone. |
| UC-11 Configure relevance threshold | Settings | Set the threshold (0 to 100, default 20). It applies to papers fetched from then on. |

### Business rules worth knowing

The full list is BR-01 to BR-20 in [design/01_problem_brief.md](design/01_problem_brief.md). The ones you notice when using the app:

* The score is 60% title and 40% abstract: the share of the topic's keywords found in each.
* A high score never queues a paper by itself. Only your tick does (BR-07), and the queue keeps the order you ticked papers in (BR-08).
* Each topic allows 10 downloads per day by default. Removing a paper from the queue deletes its PDF but does not give the download back (BR-10, BR-11).
* Export is refused when a paper is missing a citation field (author, year, title, and so on). The export buttons are disabled and the tooltip lists what is missing (BR-15, BR-16).
* When an action fails, nothing changes (BR-20). For example, if arXiv is down, no download is counted and the paper keeps its status.

## Screenshots

| | |
| :---: | :---: |
| ![Topics](docs/screenshots/01_topics.png) Topic Subscription Manager | ![Feed](docs/screenshots/02_feed.png) Relevance-Ranked Paper Feed |
| ![Archive](docs/screenshots/04_archive.png) Archive | ![Settings](docs/screenshots/05_settings.png) Settings |
| ![Remove confirmation](docs/screenshots/06_remove_confirm.png) Removing an annotated paper | ![Archive confirmation](docs/screenshots/08_archive_confirm.png) Archiving a paper |
| ![Citation](docs/screenshots/07_citation.png) BibTeX export | ![Queue](docs/screenshots/03_queue.png) Queue with annotated, triaged, and downloaded papers |

## Design

| File | Contents |
| :--- | :--- |
| [01_problem_brief.md](design/01_problem_brief.md) | Interview summary, scope, business rules BR-01 to BR-20, defaults, and a log of every design decision with the reason for it |
| [02_use_cases.md](design/02_use_cases.md) | Use case diagram and UC-01 to UC-11 with main flows and extensions |
| [03_crc_cards.md](design/03_crc_cards.md) | One CRC card per class, plus the exact behaviour of each method |
| [04_class_diagram.puml](design/04_class_diagram.puml) | Classes, attributes, method signatures, and the two ports |
| [05_state_diagram.puml](design/05_state_diagram.puml) | The reading lifecycle of a paper |
| [06_sequence_diagrams.puml](design/06_sequence_diagrams.puml) | UC-01, UC-06, UC-07, and UC-09, including the order of checks |
| [07_test_plan.md](design/07_test_plan.md) | Fixture papers and dates, and test cases TC-01 to TC-54 |

[AGENTS.md](AGENTS.md) is the contract OpenCode follows: how UML maps to Python, which exceptions to use, what each layer may import, and how to write docstrings and messages.

### Use cases

![Use case diagram](docs/diagrams/02_use_cases.png)

### Reading lifecycle

A paper starts as `DISCOVERED`. Ticking it makes it `TRIAGED`, downloading makes it `DOWNLOADED`, and the first note makes it `ANNOTATED`. Unticking from any of those three sends it back to `DISCOVERED`. `ARCHIVED` is final.

![State diagram](docs/diagrams/05_state_diagram.png)

### Classes

The class diagram is wide. Open [the SVG](docs/diagrams/04_class_diagram.svg) to zoom in, or see [the PNG](docs/diagrams/04_class_diagram.png).

### Sequence diagrams

* [UC-01 Search and subscribe](docs/diagrams/06_sequence_uc01_search.png)
* [UC-06 Remove from queue](docs/diagrams/06_sequence_uc06_remove.png)
* [UC-07 Download PDF](docs/diagrams/06_sequence_uc07_download.png)
* [UC-09 Export citation](docs/diagrams/06_sequence_uc09_export.png)

To render the diagrams again (needs Docker):

```bash
docker run --rm -e PLANTUML_LIMIT_SIZE=16384 -v "$(pwd):/work" -w /work plantuml/plantuml:latest \
  -tpng -o /work/docs/diagrams design/02_use_cases.md design/04_class_diagram.puml \
  design/05_state_diagram.puml design/06_sequence_diagrams.puml
```

In Git Bash on Windows, put `MSYS_NO_PATHCONV=1` in front of `docker` and use `$(pwd -W)`. PlantUML writes the four sequence diagrams as `06_sequence_diagrams.png` and `06_sequence_diagrams_001.png` to `_003.png`, in file order (UC-01, UC-07, UC-06, UC-09). Rename them to match the links above.

## Code layout

The code follows a ports and adapters layout. The domain knows nothing about the network, files, or the UI. It gets dates as arguments and reaches arXiv and the disk only through two interfaces, `ArxivGateway` and `PdfStore`.

```text
src/domain/           business rules and the state machine, no I/O
  engine.py           TriageEngine, the single entry point the UI calls
  item.py             ReadingQueueItem (the state machine) and Note
  topic.py            ResearchTopic and the daily download count
  paper.py            ArxivPaper and metadata verification
  scorer.py           RelevanceScorer
  exporter.py         BibtexExporter (BibTeX and APA)
  ports.py            ArxivGateway and PdfStore interfaces
  enums.py, exceptions.py
src/infrastructure/
  arxiv_http.py       arXiv API client, at most one request every 3 seconds
  pdf_store.py        PDFs in data/pdfs/
  json_store.py       saves and loads data/store.json
src/ui/main.py        NiceGUI interface
tests/                one test per test case, TC-01 to TC-54
  fakes.py            FakeArxivGateway and InMemoryPdfStore
```

Every domain class, public method, and test has a docstring naming the use case, rule, or test case it covers, such as `Implements UC-07.` or `Verifies TC-27.`

## How it was built

1. Wrote the problem brief from the stakeholder interview in [requirements/interview_outcome.txt](requirements/interview_outcome.txt), then the use cases, CRC cards, UML diagrams, and test plan. Wrote `AGENTS.md` and committed all of it before any code.
2. Ran OpenCode in PLAN mode to check the design for contradictions and gaps. Each finding was fixed in the design and recorded in the decisions log, and PLAN was run again until it came back clean.
3. Ran OpenCode in BUILD mode in three stages: the domain layer with its tests, then the infrastructure, then the UI.
4. Reviewed each build against the design: ran the tests, ran the app against the real arXiv API, and clicked through every use case. Problems in the code went back to OpenCode as BUILD prompts. Problems in the design (for example, what happens when a PDF cannot be deleted because it is open in another program) were settled first, added to the design with a new test case, and then built.

The git history shows each of these steps as its own commit.

## Known limitations

* Keyword matching is plain substring matching, so the keyword "graph" also matches "Graphical". The stakeholder asked for title and abstract scoring and left embeddings for later.
* An archived paper cannot be moved back to the queue. This was a deliberate choice (decision F8 in the problem brief).
* Long BibTeX lines scroll sideways in the citation dialog.
* arXiv asks clients to wait 3 seconds between requests, so searching several topics in a row takes a few seconds each.
