"""Organize Gmail inbox chronologically from oldest to newest into defined taxonomies."""

from __future__ import annotations

import asyncio
import json
import logging
import re
from datetime import datetime, timedelta, timezone
from typing import Tuple
from dateutil.relativedelta import relativedelta
from pathlib import Path

from avalon.client import AvalonClient
from avalon.client.avalon_mcp import BatchCategoryItem

from avalon.workflows import AvalonWorkflowClient, configure_logging

# ------------------------------------------------------------------------------
# Workflow Header Configuration
# ------------------------------------------------------------------------------
SOURCE_CATEGORY = "INBOX"
FALLBACK_CATEGORY = "Unkategorisiert"
ARCHIVE_AFTER_LABELING:bool = True
MARK_UNREAD:bool = True
MAX_LLM_CATEGORY_COUNT:int = 4

# Exkludierte System-Labels, die nicht als Taxonomie verwendet werden dürfen
SYSTEM_LABELS = {
    "INBOX", "SENT", "UNREAD", "SPAM", "TRASH", "DRAFT", "DRAFTS", "STARRED",
    "IMPORTANT", "CATEGORY_PERSONAL", "CATEGORY_SOCIAL",
    "CATEGORY_PROMOTIONS", "CATEGORY_UPDATES", "CATEGORY_FORUMS", "ALL MAIL",
}

# Persona & Instruction Prompting für den stateless LLM Call
CLASSIFICATION_INSTRUCTIONS = """<role>
Du bist ein hochpräziser, deterministischer Mail-Klassifizierungs-Assistent.
Deine Aufgabe ist es, E-Mail-Threads exakt den passenden Kategorien aus einer vorgegebenen Liste zuzuordnen.
</role>

<classification_rules>
1. MULTI-LABELING:
   - Du darfst bis zu 4 Kategorien aus der Liste ERLAUBTE KATEGORIEN wählen.
   - Wenn eine Mail mehrere Themen betrifft (z. B. eine Rechnungs-PDF einer KFZ-Versicherung), vergib alle passenden Labels (z. B. ["Versicherungen/KFZ", "Ausgaben"]).

2. PARENT-FALLBACK-REGEL:
   - Wenn eine Mail in eine Hauptkategorie passt (z. B. "Finanzen"), aber kein spezifisches Sub-Label existiert oder passt (z. B. eine neue Bank), ordne sie DIREKT der Hauptkategorie zu (z. B. "Finanzen").

3. SPEZIFITÄTS-PRINZIP:
   - Wähle immer das spezifischste passende Sub-Label (z. B. "Verträge/Office 365").
   - Gib NICHT zusätzlich das übergeordnete Haupt-Label an, wenn du bereits ein Sub-Label gewählt hast (also NICHT ["Verträge", "Verträge/Office 365"], sondern NUR ["Verträge/Office 365"]).

4. KATEGORIE "Wertlos":
   - Mails ohne langfristigen Informationsgehalt, Test-Mails an sich selbst, reine Bestätigungen für triviale Aktionen erhalten das Label "Wertlos".

5. STRIKTES CLOSED-SET:
   - Erfinde KEINE neuen Kategorien. Nutze AUSSCHLIESSLICH Strings aus der Liste ERLAUBTE KATEGORIEN.
   - Wenn gar keine Kategorie passt, antworte mit ["Unkategorisiert"].
</classification_rules>

<output_format>
Antworte AUSSCHLIESSLICH mit einem validen JSON-Objekt.
Keine Erklärungen, kein Markdown, keine Prosa.

BEISPIEL-ANTWORT:
{"categories": ["Versicherungen/KFZ", "Ausgaben"]}
</output_format>"""

configure_logging()
logger = logging.getLogger(Path(__file__).name)

