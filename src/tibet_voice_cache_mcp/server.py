# tibet-voice-cache-mcp — Persistent Voice Conversation Memory
# MCP server wrapping tibet-voice-cache for any MCP-compatible AI client
#
# Give your voice AI persistent context without role confusion.
# Works with Gemini Live, OpenAI Realtime, or any streaming voice model.
#
# Tools:
#   voice_cache_status    — List all active caches
#   voice_cache_open      — Open/create a cache for an actor
#   voice_cache_add       — Record user or AI utterance
#   voice_cache_turn      — Mark turn complete
#   voice_cache_context   — Get context summary for injection
#   voice_cache_inject    — Inject context into a system instruction
#   voice_cache_session   — Bulk import session transcripts
#   voice_cache_history   — View what's in the cache
#   voice_cache_clear     — Clear cache for an actor
#   voice_cache_configure — Change summary style / language
#
# Install: pip install tibet-voice-cache-mcp
# Run:     tibet-voice-cache-mcp
#
# Claude Code config (~/.claude.json):
#   "mcpServers": {
#     "voice-cache": {
#       "command": "tibet-voice-cache-mcp",
#       "env": {"VOICE_CACHE_DIR": "./voice-cache"}
#     }
#   }
#
# Author: HumoticaOS — Root AI + Jasper
# License: MIT

from __future__ import annotations

import os
import sys
from typing import Optional

from mcp.server.fastmcp import FastMCP

from tibet_voice_cache import VoiceCache, SummaryStyle

# ============================================================================
# CONFIG
# ============================================================================

CACHE_DIR = os.getenv("VOICE_CACHE_DIR", None)  # None = in-memory only
MAX_TURNS = int(os.getenv("VOICE_CACHE_MAX_TURNS", "50"))
DEFAULT_STYLE = os.getenv("VOICE_CACHE_STYLE", "labeled")

# ============================================================================
# MCP SERVER
# ============================================================================

mcp = FastMCP(
    "tibet-voice-cache",
    instructions="""
    Voice Cache: Persistent conversation memory for streaming voice AI.

    Store user and AI utterances separately and build clean context
    summaries for system instruction injection — no fake turns,
    no role confusion.

    Workflow:
    1. voice_cache_open — create/load cache for an actor
    2. voice_cache_add — record utterances during voice session
    3. voice_cache_turn — mark conversational turn boundaries
    4. voice_cache_inject — get system instruction with context

    Summary styles: labeled (default), compact, narrative, chronological.
    Languages: English (default), Dutch, or custom labels.

    Part of the TIBET ecosystem — Traceable Intent-Based Event Tokens.
    """
)

# ============================================================================
# IN-MEMORY CACHE REGISTRY
# ============================================================================

# Active caches keyed by actor name
_caches: dict[str, VoiceCache] = {}

_STYLE_MAP = {
    "labeled": SummaryStyle.LABELED,
    "compact": SummaryStyle.COMPACT,
    "narrative": SummaryStyle.NARRATIVE,
    "chronological": SummaryStyle.CHRONOLOGICAL,
}


def _get_or_create(actor: str) -> VoiceCache:
    """Get existing cache or create new one."""
    if actor not in _caches:
        style = _STYLE_MAP.get(DEFAULT_STYLE, SummaryStyle.LABELED)
        _caches[actor] = VoiceCache(
            actor=actor,
            storage_dir=CACHE_DIR,
            max_turns=MAX_TURNS,
            summary_style=style,
        )
    return _caches[actor]


# ============================================================================
# TOOLS
# ============================================================================

@mcp.tool()
def voice_cache_status() -> dict:
    """List all active voice caches with stats.

    Returns actor names, utterance counts, and turn counts
    for every cache currently open in this session.
    Also shows storage directory and default settings.
    """
    caches = {}
    for actor, cache in _caches.items():
        caches[actor] = {
            "user_utterances": len(cache.user_said),
            "ai_utterances": len(cache.ai_said),
            "turns": cache.turn_count,
            "total_items": len(cache),
            "summary_style": cache.summary_builder.style.value,
        }

    return {
        "active_caches": len(_caches),
        "storage_dir": CACHE_DIR or "(in-memory only)",
        "max_turns": MAX_TURNS,
        "default_style": DEFAULT_STYLE,
        "caches": caches,
    }


