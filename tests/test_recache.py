"""Tests for WP3: RE-CACHE detection and reporting
(``src/claudeglass/recache.py``).

Two styles of fixture are used, matching the rest of the suite:

- ``_turn`` builds ``model.Turn`` instances directly (like
  ``test_pricing.py``'s ``_turn`` helper) for pure ``detect``/
  ``gap_bucket``/``RecacheStats`` arithmetic tests that don't need a
  parser round-trip.
- ``tests/helpers.py``'s JSONL builders + ``parse_transcript`` for the
  one regression test that specifically exercises event precedence
  through the real parser (the last-attachment attribution bug).
"""

from __future__ import annotations

import random
import re
from pathlib import Path

import pytest

from claudeglass import recache
from claudeglass.model import EventKind, Table, TranscriptMeta, TranscriptResult, Turn
from claudeglass.parse import parse_transcript
from claudeglass.pricing import load_pricing

from helpers import attachment_line, turn_line, user_str_line, write_jsonl

PRICING = load_pricing()


def _turn(**overrides) -> Turn:
    """Build a ``Turn`` with sane zero defaults, overridable per field."""
    fields = dict(
        message_id="msg",
        request_id="req",
        turn_index=1,
        ts="2026-09-18T12:00:00.000Z",
        gap_s=None,
        model="claude-sonnet-5",
        is_synthetic=False,
        input_tokens=0,
        cache_creation_tokens=0,
        cache_read_tokens=0,
        output_tokens=0,
        cc_5m=0,
        cc_1h=0,
        ctx=0,
        preceding_tool="none",
        preceding_primary=EventKind.UNKNOWN,
        preceding_event_kinds=(),
        preceding_attachment_types=(),
        preceding_cmd_prefix=None,
    )
    fields.update(overrides)
    return Turn(**fields)


def _result(turns: list[Turn], agent_type: str | None = None) -> TranscriptResult:
    return TranscriptResult(meta=TranscriptMeta(agent_type=agent_type), turns=turns)


def _stats_for(turns: list[Turn], th: recache.RecacheThresholds | None = None, agent_type: str | None = None) -> recache.RecacheStats:
    th = th or recache.RecacheThresholds()
    stats = recache.RecacheStats(th)
    stats.add(_result(turns, agent_type=agent_type), lambda model: PRICING.resolve_model(model))
    return stats


def _table(section, name: str) -> Table:
    for table in section.tables:
        if table.name == name:
            return table
    raise AssertionError(f"no table named {name!r} in section {section.key!r}")


def _col(table: Table, key: str, row: int = 0):
    """Fetch a cell by column key rather than a fragile positional
    index -- used by the review-B5 tests below, where a new column
    (``unavoidable_limit_expiry_cost_usd``) was appended after the
    long-standing ``avoidable_cost_usd`` one."""
    for index, column in enumerate(table.columns):
        if column.key == key:
            return table.rows[row][index]
    raise AssertionError(f"no column {key!r} in table {table.name!r}")


# --------------------------------------------------------------------
# detect(): pure classifier
# --------------------------------------------------------------------


def test_full_expiry_after_high_ctx_low_read():
    turn = _turn(message_id="m2", turn_index=2, ctx=100_600, cache_creation_tokens=100_000, cache_read_tokens=500)
    detected = recache.detect([turn], recache.RecacheThresholds())
    assert len(detected) == 1
    assert detected[0].is_recache is True
    assert detected[0].recache_signature == "full-expiry"
    # Purity: the input turn itself is never mutated, and a fresh copy is returned.
    assert turn.is_recache is False
    assert detected[0] is not turn


def test_prefix_invalidated_at_full_expiry_boundary():
    # cache_read_tokens == full_expiry_cr exactly: the "<" check means this
    # is NOT full-expiry, so it must fall through to prefix-invalidated.
    turn = _turn(message_id="m2", turn_index=2, ctx=100_000, cache_creation_tokens=90_000, cache_read_tokens=2_000)
    detected = recache.detect([turn], recache.RecacheThresholds())
    assert len(detected) == 1
    assert detected[0].recache_signature == "prefix-invalidated"


def test_first_turn_never_flagged_regardless_of_ctx_or_read_ratio():
    turn = _turn(message_id="m1", turn_index=1, ctx=500_000, cache_creation_tokens=500_000, cache_read_tokens=0)
    assert recache.detect([turn], recache.RecacheThresholds()) == []


def test_ctx_at_or_below_floor_never_flagged():
    turn = _turn(message_id="m2", turn_index=2, ctx=20_000, cache_creation_tokens=20_000, cache_read_tokens=0)
    assert recache.detect([turn], recache.RecacheThresholds()) == []


def test_synthetic_turn_excluded_even_if_thresholds_are_met():
    turn = _turn(message_id="m2", turn_index=0, is_synthetic=True, ctx=500_000, cache_creation_tokens=500_000, cache_read_tokens=0)
    assert recache.detect([turn], recache.RecacheThresholds()) == []


def test_high_read_ratio_never_flagged():
    turn = _turn(message_id="m2", turn_index=2, ctx=100_000, cache_creation_tokens=1_000, cache_read_tokens=90_000)
    assert recache.detect([turn], recache.RecacheThresholds()) == []


def test_thresholds_override_changes_detection():
    turn = _turn(message_id="m2", turn_index=2, ctx=10_000, cache_creation_tokens=9_000, cache_read_tokens=1_000)
    assert recache.detect([turn], recache.RecacheThresholds()) == []
    custom = recache.RecacheThresholds(ctx_floor=5_000)
    detected = recache.detect([turn], custom)
    assert len(detected) == 1


def test_thresholds_from_config_flat_dict():
    th = recache.RecacheThresholds.from_config(
        {"ctx_floor": 1_000, "cr_ratio": 0.5, "full_expiry_cr": 100, "huge_ctx": 50_000}
    )
    assert th.ctx_floor == 1_000
    assert th.cr_ratio == 0.5
    assert th.full_expiry_cr == 100
    assert th.huge_ctx == 50_000


def test_thresholds_from_config_nested_thresholds_table():
    th = recache.RecacheThresholds.from_config({"thresholds": {"ctx_floor": 1234}})
    default = recache.RecacheThresholds()
    assert th.ctx_floor == 1234
    # Unspecified keys keep the class defaults.
    assert th.cr_ratio == default.cr_ratio
    assert th.full_expiry_cr == default.full_expiry_cr
    assert th.huge_ctx == default.huge_ctx


