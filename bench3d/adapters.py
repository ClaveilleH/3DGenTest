"""Ce qui diffère d'un CLI à l'autre : ligne de commande, identifiants, lecture de la sortie."""
import json
import re
import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path

LONG_PROMPT = 100_000


@dataclass
class Result:
    usage: list = field(default_factory=list)
    quota_reset: float | None = None  # 0 : quota épuisé, heure de remise inconnue
    error: str | None = None
    partial: bool = False  # tokens reconstitués, la session n'a pas fini
    weekly: float | None = None  # part du quota hebdomadaire consommée


class Unavailable(Exception):
    """Le fournisseur ne peut pas être utilisé pour l'instant : attendre plutôt qu'échouer."""


def _events(text):
    for line in text.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if isinstance(event, dict):
            yield event


class Claude:
    binary = "claude"

    def __init__(self, credentials=None):
        self.credentials = credentials or Path.home() / ".claude" / ".credentials.json"

    def argv(self, model, effort, prompt):
        """La demande passe par l'entrée standard."""
        argv = ["/opt/agent", "-p", "--model", model, "--output-format", "stream-json", "--verbose",
                "--include-partial-messages", "--safe-mode", "--strict-mcp-config", "--disable-slash-commands",
                "--permission-mode", "bypassPermissions", "--tools", "Bash,Read,Write,Edit"]
        if effort:
            argv += ["--effort", effort]
        return argv, prompt

    def prepare_home(self, home, auth_dir, timeout):
        """(variables d'environnement, montages). Rien de partagé en écriture avec l'hôte."""
        (home / ".claude").mkdir(parents=True)
        token = auth_dir / "claude_token"
        if token.is_file():
            return {"CLAUDE_CODE_OAUTH_TOKEN": token.read_text().strip()}, []
        oauth = json.loads(self.credentials.read_text())["claudeAiOauth"]
        if oauth.get("expiresAt", 0) / 1000 - time.time() < timeout:
            raise Unavailable("jeton Claude bientôt expiré : utiliser `claude` une fois, "
                              "ou `claude setup-token` (voir README)")
        # sans jeton de renouvellement, le conteneur ne peut pas déconnecter l'hôte
        copy = {k: v for k, v in oauth.items() if not k.startswith("refreshToken")}
        target = home / ".claude" / ".credentials.json"
        target.touch(mode=0o600)
        target.write_text(json.dumps({"claudeAiOauth": copy}))
        return {}, []

    def parse(self, stdout, stderr, returncode, model=None, now=None):
        res = Result()
        requests, final, current = {}, None, None
        for event in _events(stdout):
            kind = event.get("type")
            if kind == "stream_event":
                inner = event.get("event", {})
                if inner.get("type") == "message_start":
                    message = inner["message"]
                    current = message["id"]
                    requests[current] = {"model": message["model"], **message["usage"]}
                elif inner.get("type") == "message_delta" and current:
                    requests[current]["output_tokens"] = inner["usage"].get("output_tokens", 0)
            elif kind == "rate_limit_event":
                info = event.get("rate_limit_info", {})
                weekly = info.get("unifiedWindows", {}).get("seven_day", {}).get("utilization")
                res.weekly = weekly if weekly is not None else res.weekly
                if info.get("status") == "rejected":
                    res.quota_reset = info.get("resetsAt", 0)
            elif kind == "result":
                final = event

        by_model = {}
        for req in requests.values():
            entry = by_model.setdefault(req["model"], {
                "model": req["model"], "input": 0, "output": 0, "cache_read": 0,
                "cache_write_5m": 0, "cache_write_1h": 0, "thinking": 0, "_prompt": 0, "_long": 0})
            creation = req.get("cache_creation") or {}
            write_5m = creation.get("ephemeral_5m_input_tokens", req.get("cache_creation_input_tokens", 0))
            write_1h = creation.get("ephemeral_1h_input_tokens", 0)
            prompt = req.get("input_tokens", 0) + req.get("cache_read_input_tokens", 0) + write_5m + write_1h
            entry["input"] += req.get("input_tokens", 0)
            entry["output"] += req.get("output_tokens", 0)
            entry["cache_read"] += req.get("cache_read_input_tokens", 0)
            entry["cache_write_5m"] += write_5m
            entry["cache_write_1h"] += write_1h
            entry["_prompt"] += prompt
            entry["_long"] += prompt if prompt > LONG_PROMPT else 0
        for entry in by_model.values():
            prompt, long = entry.pop("_prompt"), entry.pop("_long")
            entry["long_share"] = long / prompt if prompt else 0

        totals = (final or {}).get("modelUsage") or {}
        if totals:
            res.usage = [{
                "model": name,
                "input": t.get("inputTokens", 0),
                "output": t.get("outputTokens", 0),
                "cache_read": t.get("cacheReadInputTokens", 0),
                "cache_write_5m": t.get("cacheCreationEphemeral5mInputTokens", 0),
                "cache_write_1h": t.get("cacheCreationEphemeral1hInputTokens", 0),
                "thinking": t.get("thinkingTokens", 0),
                "long_share": by_model.get(name, {}).get("long_share", 0),
            } for name, t in totals.items()]
        else:
            res.usage = list(by_model.values())
            res.partial = True

        if final and final.get("is_error"):
            if final.get("api_error_status") == 429:
                res.quota_reset = res.quota_reset or 0
            res.error = str(final.get("result") or final.get("subtype"))
        elif final is None:
            res.error = (stderr.strip() or f"arrêt sans résultat (code {returncode})")[-500:]
        return res


class Agy:
    binary = "agy"

    def argv(self, model, effort, prompt):
        """L'effort est porté par le nom du modèle."""
        return ["/opt/agent", "-p", prompt, "--model", model, "--output-format", "stream-json",
                "--dangerously-skip-permissions", "--disable-slash-commands"], None

    def prepare_home(self, home, auth_dir, timeout):
        source = auth_dir / "agy"
        if not source.is_dir():
            raise RuntimeError("agy n'est pas connecté : lancer `python3 -m bench3d login agy`")
        shutil.copytree(source, home, ignore=shutil.ignore_patterns(
            "brain", "conversations", "implicit", "annotations", "log", "cache", "history*", "*.db"))
        return {}, []

    def parse(self, stdout, stderr, returncode, model=None, now=None):
        res = Result()
        final = None
        candidates = list(_events(stdout))
        try:
            candidates.append(json.loads(stdout))
        except ValueError:
            pass
        for event in candidates:
            if isinstance(event, dict) and event.get("event") == "result":
                event = event.get("result")
            if isinstance(event, dict) and ("usage" in event or "status" in event):
                final = event
        if final and final.get("usage"):
            u = final["usage"]
            thinking = u.get("thinking_tokens", 0)
            res.usage = [{"model": model, "input": u.get("input_tokens", 0),
                          "output": u.get("output_tokens", 0) + thinking,
                          "cache_read": u.get("cache_read_tokens", 0), "thinking": thinking}]
        everything = stderr + stdout[-4000:]
        failed = returncode != 0 or (final or {}).get("status") == "ERROR"
        if failed and "RESOURCE_EXHAUSTED" in everything:
            delay = re.search(r"Resets in (?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?", everything)
            seconds = sum(int(v or 0) * m for v, m in zip(delay.groups(), (3600, 60, 1))) if delay else 0
            res.quota_reset = (now if now is not None else time.time()) + seconds if seconds else 0
        if failed or final is None:
            res.error = str((final or {}).get("error") or stderr.strip() or f"code {returncode}")[-500:]
            res.partial = True
        return res


ADAPTERS = {"claude": Claude(), "agy": Agy()}
