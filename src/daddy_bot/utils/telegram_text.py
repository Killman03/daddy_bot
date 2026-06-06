from __future__ import annotations

from collections.abc import Sequence


class TextSplitError(ValueError):
    """Raised when text cannot be split into Telegram message limits."""


def split_telegram_text(text: str, *, limit: int, max_parts: int) -> list[str]:
    """Split text into a limited number of Telegram-safe messages.

    Args:
        text: Text to split.
        limit: Maximum length of one Telegram message.
        max_parts: Maximum number of returned parts.

    Returns:
        A list with one or more message parts.

    Raises:
        TextSplitError: If the text cannot fit into the allowed number of messages.
    """
    normalized = text.strip()
    if not normalized:
        return []
    if len(normalized) <= limit:
        return [normalized]
    if len(normalized) > limit * max_parts:
        raise TextSplitError(
            f"Formatted text is too long: {len(normalized)} chars, max is {limit * max_parts}."
        )

    parts: list[str] = []
    remaining = normalized
    while remaining:
        if len(parts) == max_parts:
            raise TextSplitError("Text exceeds configured message count.")
        if len(remaining) <= limit:
            parts.append(remaining.strip())
            break

        split_at = _best_split_position(remaining, limit)
        parts.append(remaining[:split_at].strip())
        remaining = remaining[split_at:].strip()

    return [part for part in parts if part]


def _best_split_position(text: str, limit: int) -> int:
    """Find a natural split position before the Telegram message length limit."""
    candidates: Sequence[str] = ("\n\n", "\n", ". ", "! ", "? ", "; ", ", ", " ")
    window = text[:limit]
    for separator in candidates:
        index = window.rfind(separator)
        if index >= limit // 2:
            return index + len(separator)
    return limit
