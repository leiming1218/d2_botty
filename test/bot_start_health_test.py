from types import SimpleNamespace
from unittest.mock import Mock

import bot as bot_module


def _make_bot():
    bot = bot_module.Bot.__new__(bot_module.Bot)
    bot._curr_loc = "town"
    bot._town_manager = Mock()
    bot._town_manager.heal.return_value = "healer"
    return bot


def test_health_at_or_above_75_percent_does_not_visit_healer(monkeypatch):
    bot = _make_bot()
    monkeypatch.setattr(bot_module.meters, "get_health", lambda _: 0.75)
    monkeypatch.setattr(bot_module, "grab", Mock())
    return_to_play = Mock()
    monkeypatch.setattr(bot_module.view, "return_to_play", return_to_play)

    assert bot._heal_player_before_run()

    bot._town_manager.heal.assert_not_called()
    return_to_play.assert_not_called()


def test_health_below_75_percent_visits_healer_before_run(monkeypatch):
    bot = _make_bot()
    monkeypatch.setattr(bot_module.meters, "get_health", Mock(side_effect=(0.74, 1.0)))
    monkeypatch.setattr(bot_module, "grab", Mock())
    monkeypatch.setattr(
        bot_module, "Config", lambda: SimpleNamespace(char={"chicken": 0.7})
    )
    return_to_play = Mock(return_value=True)
    monkeypatch.setattr(bot_module.view, "return_to_play", return_to_play)

    assert bot._heal_player_before_run()

    bot._town_manager.heal.assert_called_once_with("town")
    assert bot._curr_loc == "healer"
    return_to_play.assert_called_once_with()


def test_healer_must_raise_health_above_chicken_threshold(monkeypatch):
    bot = _make_bot()
    monkeypatch.setattr(bot_module.meters, "get_health", Mock(side_effect=(0.5, 0.75)))
    monkeypatch.setattr(bot_module, "grab", Mock())
    monkeypatch.setattr(
        bot_module, "Config", lambda: SimpleNamespace(char={"chicken": 0.8})
    )
    monkeypatch.setattr(bot_module.view, "return_to_play", Mock(return_value=True))
    monkeypatch.setattr(bot_module.Logger, "error", Mock())

    assert not bot._heal_player_before_run()

    bot._town_manager.heal.assert_called_once_with("town")


def test_failed_town_heal_prevents_run_start(monkeypatch):
    bot = _make_bot()
    bot._town_manager.heal.return_value = False
    monkeypatch.setattr(bot_module.meters, "get_health", lambda _: 0.5)
    monkeypatch.setattr(bot_module, "grab", Mock())
    monkeypatch.setattr(
        bot_module, "Config", lambda: SimpleNamespace(char={"chicken": 0.7})
    )
    return_to_play = Mock()
    monkeypatch.setattr(bot_module.view, "return_to_play", return_to_play)
    monkeypatch.setattr(bot_module.Logger, "error", Mock())

    assert not bot._heal_player_before_run()

    bot._town_manager.heal.assert_called_once_with("town")
    return_to_play.assert_not_called()


def test_failed_dialog_close_prevents_run_start(monkeypatch):
    bot = _make_bot()
    monkeypatch.setattr(bot_module.meters, "get_health", lambda _: 0.5)
    monkeypatch.setattr(bot_module, "grab", Mock())
    monkeypatch.setattr(bot_module.view, "return_to_play", Mock(return_value=False))
    monkeypatch.setattr(bot_module.Logger, "error", Mock())

    assert not bot._heal_player_before_run()

    bot._town_manager.heal.assert_called_once_with("town")
