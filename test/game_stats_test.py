import pytest
import numpy as np
from logger import Logger
from game_stats import GameStats


class TestGameStats:
    def setup_method(self):
        Logger.init()
        Logger.remove_file_logger()
        self.game_stats = GameStats()

    def test_log_end_game_includes_time_until_break(self, monkeypatch):
        messages = []
        monkeypatch.setattr(Logger, "info", messages.append)
        monkeypatch.setattr("game_stats.time.time", lambda: 45.61)
        self.game_stats._timer = 0

        self.game_stats.log_end_game(seconds_until_break=1234.5)

        assert messages == [
            "End game. Elapsed time: 45.61s. Time until next break: 1234.50s"
        ]

    def test_break_timer_survives_game_end_and_resets_explicitly(self, monkeypatch):
        now = [160]
        monkeypatch.setattr("game_stats.time.monotonic", lambda: now[0])
        self.game_stats._break_timer = 100

        assert self.game_stats.get_break_elapsed_time() == 60
        self.game_stats.log_end_game()
        assert self.game_stats.get_seconds_until_break(2) == 60

        self.game_stats.reset_break_timer()
        now[0] = 175
        assert self.game_stats.get_break_elapsed_time() == 15

    @pytest.mark.parametrize("item_name, item_should_be_added", [
        ("MAGIC ITEM", True),
        ("JEWEL", True),
        ("GREATER HEALING POTION", False),
        ("CHIPPED SKULL", False),
        ("FLAWLESS SKULL", False),
    ])
    def test_log_item_keep(self, item_name: str, item_should_be_added: bool):
        self.game_stats.update_location("test_location")
        previous_item_count = len(self.game_stats._location_stats["test_location"]["items"])
        self.game_stats.log_item_keep(item_name, send_message=False, img=np.zeros([5, 5]))
        new_item_count = len(self.game_stats._location_stats["test_location"]["items"])
        item_was_added = previous_item_count < new_item_count
        assert(item_was_added == item_should_be_added)
