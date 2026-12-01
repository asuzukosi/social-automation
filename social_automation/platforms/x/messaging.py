from typing import Any
from urllib.parse import quote

from social_automation.core.models import Completeness, Conversation, Platform, ReadResult


def inbox_result(data: dict[str, Any], limit: int) -> ReadResult:
    rows = [row for row in data.get("conversations", []) if isinstance(row, dict)]
    cursor = _optional_text(data.get("cursor"))
    partial = cursor is not None or len(rows) >= limit
    return ReadResult(
        completeness=Completeness.PARTIAL if partial else Completeness.COMPLETE,
        reason="X inbox has more conversations" if partial else None,
        cursor=cursor,
        conversations=[_inbox_conversation(row, data.get("viewerId")) for row in rows],
    )


def conversation_result(
    data: dict[str, Any], requested_profile: str | None, requested_thread: str | None
) -> ReadResult:
    thread_id = _optional_text(data.get("conversationId")) or requested_thread
    if thread_id is None:
        raise ValueError("X did not return a conversation ID")
    messages = [row for row in data.get("messages", []) if isinstance(row, dict)]
    messages.sort(key=lambda row: (str(row.get("createdAt") or ""), str(row.get("id") or "")))
    cursor = _optional_text(data.get("cursor"))
    participant_id, participant_name = _participant(
        data.get("participants"), data.get("viewerId"), requested_profile
    )
    conversation = Conversation(
        platform=Platform.X,
        thread_id=thread_id,
        canonical_url=f"https://x.com/messages/{quote(thread_id, safe='')}",
        participant_id=participant_id,
        participant_name=participant_name,
        transcript="\n".join(
            _message_line(message, data.get("viewerId"), participant_id) for message in messages
        ),
        provider_metadata={"messages": messages, "participants": data.get("participants", [])},
    )
    return ReadResult(
        completeness=Completeness.PARTIAL if cursor else Completeness.COMPLETE,
        reason="X conversation has older messages" if cursor else None,
        cursor=cursor,
        conversations=[conversation],
    )


def _inbox_conversation(row: dict[str, Any], viewer_id: object) -> Conversation:
    thread_id = str(row.get("conversationId") or "")
    participant_id, participant_name = _participant(
        row.get("participants"), viewer_id, None
    )
    return Conversation(
        platform=Platform.X,
        thread_id=thread_id or None,
        canonical_url=f"https://x.com/messages/{quote(thread_id, safe='')}",
        participant_id=participant_id,
        participant_name=participant_name,
        provider_metadata={
            "type": row.get("type"),
            "unread_count": row.get("unreadCount", 0),
            "last_message": row.get("lastMessage", {}),
            "participants": row.get("participants", []),
        },
    )


def _participant(
    value: object, viewer_id: object, requested_profile: str | None
) -> tuple[str | None, str | None]:
    participants = (
        [row for row in value if isinstance(row, dict)]
        if isinstance(value, list)
        else []
    )
    others = [row for row in participants if str(row.get("id")) != str(viewer_id)]
    selected = others or participants
    if requested_profile:
        match = next(
            (row for row in selected if row.get("username") == requested_profile), None
        )
        return requested_profile, str(match.get("name")) if match and match.get("name") else None
    if len(selected) == 1:
        row = selected[0]
        identity = row.get("username") or row.get("id")
        return _optional_text(identity), _optional_text(row.get("name"))
    names = [str(row.get("name") or row.get("username")) for row in selected]
    return None, ", ".join(name for name in names if name) or None


def _message_line(message: dict[str, Any], viewer_id: object, participant_id: str | None) -> str:
    sender_id = _optional_text(message.get("senderId"))
    if sender_id == str(viewer_id):
        sender = "You"
    else:
        sender = f"@{participant_id}" if participant_id else sender_id or "Unknown"
    created_at = _optional_text(message.get("createdAt")) or "unknown time"
    text = _optional_text(message.get("text")) or "[Media attachment]"
    return f"[{created_at}] {sender}: {text}"


def _optional_text(value: object) -> str | None:
    return str(value) if value not in {None, ""} else None