def test_thresholds_from_config_none_or_empty_keeps_defaults():
    assert recache.RecacheThresholds.from_config(None) == recache.RecacheThresholds()
    assert recache.RecacheThresholds.from_config({}) == recache.RecacheThresholds()


def test_thresholds_describe_mentions_every_value():
    th = recache.RecacheThresholds()
    lines = th.describe()
    assert len(lines) == 4
    joined = " ".join(lines)
    assert "20,000" in joined
    assert "20%" in joined
    assert "2,000" in joined
    assert "200,000" in joined


# --------------------------------------------------------------------
# detect(): the four-step order (Phase 8 "Cache rebuild labels")
# --------------------------------------------------------------------

CR0 = 43_000  # the shared start every session's first call reads
CC0 = 17_000  # what that first call wrote beyond it


def _first(**overrides) -> Turn:
    """A desktop-style first call: reads the shared start, writes the rest
    at the 1-hour rate."""
    fields = dict(
        message_id="m1", turn_index=1, ctx=CR0 + CC0, cache_read_tokens=CR0,
        cache_creation_tokens=CC0, cc_1h=CC0,
    )
    fields.update(overrides)
    return _turn(**fields)


def _next(index: int, *, read: int, write: int = 1_000, gap_s: float = 60.0, **overrides) -> Turn:
    """A later call in the same conversation: ``read`` served from the
    cache and ``write`` newly written (1-hour rate unless overridden)."""
    fields = dict(
        message_id=f"m{index}", turn_index=index, gap_s=gap_s, ctx=read + write,
        cache_read_tokens=read, cache_creation_tokens=write, cc_1h=write,
    )
    fields.update(overrides)
    return _turn(**fields)


def _warm_session(extra_ctx: int = 90_000) -> list[Turn]:
    """Two calls of a session that has grown to ``CR0 + CC0 + extra_ctx``."""
    return [_first(), _next(2, read=CR0 + CC0, write=extra_ctx)]


def _signature(turns: list[Turn], message_id: str) -> str | None:
    found = {t.message_id: t.recache_signature for t in recache.detect(turns, recache.RecacheThresholds())}
    return found.get(message_id)


def test_a_limit_expiry_stays_first_whatever_the_gap_and_the_read_say():
    turns = _warm_session()
    third = _next(3, read=CR0, write=turns[-1].ctx, gap_s=7_200.0, gap_cause="limit")
    assert _signature([*turns, third], "m3") == "limit-expiry"


@pytest.mark.parametrize("gap_s,expected", [
    (299.0, "prefix-invalidated"),
    (300.0, "full-expiry"),
    (900.0, "full-expiry"),
])
def test_a_gap_at_or_past_the_five_minute_ttl_is_an_expiry(gap_s, expected):
    # The previous call wrote at the 5-minute rate; the read is a partial
    # hit of the session (10% of its own part), so only the gap can say expiry.
    first = _first(cc_1h=0, cc_5m=CC0)
    second = _next(2, read=CR0 + CC0, write=90_000, cc_1h=0, cc_5m=90_000)
    third = _next(3, read=CR0 + 11_000, write=110_000, gap_s=gap_s, cc_1h=0, cc_5m=110_000)
    assert _signature([first, second, third], "m3") == expected


@pytest.mark.parametrize("gap_s,expected", [
    (3_599.0, "prefix-invalidated"),
    (3_600.0, "full-expiry"),
])
def test_a_gap_is_measured_against_the_hour_when_the_previous_call_wrote_at_the_hour_rate(gap_s, expected):
    first, second = _warm_session()
    third = _next(3, read=CR0 + 11_000, write=110_000, gap_s=gap_s)
    assert _signature([first, second, third], "m3") == expected


def test_a_call_that_wrote_nothing_carries_the_previous_ttl_forward():
    first, second = _warm_session()
    # A pure read: it wrote nothing, so the entry it read keeps the 1-hour TTL.
    third = _next(3, read=second.ctx, write=0, cc_1h=0)
    fourth = _next(4, read=CR0 + 11_000, write=110_000, gap_s=1_800.0)
    assert _signature([first, second, third, fourth], "m4") == "prefix-invalidated"
    later = _next(4, read=CR0 + 11_000, write=110_000, gap_s=3_600.0)
    assert _signature([first, second, third, later], "m4") == "full-expiry"


