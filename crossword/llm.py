"""One client for every model call: cached replies, polite waiting, and daily call limits."""
import hashlib
import json
import os
import re
import threading
import time
import urllib.error
import urllib.request
from collections import defaultdict
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import NamedTuple

from crossword.news import ROOT, read_key

TRIES = 6
LONGEST_WAIT = 90  # seconds; a longer request to wait means the daily quota is gone


class Service(NamedTuple):
    url: str
    key_name: str
    calls_per_day: int  # for each model
    seconds_between_calls: float


SERVICES = {
    "groq": Service("https://api.groq.com/openai/v1/chat/completions", "GROQ_API_KEY", 100, 6.0),
    "nvidia": Service("https://integrate.api.nvidia.com/v1/chat/completions", "NEMOTRON_API_KEY", 3000, 1.6),
}


@dataclass(frozen=True)
class Model:
    service: str
    name: str
    temperature: float = 0.0
    max_tokens: int = 4000
    reasoning_effort: str | None = None  # Groq models
    thinking: bool | None = None         # Nemotron models


class BudgetSpent(Exception):
    """A free limit is used up. Run the same command again later; finished work is cached."""


class BadReply(Exception):
    """The model did not return JSON we could read."""


class Client:
    def __init__(self, folder=ROOT / "cache" / "llm", send=None, sleep=time.sleep, key=read_key):
        self._folder, self._send, self._sleep, self._key = Path(folder), send or _send, sleep, key
        self._lock = threading.Lock()
        self._last_call, self._asking = {}, defaultdict(threading.Lock)

    def __call__(self, model, prompt, system="", replay=0, needs=None):
        """Return the JSON object in the model's reply. `replay` asks the same question afresh.
        `needs` names a list the reply must hold; a reply without it is asked again, never kept."""
        question = {"model": asdict(model), "system": system, "prompt": prompt, "replay": replay}
        name = hashlib.sha256(json.dumps(question, sort_keys=True).encode()).hexdigest()
        file = self._folder / "replies" / f"{name}.json"
        with self._lock:
            asking = self._asking[name]
        with asking:  # two plays with the same question wait for one answer
            if file.exists():
                saved = json.loads(file.read_text(encoding="utf-8"))["answer"]
                if _has_list(saved, needs):
                    return saved
            answer, reply = self._ask(model, prompt, system, needs)
            served_by = {key: reply.get(key) for key in ("model", "system_fingerprint")}
            _save(file, {"question": question, "answer": answer, "usage": reply.get("usage"), "served_by": served_by})
            return answer

    def _ask(self, model, prompt, system, needs):
        service = SERVICES[model.service]
        body = {"model": model.name, "temperature": model.temperature, "max_tokens": model.max_tokens,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]}
        if model.reasoning_effort:
            body["reasoning_effort"] = model.reasoning_effort
        if model.thinking is not None:
            body["chat_template_kwargs"] = {"enable_thinking": model.thinking}
        problem = ""
        for attempt in range(TRIES):
            self._take_turn(model, service)
            status, headers, reply = self._send(service.url, self._key(service.key_name), body)
            if status == 200:
                try:
                    return _read(reply["choices"][0], needs), reply
                except BadReply as error:
                    problem = str(error)
                    continue
            if status not in (0, 408, 429) and status < 500:
                raise RuntimeError(f"{model.name} refused the call: {status} {str(reply)[:300]}")
            wait = float(headers.get("retry-after") or 2 ** (attempt + 1))
            if wait > LONGEST_WAIT:
                raise BudgetSpent(f"{model.name} asks us to wait {wait:.0f} seconds")
            problem = f"status {status}"
            self._sleep(wait)
        if problem.startswith("status"):
            raise BudgetSpent(f"{model.name} failed {TRIES} times: {problem}")
        raise BadReply(problem)

    def _take_turn(self, model, service):
        """Count the call against today's limit and leave a gap since the last one."""
        with self._lock:
            file, today = self._folder / "usage.json", datetime.now(timezone.utc).date().isoformat()
            usage = json.loads(file.read_text()) if file.exists() else {}
            used = usage.setdefault(today, {}).get(model.name, 0)
            if used >= service.calls_per_day:
                raise BudgetSpent(f"{model.name}: {used} calls today is our limit")
            usage[today][model.name] = used + 1
            self._folder.mkdir(parents=True, exist_ok=True)
            file.write_text(json.dumps(usage, indent=1))
            gap = service.seconds_between_calls - (time.monotonic() - self._last_call.get(model.name, -1e9))
            if gap > 0:
                self._sleep(gap)
            self._last_call[model.name] = time.monotonic()


def _has_list(answer, needs):
    return needs is None or isinstance(answer.get(needs), list)


def _save(file, data):
    """Write to a spare file first, so a crash never leaves half a reply."""
    file.parent.mkdir(parents=True, exist_ok=True)
    spare = file.with_suffix(".part")
    spare.write_text(json.dumps(data), encoding="utf-8")
    os.replace(spare, file)


def _read(choice, needs):
    """The JSON in one reply. A cut-off or incomplete reply is an error, not an empty answer."""
    if choice.get("finish_reason") == "length":
        raise BadReply("the reply was cut off at the length limit")
    answer = _find_json(choice["message"]["content"] or "")
    if not _has_list(answer, needs):
        raise BadReply(f"the reply has no list called {needs}")
    return answer


def _find_json(text):
    """The last JSON object in the text, ignoring any thinking before it."""
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
    text = text.replace("\\'", "'")  # models write \' although JSON does not allow it
    start, found = text.find("{"), None
    while start >= 0:
        try:
            found, length = json.JSONDecoder().raw_decode(text[start:])
            start = text.find("{", start + length)
        except ValueError:
            start = text.find("{", start + 1)
    if not isinstance(found, dict):
        raise BadReply(f"no JSON object in: {text[:120]!r}")
    return found


def _send(url, key, body):
    """POST and return (status, headers, reply). Status 0 means the connection failed."""
    request = urllib.request.Request(url, json.dumps(body).encode(), {
        "Content-Type": "application/json", "Authorization": f"Bearer {key}", "User-Agent": "crossword-engine/0.1"})
    try:
        with urllib.request.urlopen(request, timeout=120) as reply:
            return reply.status, {k.lower(): v for k, v in reply.headers.items()}, json.load(reply)
    except urllib.error.HTTPError as error:
        text = error.read().decode(errors="replace").replace(key, "[key]")
        return error.code, {k.lower(): v for k, v in error.headers.items()}, text
    except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
        return 0, {}, type(error).__name__
