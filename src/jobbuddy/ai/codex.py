"""OpenAI Codex CLI (`codex exec`), using the login of `codex` in your terminal.

Flags (OpenAI's non-interactive mode docs):
  codex exec -                    prompt read from stdin
  --output-schema FILE            final answer must match this JSON Schema
  -o / --output-last-message FILE the final answer, written to a file
  --sandbox read-only             any command it decides to run can't write or reach the network
  --ephemeral                     no session files saved
  --ignore-user-config            skip ~/.codex/config.toml, so none of your MCP servers load
  --skip-git-repo-check           it runs in an empty temporary directory, not a repo
  -C DIR                          that directory as the workspace

Differences from Claude Code, because Codex has no documented equivalent:
  * no separate system prompt: the instructions go first in the prompt, the posting after;
  * its shell tool can't be switched off, only sandboxed read-only in an empty directory;
  * the model actually used isn't reported, so the stored name is the one requested.
"""
import json
import os
import subprocess
import tempfile

from .base import SCHEMA, CliProvider, JudgeError


class Codex(CliProvider):
    id = "codex"
    label = "OpenAI Codex CLI (your ChatGPT / OpenAI login)"
    binary_name = "codex"
    extra_paths = ("~/.local/bin/codex", "~/.npm-global/bin/codex")
    models = ("",)          # "" = the default model of your Codex install
    free_model = True       # or type any model name your Codex account offers
    help = "Install with `npm install -g @openai/codex` and sign in once with `codex login`."

    def available(self):
        b = self.binary()
        if not b:
            return False, "The `codex` command was not found. " + self.help
        try:
            p = subprocess.run([b, "login", "status"], capture_output=True, text=True, timeout=20)
        except (OSError, subprocess.SubprocessError) as e:
            return False, f"`codex` did not start: {e}"
        status = (p.stdout or p.stderr).strip().splitlines()
        if p.returncode != 0:
            return False, "Codex is installed but not signed in: run `codex login` once in a terminal."
        return True, f"Found codex at {b}. {status[0] if status else 'Signed in.'}"

    def ask(self, system, prompt, model):
        b = self.binary()
        if not b:
            raise JudgeError("`codex` not found")
        model = self.resolve_model(model)
        # The schema and answer files live outside the workspace Codex is pointed at.
        with self.sandbox_dir() as cwd, tempfile.TemporaryDirectory(prefix="jobbuddy-judge-io-") as io:
            schema, answer = os.path.join(io, "schema.json"), os.path.join(io, "answer.json")
            with open(schema, "w", encoding="utf-8") as f:
                json.dump(SCHEMA, f)
            cmd = [b, "exec", "--ephemeral", "--skip-git-repo-check", "--ignore-user-config",
                   "--sandbox", "read-only", "-C", cwd, "--color", "never",
                   "--output-schema", schema, "-o", answer]
            if model:
                cmd += ["-m", model]
            cmd.append("-")
            p = self.run(cmd, system + "\n\n---\n\n" + prompt, cwd)
            try:
                with open(answer, encoding="utf-8") as f:
                    text = f.read()
            except OSError:
                text = ""
        if p.returncode != 0 and not text:
            raise JudgeError(self.tail(p))
        try:
            out = json.loads(text)
        except ValueError:
            raise JudgeError("Codex did not return the expected JSON: " + (text or self.tail(p))[:200])
        if not isinstance(out, dict):
            raise JudgeError("Codex returned JSON that is not an object")
        return out, f"codex/{model or 'default'}"