def _clean_json_response(raw_text: str, allowed_categories: list[str]) -> list[str]:
    """Extrahiert sauber die Kategorien-Liste aus der LLM-Antwort."""
    try:
        # Falls Markdown Codeblocks vorhanden sind
        match = re.search(r"\{.*\}", raw_text, re.DOTALL)
        if match:
            data = json.loads(match.group(0))
            cats = data.get("categories", [])
            if isinstance(cats, list):
                result_cats = [str(c) for c in cats if c in allowed_categories]
                result_cats = deduplicate_hierarchical_categories(result_cats)
                return result_cats
    except Exception:
        pass
    return [FALLBACK_CATEGORY]


async def get_date_range(workflow: AvalonWorkflowClient) -> Tuple[datetime, datetime]:
    if workflow.payload != None and len(workflow.payload_as_list()) != 0:
        custom_range = workflow.payload_as_list()
        assert len(custom_range) == 2
        since = datetime.fromisoformat(custom_range[0])
        if since.tzinfo == None: since = since.replace(tzinfo=timezone.utc)
        until = datetime.fromisoformat(custom_range[1])
        if until.tzinfo == None: until = until.replace(tzinfo=timezone.utc)
    else:
        stats = await workflow.mcp.mail.get_provider_stats()

        since = stats.oldest_inbox_message_date or datetime.now()
        since = since.replace(day=1, hour=0, second=0, microsecond=0, tzinfo=timezone.utc)

        until = (datetime.now() - timedelta(days=100)) \
                         .replace(hour=0, minute=0, second=0, microsecond=0, tzinfo=timezone.utc)

    return since, until

