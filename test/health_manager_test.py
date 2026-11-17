from types import SimpleNamespace
from unittest.mock import Mock

import pytest

import health_manager


@pytest.mark.parametrize(
    "use_merc, merc_visible, should_chicken",
    [
        (True, False, True),
        (True, True, False),
        (False, False, False),
    ],
)
def test_health_monitor_chickens_when_merc_is_dead(
    monkeypatch, use_merc: bool, merc_visible: bool, should_chicken: bool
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
    monkeypatch.setattr(health_manager.time, "perf_counter", Mock(side_effect=(0, 0)))

    def stop_after_iteration(_):
        manager._do_monitor = False

    monkeypatch.setattr(health_manager, "wait", stop_after_iteration)
    chicken = Mock(side_effect=lambda _: setattr(manager, "_do_monitor", False))
    monkeypatch.setattr(manager, "_do_chicken", chicken)

    manager.start_monitor()

    assert chicken.called is should_chicken
