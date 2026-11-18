from types import SimpleNamespace
from unittest.mock import Mock

import bot as bot_module


def _make_bot():
    bot = bot_module.Bot.__new__(bot_module.Bot)
    bot._game_stats = Mock()
    bot._curr_loc = "town"
    bot._town_manager = Mock()
    bot._town_manager.resurrect.return_value = "town"
    bot._pausing = False
    bot._is_startup_maintenance = True
    bot.toggle_pause = Mock(side_effect=lambda: setattr(bot, "_pausing", True))
    bot.trigger_or_stop = Mock()
    return bot


def test_merc_disabled_does_not_attempt_resurrection_or_pause(monkeypatch):
    bot = _make_bot()
    is_visible = Mock()
    monkeypatch.setattr(bot_module, "Config", lambda: SimpleNamespace(char={"use_merc": False}))
    monkeypatch.setattr(bot_module, "is_visible", is_visible)

    assert bot._ensure_merc_available()

    is_visible.assert_not_called()
    bot._town_manager.resurrect.assert_not_called()
    bot.toggle_pause.assert_not_called()
    bot.trigger_or_stop.assert_not_called()


def test_successful_merc_resurrection_continues(monkeypatch):
    bot = _make_bot()
    is_visible = Mock(side_effect=[False, True])
    monkeypatch.setattr(bot_module, "Config", lambda: SimpleNamespace(char={"use_merc": True}))
    monkeypatch.setattr(bot_module, "is_visible", is_visible)
    wait = Mock()
    monkeypatch.setattr(bot_module, "wait", wait)

    assert bot._ensure_merc_available()

    wait.assert_called_once_with(0.5)
    bot._town_manager.resurrect.assert_called_once_with("town")
    bot.toggle_pause.assert_not_called()
    bot.trigger_or_stop.assert_not_called()


def test_failed_merc_resurrection_saves_game_before_quitting(monkeypatch):
    bot = _make_bot()
    is_visible = Mock(return_value=False)
    monkeypatch.setattr(bot_module, "Config", lambda: SimpleNamespace(char={"use_merc": True}))
    monkeypatch.setattr(bot_module, "is_visible", is_visible)
    monkeypatch.setattr(bot_module, "wait", Mock())
    return_to_play = Mock(return_value=True)
    monkeypatch.setattr(bot_module.view, "return_to_play", return_to_play)
    monkeypatch.setattr(bot_module.Logger, "info", Mock())
    warning = Mock()
    monkeypatch.setattr(bot_module.Logger, "warning", warning)
    error = Mock()
    monkeypatch.setattr(bot_module.Logger, "error", error)
    save_and_exit = Mock(return_value=True)
    fast_save_and_exit = Mock(return_value=True)
    monkeypatch.setattr(bot_module.view, "save_and_exit", save_and_exit)
    monkeypatch.setattr(bot_module.view, "fast_save_and_exit", fast_save_and_exit)
    restore_visibility = Mock()
    monkeypatch.setattr(bot_module, "restore_d2r_window_visibility", restore_visibility)
    exit_bot = Mock()
    monkeypatch.setattr(bot_module.os, "_exit", exit_bot)

    assert not bot._ensure_merc_available()

    bot._town_manager.resurrect.assert_called_once_with("town")
    bot._game_stats.log_merc_death.assert_called_once_with()
    return_to_play.assert_called_once_with()
    warning.assert_called_once_with("Mercenary is still missing after resurrection. Quitting Botty.")
    save_and_exit.assert_called_once_with()
    fast_save_and_exit.assert_not_called()
    error.assert_not_called()
    restore_visibility.assert_called_once_with()
    exit_bot.assert_called_once_with(1)
    bot.toggle_pause.assert_not_called()
    bot.trigger_or_stop.assert_not_called()


