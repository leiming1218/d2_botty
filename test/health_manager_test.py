from types import SimpleNamespace
from unittest.mock import Mock

import pytest

import health_manager


@pytest.mark.parametrize(
    "use_merc, merc_visible, checks_before_stop, should_chicken",
    [
        (True, False, 5, True),
        (True, True, 1, False),
        (False, False, 1, False),
    ],
)
def test_health_monitor_chickens_when_merc_is_dead(
    monkeypatch,
    use_merc: bool,
    merc_visible: bool,
    checks_before_stop: int,
    should_chicken: bool,
):
    manager = health_manager.HealthManager()
    image = object()
    config = SimpleNamespace(
        char={
            "use_merc": use_merc,
            "take_rejuv_potion_health": 0,
            "take_rejuv_potion_mana": 0,
            "chicken": 0,
            "take_health_potion": 0,
            "take_mana_potion": 0,
            "heal_rejuv_merc": 0,
            "merc_chicken": 0,
            "heal_merc": 0,
        }
    )
    monkeypatch.setattr(health_manager, "Config", lambda: config)
    monkeypatch.setattr(health_manager, "get_pause_state", lambda: False)
    monkeypatch.setattr(health_manager, "grab", lambda: image)
    monkeypatch.setattr(
        health_manager,
        "is_visible",
        lambda screen_object, _: (
            True
            if screen_object is health_manager.ScreenObjects.InGame
            else merc_visible
            if screen_object is health_manager.ScreenObjects.MercIcon
            else False
        ),
    )
    monkeypatch.setattr(health_manager.meters, "get_health", lambda _: 1)
    monkeypatch.setattr(health_manager.meters, "get_mana", lambda _: 1)
    clock = [0.0]
    monkeypatch.setattr(health_manager.time, "perf_counter", lambda: clock[0])

    checks = 0

    def stop_after_checks(_):
        nonlocal checks
        checks += 1
        clock[0] += 0.3
        if checks >= checks_before_stop:
            manager._do_monitor = False

    monkeypatch.setattr(health_manager, "wait", stop_after_checks)
    chicken = Mock(side_effect=lambda _: setattr(manager, "_do_monitor", False))
    monkeypatch.setattr(manager, "_do_chicken", chicken)

    manager.start_monitor()

    assert chicken.called is should_chicken


def test_health_monitor_resets_merc_misses_when_icon_returns(monkeypatch):
    manager = health_manager.HealthManager()
    merc_visibility = iter((False, False, True, False, False, False, False))
    config = SimpleNamespace(
        char={
            "use_merc": True,
            "take_rejuv_potion_health": 0,
            "take_rejuv_potion_mana": 0,
            "chicken": 0,
            "take_health_potion": 0,
            "take_mana_potion": 0,
            "heal_rejuv_merc": 0,
            "merc_chicken": 0,
            "heal_merc": 0,
        }
    )
    monkeypatch.setattr(health_manager, "Config", lambda: config)
    monkeypatch.setattr(health_manager, "get_pause_state", lambda: False)
    monkeypatch.setattr(health_manager, "grab", lambda: object())
    monkeypatch.setattr(
        health_manager,
        "is_visible",
        lambda screen_object, _: (
            True
            if screen_object is health_manager.ScreenObjects.InGame
            else next(merc_visibility)
            if screen_object is health_manager.ScreenObjects.MercIcon
            else False
        ),
    )
    monkeypatch.setattr(health_manager.meters, "get_health", lambda _: 1)
    monkeypatch.setattr(health_manager.meters, "get_mana", lambda _: 1)
    clock = [0.0]
    monkeypatch.setattr(health_manager.time, "perf_counter", lambda: clock[0])

    checks = 0

    def stop_after_checks(_):
        nonlocal checks
        checks += 1
        clock[0] += 0.3
        if checks == 6:
            manager._do_monitor = False

    monkeypatch.setattr(health_manager, "wait", stop_after_checks)
    chicken = Mock(side_effect=lambda _: setattr(manager, "_do_monitor", False))
    monkeypatch.setattr(manager, "_do_chicken", chicken)

    manager.start_monitor()

    chicken.assert_not_called()


def test_health_monitor_checks_merc_icon_four_times_per_second(monkeypatch):
    manager = health_manager.HealthManager()
    image = object()
    config = SimpleNamespace(
        char={
            "use_merc": True,
            "take_rejuv_potion_health": 0,
            "take_rejuv_potion_mana": 0,
            "chicken": 0,
            "take_health_potion": 0,
            "take_mana_potion": 0,
            "heal_rejuv_merc": 0,
            "merc_chicken": 0,
            "heal_merc": 0,
        }
    )
    monkeypatch.setattr(health_manager, "Config", lambda: config)
    monkeypatch.setattr(health_manager, "get_pause_state", lambda: False)
    monkeypatch.setattr(health_manager, "grab", lambda: image)
    merc_checks = 0

    def is_visible(screen_object, _):
        nonlocal merc_checks
        if screen_object is health_manager.ScreenObjects.InGame:
            return True
        if screen_object is health_manager.ScreenObjects.MercIcon:
            merc_checks += 1
            return True
        return False

    monkeypatch.setattr(health_manager, "is_visible", is_visible)
    monkeypatch.setattr(health_manager.meters, "get_health", lambda _: 1)
    monkeypatch.setattr(health_manager.meters, "get_mana", lambda _: 1)
    clock = [0.0]
    monkeypatch.setattr(health_manager.time, "perf_counter", lambda: clock[0])

    def advance_frame(_):
        clock[0] += 0.125
        if clock[0] >= 1:
            manager._do_monitor = False

    monkeypatch.setattr(health_manager, "wait", advance_frame)

    manager.start_monitor()

    assert merc_checks == 4


def test_health_monitor_discards_frame_if_exit_begins_during_capture(monkeypatch):
    manager = health_manager.HealthManager()
    pause_states = iter((False, True, True))
    is_visible = Mock()
    monkeypatch.setattr(health_manager, "get_pause_state", lambda: next(pause_states))
    monkeypatch.setattr(health_manager, "grab", lambda: object())
    monkeypatch.setattr(health_manager, "is_visible", is_visible)
    monkeypatch.setattr(
        health_manager,
        "wait",
        lambda _: setattr(manager, "_do_monitor", False),
    )
    chicken = Mock()
    monkeypatch.setattr(manager, "_do_chicken", chicken)

    manager.start_monitor()

    is_visible.assert_not_called()
    chicken.assert_not_called()


def test_chicken_in_progress_covers_stop_callback_and_game_exit(monkeypatch):
    manager = health_manager.HealthManager()
    config = SimpleNamespace(
        char={"stand_still": "shift", "show_items": "alt"},
        general={"info_screenshots": False},
    )
    callback_states = []
    exit_states = []
    manager.set_callback(lambda: callback_states.append(manager.is_chicken_in_progress()))
    monkeypatch.setattr(health_manager, "Config", lambda: config)
    monkeypatch.setattr(health_manager.keyboard, "release", Mock())
    monkeypatch.setattr(health_manager.mouse, "release", Mock())
    def fast_save_and_exit():
        exit_states.append(manager.is_chicken_in_progress())
        return True

    monkeypatch.setattr(health_manager.view, "fast_save_and_exit", fast_save_and_exit)
    monkeypatch.setattr(health_manager, "set_pause_state", Mock())

    manager._do_chicken(object())

    assert callback_states == [True]
    assert exit_states == [True]
    assert manager.did_chicken()
    assert not manager.is_chicken_in_progress()
