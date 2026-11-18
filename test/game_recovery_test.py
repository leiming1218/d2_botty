from types import SimpleNamespace
from unittest.mock import Mock

from game_recovery import GameRecovery
from ui_manager import ScreenObjects


def test_recovery_retries_exit_while_still_in_game(monkeypatch):
    import game_recovery

    config = SimpleNamespace(char={"stand_still": "shift", "show_items": "alt"})
    monkeypatch.setattr(game_recovery, "Config", lambda: config)
    monkeypatch.setattr(game_recovery, "set_d2r_always_on_top", Mock())
    monkeypatch.setattr(game_recovery.keyboard, "release", Mock())
    monkeypatch.setattr(game_recovery.time, "sleep", Mock())
    monkeypatch.setattr(game_recovery.loading, "check_for_black_screen", lambda: False)
    menu_visibility = iter((False, False, True))
    monkeypatch.setattr(
        game_recovery,
        "is_visible",
        lambda screen_object: next(menu_visibility)
        if screen_object is ScreenObjects.MainMenu
        else True,
    )
    fast_save_and_exit = Mock(return_value=True)
    monkeypatch.setattr(game_recovery.view, "fast_save_and_exit", fast_save_and_exit)
    death_manager = SimpleNamespace(handle_death_screen=Mock(return_value=False))

    recovery = GameRecovery(death_manager)

    assert recovery.go_to_hero_selection()
    assert fast_save_and_exit.call_count == 2
