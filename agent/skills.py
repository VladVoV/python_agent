"""Skill library: each skill binds instructions to its allowed tools and their trust levels."""
from dataclasses import dataclass
from enum import Enum


class Trust(str, Enum):
    READ = "read"    # runs automatically
    WRITE = "write"  # needs human confirmation


@dataclass(frozen=True)
class Skill:
    name: str
    description: str  # read by the router
    instructions: str
    tools: dict[str, Trust]

    def needs_confirmation(self, tool: str) -> bool:
        return self.tools[tool] is Trust.WRITE


SKILLS = {s.name: s for s in [
    Skill(
        name="incident_rca",
        description="Investigate incidents: find the incident, read service logs, explain the root cause, optionally close it.",
        instructions=("You are a root-cause-analysis assistant for a globalization platform. "
                      "Find the relevant incident, read the logs of its service, and explain the likely root cause "
                      "citing the log lines you used. Close an incident only if the user asks."),
        tools={"search_incidents": Trust.READ, "get_logs": Trust.READ, "close_incident": Trust.WRITE},
    ),
    Skill(
        name="translation_manager",
        description="Look up, add or fix UI translations (translation keys per locale).",
        instructions=("You manage UI translations. Look up a key before changing it. "
                      "Use locale codes like de-DE, fr-FR. Keep translations short like UI labels."),
        tools={"get_translation": Trust.READ, "upsert_translation": Trust.WRITE},
    ),
]}
