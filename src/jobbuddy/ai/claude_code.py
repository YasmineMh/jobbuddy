"""Claude Code (`claude` CLI), using the login of `claude` in your terminal."""
import json
import subprocess

from .base import SCHEMA, CliProvider, JudgeError


class ClaudeCode(CliProvider):
    id = "claude_code"
    label = "Claude Code (your Claude login)"
    binary_name = "claude"
    extra_paths = ("~/.local/bin/claude", "~/.claude/local/claude")
    models = ("opus", "sonnet", "haiku")
    help = "Install Claude Code and sign in once by running `claude` in a terminal."

    def available(self):
        b = self.binary()
        if not b:
            return False, "The `claude` command was not found. " + self.help
        try:
            v = subprocess.run([b, "--version"], capture_output=True, text=True, timeout=20).stdout.strip()
        except (OSError, subprocess.SubprocessError) as e:
            return False, f"`claude` did not start: {e}"
        return True, f"Found {v or 'claude'} at {b}. It uses the login of `claude` in your terminal."

    def ask(self, system, prompt, model):
        b = self.binary()
        if not b:
            raise JudgeError("`claude` not found")
        cmd = [b, "-p", "--output-format", "json", "--model", self.resolve_model(model),
               "--tools", "",                 # no tools at all: it can only read and answer
               "--strict-mcp-config",         # and no MCP servers
               "--no-session-persistence",
               "--system-prompt", system,
               "--json-schema", json.dumps(SCHEMA)]
        # (not --bare: that drops the subscription login)
        with self.sandbox_dir() as cwd:
            p = self.run(cmd, prompt, cwd)
        try:
            out = json.loads(p.stdout)
        except ValueError:
            raise JudgeError(self.tail(p))
        if out.get("is_error") or not isinstance(out.get("structured_output"), dict):
            raise JudgeError(str(out.get("result") or out.get("subtype") or "no structured answer")[:300])
        usage = out.get("modelUsage") or {}
        # modelUsage also lists small helper calls; the main model is the one that wrote the most
        used = max(usage.items(), key=lambda kv: kv[1].get("outputTokens", 0))[0] if usage else model
        return out["structured_output"], used