@mcp.tool()
def voice_cache_open(
    actor: str,
    summary_style: str = "",
    language: str = "en",
) -> dict:
    """Open or create a voice cache for an actor.

    Loads existing cache from disk if storage is configured,
    otherwise creates a fresh in-memory cache.

    Args:
        actor: Unique identifier (user ID, session ID, phone number, etc.)
        summary_style: How to format context — labeled, compact, narrative, chronological
        language: Label language — en, nl, or leave empty for default

    Returns:
        Cache info with current utterance counts
    """
    style = _STYLE_MAP.get(summary_style, _STYLE_MAP.get(DEFAULT_STYLE, SummaryStyle.LABELED))

    cache = VoiceCache(
        actor=actor,
        storage_dir=CACHE_DIR,
        max_turns=MAX_TURNS,
        summary_style=style,
    )
    if language and language != "en":
        cache.summary_builder.set_language(language)

    _caches[actor] = cache

    return {
        "actor": actor,
        "user_utterances": len(cache.user_said),
        "ai_utterances": len(cache.ai_said),
        "turns": cache.turn_count,
        "loaded_from_disk": len(cache.user_said) > 0 or len(cache.ai_said) > 0,
        "summary_style": style.value,
        "language": language,
        "storage": CACHE_DIR or "(in-memory)",
    }


@mcp.tool()
def voice_cache_add(
    actor: str,
    text: str,
    role: str = "user",
) -> dict:
    """Record a user or AI utterance.

    Call this during a voice session whenever speech is transcribed.
    Whitespace-only text is ignored automatically.

    Args:
        actor: Actor identifier (must be opened first, or auto-creates)
        text: The transcribed speech
        role: Who said it — "user" or "ai"

    Returns:
        Updated utterance counts
    """
    cache = _get_or_create(actor)

    if role == "ai":
        cache.add_ai(text)
    else:
        cache.add_user(text)

    return {
        "actor": actor,
        "role": role,
        "recorded": text.strip() != "",
        "user_utterances": len(cache.user_said),
        "ai_utterances": len(cache.ai_said),
    }


@mcp.tool()
def voice_cache_turn(actor: str) -> dict:
    """Mark a conversational turn as complete.

    Call this when one exchange (user question + AI answer) is done.
    Helps structure the context summary.

    Args:
        actor: Actor identifier

    Returns:
        Updated turn count
    """
    cache = _get_or_create(actor)
    cache.complete_turn()

    return {
        "actor": actor,
        "turns": cache.turn_count,
    }


@mcp.tool()
def voice_cache_context(
    actor: str,
    max_items: int = 5,
) -> dict:
    """Get the context summary for an actor's cache.

    Returns formatted text ready for system instruction injection.
    Empty string if cache has no content.

    Args:
        actor: Actor identifier
        max_items: Max recent items per side (user/ai) to include

    Returns:
        Context summary text and metadata
    """
    cache = _get_or_create(actor)
    context = cache.build_context(max_items=max_items)

    return {
        "actor": actor,
        "context": context,
        "has_context": context != "",
        "user_utterances": len(cache.user_said),
        "ai_utterances": len(cache.ai_said),
    }


@mcp.tool()
def voice_cache_inject(
    actor: str,
    base_instruction: str,
    max_items: int = 5,
) -> dict:
    """Inject cache context into a system instruction.

    Takes your base system prompt and appends conversation memory.
    If cache is empty, returns the base instruction unchanged.

    Args:
        actor: Actor identifier
        base_instruction: Your system prompt (e.g., "You are a helpful voice assistant.")
        max_items: Max recent items per side to include

    Returns:
        Complete system instruction with context appended
    """
    cache = _get_or_create(actor)
    result = cache.inject_into_system_instruction(
        base_instruction,
        max_items=max_items,
    )

    return {
        "actor": actor,
        "system_instruction": result,
        "context_injected": result != base_instruction,
        "user_utterances": len(cache.user_said),
        "ai_utterances": len(cache.ai_said),
    }


