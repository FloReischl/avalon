"""Gmail's IMAP/XOAUTH2 implementation of the mail provider contract."""

from __future__ import annotations

import base64
import binascii
import logging
from collections import defaultdict
import imaplib
import json
import os
import re
import time
from datetime import datetime, timezone
from email import message_from_bytes
from email.header import decode_header, make_header
from email.policy import SMTP
from email.utils import parseaddr, parsedate_to_datetime
from pathlib import Path
from typing import Callable

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

from app.mail.models import (
    BatchCategoryFailedItem,
    BatchCategoryItem,
    BatchCategoryResult,
    BatchCategorySuccessItem,
    Mail,
    MailAttachment,
    MailAttachmentContent,
    MailMessage,
    MailProviderStats,
    MailSender,
)
from app.mail.body import render_body, select_preferred_body
from app.mail.providers import MailAuthenticationError, MailConnectionError, MailProtocolError

logger = logging.getLogger(__file__)

_SCOPE = "https://mail.google.com/"
_GMAIL_CREDENTIALS_PATH = Path("~/.avalon/security/gmail.json").expanduser()
_INTERNALDATE = re.compile(rb'INTERNALDATE "([^"]+)"')
_MESSAGE_ID = re.compile(rb"X-GM-MSGID (\d+)")
_THREAD_ID = re.compile(rb"X-GM-THRID (\d+)")
_FLAGS = re.compile(rb"FLAGS \(([^)]*)\)")
_MAILBOX = re.compile(rb' (?:"((?:[^"\\]|\\.)*)"|([^ ]+))$')
_VALID_MESSAGE_ID = re.compile(r"[0-9]+$")
_SYSTEM_LABEL_ATTRIBUTES = frozenset({
    b"\\All", b"\\Archive", b"\\Drafts", b"\\Flagged", b"\\Important",
    b"\\Inbox", b"\\Junk", b"\\Sent", b"\\Spam", b"\\Starred", b"\\Trash",
})


