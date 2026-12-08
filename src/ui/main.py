"""The NiceGUI interface for the Literature Triage & arXiv Digest Engine."""

import asyncio
import os
from datetime import date, datetime

from nicegui import app, run, ui

from src.domain import ArchiveReason, CitationFormat, ReadingStatus, TriageError
from src.infrastructure.arxiv_http import ArxivHttpGateway
from src.infrastructure.json_store import JsonStateStore
from src.infrastructure.pdf_store import LocalPdfStore

REMOVE_CONFIRM = "The PDF and all notes for this paper will be deleted. This cannot be undone."
ARCHIVE_CONFIRM = (
    "Archive this paper? It leaves the reading queue for good. "
    "Its PDF, notes, and citation stay available in the Archive."
)

STATUS_LABELS = {
    ReadingStatus.DISCOVERED: "Discovered",
    ReadingStatus.TRIAGED: "Triaged",
    ReadingStatus.DOWNLOADED: "Downloaded",
    ReadingStatus.ANNOTATED: "Annotated",
    ReadingStatus.ARCHIVED: "Archived",
}

FIELD_LABELS = {
    "arxiv_id": "arXiv ID",
    "title": "title",
    "authors": "authors",
    "published": "publication date",
    "abs_url": "arXiv page link",
}

REASON_LABELS = {
    ArchiveReason.LOW_RELEVANCE: "low relevance",
    ArchiveReason.BY_RESEARCHER: "archived by you",
}

arxiv = ArxivHttpGateway()
pdf_store = LocalPdfStore()
state_store = JsonStateStore()

try:
    engine = state_store.load(arxiv, pdf_store)
except Exception as error:
    print(str(error))
    raise SystemExit(1)

engine_lock = asyncio.Lock()


def save_state() -> bool:
    try:
        state_store.save(engine)
    except OSError:
        ui.notify("Could not save your changes to data/store.json. Close any program that has it open and try again.")
        return False
    return True


def _file_error_message(error: OSError) -> str:
    filename = error.filename or "the file"
    return f"Could not write or delete the file '{filename}'. Close any program that has it open, check there is free disk space, and try again."


async def perform(action, *args, blocking: bool = False, refresh=(), success_message: str | None = None):
    async with engine_lock:
        result = None
        ok = True
        try:
            if blocking:
                result = await run.io_bound(action, *args)
            else:
                result = action(*args)
            if save_state() and success_message is not None:
                ui.notify(success_message)
        except TriageError as error:
            ui.notify(str(error))
            ok = False
        except OSError as error:
            ui.notify(_file_error_message(error))
            ok = False
        for render in refresh:
            render()
        return ok, result


async def read_engine(fn, *args):
    async with engine_lock:
        try:
            return fn(*args)
        except TriageError as error:
            ui.notify(str(error))
            return None
        except OSError as error:
            ui.notify(_file_error_message(error))
            return None


def _summary_text(summary) -> str:
    return (
        f"{summary.topic_name}: {summary.new_count} new, {summary.updated_count} updated, "
        f"{summary.ignored_count} already saved, {summary.auto_archived_count} archived for low relevance."
    )


def _parse_keywords(text: str) -> list[str]:
    return [word.strip() for word in text.split(",") if word.strip()]


async def search_topic(query: str) -> None:
    ok, summary = await perform(
        engine.search_topic, query, blocking=True,
        refresh=(render_topics, render_feed, render_queue, render_archive),
    )
    if ok:
        ui.notify(_summary_text(summary))


async def refresh_topic(topic_name: str) -> None:
    ok, summary = await perform(
        engine.refresh_topic, topic_name, blocking=True,
        refresh=(render_feed, render_queue, render_archive),
    )
    if ok:
        ui.notify(_summary_text(summary))


async def update_keywords(topic_name: str, keywords: list[str]) -> None:
    await perform(engine.update_topic_keywords, topic_name, keywords, refresh=(render_topics,), success_message="Keywords updated.")


