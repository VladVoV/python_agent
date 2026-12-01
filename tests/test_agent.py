"""Agent tests with a scripted fake Claude client (no API key needed)."""
import json
from types import SimpleNamespace as NS

import psycopg
import pytest

from agent.core import Agent
from agent.db import connect, reset
from agent.skills import SKILLS, Trust
from agent.tools import TOOL_SCHEMAS


_db_error = None  # only the first test waits for the connection timeout


@pytest.fixture
def db():
    """Fresh demo data for every test."""
    global _db_error
    if _db_error:
        pytest.skip(_db_error)
    try:
        conn = connect()
    except psycopg.OperationalError as e:
        _db_error = f"PostgreSQL is not running (docker compose up -d): {e}"
        pytest.skip(_db_error)
    reset(conn)
    conn.close()
    conn = connect()
    yield conn
    conn.close()


class FakeClient:
    """Returns pre-scripted responses in order and records every request."""
    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []
        self.messages = NS(create=self._create)

    def _create(self, **kwargs):
        self.requests.append(kwargs)
        return self.responses.pop(0)


def text(t, stop="end_turn"):
    return NS(stop_reason=stop, content=[NS(type="text", text=t)])


def route_to(skill):
    return text(json.dumps({"skill": skill, "reason": "test"}))


def tool_call(name, **args):
    return NS(stop_reason="tool_use", content=[NS(type="tool_use", id="t1", name=name, input=args)])


def tool_result_sent(client):
    """The first tool_result the agent sent back to Claude."""
    for msg in client.requests[-1]["messages"]:
        if msg["role"] == "user" and isinstance(msg["content"], list):
            return msg["content"][0]


def test_every_skill_tool_has_a_schema():
    for skill in SKILLS.values():
        for tool, trust in skill.tools.items():
            assert tool in TOOL_SCHEMAS and isinstance(trust, Trust)


def test_read_tool_runs_without_confirmation(db):
    client = FakeClient([route_to("incident_rca"), tool_call("get_logs", service="checkout-ui"), text("Missing key.")])
    asked = []
    answer = Agent(client, db, lambda *a: asked.append(a) or True).run("why is checkout broken?")
    assert answer == "Missing key."
    assert asked == []
    assert "checkout.button" in tool_result_sent(client)["content"]


def test_only_skill_tools_are_bound(db):
    client = FakeClient([route_to("translation_manager"), text("ok")])
    Agent(client, db, lambda *a: True).run("translate checkout.button")
    sent = {t["name"] for t in client.requests[1]["tools"]}
    assert sent == {"get_translation", "upsert_translation"}


def test_denied_write_does_not_touch_db(db):
    client = FakeClient([route_to("translation_manager"),
                         tool_call("upsert_translation", key="checkout.button", locale="fr-FR", text="Payer"),
                         text("I could not save it.")])
    Agent(client, db, lambda *a: False).run("add French for checkout.button")
    assert tool_result_sent(client)["is_error"] is True
    assert db.execute("SELECT * FROM translations WHERE locale='fr-FR'").fetchone() is None


def test_approved_write_changes_db(db):
    client = FakeClient([route_to("translation_manager"),
                         tool_call("upsert_translation", key="checkout.button", locale="fr-FR", text="Payer"),
                         text("Saved.")])
    Agent(client, db, lambda *a: True).run("add French for checkout.button")
    assert db.execute("SELECT text FROM translations WHERE locale='fr-FR'").fetchone()["text"] == "Payer"


def test_tool_outside_skill_is_blocked(db):
    client = FakeClient([route_to("translation_manager"), tool_call("close_incident", incident_id=1), text("ok")])
    Agent(client, db, lambda *a: True).run("close incident 1")
    assert tool_result_sent(client)["is_error"] is True
    assert db.execute("SELECT status FROM incidents WHERE id=1").fetchone()["status"] == "open"


def test_unknown_request_routes_to_none(db):
    client = FakeClient([route_to("none")])
    assert "no skill" in Agent(client, db, lambda *a: True).run("book me a flight")


def test_step_limit_stops_runaway_loop(db):
    client = FakeClient([route_to("incident_rca")] + [tool_call("search_incidents", keyword="x")] * 3)
    answer = Agent(client, db, lambda *a: True, max_steps=3).run("loop forever")
    assert "Stopped after 3 steps" in answer
