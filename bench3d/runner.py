"""Boucle d'exécution : choisit l'étape suivante, gère quotas, arrêt et reprise."""
import time
from dataclasses import dataclass, field

UNKNOWN_RESET_WAIT = 900


@dataclass
class Outcome:
    status: str  # done, failed, quota, error
    fields: dict = field(default_factory=dict)
    quota_reset: float | None = None
    weekly: float | None = None


class Runner:
    def __init__(self, stages, providers, ledger, execute, now=time.time, sleep=time.sleep, notify=print,
                 on_stop=lambda: None, max_weekly=None):
        self.stages = stages
        self.providers = providers  # clé de modèle -> fournisseur
        self.ledger = ledger
        self.execute = execute
        self.now, self.sleep, self.notify, self.on_stop = now, sleep, notify, on_stop
        self.stopping = False
        self.blocked = {}  # fournisseur -> heure de reprise
        self.max_weekly = max_weekly
        self.disabled = set()  # plafond hebdomadaire atteint

    def stop(self):
        self.stopping = True
        self.on_stop()

    def ready(self):
        return [s for s in self.stages
                if self.ledger.state(s.id) == "pending"
                and self.providers[s.model_key] not in self.disabled
                and (s.parent_id is None or self.ledger.state(s.parent_id) == "done")]

    def run(self):
        self.ledger.recover()
        announced = None
        while not self.stopping:
            ready = self.ready()
            if not ready:
                break
            free = [s for s in ready if self.blocked.get(self.providers[s.model_key], 0) <= self.now()]
            if not free:
                until = min(self.blocked[self.providers[s.model_key]] for s in ready)
                if until != announced:
                    announced = until
                    self.notify("warn", f"quota épuisé, reprise à {time.strftime('%d/%m %H:%M', time.localtime(until))}")
                self.sleep(max(1, min(5, until - self.now())))
                continue
            self._run_stage(free[0])

    def _run_stage(self, stage):
        provider = self.providers[stage.model_key]
        attempt = self.ledger.start(stage, provider)
        name = f"{stage.label} (essai {stage.rep})"
        self.notify("info", f"début {name}")
        try:
            parent = self.ledger.done_attempt(stage.parent_id) if stage.parent_id else None
            outcome = self.execute(stage, parent)
        except Exception as error:  # une panne ne doit pas arrêter la campagne
            outcome = Outcome("error", {"error": str(error)[-500:]})
        status = "interrupted" if self.stopping else outcome.status
        self.ledger.finish(attempt, status, **outcome.fields)
        if self.max_weekly and outcome.weekly is not None and outcome.weekly >= self.max_weekly:
            self.disabled.add(provider)
            self.notify("warn", f"quota hebdomadaire à {outcome.weekly:.0%} : arrêt des tests {provider}")
        if status == "quota":
            reset = outcome.quota_reset or self.now() + UNKNOWN_RESET_WAIT
            self.blocked[provider] = max(reset, self.now() + 60)
        level = {"done": "ok", "quota": "warn", "interrupted": "warn"}.get(status, "err")
        detail = outcome.fields.get("error")
        self.notify(level, f"{status} {name}" + (f" : {detail}" if detail and status != "done" else ""))
