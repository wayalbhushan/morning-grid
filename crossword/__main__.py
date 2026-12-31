"""Command line. So far: python -m crossword news 2026-12-10"""
import sys
from collections import Counter

from crossword.news import TOPICS, load_day


def show_news(days):
    """Fetch dev days and print how many stories each topic has."""
    for day in days:
        counts = Counter(story["topic"] for story in load_day(day, "dev"))
        print(day, " ".join(f"{topic}={counts[topic]}" for topic in TOPICS))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 3 or sys.argv[1] != "news":
        sys.exit(__doc__)
    show_news(sys.argv[2:])
