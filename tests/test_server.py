"""Tests for tibet-voice-cache-mcp server tools."""

from tibet_voice_cache_mcp.server import (
    voice_cache_status,
    voice_cache_open,
    voice_cache_add,
    voice_cache_turn,
    voice_cache_context,
    voice_cache_inject,
    voice_cache_session,
    voice_cache_history,
    voice_cache_clear,
    voice_cache_configure,
    _caches,
)


def _reset():
    """Clear all caches between tests."""
    _caches.clear()


# ── Status ───────────────────────────────────────────────────────────

def test_status_empty():
    _reset()
    result = voice_cache_status()
    assert result["active_caches"] == 0
    assert result["caches"] == {}


def test_status_with_caches():
    _reset()
    voice_cache_open(actor="alice")
    voice_cache_open(actor="bob")
    result = voice_cache_status()
    assert result["active_caches"] == 2
    assert "alice" in result["caches"]
    assert "bob" in result["caches"]


# ── Open ─────────────────────────────────────────────────────────────

def test_open_new_cache():
    _reset()
    result = voice_cache_open(actor="test_user")
    assert result["actor"] == "test_user"
    assert result["user_utterances"] == 0
    assert result["ai_utterances"] == 0
    assert "test_user" in _caches


def test_open_with_style():
    _reset()
    result = voice_cache_open(actor="styled", summary_style="compact")
    assert result["summary_style"] == "compact"


def test_open_with_language():
    _reset()
    result = voice_cache_open(actor="dutch", language="nl")
    assert result["language"] == "nl"
    cache = _caches["dutch"]
    assert "EERDER BESPROKEN" in cache.summary_builder.labels["header"]


# ── Add ──────────────────────────────────────────────────────────────

def test_add_user_utterance():
    _reset()
    voice_cache_open(actor="a")
    result = voice_cache_add(actor="a", text="Hello!", role="user")
    assert result["recorded"] is True
    assert result["user_utterances"] == 1
    assert result["ai_utterances"] == 0


def test_add_ai_utterance():
    _reset()
    voice_cache_open(actor="a")
    result = voice_cache_add(actor="a", text="Hi there!", role="ai")
    assert result["recorded"] is True
    assert result["ai_utterances"] == 1


def test_add_empty_text():
    _reset()
    voice_cache_open(actor="a")
    result = voice_cache_add(actor="a", text="   ", role="user")
    assert result["recorded"] is False
    assert result["user_utterances"] == 0


def test_add_auto_creates_cache():
    _reset()
    result = voice_cache_add(actor="auto", text="test", role="user")
    assert result["user_utterances"] == 1
    assert "auto" in _caches


# ── Turn ─────────────────────────────────────────────────────────────

def test_turn_complete():
    _reset()
    voice_cache_open(actor="t")
    voice_cache_add(actor="t", text="question", role="user")
    voice_cache_add(actor="t", text="answer", role="ai")
    result = voice_cache_turn(actor="t")
    assert result["turns"] == 1


# ── Context ──────────────────────────────────────────────────────────

def test_context_empty():
    _reset()
    voice_cache_open(actor="empty")
    result = voice_cache_context(actor="empty")
    assert result["context"] == ""
    assert result["has_context"] is False


def test_context_with_data():
    _reset()
    voice_cache_open(actor="ctx")
    voice_cache_add(actor="ctx", text="What time is it?", role="user")
    voice_cache_add(actor="ctx", text="It's 3pm!", role="ai")
    result = voice_cache_context(actor="ctx")
    assert result["has_context"] is True
    assert "What time is it?" in result["context"]
    assert "3pm" in result["context"]


# ── Inject ───────────────────────────────────────────────────────────

def test_inject_with_context():
    _reset()
    voice_cache_open(actor="inj")
    voice_cache_add(actor="inj", text="Hello", role="user")
    voice_cache_add(actor="inj", text="Hi!", role="ai")
    result = voice_cache_inject(
        actor="inj",
        base_instruction="You are a bot.",
    )
    assert result["system_instruction"].startswith("You are a bot.")
    assert "Hello" in result["system_instruction"]
    assert result["context_injected"] is True


