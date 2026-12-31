"""Which news days each command may open. The split lives in config/days.json."""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

IST = timezone(timedelta(hours=5, minutes=30))
CONFIG = Path(__file__).resolve().parent.parent / "config" / "days.json"
GROUP = {"dev": "dev", "learn": "learning", "validate": "validation", "final": "final"}


class DayLocked(Exception):
    """This command may not open this news day."""


def days_for(command):
    if command not in GROUP:
        raise DayLocked(f"unknown command {command}")
    return json.loads(CONFIG.read_text(encoding="utf-8"))[GROUP[command]]


def check_day(day, command, now=None):
    """Raise DayLocked unless the command may open this day and the day is over in India."""
    if day not in days_for(command):
        raise DayLocked(f"{day} is not open to the {command} command")
    if day >= (now or datetime.now(IST)).astimezone(IST).date().isoformat():
        raise DayLocked(f"{day} is not over yet in India")


def ist_day(utc_time):
    """The Indian calendar day of a UTC time such as 2026-12-10T18:30:00Z."""
    return ist_time(utc_time).date().isoformat()


def ist_time(utc_time):
    return datetime.fromisoformat(utc_time.replace("Z", "+00:00")).astimezone(IST)