async def set_daily_limit(topic_name: str, limit: int) -> None:
    await perform(engine.set_topic_daily_limit, topic_name, limit, refresh=(render_topics,), success_message="Daily download limit updated.")


async def unsubscribe_topic(topic_name: str) -> None:
    await perform(engine.unsubscribe_topic, topic_name, refresh=(render_topics,), success_message="Topic deleted. Papers already fetched for it stay where they are.")


async def tick_item(item_id: str) -> bool:
    ok, _ = await perform(
        engine.add_to_queue, item_id, refresh=(render_feed, render_queue),
        success_message="Added to the reading queue.",
    )
    return ok


async def untick_item(item_id: str) -> bool:
    ok, _ = await perform(
        engine.remove_from_queue, item_id, refresh=(render_feed, render_queue),
        success_message="Moved back to the feed.",
    )
    return ok


async def download_item(item_id: str) -> None:
    await perform(engine.download_pdf, item_id, date.today(), blocking=True, refresh=(render_queue, render_topics), success_message="PDF downloaded.")


async def annotate_item(item_id: str, text: str) -> None:
    await perform(engine.annotate, item_id, text, datetime.now(), refresh=(render_queue,), success_message="Note saved.")


async def archive_item(item_id: str) -> bool:
    ok, _ = await perform(
        engine.archive, item_id, refresh=(render_queue, render_archive),
        success_message="Moved to the Archive.",
    )
    return ok


async def set_threshold(value: float) -> bool:
    ok, _ = await perform(engine.set_relevance_threshold, value, refresh=())
    return ok


async def export_item(item, fmt: CitationFormat) -> None:
    text = await read_engine(engine.export_citation, item.item_id, fmt)
    if text is None:
        return
    safe_id = item.paper.arxiv_id.replace("/", "_")
    if fmt is CitationFormat.BIBTEX:
        _show_citation(text, f"{safe_id}.bib", "application/x-bibtex")
    else:
        _show_citation(text, f"{safe_id}.txt", "text/plain")


def _show_citation(text: str, filename: str, media_type: str) -> None:
    with ui.dialog() as dialog, ui.card().style("min-width: 48rem"):
        ui.label("Citation").classes("font-bold")
        ui.markdown(f"```\n{text}\n```")
        with ui.row():
            ui.button("Copy", on_click=lambda: ui.clipboard.write(text))
            ui.button(
                "Save to file",
                on_click=lambda: ui.download(text.encode("utf-8"), filename, media_type),
            )
            ui.button("Close", on_click=dialog.close)
    dialog.open()


def _confirm_dialog(message: str, on_confirm, confirm_label: str = "Confirm", on_cancel=None):
    confirmed = False

    with ui.dialog() as dialog, ui.card():
        ui.label(message)
        with ui.row():
            ui.button("Cancel", on_click=dialog.close)

            async def confirm():
                nonlocal confirmed
                confirmed = True
                dialog.close()
                await on_confirm()

            ui.button(confirm_label, color="negative", on_click=confirm)

    if on_cancel is not None:

        def on_value_change(e):
            if not e.value and not confirmed:
                return on_cancel()

        dialog.on_value_change(on_value_change)

    return dialog


def _remove_dialog(item, card) -> None:
    async def confirm_remove():
        card.classes("opacity-0 translate-x-8")
        await asyncio.sleep(0.3)
        await untick_item(item.item_id)

    async def redraw_queue():
        async with engine_lock:
            render_queue()

    _confirm_dialog(REMOVE_CONFIRM, confirm_remove, confirm_label="Remove", on_cancel=redraw_queue).open()


def _archive_dialog(item, card) -> None:
    async def confirm_archive():
        card.classes("opacity-0 translate-x-8")
        await asyncio.sleep(0.3)
        await archive_item(item.item_id)

    _confirm_dialog(ARCHIVE_CONFIRM, confirm_archive, confirm_label="Archive").open()