def test_failed_normal_exit_falls_back_to_fast_exit(monkeypatch):
    bot = _make_bot()
    monkeypatch.setattr(bot_module, "Config", lambda: SimpleNamespace(char={"use_merc": True}))
    monkeypatch.setattr(bot_module, "is_visible", Mock(return_value=False))
    monkeypatch.setattr(bot_module, "wait", Mock())
    monkeypatch.setattr(bot_module.view, "return_to_play", Mock())
    monkeypatch.setattr(bot_module.view, "save_and_exit", Mock(return_value=False))
    fast_save_and_exit = Mock(return_value=False)
    monkeypatch.setattr(bot_module.view, "fast_save_and_exit", fast_save_and_exit)
    monkeypatch.setattr(bot_module.Logger, "info", Mock())
    monkeypatch.setattr(bot_module.Logger, "warning", Mock())
    error = Mock()
    monkeypatch.setattr(bot_module.Logger, "error", error)
    monkeypatch.setattr(bot_module, "restore_d2r_window_visibility", Mock())
    exit_bot = Mock()
    monkeypatch.setattr(bot_module.os, "_exit", exit_bot)

    assert not bot._ensure_merc_available()

    fast_save_and_exit.assert_called_once_with()
    error.assert_called_once_with("Could not save and exit the game before quitting Botty.")
    exit_bot.assert_called_once_with(1)


def test_failed_town_navigation_does_not_pause(monkeypatch):
    bot = _make_bot()
    bot._town_manager.resurrect.return_value = False
    monkeypatch.setattr(bot_module, "Config", lambda: SimpleNamespace(char={"use_merc": True}))
    monkeypatch.setattr(bot_module, "is_visible", Mock(return_value=False))
    wait = Mock()
    monkeypatch.setattr(bot_module, "wait", wait)

    assert not bot._ensure_merc_available()

    wait.assert_not_called()
    bot.toggle_pause.assert_not_called()
    bot.trigger_or_stop.assert_not_called()


def test_corpse_in_town_exits_game_before_merc_pause(monkeypatch):
    bot = _make_bot()
    monkeypatch.setattr(
        bot_module,
        "is_visible",
        lambda screen_object: screen_object is bot_module.ScreenObjects.Corpse,
    )
    warning = Mock()
    monkeypatch.setattr(bot_module.Logger, "warning", warning)

    assert bot._restart_for_corpse_recovery()

    warning.assert_called_once()
    bot.trigger_or_stop.assert_called_once_with("end_game", failed=True)
    bot.toggle_pause.assert_not_called()


def test_no_corpse_does_not_trigger_game_exit(monkeypatch):
    bot = _make_bot()
    monkeypatch.setattr(bot_module, "is_visible", Mock(return_value=False))

    assert not bot._restart_for_corpse_recovery()

    bot.trigger_or_stop.assert_not_called()


def test_lost_merc_during_existing_game_exits_for_new_game(monkeypatch):
    bot = _make_bot()
    bot._is_startup_maintenance = False
    monkeypatch.setattr(bot_module, "Config", lambda: SimpleNamespace(char={"use_merc": True}))
    monkeypatch.setattr(bot_module, "is_visible", Mock(return_value=False))
    warning = Mock()
    monkeypatch.setattr(bot_module.Logger, "warning", warning)

    assert bot._restart_if_merc_lost()

    warning.assert_called_once()
    bot.trigger_or_stop.assert_called_once_with("end_game", failed=True)
    bot._town_manager.resurrect.assert_not_called()
    bot.toggle_pause.assert_not_called()


def test_new_game_resets_startup_merc_check(monkeypatch):
    bot = _make_bot()
    bot._is_startup_maintenance = False
    monkeypatch.setattr(bot_module, "Config", lambda: SimpleNamespace(char={"stand_still": "shift"}))
    monkeypatch.setattr(bot_module.keyboard, "release", Mock())
    main_menu_marker = bot_module.main_menu.MAIN_MENU_MARKERS[0]
    monkeypatch.setattr(
        bot_module.template_finder,
        "search_and_wait",
        Mock(return_value=SimpleNamespace(valid=True, name=main_menu_marker)),
    )
    bot.trigger_or_stop = Mock()

    bot.on_init()

    assert bot._is_startup_maintenance
    bot._game_stats.log_start_game.assert_called_once_with()
    bot.trigger_or_stop.assert_called_once_with("select_character")
