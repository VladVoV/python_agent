"""Usage: python -m agent ["question"]. Without a question it starts a chat."""
import logging
import sys

import anthropic

from .core import Agent
from .db import connect


def ask_human(tool: str, tool_input: dict) -> bool:
    if not sys.stdin.isatty():  # no human to ask (e.g. docker run without -it): deny writes
        return False
    return input(f"\n⚠ Agent wants to run {tool}({tool_input}). Allow? [y/N] ").strip().lower() == "y"


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="  [%(levelname)s] %(message)s")
    agent = Agent(anthropic.Anthropic(), connect(), ask_human)

    if len(sys.argv) > 1:
        print(agent.run(" ".join(sys.argv[1:])))
        return
    while (question := input("\nYou: ").strip()) not in ("", "exit", "quit"):
        print("\nAgent:", agent.run(question))


if __name__ == "__main__":
    main()
