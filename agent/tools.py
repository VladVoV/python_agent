"""Agent tools. Arguments come from the model, so all SQL is parameterised."""
import psycopg


def search_incidents(conn: psycopg.Connection, keyword: str) -> list[dict]:
    rows = conn.execute(
        "SELECT * FROM incidents WHERE title ILIKE %s OR service ILIKE %s",
        (f"%{keyword}%", f"%{keyword}%"))
    return [dict(r) for r in rows]


def get_logs(conn: psycopg.Connection, service: str) -> list[dict]:
    rows = conn.execute("SELECT level, message FROM logs WHERE service = %s", (service,))
    return [dict(r) for r in rows]


def get_translation(conn: psycopg.Connection, key: str) -> list[dict]:
    rows = conn.execute("SELECT locale, text FROM translations WHERE key = %s", (key,))
    return [dict(r) for r in rows]


def upsert_translation(conn: psycopg.Connection, key: str, locale: str, text: str) -> str:
    conn.execute("INSERT INTO translations (key, locale, text) VALUES (%s, %s, %s) "
                 "ON CONFLICT (key, locale) DO UPDATE SET text = EXCLUDED.text",
                 (key, locale, text))
    return f"Saved {key} [{locale}] = {text!r}"


def close_incident(conn: psycopg.Connection, incident_id: int) -> str:
    cur = conn.execute("UPDATE incidents SET status = 'closed' WHERE id = %s", (incident_id,))
    return f"Incident {incident_id} closed" if cur.rowcount else f"Incident {incident_id} not found"


FUNCTIONS = {f.__name__: f for f in
             (search_incidents, get_logs, get_translation, upsert_translation, close_incident)}


def _schema(name: str, description: str, **props: str) -> dict:
    return {
        "name": name,
        "description": description,
        "strict": True,
        "input_schema": {
            "type": "object",
            "properties": {p: {"type": t} for p, t in props.items()},
            "required": list(props),
            "additionalProperties": False,
        },
    }


TOOL_SCHEMAS = {
    "search_incidents": _schema("search_incidents", "Find incidents by keyword in title or service name.", keyword="string"),
    "get_logs": _schema("get_logs", "Get log lines for an exact service name.", service="string"),
    "get_translation": _schema("get_translation", "Get all locale texts for a translation key.", key="string"),
    "upsert_translation": _schema("upsert_translation", "Create or overwrite the text of a translation key for one locale.",
                                  key="string", locale="string", text="string"),
    "close_incident": _schema("close_incident", "Mark an incident as closed.", incident_id="integer"),
}