def test_inject_empty_cache():
    _reset()
    voice_cache_open(actor="empty_inj")
    result = voice_cache_inject(
        actor="empty_inj",
        base_instruction="You are a bot.",
    )
    assert result["system_instruction"] == "You are a bot."
    assert result["context_injected"] is False


# ── Session bulk ─────────────────────────────────────────────────────

def test_session_import():
    _reset()
    voice_cache_open(actor="bulk")
    result = voice_cache_session(
        actor="bulk",
        user_texts=["hello", "how are you", ""],
        ai_texts=["hi!", "I'm good"],
    )
    assert result["imported_user"] == 2  # empty string filtered
    assert result["imported_ai"] == 2
    assert result["total_user"] == 2


# ── History ──────────────────────────────────────────────────────────

def test_history():
    _reset()
    voice_cache_open(actor="hist")
    voice_cache_add(actor="hist", text="msg1", role="user")
    voice_cache_add(actor="hist", text="msg2", role="user")
    voice_cache_add(actor="hist", text="reply1", role="ai")
    result = voice_cache_history(actor="hist")
    assert result["user_said"] == ["msg1", "msg2"]
    assert result["ai_said"] == ["reply1"]
    assert result["total_user"] == 2


# ── Clear ────────────────────────────────────────────────────────────

def test_clear():
    _reset()
    voice_cache_open(actor="cl")
    voice_cache_add(actor="cl", text="test", role="user")
    voice_cache_add(actor="cl", text="reply", role="ai")
    result = voice_cache_clear(actor="cl")
    assert result["cleared_user"] == 1
    assert result["cleared_ai"] == 1
    assert result["status"] == "cleared"

    # Verify actually empty
    hist = voice_cache_history(actor="cl")
    assert hist["total_user"] == 0
    assert hist["total_ai"] == 0


# ── Configure ────────────────────────────────────────────────────────

def test_configure_style():
    _reset()
    voice_cache_open(actor="cfg")
    result = voice_cache_configure(actor="cfg", summary_style="narrative")
    assert result["summary_style"] == "narrative"


def test_configure_language():
    _reset()
    voice_cache_open(actor="cfg_nl")
    voice_cache_configure(actor="cfg_nl", language="nl")
    voice_cache_add(actor="cfg_nl", text="Hallo", role="user")
    ctx = voice_cache_context(actor="cfg_nl")
    assert "EERDER BESPROKEN" in ctx["context"]


def test_configure_no_replay_off():
    _reset()
    voice_cache_open(actor="cfg_nr")
    voice_cache_configure(actor="cfg_nr", no_replay_instruction=False)
    voice_cache_add(actor="cfg_nr", text="test", role="user")
    ctx = voice_cache_context(actor="cfg_nr")
    assert "Do NOT respond" not in ctx["context"]


# ── Full workflow ────────────────────────────────────────────────────

def test_full_voice_session_workflow():
    """Simulate a complete voice session lifecycle via MCP tools."""
    _reset()

    # 1. Open cache
    voice_cache_open(actor="session_1", summary_style="labeled")

    # 2. Voice conversation
    voice_cache_add(actor="session_1", text="What's the weather?", role="user")
    voice_cache_add(actor="session_1", text="It's sunny and 22 degrees!", role="ai")
    voice_cache_turn(actor="session_1")

    voice_cache_add(actor="session_1", text="Should I bring a jacket?", role="user")
    voice_cache_add(actor="session_1", text="No, you'll be fine!", role="ai")
    voice_cache_turn(actor="session_1")

    # 3. Check history
    hist = voice_cache_history(actor="session_1")
    assert hist["total_user"] == 2
    assert hist["total_ai"] == 2
    assert hist["turns"] == 2

    # 4. Next session: inject into system instruction
    result = voice_cache_inject(
        actor="session_1",
        base_instruction="You are a helpful weather assistant.",
    )
    instruction = result["system_instruction"]
    assert instruction.startswith("You are a helpful weather assistant.")
    assert "weather" in instruction.lower()
    assert "sunny" in instruction.lower()
    assert "jacket" in instruction.lower()
    assert result["context_injected"] is True

    # 5. Status shows our cache
    status = voice_cache_status()
    assert status["active_caches"] == 1
    assert "session_1" in status["caches"]
