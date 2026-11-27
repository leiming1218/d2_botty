from datetime import date, datetime, time
import random
from threading import Lock


_BOT_START_MINUTES = (7 * 60, 7 * 60 + 30)
_BOT_END_MINUTES = (23 * 60, 23 * 60 + 30)
_daily_windows: dict[date, tuple[time, time]] = {}
_daily_windows_lock = Lock()


def get_bot_start_window(current_date: date | None = None) -> tuple[time, time]:
    if current_date is None:
        current_date = datetime.now().date()

    with _daily_windows_lock:
        if current_date not in _daily_windows:
            start_minute = random.randint(*_BOT_START_MINUTES)
            end_minute = random.randint(*_BOT_END_MINUTES)
            _daily_windows[current_date] = (
                time(start_minute // 60, start_minute % 60),
                time(end_minute // 60, end_minute % 60),
            )
        return _daily_windows[current_date]


def is_bot_start_time_allowed(current_time: time | datetime | None = None) -> bool:
    if isinstance(current_time, datetime):
        current_date = current_time.date()
        current_time = current_time.time()
    elif current_time is None:
        now = datetime.now()
        current_date = now.date()
        current_time = now.time()
    else:
        current_date = datetime.now().date()
    start_time, end_time = get_bot_start_window(current_date)
    return start_time <= current_time < end_time
