"""The agent: route the question to a skill, then run a tool-use loop restricted to that skill."""
import json
import logging
from typing import Callable

from .skills import SKILLS, Skill
from .tools import FUNCTIONS, TOOL_SCHEMAS

MODEL = "claude-haiku-5-5"
log = logging.getLogger("agent")

Confirm = Callable[[str, dict], bool]


class Agent:
    def __init__(self, client, conn, confirm: Confirm, max_steps: int = 10):
        self.client = client
        self.conn = conn
        self.confirm = confirm
        self.max_steps = max_steps

    def _create(self, **kwargs):
        return self.client.messages.create(model=MODEL, max_tokens=16000, **kwargs)

    def route(self, question: str) -> Skill | None:
        catalog = "\n".join(f"- {s.name}: {s.description}" for s in SKILLS.values())
        response = self._create(
            system=f"Pick the one skill that fits the user's request, or 'none'.\nSkills:\n{catalog}",
            messages=[{"role": "user", "content": question}],
            output_config={"effort": "low", "format": {"type": "json_schema", "schema": {
                "type": "object",
                "properties": {"skill": {"type": "string", "enum": [*SKILLS, "none"]},
                               "reason": {"type": "string"}},
                "required": ["skill", "reason"],
                "additionalProperties": False,
            }}},
        )
        if response.stop_reason == "refusal":
            return None
        choice = json.loads(next(b.text for b in response.content if b.type == "text"))
        log.info("router -> %s (%s)", choice["skill"], choice["reason"])
        return SKILLS.get(choice["skill"])

    def run(self, question: str) -> str:
        skill = self.route(question)
        if skill is None:
            return "Sorry, no skill in the library can handle that request."

        messages = [{"role": "user", "content": question}]
        tools = [TOOL_SCHEMAS[name] for name in skill.tools]

        for _ in range(self.max_steps):
            response = self._create(system=skill.instructions, tools=tools, messages=messages)
            if response.stop_reason == "refusal":
                return "The model declined this request."
            messages.append({"role": "assistant", "content": response.content})
            if response.stop_reason != "tool_use":
                return "".join(b.text for b in response.content if b.type == "text")

            results = [self._execute(skill, b) for b in response.content if b.type == "tool_use"]
            messages.append({"role": "user", "content": results})  # all results in one message

        return f"Stopped after {self.max_steps} steps without a final answer."

    def _execute(self, skill: Skill, block) -> dict:
        """Run one tool call, enforcing the skill's permissions. Never raises."""
        def result(content: str, error: bool = False) -> dict:
            return {"type": "tool_result", "tool_use_id": block.id, "content": content, "is_error": error}

        if block.name not in skill.tools:  # defence in depth
            log.warning("BLOCKED %s: not bound to skill %s", block.name, skill.name)
            return result(f"Tool {block.name} is not allowed in skill {skill.name}.", True)

        if skill.needs_confirmation(block.name) and not self.confirm(block.name, block.input):
            log.warning("DENIED %s %s", block.name, block.input)
            return result("The user did not approve this action. Do not retry it; explain what you wanted to do.", True)

        try:
            output = FUNCTIONS[block.name](self.conn, **block.input)
        except Exception as e:
            log.exception("tool %s failed", block.name)
            return result(f"Tool error: {e}", True)
        log.info("TOOL %s %s", block.name, block.input)
        return result(json.dumps(output, ensure_ascii=False))
