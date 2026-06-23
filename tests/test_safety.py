"""Session vocabulary: stop vs. sleep phrase detection, and the kill switch."""

import pytest

from core import safety


@pytest.mark.parametrize(
    "phrase",
    [
        "go to sleep",
        "Jarvis, go to sleep.",
        "jarvis turn off",
        "stop listening",
        "goodbye",
        "ok jarvis you can go to sleep now",
    ],
)
def test_sleep_phrases(phrase):
    assert safety.is_sleep_phrase(phrase)


@pytest.mark.parametrize(
    "phrase",
    ["open spotify", "type hello", "what time is it", "stop"],
)
def test_non_sleep_phrases(phrase):
    assert not safety.is_sleep_phrase(phrase)


def test_stop_is_not_sleep():
    # "stop" interrupts the action but must NOT end the session.
    assert safety.is_stop_phrase("stop")
    assert not safety.is_sleep_phrase("stop")


def test_stop_event_trip_clear():
    ev = safety.StopEvent()
    assert not ev
    ev.trip()
    assert ev and ev.is_set()
    ev.clear()
    assert not ev