async def _run(workflow: AvalonWorkflowClient) -> None:
    client = workflow.client
    mail = client.mcp.mail
    
    workflow.model_context = None  # Kein störender Chat-Kontext

    workflow.log("Starting Mail Organization Workflow")
    await workflow.progress("Initialisiere E-Mail-Organisations-Workflow...")

    # Set Provider Gmail
    await mail.set_provider("gmail")

    # Bekannte Gmail-Labels als Taxonomie holen & System-Labels ausfiltern
    all_categories = await mail.get_categories()
    allowed_categories = [
        cat for cat in all_categories if cat.upper() not in SYSTEM_LABELS and not cat.startswith("[Gmail]") and not cat.startswith("Jahre/")
    ]
    workflow.log(f"Taxonomie geladen ({len(allowed_categories)} erlaubte Labels)")

    since, until = await get_date_range(workflow)
    workflow.log(f"Verarbeite Mails von {since} bis {until}")

    current_batch_start = since

    processed_threads: set[str] = set()
    total_messages_processed = 0

    batch_items = list[BatchCategoryItem]()

    # Monatsweise Iteration von alt nach neu
    while current_batch_start < until:
        batch_end = min(current_batch_start + relativedelta(months=1), until)
        month_label = current_batch_start.strftime("%Y-%m")

        logger.info(f"Processing Batch: {month_label} ({current_batch_start.date()} bis {batch_end.date()})")

        # Mails im Monatsfenster holen (since >=, before <)
        messages = await mail.get_messages(
            category=SOURCE_CATEGORY,
            since=current_batch_start,
            before=batch_end,
        )

        if not messages:
            logger.info(f"Keine Mails in {month_label}")
            workflow.log(f"Keine Mails in {month_label}")
            current_batch_start = batch_end
            continue

        logger.info(f"{len(messages)} Nachricht(en) in {month_label} gefunden.")
        await workflow.progress(f"{len(messages)} Nachricht(en) in {month_label} gefunden.")

        for msg in messages:
            msg_id = msg.message_id
            thread_id = msg.thread_id or msg_id
            internal_date_str = str(msg.internal_date)
            logger.info(f"Mail {total_messages_processed}: {msg.subject}")

            # --- A. Deterministisches Jahre-Labeling auf Message-Ebene ---
            msg_date = datetime.fromisoformat(internal_date_str.replace("Z", "+00:00"))
            year_category = f"Jahre/{msg_date.year}"

            # Jahres-Label sicherstellen & auf Nachricht anwenden
            if year_category not in all_categories:
                await mail.create_categories([year_category])
                all_categories.append(year_category)

            # --- B. Themen-Kategorisierung auf Thread-Ebene ---
            if thread_id in processed_threads:
                total_messages_processed += 1
                continue

            # Thread-Kontext für LLM aufbereiten
            thread_messages = await mail.get_messages_by_thread(thread_id)

            if thread_messages:
                raw_subject = thread_messages[0].subject or "Kein Betreff"
            else:
                raw_subject = msg.subject or "Kein Betreff"

            thread_root_subject = re.sub(r'^(?i:\s*(?:re|fwd|fw|wg|aw)\s*:\s*)+', '', str(raw_subject)).strip() or "Kein Betreff"

            # Thread-Inhalte zusammenstellen
            thread_summary = []
            for t_msg in thread_messages:
                full_mail = await mail.get_mail(t_msg.message_id, as_text=True)
                internal_date_str = str(t_msg.internal_date)
                sender = full_mail.sender.name or full_mail.sender.email_address
                body = full_mail.body_content[:1000]  # Ersten 1000 Zeichen je Mail genügen
                thread_summary.append(f"Von: {sender}\nDatum: {internal_date_str}\nInhalt: {body}")

            combined_thread_text = "\n---\n".join(thread_summary)

            prompt = (
                f"AKTUELLES DATUM: {datetime.now().strftime('%Y-%m-%d %H:%M %z')}\n\n"
                f"ERLAUBTE KATEGORIEN:\n"
                f"{json.dumps(allowed_categories, indent=2, ensure_ascii=False)}\n\n"
                f"ZULÄSSIGER E-MAIL THREAD (Haupt-Betreff: '{thread_root_subject}'):\n"
                f"{combined_thread_text}\n\n----"
                f"Welche Kategorien treffen auf diesen Thread zu?"
            )

            # LLM Stateless Aufruf
            llm_response = await workflow.llm(
                prompt=prompt,
                instructions=CLASSIFICATION_INSTRUCTIONS,
                context=None,
            )

            chosen_categories = _clean_json_response(llm_response, allowed_categories)[:MAX_LLM_CATEGORY_COUNT]

            # Themen-Labels auf alle Nachrichten des Threads setzen
            for t_msg in thread_messages:
                batch_items.append(BatchCategoryItem(t_msg.message_id, chosen_categories, ARCHIVE_AFTER_LABELING, MARK_UNREAD))

            processed_threads.add(thread_id)
            total_messages_processed += 1

            if len(batch_items) >= 100:
                await progress_categories_batch(client, batch_items)

        await progress_categories_batch(client, batch_items)

        # Nächster Monat
        current_batch_start = batch_end

    await workflow.progress(
        f"Mail-Organisation abgeschlossen! Insgesamt {total_messages_processed} Mails / {len(processed_threads)} Threads verarbeitet."
    )


async def main() -> None:
    async with AvalonWorkflowClient.from_stdin() as workflow:
        await _run(workflow)

async def progress_categories_batch(client: AvalonClient, batch_items: list[BatchCategoryItem]):
    if len(batch_items) != 0:
        logger.info("Writing categories batch to provider")
        await client.mcp.mail.set_categories_batch(batch_items)
        batch_items.clear()

def deduplicate_hierarchical_categories(categories: list[str]) -> list[str]:
    """
    Entfernt Parent-Labels, wenn bereits ein spezifischeres Sub-Label
    vorhanden ist (z. B. entfernt 'Ausgaben', wenn 'Ausgaben/Shopping' enthalten ist).
    """
    sorted_cats = sorted(categories, key=len, reverse=True)
    filtered = []

    for cat in sorted_cats:
        # Ein Label wird nur behalten, wenn es kein Präfix (Parent) eines bereits gewählten spezifischeren Labels ist
        if not any(existing.startswith(cat + "/") for existing in filtered):
            filtered.append(cat)

    return filtered


