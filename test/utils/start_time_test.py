from datetime import date, datetime, time
from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest

import utils.start_time as start_time_module


@pytest.mark.parametrize(
    "current_time, expected",
    [
        (datetime(2026, 11, 13, 6, 59, 59), False),
        (datetime(2026, 11, 13, 7, 0), True),
        (datetime(2026, 11, 13, 22, 59, 59), True),
        (datetime(2026, 11, 13, 23, 0), False),
    ],
)
def test_bot_start_time_window(monkeypatch, current_time: datetime, expected: bool):
    monkeypatch.setattr(start_time_module, "_daily_windows", {})
    monkeypatch.setattr(
        start_time_module.random,
        "randint",
        Mock(side_effect=(7 * 60, 23 * 60)),
    )

    assert start_time_module.is_bot_start_time_allowed(current_time) is expected


def test_daily_start_window_is_randomized_once_within_requested_ranges(monkeypatch):
    monkeypatch.setattr(start_time_module, "_daily_windows", {})
    randint = Mock(side_effect=(7 * 60 + 17, 23 * 60 + 12))
    monkeypatch.setattr(start_time_module.random, "randint", randint)
    current_date = date(2026, 11, 13)

    expected_window = (time(7, 17), time(23, 12))
    assert start_time_module.get_bot_start_window(current_date) == expected_window
    assert start_time_module.get_bot_start_window(current_date) == expected_window
    randint.assert_has_calls((call(7 * 60, 7 * 60 + 30), call(23 * 60, 23 * 60 + 30)))
    assert randint.call_count == 2


def test_start_window_includes_latest_open_and_excludes_latest_close(monkeypatch):
    monkeypatch.setattr(start_time_module, "_daily_windows", {})
    monkeypatch.setattr(
        start_time_module.random,
        "randint",
        Mock(side_effect=(7 * 60 + 30, 23 * 60 + 30)),
    )

    assert start_time_module.is_bot_start_time_allowed(datetime(2026, 11, 13, 7, 30))
    assert start_time_module.is_bot_start_time_allowed(datetime(2026, 11, 13, 23, 29))
    assert not start_time_module.is_bot_start_time_allowed(datetime(2026, 11, 13, 23, 30))


@pytest.mark.parametrize("initially_paused", [False, True])
def test_bot_waits_until_start_window_opens_after_game(monkeypatch, capsys, initially_paused: bool):
    import bot as bot_module

    times = iter((
        datetime(2026, 11, 13, 23, 30),
        datetime(2026, 11, 14, 6, 59),
        datetime(2026, 11, 14, 7, 30),
    ))
    config = SimpleNamespace(
        general={
            "info_screenshots": False,
            "max_runtime_before_break_m": 0,
            "break_length_m": 0,
            "randomize_runs": False,
        }
    )
    monkeypatch.setattr(bot_module, "Config", lambda: config)
    monkeypatch.setattr(bot_module, "datetime", SimpleNamespace(now=lambda: next(times)))
    exit_events = []

    def save_and_exit():
        exit_events.append("save_and_exit")
        return True

    def set_pause_state(paused):
        if paused:
            exit_events.append("pause_health_monitor")

    monkeypatch.setattr(bot_module, "view", SimpleNamespace(save_and_exit=save_and_exit))
    monkeypatch.setattr(bot_module, "set_pause_state", set_pause_state)
    monkeypatch.setattr(bot_module, "restore_d2r_window_visibility", Mock())
    set_always_on_top = Mock()
    monkeypatch.setattr(bot_module, "set_d2r_always_on_top", set_always_on_top)
    sleep = Mock()
    monkeypatch.setattr(bot_module.time, "sleep", sleep)
    monkeypatch.setattr(bot_module.Logger, "info", lambda _: None)

    bot = bot_module.Bot.__new__(bot_module.Bot)
    bot._game_stats = Mock()
    bot._curr_loc = None
    bot._pre_buffed = False
    bot._do_runs = {"run": True}
    bot._do_runs_reset = {"run": True}
    bot._timer = bot_module.time.time()
    bot._messenger = SimpleNamespace(enabled=False)
    bot._stopping = False
    bot._pausing = initially_paused
    bot.toggle_pause = Mock(side_effect=lambda: setattr(bot, "_pausing", not bot._pausing))
    bot.trigger_or_stop = Mock()

    bot.on_end_game()

    assert exit_events[:2] == ["pause_health_monitor", "save_and_exit"]
    bot._game_stats.log_end_game.assert_called_once_with(failed=False, seconds_until_break=None)
    assert bot._pausing is False
    assert bot.toggle_pause.call_count == (1 if initially_paused else 2)
    bot.trigger_or_stop.assert_called_once_with("init")
    bot_module.restore_d2r_window_visibility.assert_called_once_with()
    set_always_on_top.assert_called_once_with()
    sleep.assert_called_once_with(60)
    output = capsys.readouterr().out
    assert "Bot paused after this game" in output
    assert "Resuming bot" in output