def test_an_equal_split_counts_as_the_five_minute_rate():
    first = _first(cc_1h=CC0 // 2, cc_5m=CC0 // 2)
    even = _next(2, read=CR0 + CC0, write=90_000, cc_1h=45_000, cc_5m=45_000)
    third = _next(3, read=CR0 + 11_000, write=110_000, gap_s=400.0)
    assert _signature([first, even, third], "m3") == "full-expiry"
    # With a strict 1-hour majority on the previous call, 400 s is within the TTL.
    hourly = _next(2, read=CR0 + CC0, write=90_000, cc_1h=60_000, cc_5m=30_000)
    assert _signature([first, hourly, third], "m3") == "prefix-invalidated"


def test_a_call_with_no_recorded_ttl_split_counts_as_five_minutes():
    first = _first(cc_1h=0, cc_5m=0, ttl_split_unknown=True)
    second = _next(2, read=CR0 + CC0, write=90_000, cc_1h=0, ttl_split_unknown=True)
    third = _next(3, read=CR0 + 11_000, write=110_000, gap_s=400.0)
    assert _signature([first, second, third], "m3") == "full-expiry"


def test_write_ttl_s_is_how_long_the_entry_a_call_wrote_lasts():
    assert recache.write_ttl_s(_turn(cc_5m=10)) == 300.0
    assert recache.write_ttl_s(_turn(cc_1h=10)) == 3_600.0
    assert recache.write_ttl_s(_turn(cc_1h=10, cc_5m=10)) == 300.0
    assert recache.write_ttl_s(_turn(cache_creation_tokens=10, ttl_split_unknown=True)) == 300.0
    assert recache.write_ttl_s(_turn()) is None


@pytest.mark.parametrize("gap_s,before_ttl,expected", [
    (299.0, 300.0, False),
    (300.0, 300.0, True),
    (60.0, 3_600.0, False),
    (3_600.0, 3_600.0, True),
    (None, 300.0, False),
    (900.0, None, False),
])
def test_expired_by_clock_needs_a_known_wait_and_lifetime_and_reaches_the_lifetime(gap_s, before_ttl, expected):
    assert recache.expired_by_clock(gap_s, before_ttl) is expected


def test_a_read_only_expiry_keeps_its_label_but_is_not_expired_by_the_clock():
    """Rule 4 still calls a 60 s wait that read only the shared start an
    expiry (the rebuild section and the cold-return advice rely on it), but
    the clock test is the one ``ttl.py`` uses to tell it from a timed one."""
    first, second = _warm_session()
    read_only = _next(3, read=CR0, write=110_000, gap_s=60.0)
    assert _signature([first, second, read_only], "m3") == "full-expiry"
    assert not recache.expired_by_clock(read_only.gap_s, recache.write_ttl_s(second))
    timed = _next(3, read=CR0, write=110_000, gap_s=3_600.0)
    assert _signature([first, second, timed], "m3") == "full-expiry"
    assert recache.expired_by_clock(timed.gap_s, recache.write_ttl_s(second))


def test_the_session_explainer_does_not_say_every_expired_cache_followed_a_pause():
    """A read-only expiry is labelled "full-expiry" with a wait well inside
    the cache lifetime, so the explainer must not claim a pause."""
    from claudeglass.service.explain import _REBUILD_LABELS

    assert "pause" not in _REBUILD_LABELS["full-expiry"]
    assert _REBUILD_LABELS["full-expiry"].startswith("the cache had expired")


def test_a_read_at_the_shared_start_plus_3k_is_an_expiry_of_the_session_part():
    """The shared start survives an expiry, so the cache read is the start
    plus a little. 46k of a 156k context is over 20% of the whole, which
    the old test took as a warm hit."""
    first, second = _warm_session()
    at_the_margin = _next(3, read=CR0 + 3_000, write=110_000)
    assert at_the_margin.cache_read_tokens >= 0.2 * at_the_margin.ctx
    assert _signature([first, second, at_the_margin], "m3") == "full-expiry"
    # One token more and it read some of the session: a change broke it.
    past_it = _next(3, read=CR0 + 3_001, write=110_000)
    assert _signature([first, second, past_it], "m3") == "prefix-invalidated"


def test_prefix_invalidation_is_judged_on_the_part_beyond_the_shared_start():
    first, second = _warm_session()
    # 36% of the 110k beyond the start was read: a real hit, not a rebuild.
    assert _signature([first, second, _next(3, read=CR0 + 40_000, write=70_000)], "m3") is None
    # 11% of it: flagged, and not an expiry because the session was partly read.
    assert _signature([first, second, _next(3, read=CR0 + 12_000, write=100_000)], "m3") == "prefix-invalidated"


def test_a_warm_read_is_never_a_rebuild():
    first, second = _warm_session()
    assert _signature([first, second, _next(3, read=second.ctx, write=500)], "m3") is None


def test_a_context_that_shrank_is_a_compaction_not_an_expiry():
    first, second = _warm_session(extra_ctx=200_000)
    # After a compaction the context restarts from the shared start plus a
    # summary: it reads only the start, but nothing expired.
    compacted = _next(3, read=CR0, write=15_000)
    assert compacted.ctx < second.ctx
    assert _signature([first, second, compacted], "m3") is None


def _compaction_call(**overrides) -> Turn:
    """The estimated request that wrote a compaction's summary (parse.py)."""
    fields = dict(
        message_id="compaction-x", turn_index=3, is_synthetic=True, estimated="compaction",
        ctx=CR0 + CC0 + 90_000, cache_read_tokens=CR0 + CC0 + 90_000, output_tokens=8_000,
    )
    fields.update(overrides)
    return _turn(**fields)


def test_the_first_reply_after_a_summary_is_post_compaction_not_an_expiry_of_the_session_part():
    """A summary that is smaller than the last real reply's context normally
    shrinks the context, so nothing is flagged. When the reply after it is
    larger than the last real reply (a small session, or files read straight
    back in) it reads only the shared start, which used to be called an expiry."""
    first, second = _warm_session()
    summary = _compaction_call(turn_index=3)
    after = _next(4, read=CR0, write=second.ctx + 20_000, gap_s=90.0)
    assert after.ctx > second.ctx
    # Without the summary in the list, the same reply is what it always was.
    assert _signature([first, second, after], "m4") == "full-expiry"
    # With it, it is the compaction's write.
    assert _signature([first, second, summary, after], "m4") == "post-compaction"
    # Still a rebuild: the count that sizes the run-split re-read allowance is as before.
    flagged = recache.detect([first, second, summary, after], recache.RecacheThresholds())
    assert [t.message_id for t in flagged] == ["m4"] and flagged[0].is_recache
    plain = recache.detect([first, second, after], recache.RecacheThresholds())
    assert [t.message_id for t in plain] == [t.message_id for t in flagged]


def test_a_compact_boundary_marks_the_first_reply_after_it_even_with_no_estimated_call():
    first, second = _warm_session()
    after = _next(3, read=CR0 + 11_000, write=second.ctx + 30_000, gap_s=30.0,
                  preceding_event_kinds=(EventKind.COMPACT_BOUNDARY,))
    assert _signature([first, second, after], "m3") == "post-compaction"


def test_the_post_compaction_label_outranks_the_clock_but_not_a_usage_limit_pause():
    first, second = _warm_session()
    summary = _compaction_call(turn_index=3)
    # The wait since the last real reply includes the whole compaction, past the cache lifetime.
    long_wait = _next(4, read=CR0, write=second.ctx + 20_000, gap_s=7_200.0)
    assert _signature([first, second, summary, long_wait], "m4") == "post-compaction"
    paused = _next(4, read=CR0, write=second.ctx + 20_000, gap_s=7_200.0, gap_cause="limit")
    assert _signature([first, second, summary, paused], "m4") == "limit-expiry"


def test_only_the_first_reply_after_a_summary_gets_the_post_compaction_label():
    first, second = _warm_session()
    summary = _compaction_call(turn_index=3)
    after = _next(4, read=CR0, write=second.ctx + 20_000, gap_s=90.0)
    # A later reply that really did expire is labelled as before.
    later = _next(5, read=CR0, write=after.ctx, gap_s=4_000.0)
    found = {t.message_id: t.recache_signature for t in
             recache.detect([first, second, summary, after, later], recache.RecacheThresholds())}
    assert found == {"m4": "post-compaction", "m5": "full-expiry"}


def test_a_shrunk_reply_after_a_summary_is_still_no_rebuild():
    first, second = _warm_session(extra_ctx=200_000)
    summary = _compaction_call(turn_index=3)
    compacted = _next(4, read=CR0, write=15_000)
    assert recache.detect([first, second, summary, compacted], recache.RecacheThresholds()) == []


def test_the_signature_table_has_a_post_compaction_row_that_the_other_rows_do_not_count():
    first, second = _warm_session()
    summary = _compaction_call(turn_index=3)
    after = _next(4, read=CR0, write=second.ctx + 20_000, gap_s=90.0)
    section = recache.build_section(_stats_for([first, second, summary, after]), PRICING, recache.RecacheThresholds())
    split = _table(section, "recache_signature_split")
    rows = {row[0]: row for row in split.rows}
    assert rows["post-compaction"][1] == 1 and rows["full-expiry"][1] == 0
    assert "post-compaction" in recache.SIGNATURES


def test_a_small_session_part_reading_the_shared_start_is_not_a_rebuild():
    """With 1k written beyond the shared start, a warm read of the start
    plus that 1k looks the same as an expired one, so nothing is flagged."""
    first = _first(ctx=CR0 + 1_000, cache_creation_tokens=1_000, cc_1h=1_000)
    second = _next(2, read=CR0 + 1_000, write=500)
    third = _next(3, read=CR0, write=1_500, gap_s=4_000.0)
    assert _signature([first, second, third], "m3") is None


def test_without_the_first_call_the_original_rules_apply():
    # A list that does not start at the transcript's first turn: no cr0, no
    # previous call. 46k of 150k is 31%, a warm hit as before.
    warm = _turn(message_id="m3", turn_index=3, gap_s=7_200.0, ctx=150_000, cache_read_tokens=46_000, cache_creation_tokens=104_000)
    assert recache.detect([warm], recache.RecacheThresholds()) == []
    # And a low read is full-expiry on the floor alone, whatever the gap.
    cold = _turn(message_id="m3", turn_index=3, gap_s=10.0, ctx=150_000, cache_read_tokens=500, cache_creation_tokens=149_500)
    assert _signature([cold], "m3") == "full-expiry"


def test_a_synthetic_turn_does_not_become_the_previous_call_or_the_shared_start():
    first, second = _warm_session()
    synthetic = _turn(message_id="syn", turn_index=0, is_synthetic=True, ctx=0)
    third = _next(3, read=CR0, write=110_000, gap_s=4_000.0)
    assert _signature([first, synthetic, second, third], "m3") == "full-expiry"


# --------------------------------------------------------------------
# gap_bucket(): boundaries
# --------------------------------------------------------------------


@pytest.mark.parametrize(
    "gap_s,expected",
    [
        (None, "unknown"),
        (0, "<1m"),
        (59.9, "<1m"),
        (60, "1-5m"),
        (299, "1-5m"),
        (300, "5-15m"),  # inclusive lower boundary, per the plan
        (899, "5-15m"),
        (900, "15-60m"),
        (3599, "15-60m"),
        (3600, ">60m"),
        (10_000, ">60m"),
    ],
)
def test_gap_bucket_boundaries(gap_s, expected):
    assert recache.gap_bucket(gap_s) == expected


# --------------------------------------------------------------------
# RecacheStats / build_section: avoidable cost
# --------------------------------------------------------------------


def test_avoidable_cost_hand_computed_for_sonnet_5_turn():
    # cc=100k, all in the 5m bucket: write 100k*2.5/1e6 - read 100k*0.2/1e6 = 0.23
    turn = _turn(
        message_id="m2",
        turn_index=2,
        model="claude-sonnet-5",
        ctx=100_600,
        input_tokens=100,
        cache_creation_tokens=100_000,
        cache_read_tokens=500,
        cc_5m=100_000,
        cc_1h=0,
    )
    stats = _stats_for([turn])
    section = recache.build_section(stats, PRICING, recache.RecacheThresholds())
    summary = _table(section, "recache_summary")
    assert summary.rows[0][0] == "all"
    avoidable = _col(summary, "avoidable_cost_usd")
    assert avoidable == pytest.approx(0.23, abs=1e-9)


def test_avoidable_cost_is_zero_for_non_recache_turns():
    turn = _turn(message_id="m2", turn_index=2, ctx=100, cache_creation_tokens=10, cache_read_tokens=90)
    stats = _stats_for([turn])
    section = recache.build_section(stats, PRICING, recache.RecacheThresholds())
    summary = _table(section, "recache_summary")
    assert _col(summary, "avoidable_cost_usd") == 0.0


def test_avoidable_cost_excludes_limit_expiry_turns():
    """B5 regression: a limit-expiry turn's cost delta must never be
    folded into recache_summary's headline avoidable_cost_usd -- it is
    unavoidable (an external usage-cap pause, not a caching problem) and
    is already reported by limits.py's limits_summary, so counting it as
    avoidable would both mislabel and double-count it. It must instead
    show up in the separate unavoidable_limit_expiry_cost_usd column."""
    behavioural_turn = _turn(
        message_id="m2",
        turn_index=2,
        model="claude-sonnet-5",
        ctx=100_600,
        cache_creation_tokens=100_000,
        cache_read_tokens=500,
        cc_5m=100_000,
        cc_1h=0,
    )
    limit_turn = _turn(
        message_id="m3",
        turn_index=3,
        model="claude-sonnet-5",
        ctx=100_600,
        cache_creation_tokens=100_000,
        cache_read_tokens=500,
        cc_5m=100_000,
        cc_1h=0,
        gap_cause="limit",
        gap_s=10_800.0,
    )
    stats = _stats_for([behavioural_turn, limit_turn])
    section = recache.build_section(stats, PRICING, recache.RecacheThresholds())
    summary = _table(section, "recache_summary")

    # Both turns cost the same 0.23 (see the hand-computed test above);
    # only the behavioural one may count as avoidable.
    assert _col(summary, "avoidable_cost_usd") == pytest.approx(0.23, abs=1e-9)
    assert _col(summary, "unavoidable_limit_expiry_cost_usd") == pytest.approx(0.23, abs=1e-9)

    # The signature-split table still reports the limit-expiry row's own
    # cost (never hidden), and it isn't summed into the other two
    # signatures' rows either.
    split = _table(section, "recache_signature_split")
    limit_row = next(row for row in split.rows if row[0] == "limit-expiry")
    full_expiry_row = next(row for row in split.rows if row[0] == "full-expiry")
    assert limit_row[3] == pytest.approx(0.23, abs=1e-9)
    assert full_expiry_row[3] == pytest.approx(0.23, abs=1e-9)


# --------------------------------------------------------------------
# RecacheStats / build_section: control columns
# --------------------------------------------------------------------


def test_gap_bucket_control_column_sums_to_all_priced_turns():
    turns = [
        _turn(message_id="m1", turn_index=1, ctx=100, cache_read_tokens=100, gap_s=None),
        _turn(message_id="m2", turn_index=2, ctx=100_000, cache_read_tokens=100, cache_creation_tokens=90_000, gap_s=30),
        _turn(message_id="m3", turn_index=3, ctx=100_000, cache_read_tokens=90_000, cache_creation_tokens=1_000, gap_s=120),
        _turn(message_id="m4", turn_index=4, ctx=50, cache_read_tokens=10, gap_s=4_000),
    ]
    stats = _stats_for(turns)
    section = recache.build_section(stats, PRICING, recache.RecacheThresholds())
    gap_table = _table(section, "recache_gap_buckets")
    # columns: bucket, turns, share_pct_turns, control_turns, control_share_pct_turns, ...
    control_total = sum(row[3] for row in gap_table.rows)
    assert control_total == len(turns)


def test_preceding_tool_control_column_sums_to_all_priced_turns():
    turns = [
        _turn(message_id="m1", turn_index=1, ctx=100, cache_read_tokens=100, preceding_tool="n/a"),
        _turn(message_id="m2", turn_index=2, ctx=100_000, cache_read_tokens=100, cache_creation_tokens=90_000, preceding_tool="Bash"),
        _turn(message_id="m3", turn_index=3, ctx=100, cache_read_tokens=90, preceding_tool="none"),
    ]
    stats = _stats_for(turns)
    section = recache.build_section(stats, PRICING, recache.RecacheThresholds())
    tool_table = _table(section, "recache_preceding_tool")
    # columns: preceding_tool, turns, share_pct_turns, control_turns, control_share_pct_turns, ...
    control_total = sum(row[3] for row in tool_table.rows)
    assert control_total == len(turns)


def test_huge_context_table_population_is_all_priced_turns():
    # claude-haiku-4-5-20251001 resolves to the 200k-window default (it
    # is not in V24's natively-1M list), so this exercises the plain
    # population arithmetic without the per-model scaling below.
    turns = [
        _turn(
            message_id="m1", turn_index=1, model="claude-haiku-4-5-20251001",
            ctx=250_000, cache_read_tokens=200_000,
        ),
        _turn(message_id="m2", turn_index=2, model="claude-haiku-4-5-20251001", ctx=100, cache_read_tokens=50),
    ]
    stats = _stats_for(turns)
    section = recache.build_section(stats, PRICING, recache.RecacheThresholds())
    huge_table = _table(section, "recache_huge_context")
    row = huge_table.rows[0]
    assert row[0] == "all"  # metric (row key)
    assert row[1] == 1  # huge_ctx_turns
    assert row[2] == 2  # total_priced_turns
    assert row[3] == 200_000  # huge_ctx_cache_read_tokens
    assert row[4] == 200_050  # total_cache_read_tokens
    assert row[5] == pytest.approx(100.0 * 200_000 / 200_050)


def test_huge_context_threshold_scales_with_resolved_model_window():
    # D2/D4/COV-12: claude-sonnet-5 is natively 1M (V24), so 250k tokens
    # of context is no longer "huge" for it, unlike the 200k-window
    # model above -- fewer near-the-limit warnings, correctly.
    turns = [
        _turn(message_id="m1", turn_index=1, model="claude-sonnet-5", ctx=250_000, cache_read_tokens=200_000),
        _turn(message_id="m2", turn_index=2, model="claude-sonnet-5", ctx=1_200_000, cache_read_tokens=900_000),
    ]
    stats = _stats_for(turns)
    section = recache.build_section(stats, PRICING, recache.RecacheThresholds())
    huge_table = _table(section, "recache_huge_context")
    row = huge_table.rows[0]
    assert row[1] == 1  # only the 1.2M-ctx turn clears sonnet-5's 1M window
    assert row[3] == 900_000  # huge_ctx_cache_read_tokens


def test_huge_context_threshold_falls_back_to_th_huge_ctx_for_unresolved_model():
    turns = [
        _turn(message_id="m1", turn_index=1, model="claude-totally-unheard-of", ctx=250_000, cache_read_tokens=200_000),
    ]
    stats = _stats_for(turns)
    section = recache.build_section(stats, PRICING, recache.RecacheThresholds(huge_ctx=100_000))
    huge_table = _table(section, "recache_huge_context")
    row = huge_table.rows[0]
    assert row[1] == 1  # 250k clears the configured 100k fallback


def test_by_group_filtering():
    turns_a = [_turn(message_id="a2", turn_index=2, ctx=100_000, cache_creation_tokens=90_000, cache_read_tokens=100)]
    turns_b = [_turn(message_id="b2", turn_index=2, ctx=100, cache_read_tokens=90)]
    th = recache.RecacheThresholds()
    stats = recache.RecacheStats(th, group_key=lambda result: result.meta.project_slug or "?")
    stats.add(TranscriptResult(meta=TranscriptMeta(project_slug="proj-a"), turns=turns_a), lambda m: PRICING.resolve_model(m))
    stats.add(TranscriptResult(meta=TranscriptMeta(project_slug="proj-b"), turns=turns_b), lambda m: PRICING.resolve_model(m))

    assert stats.groups() == ("proj-a", "proj-b")

    section_a = recache.build_section(stats, PRICING, th, group="proj-a")
    summary_a = _table(section_a, "recache_summary")
    assert summary_a.rows[0][0] == "all"  # metric (row key)
    assert summary_a.rows[0][1] == 1  # transcripts folded into this group
    assert summary_a.rows[0][3] == 1  # recache_turns

    section_b = recache.build_section(stats, PRICING, th, group="proj-b")
    summary_b = _table(section_b, "recache_summary")
    assert summary_b.rows[0][3] == 0

    section_all = recache.build_section(stats, PRICING, th, group=None)
    summary_all = _table(section_all, "recache_summary")
    assert summary_all.rows[0][1] == 2
    assert summary_all.rows[0][3] == 1


# --------------------------------------------------------------------
# Regression: primary cause via the real parser, not the last attachment
# --------------------------------------------------------------------


def test_regression_primary_is_notification_not_last_attachment(tmp_path: Path):
    lines = [
        turn_line(message_id="msg_1", input_tokens=100, output_tokens=20),
        user_str_line("<task-notification>Agent X finished</task-notification>"),
        attachment_line("environment", rendered="cwd=<path>"),
        attachment_line("file", rendered="contents"),
        turn_line(
            message_id="msg_2",
            timestamp="2026-09-18T12:02:00.000Z",
            input_tokens=100,
            cache_creation_input_tokens=100_000,
            cache_read_input_tokens=5_000,
            ephemeral_5m_input_tokens=100_000,
            output_tokens=20,
        ),
    ]
    path = tmp_path / "session.jsonl"
    write_jsonl(path, lines)
    result = parse_transcript(path, TranscriptMeta(path=str(path)))

    turn_2 = result.turns[1]
    # The notification out-ranks both attachments regardless of stream
    # order — a regression guard against attributing the cause to
    # whichever attachment happened to arrive last.
    assert turn_2.preceding_primary == EventKind.TASK_NOTIFICATION
    assert set(turn_2.preceding_attachment_types) == {"environment", "file"}

    detected = recache.detect(result.turns, recache.RecacheThresholds())
    assert len(detected) == 1
    assert detected[0].recache_signature == "prefix-invalidated"
    assert detected[0].preceding_primary == EventKind.TASK_NOTIFICATION

    stats = recache.RecacheStats(recache.RecacheThresholds())
    stats.add(result, lambda m: PRICING.resolve_model(m))
    section = recache.build_section(stats, PRICING, recache.RecacheThresholds())
    primary_table = _table(section, "recache_primary_cause")
    assert primary_table.rows[0][0] == "task_notification"

    attach_table = _table(section, "recache_attachment_subsplit")
    attach_types = {row[0] for row in attach_table.rows}
    assert attach_types == {"environment", "file"}


# --------------------------------------------------------------------
# Privacy
# --------------------------------------------------------------------

_PRIVACY_DRIVE_RE = re.compile(r"[A-Za-z]:\\")
_PRIVACY_WIN_USERS_RE = re.compile(r"\\Users\\")
_PRIVACY_POSIX_HOME_RE = re.compile(r"/home/")
_MAX_CELL_LEN = 200  # generous: cmd prefixes are <=40 chars, but labels/notes are prose


def _assert_table_rows_privacy_clean(table: Table) -> None:
    for row in table.rows:
        for cell in row:
            if not isinstance(cell, str):
                continue
            assert not _PRIVACY_DRIVE_RE.search(cell), f"{table.name}: drive path leaked in {cell!r}"
            assert not _PRIVACY_WIN_USERS_RE.search(cell), f"{table.name}: \\Users\\ path leaked in {cell!r}"
            assert not _PRIVACY_POSIX_HOME_RE.search(cell), f"{table.name}: /home/ path leaked in {cell!r}"


def test_assert_privacy_on_every_table_row(tmp_path: Path):
    lines = [
        turn_line(message_id="msg_1", input_tokens=100, output_tokens=20, content=[
            {"type": "tool_use", "id": "tu1", "name": "Bash", "input": {"command": "cat C:\\Users\\paulm\\secret.txt"}}
        ]),
        turn_line(
            message_id="msg_2",
            timestamp="2026-09-18T13:00:00.000Z",
            input_tokens=100,
            cache_creation_input_tokens=100_000,
            cache_read_input_tokens=500,
            ephemeral_5m_input_tokens=100_000,
            output_tokens=20,
        ),
    ]
    path = tmp_path / "session.jsonl"
    write_jsonl(path, lines)
    result = parse_transcript(path, TranscriptMeta(path=str(path)))

    stats = recache.RecacheStats(recache.RecacheThresholds())
    stats.add(result, lambda m: PRICING.resolve_model(m))
    section = recache.build_section(stats, PRICING, recache.RecacheThresholds())

    assert len(section.tables) == 11
    for table in section.tables:
        _assert_table_rows_privacy_clean(table)


# --------------------------------------------------------------------
# apply() (fix item 1): signatures land on the real, returned turns
# --------------------------------------------------------------------


def test_apply_sets_is_recache_and_signature_on_qualifying_turns():
    t1 = _turn(message_id="msg_1", turn_index=1, ctx=0, cache_read_tokens=0, cache_creation_tokens=1000)
    # Qualifies: turn_index > 1, ctx > 20_000, cache_read (5_000) < 0.2 * ctx (20_000),
    # cache_read (5_000) >= full_expiry_cr (2_000) -> prefix-invalidated.
    t2 = _turn(message_id="msg_2", turn_index=2, ctx=100_000, cache_read_tokens=5_000, cache_creation_tokens=95_000)
    t3 = _turn(message_id="msg_3", turn_index=3, ctx=0, cache_read_tokens=0, cache_creation_tokens=100)
    result = _result([t1, t2, t3])

    updated = recache.apply(result, recache.RecacheThresholds())

    assert updated is not result
    assert [t.message_id for t in updated.turns] == ["msg_1", "msg_2", "msg_3"]
    assert updated.turns[0].is_recache is False
    assert updated.turns[0] is t1  # non-qualifying turns pass through unchanged
    assert updated.turns[1].is_recache is True
    assert updated.turns[1].recache_signature == "prefix-invalidated"
    assert updated.turns[2] is t3
    # apply() never mutates the input.
    assert t2.is_recache is False
    assert t2.recache_signature is None


# --------------------------------------------------------------------
# build_section: deterministic row order (fix recache/deterministic-order)
# --------------------------------------------------------------------


def test_build_section_row_order_is_stable_across_shuffled_input():
    """Several tables in build_section (notably the two "Re-cache primary
    cause" tables and the attachment sub-split table) group rows by a
    key collected via a set/dict built while iterating turns, then sort
    by a numeric column. When every group ties on that numeric column
    (e.g. all-zero cache-creation tokens), the pre-fix sort fell back on
    whatever order the set/dict happened to iterate in -- which isn't
    guaranteed stable across runs (Python's string hashing is
    randomized per process). Feeding build_section the exact same turns
    in two different orders must now still produce byte-identical row
    order in every table.
    """
    primaries = [
        EventKind.API_ERROR,
        EventKind.HOOK_OUTPUT,
        EventKind.REMINDER,
        EventKind.META,
        EventKind.TOOL_DENIAL,
    ]
    turns = [
        _turn(
            message_id=f"m{i}",
            turn_index=i + 2,
            preceding_primary=primary,
            preceding_attachment_types=(f"attach-{i}",),
            ctx=30_000,
            cache_read_tokens=2_500,  # prefix-invalidated: >= full_expiry_cr, < cr_ratio * ctx
            cache_creation_tokens=5_000,  # tied across every row below
        )
        for i, primary in enumerate(primaries)
    ]

    shuffled = turns[:]
    random.Random(20260919).shuffle(shuffled)
    assert [t.message_id for t in shuffled] != [t.message_id for t in turns]  # sanity: order genuinely differs

    section_a = recache.build_section(_stats_for(turns), PRICING, recache.RecacheThresholds())
    section_b = recache.build_section(_stats_for(shuffled), PRICING, recache.RecacheThresholds())

    tables_a = {t.name: t for t in section_a.tables}
    tables_b = {t.name: t for t in section_b.tables}
    assert tables_a.keys() == tables_b.keys()
    for name in tables_a:
        assert tables_a[name].rows == tables_b[name].rows, f"{name} row order differs across shuffled input"

    # And the tied rows are genuinely present (not accidentally filtered
    # out), so this test would actually catch a regression.
    primary_cause = tables_a["recache_primary_cause"]
    assert len({row[0] for row in primary_cause.rows} & {p.value for p in primaries}) == len(primaries)
    prefix_invalidated = tables_a["recache_primary_cause_prefix_invalidated"]
    assert len({row[0] for row in prefix_invalidated.rows} & {p.value for p in primaries}) == len(primaries)
    attachment_subsplit = tables_a["recache_attachment_subsplit"]
    assert len(attachment_subsplit.rows) == len(primaries)


def test_build_section_row_order_matches_string_tiebreak_for_tied_primaries():
    """Pin the exact tie-break rule (fix recache/deterministic-order):
    when cache-creation tokens tie, rows sort by the row-key string,
    descending (matching the numeric column's ``reverse=True``) -- not
    merely *some* stable-but-arbitrary order.
    """
    primaries = [EventKind.API_ERROR, EventKind.HOOK_OUTPUT, EventKind.REMINDER]
    turns = [
        _turn(
            message_id=f"m{i}",
            turn_index=i + 2,
            preceding_primary=primary,
            ctx=30_000,
            cache_read_tokens=2_500,
            cache_creation_tokens=5_000,
        )
        for i, primary in enumerate(primaries)
    ]
    section = recache.build_section(_stats_for(turns), PRICING, recache.RecacheThresholds())
    primary_cause = _table(section, "recache_primary_cause")
    tied_labels = [row[0] for row in primary_cause.rows if row[0] in {p.value for p in primaries}]
    assert tied_labels == sorted((p.value for p in primaries), reverse=True)


# --------------------------------------------------------------------
# Accounting audit: the API's own cache-miss reason, and the very-large bar
# --------------------------------------------------------------------


def _subagent_pair(reason: str | None, **second) -> list[Turn]:
    """A subagent's first call (it read the 48,000-token tool prefix) and
    a second one 3.4 seconds later that read the same prefix again but
    wrote 201,987 tokens: the session part was not read. Judged on the
    clock and the read alone, that is a full expiry."""
    first = _turn(message_id="m1", turn_index=1, ctx=50_000, cache_creation_tokens=2_000, cache_read_tokens=48_000,
                  cc_5m=2_000)
    fields = dict(
        message_id="m2", turn_index=2, gap_s=3.4, ctx=250_773, cache_creation_tokens=201_987,
        cache_read_tokens=48_786, cc_5m=201_987, cache_miss_reason=reason,
    )
    fields.update(second)
    return [first, _turn(**fields)]


def test_a_tools_changed_miss_is_prefix_invalidated_not_full_expiry():
    detected = recache.detect(_subagent_pair("tools_changed"), recache.RecacheThresholds())

    assert [t.recache_signature for t in detected] == ["prefix-invalidated"]


@pytest.mark.parametrize("reason", ["messages_changed", "system_changed", "tools_changed", "model_changed"])
def test_every_changed_reason_means_the_prefix_was_invalidated(reason):
    detected = recache.detect(_subagent_pair(reason), recache.RecacheThresholds())

    assert detected[0].recache_signature == "prefix-invalidated"


@pytest.mark.parametrize("reason", ["previous_message_not_found", "unavailable", "other", None])
def test_a_miss_that_is_not_a_change_keeps_the_current_rules(reason):
    detected = recache.detect(_subagent_pair(reason), recache.RecacheThresholds())

    assert detected[0].recache_signature == "full-expiry"


def test_the_api_reason_does_not_override_a_post_compaction_or_limit_label():
    th = recache.RecacheThresholds()
    compaction = _subagent_pair("tools_changed", preceding_event_kinds=(EventKind.COMPACT_BOUNDARY,))
    limit = _subagent_pair("tools_changed", gap_cause="limit")

    assert recache.detect(compaction, th)[0].recache_signature == "post-compaction"
    assert recache.detect(limit, th)[0].recache_signature == "limit-expiry"


def test_a_clock_expiry_the_api_blames_on_the_prefix_is_prefix_invalidated():
    # 4,000 seconds after a call that wrote at the 5-minute rate.
    pair = _subagent_pair("system_changed", gap_s=4_000.0)

    detected = recache.detect(pair, recache.RecacheThresholds())

    assert detected[0].recache_signature == "prefix-invalidated"


def test_the_signature_table_shows_the_api_cause_with_counts():
    turns = _subagent_pair("tools_changed")
    more = _subagent_pair("tools_changed", message_id="m3", turn_index=3)[1]
    stats = _stats_for([*turns, more])

    section = recache.build_section(stats, PRICING, recache.RecacheThresholds())
    table = _table(section, "recache_signature_split")
    rows = {row[0]: dict(zip([c.key for c in table.columns], row)) for row in table.rows}

    assert rows["prefix-invalidated"]["api_cause"] == "tools_changed 2"
    assert rows["full-expiry"]["api_cause"] == ""
    assert any("API" in note for note in table.notes)


@pytest.mark.parametrize(
    ("model_window", "compact_window", "expected"),
    [
        # 80% of the point where summarising starts: the window less 33,000.
        (1_000_000, 400_000, 293_600),
        (1_000_000, None, 773_600),
        (None, 400_000, 293_600),
        # A setting above the model's own window can't be reached.
        (200_000, 1_000_000, 133_600),
        (200_000, None, 133_600),
        # Neither known: the configured fallback.
        (None, None, 200_000),
    ],
)
def test_the_very_large_bar_is_a_share_of_where_the_session_summarises(model_window, compact_window, expected):
    assert recache.very_large_context_bar(model_window, compact_window, 200_000) == expected


def _huge_row(compact_window):
    turns = [
        _turn(message_id="m1", turn_index=1, model="claude-sonnet-5", ctx=330_000, cache_read_tokens=300_000),
        _turn(message_id="m2", turn_index=2, model="claude-sonnet-5", ctx=100_000, cache_read_tokens=90_000),
    ]
    stats = recache.RecacheStats(recache.RecacheThresholds())
    stats.add(_result(turns), lambda model: PRICING.resolve_model(model), compact_window=compact_window)
    section = recache.build_section(stats, PRICING, recache.RecacheThresholds())
    return dict(zip([c.key for c in _table(section, "recache_huge_context").columns],
                    _table(section, "recache_huge_context").rows[0]))


def test_a_400k_session_reaches_the_very_large_bar_at_330k_tokens():
    row = _huge_row(compact_window=400_000)

    assert row["huge_ctx_turns"] == 1
    assert row["huge_ctx_cache_read_tokens"] == 300_000


def test_the_same_context_is_not_very_large_when_the_session_summarises_at_the_model_window():
    row = _huge_row(compact_window=None)

    assert row["huge_ctx_turns"] == 0


def test_the_very_large_note_says_what_the_bar_is_measured_against():
    stats = _stats_for([_turn(message_id="m1", turn_index=1)])

    note = " ".join(_table(recache.build_section(stats, PRICING, recache.RecacheThresholds()),
                           "recache_huge_context").notes)

    assert "auto-compact window setting" in note
    assert "autoCompactWindow" not in note  # plain words: a setting's key is not help copy
    assert "33,000" in note
    assert all(len(sentence.split()) <= 25 for sentence in re.split(r"(?<=[.?!])\s+", note))


def test_every_note_of_the_re_cache_section_keeps_to_short_plain_sentences():
    """The dashboard shows the section's notes (the thresholds' sentences
    included) as written: 25 words at most to a sentence, and no camelCase
    setting key, which belongs in a fix's command and not in help."""
    stats = _stats_for([_turn(message_id="m1", turn_index=1)])
    section = recache.build_section(stats, PRICING, recache.RecacheThresholds())

    notes = [*section.notes, *(note for table in section.tables for note in table.notes)]

    assert any("API cause" in note for note in notes) and any("very large" in note for note in notes)
    for note in notes:
        for sentence in re.split(r"(?<=[.?!])[\"')]*\s+", note):
            assert len(sentence.split()) <= 25, sentence
        assert not re.search(r"\b[a-z]+[A-Z][A-Za-z]*\b", note), note


def _huge_row_on(version, compact_window=None, model="claude-sonnet-5"):
    turns = [
        _turn(message_id="m1", turn_index=1, model=model, ctx=330_000, cache_read_tokens=300_000),
        _turn(message_id="m2", turn_index=2, model=model, ctx=100_000, cache_read_tokens=90_000),
    ]
    stats = recache.RecacheStats(recache.RecacheThresholds())
    result = TranscriptResult(meta=TranscriptMeta(claude_version=version), turns=turns)
    stats.add(result, lambda m: PRICING.resolve_model(m), compact_window=compact_window)
    section = recache.build_section(stats, PRICING, recache.RecacheThresholds())
    table = _table(section, "recache_huge_context")
    return dict(zip([c.key for c in table.columns], table.rows[0]))


def test_with_no_window_set_a_2_1_334_session_is_measured_against_the_400k_default():
    # Claude Code 2.1.334: "auto" is 400K on current 1M models, so the session
    # summarises at about 367K and 330K is past 80% of that.
    assert _huge_row_on("2.1.334")["huge_ctx_turns"] == 1
    assert _huge_row_on("2.1.339")["huge_ctx_turns"] == 1


def test_with_no_window_set_an_older_session_is_measured_against_the_whole_window():
    assert _huge_row_on("2.1.333")["huge_ctx_turns"] == 0


def test_a_window_setting_still_beats_the_default():
    assert _huge_row_on("2.1.339", compact_window=1_000_000)["huge_ctx_turns"] == 0


def test_a_1m_model_without_a_400k_auto_keeps_its_whole_window():
    # Sonnet 4.6 is natively 1M but not among the models "auto" moved to 400K.
    assert _huge_row_on("2.1.339", model="claude-sonnet-4-6")["huge_ctx_turns"] == 0


def test_window_in_force_is_the_setting_else_the_models_default():
    stats = recache.RecacheStats(recache.RecacheThresholds())
    turn = _turn(message_id="m1", turn_index=1, model="claude-opus-5-5")
    stats.add(TranscriptResult(meta=TranscriptMeta(claude_version="2.1.339"), turns=[turn]), PRICING.resolve_model)
    stats.add(
        TranscriptResult(meta=TranscriptMeta(claude_version="2.1.339"), turns=[turn]),
        PRICING.resolve_model,
        compact_window=250_000,
    )

    assert [recache.window_in_force(r, PRICING) for r in stats.records] == [400_000, 250_000]
    assert recache.window_in_force(stats.records[0], None) is None
