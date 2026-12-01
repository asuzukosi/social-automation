from unittest.mock import AsyncMock

import pytest

from social_automation.platforms.x.adapter import XAdapter


def test_x_capabilities_include_dm_reads() -> None:
    capabilities = {item.operation: item for item in XAdapter().capabilities()}

    assert capabilities["get_inbox"].supported is True
    assert capabilities["get_inbox"].max_items_per_call == 50
    assert capabilities["get_conversation"].supported is True
    assert capabilities["get_conversation"].max_items_per_call == 100


async def test_x_inbox_normalizes_recent_conversations() -> None:
    adapter = XAdapter()
    adapter._call = AsyncMock(
        return_value={
            "viewerId": "100",
            "cursor": "next-page",
            "conversations": [
                {
                    "conversationId": "100-200",
                    "participants": [
                        {"id": "100", "username": "me", "name": "Me"},
                        {"id": "200", "username": "reader", "name": "Reader"},
                    ],
                    "lastMessage": {
                        "text": "Hello",
                        "createdAt": "2026-11-17T09:00:00.000Z",
                        "senderId": "200",
                    },
                    "unreadCount": 2,
                    "type": "one_to_one",
                }
            ],
        }
    )

    result = await adapter.get_inbox(20)

    assert result.completeness.value == "partial"
    assert result.cursor == "next-page"
    assert result.conversations[0].thread_id == "100-200"
    assert result.conversations[0].participant_id == "reader"
    assert result.conversations[0].participant_name == "Reader"
    assert result.conversations[0].canonical_url == "https://x.com/messages/100-200"
    assert result.conversations[0].provider_metadata["unread_count"] == 2


async def test_x_conversation_returns_chronological_transcript() -> None:
    adapter = XAdapter()
    adapter._call = AsyncMock(
        return_value={
            "conversationId": "100-200",
            "viewerId": "100",
            "cursor": "older-page",
            "participants": [{"id": "200", "username": "reader", "name": "Reader"}],
            "messages": [
                {
                    "id": "2",
                    "text": "Hi back",
                    "senderId": "100",
                    "createdAt": "2026-11-17T09:01:00.000Z",
                    "media": None,
                    "reactions": [],
                },
                {
                    "id": "1",
                    "text": "Hello",
                    "senderId": "200",
                    "createdAt": "2026-11-17T09:00:00.000Z",
                    "media": None,
                    "reactions": [],
                },
            ],
        }
    )

    result = await adapter.get_conversation(thread_id="100-200")

    assert result.completeness.value == "partial"
    assert result.cursor == "older-page"
    assert result.conversations[0].transcript == (
        "[2026-11-17T09:00:00.000Z] @reader: Hello\n"
        "[2026-11-17T09:01:00.000Z] You: Hi back"
    )
    assert result.conversations[0].provider_metadata["messages"][0]["id"] == "1"


async def test_x_conversation_accepts_a_profile_handle() -> None:
    adapter = XAdapter()
    adapter._call = AsyncMock(
        return_value={
            "conversationId": "100-200",
            "viewerId": "100",
            "cursor": None,
            "participants": [{"id": "200", "username": "reader", "name": "Reader"}],
            "messages": [],
        }
    )

    result = await adapter.get_conversation(profile_id="@reader", index=1)

    adapter._call.assert_awaited_once_with(
        "get_conversation",
        {"profile_id": "reader", "thread_id": None, "index": 1},
    )
    assert result.conversations[0].participant_id == "reader"
    assert result.conversations[0].thread_id == "100-200"


async def test_x_conversation_rejects_unsafe_thread_ids() -> None:
    adapter = XAdapter()
    adapter._call = AsyncMock()

    with pytest.raises(ValueError, match="conversation IDs"):
        await adapter.get_conversation(thread_id="../settings?unsafe=1")

    adapter._call.assert_not_awaited()