class GmailMailProvider:
    """Read metadata from Gmail without exposing bodies or attachments."""

    RAW_FETCH_BATCH_SIZE = 10

    def __init__(
        self,
        config: object | None = None,
        imap_factory: Callable[..., imaplib.IMAP4_SSL] = imaplib.IMAP4_SSL,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
        batch_chunk_limit: int = 50,
    ) -> None:
        # Kept solely for the dormant OAuth2 helpers below.  Gmail connections
        # deliberately never consult it.
        self._config = config
        self._imap_factory = imap_factory
        self._clock = clock
        self._sleep = sleep
        self._batch_chunk_limit = batch_chunk_limit
        self._client: imaplib.IMAP4_SSL | None = None
        self._last_command_at: float | None = None
        self._category_cache: list[tuple[str, bool]] | None = None

    def connect(self) -> None:
        if self._client is not None:
            return
        account, password = self._app_password_credentials()
        client: imaplib.IMAP4_SSL | None = None
        try:
            client = self._imap_factory("imap.gmail.com", 993)
        except (imaplib.IMAP4.error, OSError) as exc:
            logger.exception(exc)
            if client is not None:
                self._close_client(client)
            raise MailConnectionError("Could not connect to Gmail IMAP.") from exc
        try:
            status, _ = self._command(client.login, account, password, wrap_errors=False)
        except imaplib.IMAP4.error as exc:
            logger.exception(exc)
            self._close_client(client)
            raise MailAuthenticationError("Gmail IMAP authentication was rejected.") from exc
        except OSError as exc:
            logger.exception(exc)
            self._close_client(client)
            raise MailConnectionError("Could not connect to Gmail IMAP.") from exc
        if status != "OK":
            self._close_client(client)
            raise MailAuthenticationError("Gmail IMAP authentication was rejected.")
        self._client = client

    @staticmethod
    def _app_password_credentials() -> tuple[str, str]:
        try:
            raw = _GMAIL_CREDENTIALS_PATH.read_text(encoding="utf-8")
        except FileNotFoundError as exc:
            raise MailAuthenticationError("Gmail credential file is missing.") from exc
        except (OSError, UnicodeError) as exc:
            raise MailAuthenticationError("Gmail credential file could not be read.") from exc
        try:
            credentials = json.loads(raw)
        except json.JSONDecodeError as exc:
            logger.exception(exc)
            raise MailAuthenticationError("Gmail credential file contains invalid JSON.") from exc
        if not isinstance(credentials, dict):
            raise MailAuthenticationError("Gmail credential file must contain a JSON object.")
        account = credentials.get("account")
        password = credentials.get("password")
        if not isinstance(account, str) or not account.strip():
            raise MailAuthenticationError("Gmail credential file has an invalid account.")
        if not isinstance(password, str) or not password.strip():
            raise MailAuthenticationError("Gmail credential file has an invalid password.")
        return account.strip(), password.strip()

    def disconnect(self) -> None:
        if self._client is None:
            return
        try:
            self._command(self._client.logout)
        finally:
            self._client = None

    def get_provider_stats(self) -> MailProviderStats:
        all_mail = self._all_mailbox()
        all_count = self._select_count(all_mail)
        inbox_count = self._select_count("INBOX")
        oldest_inbox, _ = self._edge_dates(inbox_count)
        inbox_unread = len(self._search("UNSEEN"))
        self._select(all_mail)
        oldest, newest = self._edge_dates(all_count)
        return MailProviderStats(
            all_messages_count=all_count,
            inbox_messages_count=inbox_count,
            inbox_unread_count=inbox_unread,
            oldest_message_date=oldest,
            newest_message_date=newest,
            oldest_inbox_message_date=oldest_inbox,
        )

    def get_messages(self, category: str, since: datetime | None, before: datetime | None) -> list[MailMessage]:
        if category != "INBOX":
            raise ValueError("Gmail AP1 supports only category 'INBOX'.")
        since = self._utc_timestamp(since)
        before = self._utc_timestamp(before)
        if since is not None and before is not None and since >= before:
            raise ValueError("since must be earlier than before.")
        self._select("INBOX")
        identifiers = self._search("ALL")
        return self._messages(identifiers, since, before)

    def get_messages_by_thread(self, thread_id: str) -> list[MailMessage]:
        if not thread_id.strip():
            raise ValueError("thread_id must not be empty.")
        self._select(self._all_mailbox())
        return self._messages(self._search("X-GM-THRID", thread_id), None, None)

    def get_mail(self, message_id: str, as_text: bool = True) -> Mail:
        metadata, raw_message = self._raw_message(message_id)
        return self._mail(metadata, raw_message, as_text)

    def get_attachment(self, message_id: str, attachment_id: str) -> MailAttachmentContent:
        _, raw_message = self._raw_message(message_id)
        if not attachment_id.isdecimal():
            raise ValueError("attachment_id must be an attachment ID returned by get_mail.")
        attachment = next(
            (
                part for index, part in self._attachment_parts(message_from_bytes(raw_message))
                if index == int(attachment_id)
            ),
            None,
        )
        if attachment is None:
            raise MailProtocolError("Gmail attachment ID was not found for the requested message.")
        return MailAttachmentContent(
            file_name=attachment.get_filename() or "",
            mime_type=attachment.get_content_type(),
            content=self._attachment_bytes(attachment),
        )

    def _raw_messages(
        self,
        message_ids: list[str],
        raise_if_not_found: bool = True,
    ) -> list[tuple[bytes, bytes]]:
        if not message_ids:
            return []
        for msg_id in message_ids:
            if _VALID_MESSAGE_ID.fullmatch(msg_id) is None:
                raise ValueError("message_id must be a Gmail message ID returned by get_messages.")

        identifiers = self._message_identifiers(message_ids, raise_if_not_found=raise_if_not_found)
        if not identifiers:
            return []

        chunk_size = self.RAW_FETCH_BATCH_SIZE
        raw_results: list[tuple[bytes, bytes]] = []

        for i in range(0, len(identifiers), chunk_size):
            chunk = identifiers[i : i + chunk_size]
            joined = b",".join(chunk)
            status, data = self._command(
                self._client_or_raise().fetch,
                joined,
                "(X-GM-MSGID X-GM-THRID FLAGS INTERNALDATE BODY.PEEK[])",
            )
            if status != "OK" or not data:
                raise MailProtocolError("Gmail did not return requested messages.")
            for item in data:
                if isinstance(item, tuple) and len(item) >= 2:
                    raw_results.append((item[0], item[1]))

        if raise_if_not_found and len(raw_results) != len(message_ids):
            raise MailProtocolError("One or more messages could not be fetched.")

        return raw_results

    def _raw_message(self, message_id: str) -> tuple[bytes, bytes]:
        return self._raw_messages([message_id], raise_if_not_found=True)[0]

    def get_categories(self) -> list[str]:
        return [name for name, _ in self._list_categories()]

    def invalidate_categories_cache(self) -> None:
        self._category_cache = None

    def create_categories(self, categories: list[str]) -> None:
        try:
            existing = {name for name, _ in self._list_categories()}
            for category in dict.fromkeys(categories):
                if category in existing:
                    continue
                status, _ = self._command(
                    self._client_or_raise().create, self._mailbox_argument(category)
                )
                if status != "OK":
                    raise MailProtocolError(f"Could not create Gmail label '{category}'.")
                existing.add(category)
        finally:
            self.invalidate_categories_cache()

    def set_categories(
        self,
        message_id: str,
        categories: list[str],
        archive: bool = False,
        mark_unread: bool | None = None,
    ) -> None:
        if archive and "INBOX" in categories:
            raise ValueError("INBOX cannot be set while archive is true.")
        self._validate_writable_categories(categories)
        identifier = self._message_identifier(message_id)
        if categories:
            self._store_labels(identifier, "+X-GM-LABELS", categories)
        if archive:
            self._store_labels(identifier, "-X-GM-LABELS", ["INBOX"])
        if mark_unread is not None:
            self._store_flags(identifier, "-FLAGS" if mark_unread else "+FLAGS", ["\\Seen"])

    def set_categories_batch(
        self,
        items: list[BatchCategoryItem],
    ) -> BatchCategoryResult:
        if not items:
            return BatchCategoryResult(succeeded=[], failed=[])

        succeeded: list[tuple[int, BatchCategorySuccessItem]] = []
        failed: list[tuple[int, BatchCategoryFailedItem]] = []
        valid_items: list[tuple[int, BatchCategoryItem]] = []

        # 1. Pre-validation per item
        for idx, item in enumerate(items):
            if item.archive and "INBOX" in item.categories:
                failed.append((idx, BatchCategoryFailedItem(
                    message_id=item.message_id,
                    categories=item.categories,
                    archive=item.archive,
                    mark_unread=item.mark_unread,
                    error="INBOX cannot be set while archive is true.",
                )))
                continue
            try:
                self._validate_writable_categories(item.categories)
            except ValueError as exc:
                logger.exception(exc)
                failed.append((idx, BatchCategoryFailedItem(
                    message_id=item.message_id,
                    categories=item.categories,
                    archive=item.archive,
                    mark_unread=item.mark_unread,
                    error=str(exc),
                )))
                continue
            valid_items.append((idx, item))

        if not valid_items:
            failed.sort(key=lambda x: x[0])
            return BatchCategoryResult(
                succeeded=[],
                failed=[f for _, f in failed],
            )

        # 2. Select All Mail and resolve message identifiers
        try:
            self._select(self._all_mailbox(), False)
        except (MailConnectionError, MailAuthenticationError):
            raise
        except Exception as exc:
            logger.exception(exc)
            for idx, item in valid_items:
                failed.append((idx, BatchCategoryFailedItem(
                    message_id=item.message_id,
                    categories=item.categories,
                    archive=item.archive,
                    mark_unread=item.mark_unread,
                    error=str(exc),
                )))
            failed.sort(key=lambda x: x[0])
            return BatchCategoryResult(
                succeeded=[],
                failed=[f for _, f in failed],
            )

        msg_id_cache: dict[str, bytes | None] = {}
        items_with_ident: list[tuple[int, BatchCategoryItem, bytes]] = []

        for idx, item in valid_items:
            ident = msg_id_cache.get(item.message_id)
            if ident is None and item.message_id not in msg_id_cache:
                try:
                    identifiers = self._search("X-GM-MSGID", item.message_id)
                    if not identifiers:
                        msg_id_cache[item.message_id] = None
                    else:
                        ident = identifiers[0]
                        msg_id_cache[item.message_id] = ident
                except (MailConnectionError, MailAuthenticationError):
                    raise
                except Exception as exc:
                    logger.exception(exc)
                    msg_id_cache[item.message_id] = None
                    failed.append((idx, BatchCategoryFailedItem(
                        message_id=item.message_id,
                        categories=item.categories,
                        archive=item.archive,
                        mark_unread=item.mark_unread,
                        error=str(exc),
                    )))
                    continue

            if ident is None:
                failed.append((idx, BatchCategoryFailedItem(
                    message_id=item.message_id,
                    categories=item.categories,
                    archive=item.archive,
                    mark_unread=item.mark_unread,
                    error="Gmail message ID was not found.",
                )))
                continue

            items_with_ident.append((idx, item, ident))

        # 3. Grouping / Bucket-Bildung by identical operations/states
        buckets: dict[tuple, list[tuple[int, BatchCategoryItem, bytes]]] = defaultdict(list)
        for entry in items_with_ident:
            _, item, _ = entry
            key = (tuple(sorted(set(item.categories))), item.mark_unread, item.archive)
            buckets[key].append(entry)

        # 4. Process each bucket in chunks of at most _batch_chunk_limit
        for (categories_tuple, mark_unread, archive), bucket_items in buckets.items():
            categories_to_set = list(categories_tuple)
            chunk_size = self._batch_chunk_limit

            for i in range(0, len(bucket_items), chunk_size):
                chunk = bucket_items[i : i + chunk_size]
                active_chunk = list(chunk)

                # Step 1: Set categories (+X-GM-LABELS)
                if categories_to_set and active_chunk:
                    active_chunk = self._apply_batch_step(
                        active_chunk,
                        lambda idents, cats=categories_to_set: self._store_labels(idents, "+X-GM-LABELS", cats),
                        failed,
                    )

                # Step 2: Handle mark_unread (-FLAGS or +FLAGS)
                if mark_unread is not None and active_chunk:
                    flag_op = "-FLAGS" if mark_unread else "+FLAGS"
                    active_chunk = self._apply_batch_step(
                        active_chunk,
                        lambda idents, op=flag_op: self._store_flags(idents, op, ["\\Seen"]),
                        failed,
                    )

                # Step 3: Archive (-X-GM-LABELS ("INBOX"))
                if archive and active_chunk:
                    active_chunk = self._apply_batch_step(
                        active_chunk,
                        lambda idents: self._archive_messages(idents),
                        failed,
                    )

                # All surviving items in active_chunk succeeded
                for idx, item, _ in active_chunk:
                    succeeded.append((idx, BatchCategorySuccessItem(
                        message_id=item.message_id,
                        categories=item.categories,
                        archive=item.archive,
                        mark_unread=item.mark_unread,
                    )))

        succeeded.sort(key=lambda x: x[0])
        failed.sort(key=lambda x: x[0])
        return BatchCategoryResult(
            succeeded=[item for _, item in succeeded],
            failed=[item for _, item in failed],
        )

    def _apply_batch_step(
        self,
        active_items: list[tuple[int, BatchCategoryItem, bytes]],
        action: Callable[[bytes], None],
        failed: list[tuple[int, BatchCategoryFailedItem]],
    ) -> list[tuple[int, BatchCategoryItem, bytes]]:
        if not active_items:
            return []
        if len(active_items) == 1:
            idx, item, ident = active_items[0]
            try:
                action(ident)
                return active_items
            except (MailConnectionError, MailAuthenticationError):
                raise
            except Exception as exc:
                logger.exception(exc)
                failed.append((idx, BatchCategoryFailedItem(
                    message_id=item.message_id,
                    categories=item.categories,
                    archive=item.archive,
                    mark_unread=item.mark_unread,
                    error=str(exc),
                )))
                return []

        joined_idents = b",".join(ident for _, _, ident in active_items)
        try:
            action(joined_idents)
            return active_items
        except (MailConnectionError, MailAuthenticationError):
            raise
        except Exception:
            surviving: list[tuple[int, BatchCategoryItem, bytes]] = []
            for idx, item, ident in active_items:
                try:
                    action(ident)
                    surviving.append((idx, item, ident))
                except (MailConnectionError, MailAuthenticationError):
                    raise
                except Exception as exc:
                    logger.exception(exc)
                    failed.append((idx, BatchCategoryFailedItem(
                        message_id=item.message_id,
                        categories=item.categories,
                        archive=item.archive,
                        mark_unread=item.mark_unread,
                        error=str(exc),
                    )))
            return surviving

    def unset_categories(self, message_id: str, categories: list[str]) -> None:
        self._validate_writable_categories(categories)
        identifier = self._message_identifier(message_id)
        if categories:
            self._store_labels(identifier, "-X-GM-LABELS", categories)

    def _list_categories(self) -> list[tuple[str, bool]]:
        status, mailboxes = self._command(self._client_or_raise().list)
        if status != "OK" or mailboxes is None:
            raise MailProtocolError("Could not list Gmail labels.")
        return [
            (self._parse_mailbox_name(mailbox), self._is_system_mailbox(mailbox))
            for mailbox in mailboxes if mailbox
        ]

    def _cached_categories(self) -> list[tuple[str, bool]]:
        if self._category_cache is None:
            self._category_cache = self._list_categories()
        return self._category_cache

    def _validate_writable_categories(self, categories: list[str]) -> None:
        available = {name: system for name, system in self._cached_categories()}
        for category in categories:
            system = available.get(category)
            if system is None:
                raise ValueError(f"Gmail label '{category}' does not exist.")
            if system and category != "INBOX":
                raise ValueError(f"Gmail system label '{category}' cannot be changed.")


    def _message_identifiers(
        self,
        message_ids: list[str],
        raise_if_not_found: bool = True,
    ) -> list[bytes]:
        if not message_ids:
            return []

        self._select(self._all_mailbox())
        unique_ids = list(dict.fromkeys(message_ids))
        resolved_map: dict[str, bytes] = {}
        chunk_size = self._batch_chunk_limit

        for i in range(0, len(unique_ids), chunk_size):
            chunk = unique_ids[i : i + chunk_size]
            if not chunk:
                continue

            # Build IMAP SEARCH OR sequence for the chunk
            criteria: list[str] = []
            for idx, msg_id in enumerate(chunk):
                if idx < len(chunk) - 1:
                    criteria.append("OR")
                criteria.extend(["X-GM-MSGID", msg_id])

            found_uids = self._search(*criteria)
            if not found_uids:
                continue

            # Fetch X-GM-MSGID for the found UIDs to map 1-to-1
            joined_uids = b",".join(found_uids)
            status, data = self._command(
                self._client_or_raise().fetch,
                joined_uids,
                "(X-GM-MSGID)",
            )
            if status != "OK" or not data:
                continue

            for item in data:
                raw_item = item[0] if isinstance(item, tuple) else item
                if not isinstance(raw_item, bytes):
                    continue
                match = _MESSAGE_ID.search(raw_item)
                if match:
                    gm_id = match.group(1).decode("ascii")
                    # Retrieve the UID from the fetch metadata line header
                    uid = raw_item.split()[0]
                    resolved_map[gm_id] = uid

        results: list[bytes] = []
        for msg_id in message_ids:
            uid = resolved_map.get(msg_id)
            if uid is None:
                if raise_if_not_found:
                    raise MailProtocolError(f"Gmail message ID '{msg_id}' was not found.")
                continue
            results.append(uid)

        if raise_if_not_found and len(results) != len(message_ids):
            raise MailProtocolError("One or more Gmail message IDs were not found.")

        return results

    def _message_identifier(self, message_id: str) -> bytes:
        return self._message_identifiers([message_id], raise_if_not_found=True)[0]

    def _archive_messages(self, identifiers: list[bytes] | bytes) -> None:
        idents_list = [identifiers] if isinstance(identifiers, bytes) else identifiers
        if not idents_list:
            return
        chunk_size = self._batch_chunk_limit
        all_mail_folder = self._mailbox_argument(self._all_mailbox())
        for i in range(0, len(idents_list), chunk_size):
            chunk = idents_list[i : i + chunk_size]
            joined = b",".join(chunk)
            try:
                status, data = self._command(self._client_or_raise().store, joined, "-X-GM-LABELS", '("\\Inbox")')
                if status == "OK":
                    continue
            except Exception:
                pass
            try:
                status, data = self._command(self._client_or_raise().uid, "MOVE", joined, all_mail_folder)
                if status == "OK":
                    continue
            except Exception:
                pass
            self._command(self._client_or_raise().uid, "COPY", joined, all_mail_folder)
            self._store_flags(joined, "+FLAGS", [r"\Deleted"])

    def _store_labels(self, identifiers: list[bytes] | bytes, operation: str, categories: list[str]) -> None:
        idents_list = [identifiers] if isinstance(identifiers, bytes) else identifiers
        if not idents_list:
            return
        labels = "(" + " ".join(self._mailbox_argument(category) for category in categories) + ")"
        chunk_size = self._batch_chunk_limit
        for i in range(0, len(idents_list), chunk_size):
            chunk = idents_list[i : i + chunk_size]
            joined = b",".join(chunk)
            status, data = self._command(self._client_or_raise().store, joined, operation, labels)
            if status != "OK":
                logger.error(f"Could not update Gmail labels: status={status}, response={data}")
                raise MailProtocolError(f"Could not update Gmail labels: status={status}, response={data}")

    def _store_flags(self, identifiers: list[bytes] | bytes, operation: str, flags: list[str]) -> None:
        idents_list = [identifiers] if isinstance(identifiers, bytes) else identifiers
        if not idents_list:
            return
        value = "(" + " ".join(flags) + ")"
        chunk_size = self._batch_chunk_limit
        for i in range(0, len(idents_list), chunk_size):
            chunk = idents_list[i : i + chunk_size]
            joined = b",".join(chunk)
            status, data = self._command(self._client_or_raise().store, joined, operation, value)
            if status != "OK":
                logger.error(f"Could not update Gmail flags: status={status}, response={data}")
                raise MailProtocolError("Could not update Gmail flags: status={status}, response={data}.")

    @staticmethod
    def _is_system_mailbox(mailbox: bytes) -> bool:
        attributes = mailbox.split(b")", 1)[0].lstrip(b"(").split()
        return bool(_SYSTEM_LABEL_ATTRIBUTES.intersection(attributes))

    @staticmethod
    def _mailbox_argument(name: str) -> str:
        encoded = GmailMailProvider._encode_modified_utf7(name)
        return '"' + encoded.replace("\\", "\\\\").replace('"', '\\"') + '"'

    def _credentials(self) -> Credentials:
        if self._config is None:
            raise MailAuthenticationError("Gmail OAuth configuration is unavailable.")
        credentials: Credentials | None = None
        try:
            if self._config.oauth_token.is_file():
                credentials = Credentials.from_authorized_user_file(str(self._config.oauth_token), [_SCOPE])
            if credentials and credentials.expired and credentials.refresh_token:
                credentials.refresh(Request())
            if not credentials or not credentials.valid:
                flow = InstalledAppFlow.from_client_secrets_file(str(self._config.client_secret), [_SCOPE])
                credentials = flow.run_local_server(host="localhost", port=0, open_browser=True)
            self._store_token(credentials)
            return credentials
        except Exception as exc:
            logger.exception(exc)
            raise MailAuthenticationError("Gmail OAuth authentication failed.") from exc

    def _store_token(self, credentials: Credentials) -> None:
        serialized = credentials.to_json()
        path = self._config.oauth_token
        if path.exists() and path.read_text(encoding="utf-8") == serialized:
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(serialized, encoding="utf-8")
        os.chmod(path, 0o600)

    def _client_or_raise(self) -> imaplib.IMAP4_SSL:
        if self._client is None:
            raise MailConnectionError("Gmail provider is not connected.")
        return self._client

    @staticmethod
    def _close_client(client: imaplib.IMAP4_SSL) -> None:
        try:
            client.logout()
        except (imaplib.IMAP4.error, OSError):
            pass

    def _command(self, method, *args, wrap_errors: bool = True):
        if self._last_command_at is not None:
            delay = 0.5 - (self._clock() - self._last_command_at)
            if delay > 0:
                self._sleep(delay)
        try:
            result = method(*args)
        except (imaplib.IMAP4.error, OSError) as exc:
            if not wrap_errors:
                raise
            raise MailProtocolError("Gmail IMAP command failed.") from exc
        self._last_command_at = self._clock()
        return result

    def _select(self, mailbox: str, readonly: bool = True) -> None:
        status, _ = self._command(self._client_or_raise().select, f'"{mailbox}"', readonly)
        if status != "OK":
            raise MailProtocolError(f"Could not select Gmail mailbox '{mailbox}'.")

    def _select_count(self, mailbox: str) -> int:
        status, data = self._command(self._client_or_raise().select, f'"{mailbox}"', True)
        if status != "OK" or not data or data[0] is None:
            raise MailProtocolError(f"Could not select Gmail mailbox '{mailbox}'.")
        return int(data[0])

    def _search(self, *criteria: str) -> list[bytes]:
        status, data = self._command(self._client_or_raise().search, None, *criteria)
        if status != "OK" or not data:
            raise MailProtocolError("Gmail IMAP search failed.")
        return data[0].split()

    def _all_mailbox(self) -> str:
        status, mailboxes = self._command(self._client_or_raise().list)
        if status != "OK" or not mailboxes:
            raise MailProtocolError("Could not discover Gmail All Mail mailbox.")
        matches = [line for line in mailboxes if line and b"\\All" in line.split(b")", 1)[0]]
        if len(matches) != 1:
            raise MailProtocolError("Gmail All Mail mailbox is ambiguous or unavailable.")
        return self._parse_mailbox_name(matches[0])

    def _edge_dates(self, count: int) -> tuple[datetime | None, datetime | None]:
        if count == 0:
            return None, None
        return self._internal_date(b"1"), self._internal_date(b"*")


    def _internal_date(self, identifier: bytes) -> datetime:
        status, data = self._command(self._client_or_raise().fetch, identifier, "(INTERNALDATE)")
        if status != "OK" or not data:
            raise MailProtocolError("Gmail did not return an INTERNALDATE.")
        
        # imaplib delivers either a tuple (if literals exist) or raw bytes
        raw_response = data[0][0] if isinstance(data[0], tuple) else data[0]
        if not isinstance(raw_response, bytes):
            raise MailProtocolError("Gmail did not return an INTERNALDATE.")
            
        match = _INTERNALDATE.search(raw_response)
        if match is None:
            raise MailProtocolError("Gmail did not return an INTERNALDATE.")
        return parsedate_to_datetime(match.group(1).decode("ascii")).astimezone(timezone.utc)

    # def _internal_date(self, identifier: bytes) -> datetime:
    #     status, data = self._command(self._client_or_raise().fetch, identifier, "(INTERNALDATE)")
    #     if status != "OK" or not data or not isinstance(data[0], tuple):
    #         raise MailProtocolError("Gmail did not return an INTERNALDATE.")
    #     match = _INTERNALDATE.search(data[0][0])
    #     if match is None:
    #         raise MailProtocolError("Gmail did not return an INTERNALDATE.")
    #     return parsedate_to_datetime(match.group(1).decode("ascii")).astimezone(timezone.utc)


    def _messages(self, identifiers: list[bytes], since: datetime | None, before: datetime | None) -> list[MailMessage]:
        if not identifiers:
            return []
        chunk_size = self._batch_chunk_limit
        messages: list[MailMessage] = []
        for i in range(0, len(identifiers), chunk_size):
            chunk = identifiers[i : i + chunk_size]
            joined_idents = b",".join(chunk)
            status, data = self._command(
                self._client_or_raise().fetch,
                joined_idents,
                "(X-GM-MSGID X-GM-THRID FLAGS INTERNALDATE BODY.PEEK[HEADER.FIELDS (FROM SUBJECT)])",
            )
            if status != "OK" or not data:
                raise MailProtocolError("Gmail did not return message metadata.")
            for item in data:
                if not isinstance(item, tuple) or len(item) < 2:
                    continue
                metadata, headers = item[0], item[1]
                if not isinstance(metadata, bytes) or not isinstance(headers, bytes):
                    continue
                internal = self._parse_internal_date(metadata)
                if (since is not None and internal < since) or (before is not None and internal >= before):
                    continue
                message_id = _MESSAGE_ID.search(metadata)
                if message_id is None:
                    raise MailProtocolError("Gmail did not return X-GM-MSGID.")
                thread_id = _THREAD_ID.search(metadata)
                flags = _FLAGS.search(metadata)
                if flags is None:
                    raise MailProtocolError("Gmail did not return FLAGS.")
                message = message_from_bytes(headers)
                messages.append(
                    MailMessage(
                        message_id=message_id.group(1).decode(),
                        thread_id=thread_id.group(1).decode() if thread_id else None,
                        internal_date=internal,
                        subject=str(make_header(decode_header(message.get("Subject", "")))),
                        sender=str(make_header(decode_header(message.get("From", "")))),
                        is_read=b"\\Seen" in flags.group(1).split(),
                    )
                )
        return messages

    def _mail(self, metadata: bytes, raw_message: bytes, as_text: bool) -> Mail:
        message_id = _MESSAGE_ID.search(metadata)
        if message_id is None:
            raise MailProtocolError("Gmail did not return X-GM-MSGID.")
        flags = _FLAGS.search(metadata)
        if flags is None:
            raise MailProtocolError("Gmail did not return FLAGS.")
        thread_id = _THREAD_ID.search(metadata)
        message = message_from_bytes(raw_message)
        sender_name, sender_email = parseaddr(str(make_header(decode_header(message.get("From", "")))))
        body_parts, attachments = self._content_parts(message)
        body_mime_type, body_content = render_body(*select_preferred_body(body_parts), as_text)
        return Mail(
            message_id=message_id.group(1).decode(),
            is_read=b"\\Seen" in flags.group(1).split(),
            internal_date=self._parse_internal_date(metadata),
            subject=str(make_header(decode_header(message.get("Subject", "")))),
            sender=MailSender(name=sender_name, email_address=sender_email),
            thread_id=thread_id.group(1).decode() if thread_id else None,
            body_mime_type=body_mime_type,
            body_content=body_content,
            attachments=attachments,
        )

    @staticmethod
    def _content_parts(message) -> tuple[list[tuple[str, str]], list[MailAttachment]]:
        body: list[tuple[str, str]] = []
        attachments: list[MailAttachment] = []
        for index, part, is_attachment in GmailMailProvider._mail_parts(message):
            if is_attachment:
                attachments.append(
                    MailAttachment(
                        name=part.get_filename() or "",
                        id=str(index),
                        mime_type=part.get_content_type(),
                    )
                )
                continue
            if part.is_multipart():
                continue
            if part.get_content_type() not in {"text/plain", "text/html"}:
                continue
            try:
                payload = part.get_payload(decode=True) or b""
                charset = part.get_content_charset() or "utf-8"
                content = payload.decode(charset)
            except (binascii.Error, LookupError, TypeError, UnicodeError, ValueError):
                continue
            body.append((part.get_content_type(), content))
        return body, attachments

    @staticmethod
    def _mail_parts(message):
        next_index = 0

        def visit(part, is_root: bool = False):
            nonlocal next_index
            index = next_index
            next_index += 1
            disposition = part.get_content_disposition()
            filename = part.get_filename()
            is_attachment = not is_root and GmailMailProvider._is_attachment_part(
                part, disposition, filename
            )
            yield index, part, is_attachment
            if is_attachment:
                return
            if part.is_multipart():
                for child in part.get_payload():
                    yield from visit(child)

        yield from visit(message, is_root=True)

    @staticmethod
    def _attachment_parts(message):
        yield from (
            (index, part)
            for index, part, is_attachment in GmailMailProvider._mail_parts(message)
            if is_attachment
        )

    @staticmethod
    def _is_attachment_part(part, disposition: str | None, filename: str | None) -> bool:
        return (
            disposition == "attachment"
            or filename is not None
            or part.get_content_type() == "message/rfc822"
        )

    @staticmethod
    def _attachment_bytes(part) -> bytes:
        payload = part.get_payload(decode=True)
        if payload is not None:
            return payload
        if part.get_content_type() == "message/rfc822" and isinstance(part.get_payload(), list):
            return b"".join(item.as_bytes(policy=SMTP) for item in part.get_payload())
        raise MailProtocolError("Gmail attachment content could not be decoded.")

    @staticmethod
    def _parse_mailbox_name(mailbox: bytes) -> str:
        match = _MAILBOX.search(mailbox)
        if match is None:
            raise MailProtocolError("Could not parse Gmail mailbox name.")
        encoded = match.group(1) if match.group(1) is not None else match.group(2)
        assert encoded is not None
        return GmailMailProvider._decode_modified_utf7(
            GmailMailProvider._unescape_mailbox_name(encoded)
        )

    @staticmethod
    def _unescape_mailbox_name(value: bytes) -> bytes:
        result = bytearray()
        position = 0
        while position < len(value):
            character = value[position]
            if character != ord("\\"):
                result.append(character)
                position += 1
                continue
            position += 1
            if position == len(value) or value[position] not in (ord('"'), ord("\\")):
                raise MailProtocolError("Could not parse Gmail mailbox name.")
            result.append(value[position])
            position += 1
        return bytes(result)

    @staticmethod
    def _decode_modified_utf7(value: bytes) -> str:
        """Decode the modified UTF-7 mailbox representation used by IMAP."""
        result: list[str] = []
        position = 0
        try:
            while position < len(value):
                marker = value.find(b"&", position)
                if marker < 0:
                    result.append(value[position:].decode("ascii"))
                    break
                result.append(value[position:marker].decode("ascii"))
                end = value.find(b"-", marker)
                if end < 0:
                    raise MailProtocolError("Could not decode Gmail mailbox name.")
                encoded = value[marker + 1:end]
                if not encoded:
                    result.append("&")
                else:
                    padding = b"=" * (-len(encoded) % 4)
                    decoded = base64.b64decode(
                        encoded.replace(b",", b"/") + padding,
                        validate=True,
                    )
                    result.append(decoded.decode("utf-16-be"))
                position = end + 1
        except (binascii.Error, UnicodeDecodeError, ValueError):
            raise MailProtocolError("Could not decode Gmail mailbox name.") from None
        return "".join(result)

    @staticmethod
    def _encode_modified_utf7(value: str) -> str:
        """Encode a Unicode mailbox name for IMAP's modified UTF-7."""
        result: list[str] = []
        unicode_run: list[str] = []

        def flush() -> None:
            if not unicode_run:
                return
            encoded = base64.b64encode("".join(unicode_run).encode("utf-16-be"))
            result.append("&" + encoded.rstrip(b"=").replace(b"/", b",").decode("ascii") + "-")
            unicode_run.clear()

        for character in value:
            if 0x20 <= ord(character) <= 0x7E and character != "&":
                flush()
                result.append(character)
            elif character == "&":
                flush()
                result.append("&-")
            else:
                unicode_run.append(character)
        flush()
        return "".join(result)

    @staticmethod
    def _parse_internal_date(metadata: bytes) -> datetime:
        match = _INTERNALDATE.search(metadata)
        if match is None:
            raise MailProtocolError("Gmail did not return an INTERNALDATE.")
        return parsedate_to_datetime(match.group(1).decode("ascii")).astimezone(timezone.utc)

    @staticmethod
    def _utc_timestamp(value: datetime | None) -> datetime | None:
        if value is None:
            return None
        return value.astimezone(timezone.utc)