def test_f11_does_not_exit_app_when_start_window_is_closed(monkeypatch):
    import main as main_module

    now = datetime(2026, 11, 13, 23, 0)
    monkeypatch.setattr(main_module, "datetime", SimpleNamespace(now=lambda: now))
    monkeypatch.setattr(main_module, "is_bot_start_time_allowed", lambda _: False)
    report_restriction = Mock()
    monkeypatch.setattr(main_module, "report_start_time_restriction", report_restriction)
    exit_app = Mock()
    monkeypatch.setattr(main_module, "on_exit", exit_app)
    schedule_start = Mock()
    monkeypatch.setattr(main_module, "schedule_bot_start", schedule_start)
    game = SimpleNamespace(is_running=False, start=Mock())
    controllers = SimpleNamespace(game=game, debugger=SimpleNamespace(stop=Mock()))

    main_module.start_or_pause_bot(controllers)

    report_restriction.assert_called_once_with(now)
    schedule_start.assert_called_once_with(controllers)
    exit_app.assert_not_called()
    game.start.assert_not_called()


def test_scheduled_f11_starts_bot_when_window_opens(monkeypatch):
    import main as main_module

    times = iter((
        datetime(2026, 11, 13, 23, 30),
        datetime(2026, 11, 14, 7, 30),
    ))
    monkeypatch.setattr(main_module, "datetime", SimpleNamespace(now=lambda: next(times)))
    sleep = Mock()
    monkeypatch.setattr(main_module.time, "sleep", sleep)
    start_detecting_window = Mock()
    monkeypatch.setattr(main_module.screen, "start_detecting_window", start_detecting_window)

    game = SimpleNamespace(is_running=False)
    game.start = Mock(side_effect=lambda: setattr(game, "is_running", True))
    debugger = SimpleNamespace(stop=Mock())
    controllers = main_module.Controllers(game, debugger)

    main_module.wait_and_start_bot(controllers)

    sleep.assert_called_once_with(60)
    debugger.stop.assert_called_once_with()
    start_detecting_window.assert_called_once_with()
    game.start.assert_called_once_with()
    assert controllers.start_wait_thread is None


def test_app_boot_is_not_restricted_by_start_window(monkeypatch):
    import main as main_module

    advanced_options = {
        "logg_lvl": "info",
        "restore_settings_from_backup_key": "restore",
        "settings_backup_key": "backup",
        "auto_settings_key": "auto",
        "graphic_debugger_key": "debugger",
        "resume_key": "resume",
        "exit_key": "exit",
    }
    config = SimpleNamespace(general={"name": "Botty"}, advanced_options=advanced_options)
    monkeypatch.setattr(main_module, "Config", lambda: config)
    monkeypatch.setattr(main_module.os, "makedirs", Mock())
    monkeypatch.setattr(main_module, "GameController", Mock())
    monkeypatch.setattr(main_module, "GraphicDebuggerController", Mock())
    monkeypatch.setattr(main_module.Logger, "init", Mock())
    monkeypatch.setattr(main_module, "startup_checks", Mock())
    monkeypatch.setattr(main_module.keyboard, "add_hotkey", Mock())
    wait_for_hotkey = Mock()
    monkeypatch.setattr(main_module.keyboard, "wait", wait_for_hotkey)
    check_start_time = Mock(return_value=False)
    monkeypatch.setattr(main_module, "is_bot_start_time_allowed", check_start_time)

    assert main_module.main() is True

    check_start_time.assert_not_called()
    wait_for_hotkey.assert_called_once_with()


def test_configured_break_randomizes_duration_by_twenty_percent(monkeypatch):
    import bot as bot_module

    now = datetime(2026, 11, 13, 22, 0)
    config = SimpleNamespace(
        general={
            "info_screenshots": False,
            "max_runtime_before_break_m": 60,
            "break_length_m": 25,
            "randomize_runs": False,
        }
    )
    monkeypatch.setattr(bot_module, "Config", lambda: config)
    monkeypatch.setattr(bot_module, "datetime", SimpleNamespace(now=lambda: now))
    monkeypatch.setattr(bot_module, "is_bot_start_time_allowed", lambda _: True)
    monkeypatch.setattr(bot_module, "view", SimpleNamespace(save_and_exit=lambda: True))
    monkeypatch.setattr(bot_module, "set_pause_state", lambda _: None)
    monkeypatch.setattr(bot_module.Logger, "info", lambda _: None)
    monkeypatch.setattr(bot_module.Logger, "debug", lambda _: None)
    timestamps = iter((3_601, 3_602))
    monkeypatch.setattr(bot_module.time, "time", lambda: next(timestamps))
    wait = Mock()
    monkeypatch.setattr(bot_module, "wait", wait)
    uniform = Mock(return_value=30)
    monkeypatch.setattr(bot_module.random, "uniform", uniform)

    bot = bot_module.Bot.__new__(bot_module.Bot)
    bot._game_stats = Mock()
    bot._game_stats.get_seconds_until_break.return_value = 0
    bot._game_stats.get_break_elapsed_time.return_value = 3_601
    bot._curr_loc = None
    bot._pre_buffed = False
    bot._do_runs = {"run": True}
    bot._do_runs_reset = {"run": True}
    bot._messenger = SimpleNamespace(enabled=False)
    bot._pausing = False
    bot.toggle_pause = Mock(side_effect=lambda: setattr(bot, "_pausing", not bot._pausing))
    bot.trigger_or_stop = Mock()

    bot.on_end_game()

    bot._game_stats.log_end_game.assert_called_once_with(failed=False, seconds_until_break=0)
    uniform.assert_called_once_with(20, 30)
    wait.assert_called_once_with(30 * 60)
    bot._game_stats.reset_break_timer.assert_called_once_with()
    assert bot.toggle_pause.call_count == 2
    bot.trigger_or_stop.assert_called_once_with("init")