def _export_buttons(item) -> None:
    with ui.row():
        bibtex = ui.button("BibTeX", on_click=lambda: export_item(item, CitationFormat.BIBTEX))
        apa = ui.button("APA", on_click=lambda: export_item(item, CitationFormat.APA))
        if not item.paper.metadata_verified:
            missing = ", ".join(FIELD_LABELS[field] for field in item.paper.missing_citation_fields())
            bibtex.disable()
            apa.disable()
            bibtex.tooltip(f"Export is off because arXiv's record for this paper has no valid {missing}.")
            apa.tooltip(f"Export is off because arXiv's record for this paper has no valid {missing}.")


def _authors(item) -> str:
    return ", ".join(item.paper.authors) or "No authors"


def _feed_card(item) -> None:
    with feed_panel:
        card = ui.card().classes("w-full transition-all duration-300 ease-in-out")
        with card:
            with ui.row():
                ui.label(f"Score {item.relevance_score}").classes("font-bold")
                ui.link(item.paper.title, item.paper.abs_url, new_tab=True).classes("font-bold")
                if item.new_version_available:
                    ui.badge("New Version Available", color="orange")
            ui.label(_authors(item))
            ui.label(item.paper.abstract)

            async def on_tick(e):
                if e.value:
                    card.classes("opacity-0 translate-x-8")
                    await asyncio.sleep(0.3)
                    await tick_item(item.item_id)

            ui.checkbox("Add to reading queue", value=False, on_change=on_tick)
            _export_buttons(item)


def _queue_card(item) -> None:
    with queue_panel:
        card = ui.card().classes("w-full transition-all duration-300 ease-in-out")
        with card:
            with ui.row():
                async def on_untick(e):
                    if e.value:
                        return
                    if item.status in (ReadingStatus.DOWNLOADED, ReadingStatus.ANNOTATED):
                        _remove_dialog(item, card)
                    else:
                        card.classes("opacity-0 translate-x-8")
                        await asyncio.sleep(0.3)
                        await untick_item(item.item_id)

                ui.checkbox("In queue", value=True, on_change=on_untick)
                ui.label(item.paper.title).classes("font-bold")
                if item.new_version_available:
                    ui.badge("New Version Available", color="orange")
            ui.label(f"Status: {STATUS_LABELS[item.status]}")
            ui.label(_authors(item))
            with ui.row():
                ui.button("Download PDF", on_click=lambda: download_item(item.item_id))
                if item.pdf_path is not None:
                    ui.link("Open PDF", f"/pdfs/{os.path.basename(item.pdf_path)}", new_tab=True)
            for note in item.notes:
                ui.label(f"{note.text}  ({note.created_at:%Y-%m-%d %H:%M})")
            with ui.row():
                note_input = ui.input("Add a note")
                ui.button("Save note", on_click=lambda: annotate_item(item.item_id, note_input.value))
            ui.button("Archive", color="negative", on_click=lambda: _archive_dialog(item, card))
            _export_buttons(item)


def _archive_card(item) -> None:
    with archive_panel, ui.card().classes("w-full"):
        ui.label(item.paper.title).classes("font-bold")
        ui.label(_authors(item))
        reason = REASON_LABELS.get(item.archive_reason, "")
        ui.label(f"Reason: {reason}")
        if item.pdf_path is not None:
            ui.link("Open PDF", f"/pdfs/{os.path.basename(item.pdf_path)}", new_tab=True)
        for note in item.notes:
            ui.label(f"{note.text}  ({note.created_at:%Y-%m-%d %H:%M})")
        _export_buttons(item)


