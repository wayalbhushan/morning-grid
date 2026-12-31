import json

import pytest

from crossword import llm
from crossword.llm import BadReply, BudgetSpent, Client, Model

MODEL = Model("groq", "test-model")


class FakeWeb:
    """Stands in for the model service. Each reply is (status, headers, text)."""

    def __init__(self, *replies):
        self.replies, self.sent = list(replies), []

    def __call__(self, url, key, body):
        self.sent.append(body)
        status, headers, text, *ending = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        choice = {"message": {"content": text}, "finish_reason": ending[0] if ending else "stop"}
        reply = {"choices": [choice], "usage": {"total_tokens": 10}, "model": "served-model"}
        return status, headers, reply


@pytest.fixture
def client(tmp_path):
    def make(*replies):
        web = FakeWeb(*replies)
        return Client(tmp_path, send=web, sleep=lambda seconds: web.sent.append(seconds), key=lambda name: "k"), web
    return make


def calls(web):
    return [x for x in web.sent if isinstance(x, dict)]


def test_returns_the_json_in_the_reply(client):
    ask, _ = client((200, {}, 'Sure!\n```json\n{"a": 1}\n```'))
    assert ask(MODEL, "hello") == {"a": 1}


def test_thinking_text_before_the_answer_is_ignored(client):
    ask, _ = client((200, {}, '<think>maybe {"a": 0}?</think>{"a": 1}'))
    assert ask(MODEL, "hello") == {"a": 1}


def test_the_same_question_is_answered_from_the_cache(client):
    ask, web = client((200, {}, '{"a": 1}'))
    assert ask(MODEL, "hello") == ask(MODEL, "hello")
    assert len(calls(web)) == 1


@pytest.mark.parametrize("change", [dict(prompt="other"), dict(replay=1), dict(model=Model("groq", "test-model", temperature=0.5))])
def test_any_change_to_the_question_makes_a_new_call(client, change):
    ask, web = client((200, {}, '{"a": 1}'))
    ask(MODEL, "hello")
    ask(change.get("model", MODEL), change.get("prompt", "hello"), replay=change.get("replay", 0))
    assert len(calls(web)) == 2


def test_waits_as_long_as_the_service_asks(client):
    ask, web = client((429, {"retry-after": "7"}, ""), (200, {}, '{"a": 1}'))
    assert ask(MODEL, "hello") == {"a": 1}
    assert 7 in web.sent


def test_stops_when_the_service_asks_for_a_very_long_wait(client):
    ask, _ = client((429, {"retry-after": "4000"}, ""))
    with pytest.raises(BudgetSpent):
        ask(MODEL, "hello")


def test_stops_at_our_own_daily_call_limit(client, monkeypatch):
    monkeypatch.setitem(llm.SERVICES, "groq", llm.SERVICES["groq"]._replace(calls_per_day=2))
    ask, web = client((200, {}, '{"a": 1}'))
    ask(MODEL, "one"), ask(MODEL, "two")
    with pytest.raises(BudgetSpent):
        ask(MODEL, "three")
    assert len(calls(web)) == 2


def test_an_unreadable_reply_is_tried_again_and_never_cached(client, tmp_path):
    ask, web = client((200, {}, "no json here"))
    with pytest.raises(BadReply):
        ask(MODEL, "hello")
    assert len(calls(web)) == llm.TRIES and not list(tmp_path.glob("replies/*"))


def test_the_key_is_not_stored(tmp_path):
    ask = Client(tmp_path, send=FakeWeb((200, {}, '{"a": 1}')), sleep=lambda s: None, key=lambda name: "SECRETKEY")
    ask(MODEL, "hello")
    assert all("SECRETKEY" not in f.read_text() for f in tmp_path.rglob("*.json"))


@pytest.mark.parametrize("thinking, sent", [(None, None), (False, {"enable_thinking": False}), (True, {"enable_thinking": True})])
def test_thinking_can_be_switched_on_or_off(client, thinking, sent):
    ask, web = client((200, {}, '{"a": 1}'))
    ask(Model("groq", "test-model", thinking=thinking), "hello")
    assert calls(web)[0].get("chat_template_kwargs") == sent


def test_an_escaped_apostrophe_is_accepted(client):
    ask, _ = client((200, {}, r'{"a": "Rajinikanth\'s film"}'))
    assert ask(MODEL, "hello") == {"a": "Rajinikanth's film"}


def test_a_dropped_connection_is_given_over_a_minute_to_come_back(client):
    ask, web = client(*[(0, {}, "")] * 5, (200, {}, '{"a": 1}'))
    assert ask(MODEL, "hello") == {"a": 1}
    assert sum(x for x in web.sent if not isinstance(x, dict)) > 60


def test_a_reply_cut_off_at_the_length_limit_is_asked_again(client):
    """A cut-off reply once came back as one guess, and the play was scored as if the player knew nothing."""
    cut = '{"guesses": [{"id": "1D", "answer": "TRAILER"}, {"id": "2D"'
    ask, web = client((200, {}, cut, "length"), (200, {}, '{"guesses": []}'))
    assert ask(MODEL, "hello") == {"guesses": []} and len(calls(web)) == 2


@pytest.mark.parametrize("bad", ['{"guesses": [{"id": "1D"},]}', '{"guesses": "none"}', '{"other": []}'])
def test_a_reply_without_the_needed_list_is_never_kept(client, bad):
    ask, web = client((200, {}, bad), (200, {}, '{"guesses": [1]}'))
    assert ask(MODEL, "hello", needs="guesses") == {"guesses": [1]}
    assert ask(MODEL, "hello", needs="guesses") == {"guesses": [1]} and len(calls(web)) == 2


def test_a_saved_reply_without_the_needed_list_is_replaced(client):
    ask, _ = client((200, {}, '{"id": "1D"}'), (200, {}, '{"guesses": [1]}'))
    ask(MODEL, "hello")
    assert ask(MODEL, "hello", needs="guesses") == {"guesses": [1]}


def test_two_plays_asking_the_same_question_at_once_share_one_answer(tmp_path):
    import time
    from concurrent.futures import ThreadPoolExecutor
    sent = []

    def slow_web(url, key, body):
        sent.append(body)
        time.sleep(0.05)
        return 200, {}, {"choices": [{"message": {"content": json.dumps({"n": len(sent)})}}]}
    ask = Client(tmp_path, send=slow_web, sleep=lambda seconds: None, key=lambda name: "k")
    with ThreadPoolExecutor(4) as pool:
        answers = list(pool.map(lambda _: ask(MODEL, "hello"), range(4)))
    assert answers == [{"n": 1}] * 4


def test_the_model_that_really_answered_is_saved(client, tmp_path):
    ask, _ = client((200, {}, '{"a": 1}'))
    ask(MODEL, "hello")
    saved = json.loads(next((tmp_path / "replies").glob("*.json")).read_text(encoding="utf-8"))
    assert saved["served_by"]["model"] == "served-model"
