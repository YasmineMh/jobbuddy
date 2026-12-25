"""AI back ends for the judge. Pick one in Settings → AI judge.

    off           nothing is sent anywhere
    claude_code   Claude Code CLI, your Claude login          (ai/claude_code.py)
    codex         OpenAI Codex CLI, your ChatGPT/OpenAI login (ai/codex.py)

To add one (an API key, another CLI): subclass Provider (or CliProvider for a command-line tool)
in a new module, give it an id, label, models, available() and ask(), and add it to REGISTRY.
Settings, the API and the UI pick it up from describe(); nothing else changes.
"""
from .base import SCHEMA, VERDICTS, CliProvider, JudgeError, Provider
from .claude_code import ClaudeCode
from .codex import Codex


class Off(Provider):
    id, label = "off", "Off"
    free_model = True      # the model is unused while off; keep whatever was chosen
    help = "Choose a back end to have each new match read in full."

    def available(self):
        return False, "AI judging is switched off."

    def ask(self, system, prompt, model):
        raise JudgeError("AI judging is switched off (Settings → AI judge).")


REGISTRY = {p.id: p for p in (Off(), ClaudeCode(), Codex())}


def get(provider_id):
    return REGISTRY.get(provider_id, REGISTRY["off"])


__all__ = ["SCHEMA", "VERDICTS", "Provider", "CliProvider", "JudgeError", "REGISTRY", "get", "Off",
           "ClaudeCode", "Codex"]