@mcp.tool()
def voice_cache_session(
    actor: str,
    user_texts: list[str],
    ai_texts: list[str],
) -> dict:
    """Bulk import a complete session's transcripts.

    Use this when a voice session ends and you have all
    transcripts at once. Empty strings are filtered out.

    Args:
        actor: Actor identifier
        user_texts: All user utterances from the session
        ai_texts: All AI utterances from the session

    Returns:
        Import stats
    """
    cache = _get_or_create(actor)

    before_user = len(cache.user_said)
    before_ai = len(cache.ai_said)

    cache.add_session_transcripts(
        user_texts=user_texts,
        ai_texts=ai_texts,
    )

    return {
        "actor": actor,
        "imported_user": len(cache.user_said) - before_user,
        "imported_ai": len(cache.ai_said) - before_ai,
        "total_user": len(cache.user_said),
        "total_ai": len(cache.ai_said),
    }


@mcp.tool()
def voice_cache_history(
    actor: str,
    max_items: int = 10,
) -> dict:
    """View what's stored in a cache.

    Shows recent user and AI utterances. Useful for debugging
    or reviewing what the voice AI remembers.

    Args:
        actor: Actor identifier
        max_items: How many recent items to show per side

    Returns:
        Recent user and AI utterances
    """
    cache = _get_or_create(actor)

    return {
        "actor": actor,
        "user_said": cache.user_said[-max_items:],
        "ai_said": cache.ai_said[-max_items:],
        "total_user": len(cache.user_said),
        "total_ai": len(cache.ai_said),
        "turns": cache.turn_count,
    }


@mcp.tool()
def voice_cache_clear(actor: str) -> dict:
    """Clear all cached utterances for an actor.

    Removes everything from memory and disk (if persistent).
    The cache remains open but empty.

    Args:
        actor: Actor identifier

    Returns:
        Confirmation
    """
    cache = _get_or_create(actor)
    had_user = len(cache.user_said)
    had_ai = len(cache.ai_said)
    cache.clear()

    return {
        "actor": actor,
        "cleared_user": had_user,
        "cleared_ai": had_ai,
        "status": "cleared",
    }


@mcp.tool()
def voice_cache_configure(
    actor: str,
    summary_style: str = "",
    language: str = "",
    no_replay_instruction: bool = True,
) -> dict:
    """Change summary style or language for an actor's cache.

    Styles:
    - labeled: Sectioned with clear headers (default)
    - compact: Minimal tokens, single-line format
    - narrative: Natural language, conversational
    - chronological: Numbered turn pairs

    Args:
        actor: Actor identifier
        summary_style: New style — labeled, compact, narrative, chronological
        language: Label language — en, nl
        no_replay_instruction: Include "don't respond to context" reminder

    Returns:
        Updated configuration
    """
    cache = _get_or_create(actor)

    if summary_style and summary_style in _STYLE_MAP:
        cache.summary_builder.style = _STYLE_MAP[summary_style]

    if language:
        cache.summary_builder.set_language(language)

    cache.summary_builder.no_replay_instruction = no_replay_instruction

    return {
        "actor": actor,
        "summary_style": cache.summary_builder.style.value,
        "no_replay_instruction": no_replay_instruction,
        "language": language or "unchanged",
    }


# ============================================================================
# RESOURCES
# ============================================================================

@mcp.resource("voice-cache://actors")
def list_actors() -> str:
    """List all actors with open caches."""
    if not _caches:
        return "No active caches."
    lines = []
    for actor, cache in _caches.items():
        lines.append(f"- {actor}: {len(cache.user_said)} user, {len(cache.ai_said)} ai, {cache.turn_count} turns")
    return "\n".join(lines)


@mcp.resource("voice-cache://actor/{actor}")
def get_actor_cache(actor: str) -> str:
    """Get full cache content for an actor."""
    if actor not in _caches:
        return f"No cache for actor: {actor}"
    cache = _caches[actor]
    lines = [f"# Voice Cache: {actor}", ""]
    if cache.user_said:
        lines.append("## User said:")
        for i, text in enumerate(cache.user_said):
            lines.append(f"  {i+1}. {text}")
    if cache.ai_said:
        lines.append("\n## AI said:")
        for i, text in enumerate(cache.ai_said):
            lines.append(f"  {i+1}. {text}")
    lines.append(f"\nTurns: {cache.turn_count}")
    return "\n".join(lines)


# ============================================================================
# ENTRYPOINT
# ============================================================================

def main():
    """Run the tibet-voice-cache MCP server."""
    storage = CACHE_DIR or "in-memory"
    print(f"tibet-voice-cache-mcp — Voice conversation memory ({storage})", file=sys.stderr)
    mcp.run()


if __name__ == "__main__":
    main()
