from social_automation.core.models import AccessMode, Capability


def capability(operation: str, write: bool, supported: bool) -> Capability:
    restrictions = [
        "Uses X's web HTTP interfaces, which may change without notice",
        "Bulk automation is not supported" if write else "Reads are bounded",
    ]
    if operation == "get_feed":
        restrictions.append(
            "Supports home, following, list:<id>, X list URLs, and named account feeds"
        )
    if operation in {"get_inbox", "get_conversation"}:
        restrictions.append("Requires the configured authenticated X session")
    return Capability(
        operation=operation,
        supported=supported,
        write=write,
        authentication="Local X browser session for writes and personal reads",
        access=AccessMode.UNOFFICIAL_HTTP,
        automation_allowed=supported and not write,
        approval_required=supported and write,
        reliably_confirmed=supported,
        max_items_per_call=_read_limit(operation) if supported and not write else None,
        max_writes_per_confirmation=1 if supported and write else None,
        restrictions=restrictions,
    )


def _read_limit(operation: str) -> int:
    return {
        "get_thread": 200,
        "get_conversation": 100,
        "get_inbox": 50,
        "search": 25,
        "get_feed": 25,
    }.get(operation, 1)
