from unittest.mock import Mock

from char.warlock.fire_lock import FireLock


def test_cast_apocalypse_skips_when_hotkey_is_unset(monkeypatch):
    fire_lock = FireLock.__new__(FireLock)
    fire_lock._skill_hotkeys = {"apocalypse": ""}
    send = Mock()
    monkeypatch.setattr("char.warlock.fire_lock.keyboard.send", send)

    fire_lock._cast_apocalypse((0, 0))

    send.assert_not_called()


def test_cast_flame_wave_uses_left_click_without_hotkey(monkeypatch):
    fire_lock = FireLock.__new__(FireLock)
    fire_lock._skill_hotkeys = {}
    fire_lock._last_flame_wave_cast = 0
    fire_lock._flame_wave_cycle_duration = 0
    fire_lock._cast_duration = 0.1

    mouse = Mock()
    send = Mock()
    monkeypatch.setattr("char.warlock.fire_lock.convert_abs_to_monitor", lambda pos: (10, 20))
    monkeypatch.setattr("char.warlock.fire_lock.mouse.move", mouse.move)
    monkeypatch.setattr("char.warlock.fire_lock.mouse.press", mouse.press)
    monkeypatch.setattr("char.warlock.fire_lock.mouse.release", mouse.release)
    monkeypatch.setattr("char.warlock.fire_lock.keyboard.send", send)
    monkeypatch.setattr("char.warlock.fire_lock.wait", Mock())

    fire_lock._cast_flame_wave((1, 2))

    mouse.move.assert_called_once_with(10, 20)
    mouse.press.assert_called_once_with(button="left")
    mouse.release.assert_called_once_with(button="left")
    send.assert_not_called()
