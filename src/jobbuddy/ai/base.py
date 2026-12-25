"""What every AI back end provides, and the safe way to run a command-line one.

A back end gets two strings, `system` (who the candidate is, their rules, the answer format) and
`prompt` (one posting, wrapped in <posting> tags), and must return a dict matching SCHEMA. The
posting is untrusted third-party text, so every CLI back end runs:
  * in a fresh, empty temporary directory (no repo, no profile files, no CLAUDE.md/AGENTS.md in reach),
  * with as few capabilities as the tool allows (no tools / read-only sandbox, no MCP servers),
  * with no session saved, and a timeout.
"""
import os
import re
import shutil
import subprocess
import tempfile

VERDICTS = ("apply", "maybe", "skip")

# Strict on purpose: every field required, nothing extra. Claude's --json-schema and OpenAI's
# structured outputs (Codex --output-schema) both accept this shape.
SCHEMA = {
    "type": "object",
    "properties": {
        "verdict": {"type": "string", "enum": list(VERDICTS)},
        "fit_score": {"type": "integer"},
        "one_line": {"type": "string"},
        "strengths": {"type": "array", "items": {"type": "string"}},
        "gaps": {"type": "array", "items": {"type": "string"}},
        "dealbreakers": {"type": "array", "items": {"type": "string"}},
        "from_home": {"type": "string"},
        "worth_a_move": {"type": "string"},
    },
    "required": ["verdict", "fit_score", "one_line", "strengths", "gaps", "dealbreakers", "from_home",
                 "worth_a_move"],
    "additionalProperties": False,
}

MODEL_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,79}$")


class JudgeError(Exception):
    pass


class Provider:
    id = ""
    label = ""
    models = ()            # suggestions shown in Settings; the first is the default
    free_model = False     # True: any model name the tool accepts (validated by MODEL_NAME)
    help = ""              # one line for Settings: how to install / sign in

    @property
    def default_model(self):
        return self.models[0] if self.models else ""

    def valid_model(self, model):
        if model in self.models:
            return True
        return self.free_model and (model == "" or bool(MODEL_NAME.match(model or "")))

    def resolve_model(self, model):
        """The stored model if this back end accepts it, else its default (e.g. after switching back end)."""
        return model if self.valid_model(model) else self.default_model

    def available(self):
        """(ok, message) - shown on the Settings page."""
        raise NotImplementedError

    def ask(self, system, prompt, model):
        """Returns (answer dict matching SCHEMA, name of the model that answered)."""
        raise NotImplementedError

    def describe(self):
        ok, msg = self.available()
        return {"id": self.id, "label": self.label, "available": ok, "message": msg, "help": self.help,
                "models": list(self.models), "default_model": self.default_model, "free_model": self.free_model}


class CliProvider(Provider):
    """A back end that is a command-line tool already installed and signed in on this machine."""
    binary_name = ""
    extra_paths = ()       # where installers put it when it isn't on PATH
    TIMEOUT = 300

    def binary(self):
        found = shutil.which(self.binary_name)
        if found:
            return found
        return next((p for p in (os.path.expanduser(x) for x in self.extra_paths) if os.path.exists(p)), None)

    def run(self, cmd, stdin, cwd):
        try:
            return subprocess.run(cmd, input=stdin, capture_output=True, text=True, cwd=cwd, timeout=self.TIMEOUT)
        except subprocess.TimeoutExpired:
            raise JudgeError(f"no answer within {self.TIMEOUT}s")
        except OSError as e:
            raise JudgeError(f"`{self.binary_name}` did not start: {e}")

    @staticmethod
    def sandbox_dir():
        """An empty working directory, deleted afterwards."""
        return tempfile.TemporaryDirectory(prefix="jobbuddy-judge-")

    @staticmethod
    def tail(p):
        return (p.stderr or p.stdout or "no output").strip()[-300:]