def _topic_card(topic) -> None:
    with topics_list, ui.card().classes("w-full"):
        ui.label(topic.name).classes("font-bold")
        ui.label("Keywords: " + ", ".join(topic.keywords))
        ui.label(f"Remaining downloads today: {topic.remaining_downloads(date.today())}")
        ui.button("Refresh", on_click=lambda: refresh_topic(topic.name))
        with ui.row():
            keyword_input = ui.input("Keywords (comma separated)", value=", ".join(topic.keywords))
            ui.button(
                "Update keywords",
                on_click=lambda: update_keywords(topic.name, _parse_keywords(keyword_input.value)),
            )
        with ui.row():
            limit_input = ui.number("Daily download limit", value=topic.daily_download_limit, min=1)
            ui.button(
                "Set limit",
                on_click=lambda: set_daily_limit(topic.name, int(limit_input.value or 0)),
            )
        ui.button("Delete topic", color="negative", on_click=lambda: unsubscribe_topic(topic.name))


def render_topics() -> None:
    topics_list.clear()
    topics = engine.get_subscribed_topics()
    if not topics:
        with topics_list:
            ui.label("No topics subscribed yet. Search above to add one.")
    for topic in topics:
        _topic_card(topic)


def render_feed() -> None:
    feed_panel.clear()
    items = engine.get_feed()
    if not items:
        with feed_panel:
            ui.label("No papers waiting here. Search a topic, or refresh one, to fetch more.")
    for item in items:
        _feed_card(item)


def render_queue() -> None:
    queue_panel.clear()
    items = engine.get_reading_queue()
    if not items:
        with queue_panel:
            ui.label("The reading queue is empty. Tick papers in the feed to add them.")
    for item in items:
        _queue_card(item)


def render_archive() -> None:
    archive_panel.clear()
    items = engine.get_archive()
    if not items:
        with archive_panel:
            ui.label("Nothing archived yet.")
    for item in items:
        _archive_card(item)


os.makedirs("data/pdfs", exist_ok=True)
app.add_static_files("/pdfs", "data/pdfs", max_cache_age=0)

with ui.dialog() as settings_dialog, ui.card().style("min-width: 24rem"):
    ui.label("Settings").classes("font-bold")
    threshold_input = ui.number(
        "Relevance threshold (0 to 100)", min=0, max=100, value=engine.get_relevance_threshold()
    ).classes("w-full")
    ui.label(
        "Papers that score below this are archived automatically. "
        "A new value applies to papers fetched from now on."
    )

    async def save_threshold():
        value = threshold_input.value
        if value is None:
            ui.notify("Enter a threshold between 0 and 100.")
            return
        ok = await set_threshold(value)
        threshold_input.value = engine.get_relevance_threshold()
        if ok:
            ui.notify("Threshold saved.")
            settings_dialog.close()

    with ui.row().classes("w-full justify-end"):
        ui.button("Save", on_click=save_threshold)
        ui.button("Close", on_click=settings_dialog.close)

with ui.row().classes("items-center gap-2"):
    ui.label("Literature Triage").classes("text-lg font-bold")
    ui.button("Settings", on_click=settings_dialog.open)

with ui.tabs().classes("w-full") as tabs:
    ui.tab("topics", "Topic Subscription Manager")
    ui.tab("feed", "Relevance-Ranked Paper Feed")
    ui.tab("queue", "Reading Queue and Status Board")
    ui.tab("archive", "Archive")

with ui.tab_panels(tabs, value="topics").classes("w-full"):
    with ui.tab_panel("topics"):
        with ui.column().classes("w-full"):
            with ui.row():
                search_input = ui.input("Search arXiv").classes("w-96")
                ui.button("Search", on_click=lambda: search_topic(search_input.value))
            topics_list = ui.column().classes("w-full")
    with ui.tab_panel("feed"):
        feed_panel = ui.column().classes("w-full")
    with ui.tab_panel("queue"):
        queue_panel = ui.column().classes("w-full")
    with ui.tab_panel("archive"):
        archive_panel = ui.column().classes("w-full")

render_topics()
render_feed()
render_queue()
render_archive()

if __name__ == "__main__":
    ui.run(title="Literature Triage", reload=False)