async def _create_gmail_labels(workflow: AvalonWorkflowClient) -> None:
    taxonomy_categories = [
        "Finanzen", "Finanzen/BMW Bank", "Finanzen/C24 Bank", "Finanzen/DKB Bank", "Finanzen/Finanzen Zero",
        "Finanzen/S Broker", "Finanzen/Scalable", "Finanzen/Sparkasse",
        "Business", "Business/LinkedIn", "Business/Munich Re",
        "Privat", "Privat/Geburtstage", "Privat/Oktoberfest", "Privat/Todesfälle",
        "Wohnung", "Wohnung/Eigentümerversammlungen", "Wohnung/Hausverwaltung",
        "Versicherungen", "Versicherungen/Haftpflicht", "Versicherungen/Hausrat", "Versicherungen/KFZ", "Versicherungen/Krankenversicherung",
        "Verträge", "Verträge/ADAC", "Verträge/AI", "Verträge/Fitstar", "Verträge/Klarmobil", "Verträge/Office 365", "Verträge/Telefonika",
        "Ausgaben", "Ausgaben/MVG", "Ausgaben/Shopping", "Ausgaben/Shopping/Amazon", "Ausgaben/Shopping/Büromaterial", "Ausgaben/Shopping/Outdoor",
        "Urlaub", "Urlaub/Finnland 2021", "Urlaub/Finnland 2026", "Urlaub/Nepal 2020", "Urlaub/Schweden 2025", "Urlaub/Slowenien 2022",
        "Werbung", "Werbung/Gutscheine",

        # Root Fallbacks
        "Wertlos", "Unkategorisiert",
    ]

# Ingrid
# # # Finanzen
# # # Finanzen/BMW Bank
# # # Finanzen/C24 Bank
# # # Finanzen/DKB Bank
# # # Finanzen/Finanzen Zero
# # # Finanzen/S Broker
# # # Finanzen/Scalable
# # # Finanzen/Sparkasse
# # # Finanzen/Finanzamt
# # # Business
# # # Business/BMW
# # # Jahre
# # # Jahre/2022
# # # Jahre/2023
# # # Jahre/2024
# # # Jahre/2025
# # # Jahre/2026
# # # Sport             (Veranstaltunge, Osteopathie)
# # # Privat
# # # Privat/Todesfälle
# # # Wohnung
# # # Wohnung/Ausgaben
# # # Versicherungen
# # # Verträge                   (Vodaphone)
# # # Verträge/ADAC
# # # Verträge/AI
# # # Verträge/Fitstar
# # # Verträge/Klarmobil
# # # Verträge/Office 365
# # # Ausgaben
# # # Ausgaben/MVG
# # # Ausgaben/Osteopathie
# # # Ausgaben/Shopping
# # # Ausgaben/Shopping/Büromaterial
# # # Ausgaben/Shopping/Outdoor
# # # Urlaub
# # # Werbung
# # # Werbung/Gutscheine

# # # Unkategorisiert
# # # Wertlos


    workflow.model_context = None  # Kein störender Chat-Kontext
    mail = workflow.client.mcp.mail

    workflow.log("Starting Category Creation")
    await workflow.progress("Initialisiere E-Mail-Organisations-Workflow...")

    # Set Provider Gmail
    await mail.set_provider("gmail")

    # # Bekannte Gmail-Labels als Taxonomie holen & System-Labels ausfiltern
    await mail.create_categories(taxonomy_categories)
    workflow.log(f"Ensured existence of {len(taxonomy_categories)} categories")


async def create_gmail_labels() -> None:
    async with AvalonWorkflowClient.from_stdin() as workflow:
        await _create_gmail_labels(workflow)


if __name__ == "__main__":
    from avalon.workflows.execution_manager import WorkflowExecutionManager

    client = AvalonClient("mailorga")
    agents = asyncio.run(client.api.agents.get_all())
    agent = [x for x in agents if x.key == "mailorga"][0]

    wfe = WorkflowExecutionManager()
    wfe_id = wfe.create_execution("New 2026-12-07 16:18:51", "gmail-organization", agent.key)
    agent = json.loads(agent.model_dump_json())
    wfe.run_workflow(callback=main, agent=agent, execution_id=wfe_id, payload=None)

