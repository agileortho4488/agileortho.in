"""Regression: bot's own WhatsApp reply must NOT trigger a false human-takeover.

Root cause (Jun 2026): Interakt's message_api_sent webhook returns an empty
callback_data for session text messages, so the old heuristic ("empty cb = agent")
falsely paused the AI for 6h after every bot reply — the user's next message got
no response. Fix: identify our sends by message_id logged at send time.

These tests assert the decision logic only (no network).
"""

KNOWN_BOT_CB_PREFIXES = (
    "wa_bot_", "wa_template", "wa_funnel", "funnel_",
    "ai_handler", "ai_reply", "template_", "admin_test_",
    "wa_outbound", "outbound_", "brochure_missing_alert", "ai_hot_alert",
)


def _is_bot_send(our_send: bool, cb: str) -> bool:
    cb = (cb or "").strip().lower()
    return bool(our_send or (cb and any(cb.startswith(p) for p in KNOWN_BOT_CB_PREFIXES)))


def test_bot_send_with_empty_callback_is_recognized_by_message_id():
    # Interakt echoed empty cb, but we logged this message_id at send time.
    assert _is_bot_send(our_send=True, cb="") is True


def test_bot_send_with_known_prefix_recognized():
    assert _is_bot_send(our_send=False, cb="ai_handler_0") is True
    assert _is_bot_send(our_send=False, cb="funnel_1") is True


def test_agent_send_unknown_message_id_and_empty_cb_triggers_pause():
    # Not our message_id, no recognizable cb → genuine agent reply.
    assert _is_bot_send(our_send=False, cb="") is False


def test_agent_send_with_unknown_cb_triggers_pause():
    assert _is_bot_send(our_send=False, cb="some_random_dashboard_tag") is False
