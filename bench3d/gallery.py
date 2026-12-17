"""Galerie locale : notation à l'aveugle, puis résultats."""
import hashlib
import html
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .ledger import Ledger
from .pricing import KINDS, cost

CRITERIA = (("resemblance", "Ressemblance (les objets sont reconnaissables)"),
            ("finish", "Finition (proportions, raccords, matériaux)"))
SCORES = ("total", "layout", "detail", "game")
STYLE = """<style>body{font:14px system-ui;margin:2rem auto;max-width:1400px;background:#16181c;color:#e8e8e8}
img{width:100%;margin:.4rem 0;border-radius:6px}a{color:#8ab4f8}table{border-collapse:collapse;width:100%}
td,th{border-bottom:1px solid #333;padding:.4rem;text-align:right}td:first-child,th:first-child{text-align:left}
form{position:sticky;bottom:0;background:#22252b;padding:1rem;border-radius:6px}label{margin-right:.6rem}</style>"""


def _page(title, body):
    return f"<!doctype html><meta charset=utf-8><title>{title}</title>{STYLE}<h1>{title}</h1>{body}"


def _done(ledger):
    return {a["stage_id"]: a for a in ledger.attempts() if a["status"] == "done"}


def rating_page(ledger):
    done, rated = _done(ledger), ledger.ratings()
    todo = sorted((s for s, a in done.items() if s not in rated and a["role"] != "layout"), key=lambda s: hashlib.sha256(s.encode()).hexdigest()[::-1])
    link = '<p><a href="/results">Voir les résultats (révèle les modèles)</a></p>'
    if not todo:
        return _page("Notation", "<p>Tout est noté.</p>" + link)
    stage = todo[0]
    render = Path(done[stage]["dir"]) / "render"
    images = "".join(f'<img src="/img/{stage}/{p.name}">' for p in sorted(render.glob("*.png")))
    radios = "".join(
        f"<p><b>{label}</b> " + "".join(
            f'<label><input type=radio name={key} value={v} required> {v}</label>' for v in range(1, 6)) + "</p>"
        for key, label in CRITERIA)
    form = f'<form method=post action=/rate><input type=hidden name=id value={stage}>{radios}<button>Noter</button></form>'
    return _page("Notation", f"<p>{len(todo)} à noter</p>{images}{form}{link}")


def outcomes(ledger, stages):
    """(réussites, essais terminés) par configuration ; une étape ratée fait échouer la suite."""
    by_id = {s.id: s for s in stages}
    counts = {}
    for stage in stages:
        states, current = [], stage
        while current:
            states.append(ledger.state(current.id))
            current = by_id.get(current.parent_id)
        failed = "failed" in states
        if failed or states[0] == "done":
            success, finished = counts.get(stage.label, (0, 0))
            counts[stage.label] = (success + (not failed), finished + 1)
    return counts


def results(ledger, prices, stages=()):
    """Une ligne par configuration ; les totaux d'un enchaînement comptent les étapes précédentes."""
    attempts = ledger.attempts()
    done, ratings = _done(ledger), ledger.ratings()
    wasted, failures = {}, {}  # pannes et interruptions / échecs du modèle
    for a in attempts:
        if a["status"] != "done":
            bucket = failures if a["status"] in ("failed", "discarded") else wasted
            bucket[a["label"]] = bucket.get(a["label"], 0) + (cost(a["usage"], prices) or 0)
    counts = outcomes(ledger, stages)
    runs = {}
    for stage_id, last in done.items():
        steps = [last]
        while steps[-1]["parent_id"] in done:
            steps.append(done[steps[-1]["parent_id"]])
        costs = [cost(s["usage"], prices) for s in steps]
        run = {
            "cost": None if None in costs else sum(costs),
            "duration": sum(s["duration"] or 0 for s in steps),
            "tokens": sum(u.get(k, 0) for s in steps for u in s["usage"] for k in KINDS),
            "previews": sum(s["previews"] or 0 for s in steps),
            "triangles": last["stats"].get("triangles"),
            "timeouts": sum(1 for s in steps if s["timed_out"]),
            "retained": last["stats"].get("retained"),
            **last["stats"].get("score", {}),
        }
        if stage_id in ratings:
            run.update(zip((k for k, _ in CRITERIA), ratings[stage_id]))
        run["partial_brief"] = last["role"] == "layout"
        runs.setdefault(last["label"], []).append(run)

    def mean(items, key):
        values = [i[key] for i in items if i.get(key) is not None]
        return sum(values) / len(values) if values else None

    rows = []
    for label in sorted(set(runs) | set(counts)):
        items = runs.get(label, [])
        success, finished = counts.get(label, (len(items), len(items)))
        row = {key: mean(items, key) for key in
               ("cost", "duration", "tokens", "previews", "triangles", "retained", *SCORES,
                *(k for k, _ in CRITERIA))}
        row.update(partial_brief=any(i["partial_brief"] for i in items), label=label, runs=len(items), rated=sum(1 for i in items if "resemblance" in i),
                   timeouts=sum(i["timeouts"] for i in items), wasted=wasted.get(label, 0),
                   failed_cost=failures.get(label, 0), success=success, finished=finished)
        rows.append(row)
    complete = [r for r in rows if not r["partial_brief"] and r["total"] is not None and r["cost"] is not None]
    for row in rows:  # ★ : aucune autre configuration n'est à la fois moins chère et plus conforme
        row["efficient"] = row in complete and not any(
            o["cost"] <= row["cost"] and o["total"] >= row["total"]
            and (o["cost"], o["total"]) != (row["cost"], row["total"]) for o in complete)
    return rows


def results_page(ledger, prices, stages=()):
    def show(value, pattern="{:.1f}"):
        return "—" if value is None else pattern.format(value)

    def percent(value):
        return "—" if value is None else f"{value:.0%}"

    head = ("Configuration", "Réussites", "Conformité", "Gros œuvre", "Détails", "Règles de jeu",
            "Essais notés", "Ressemblance", "Finition", "Coût ($)", "Tokens", "Script conservé",
            "Échecs ($)", "Pannes et arrêts ($)", "Durée (min)", "Aperçus", "Triangles", "Délais dépassés")
    body = ""
    for r in results(ledger, prices, stages):
        cells = (("★ " if r["efficient"] else "") + html.escape(r["label"]), f"{r['success']}/{r['finished']}",
                 *(percent(r[k]) for k in SCORES), f"{r['rated']}/{r['runs']}", show(r["resemblance"]),
                 show(r["finish"]), show(r["cost"], "{:.3f}"), show(r["tokens"], "{:,.0f}"), percent(r["retained"]),
                 show(r["failed_cost"], "{:.3f}"), show(r["wasted"], "{:.3f}"),
                 show(r["duration"] and r["duration"] / 60), show(r["previews"]),
                 show(r["triangles"], "{:,.0f}"), r["timeouts"])
        body += "<tr>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>"
    table = "<table><tr>" + "".join(f"<th>{h}</th>" for h in head) + f"</tr>{body}</table>"
    legend = "<p>★ : aucune configuration complète n'est à la fois moins chère et plus conforme. ★ ne tient pas compte de l'apparence : voir les colonnes Ressemblance et Finition.</p>"
    return _page("Résultats", legend + table + '<p><a href="/">Retour à la notation</a></p>')


def serve(db_path, prices, port, stages=()):
    class Handler(BaseHTTPRequestHandler):
        def send(self, status, body, kind="text/html; charset=utf-8", headers=()):
            self.send_response(status)
            self.send_header("Content-Type", kind)
            for header in headers:
                self.send_header(*header)
            self.end_headers()
            self.wfile.write(body)

        def local(self):
            """Refuse les requêtes venues d'un autre site (DNS rebinding, formulaire tiers)."""
            hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
            origin = self.headers.get("Origin")
            return self.headers.get("Host") in hosts and (origin is None or urlparse(origin).netloc in hosts)

        def do_GET(self):
            if not self.local():
                return self.send(403, b"")
            path = urlparse(self.path).path
            ledger = Ledger(db_path)
            try:
                if path == "/":
                    return self.send(200, rating_page(ledger).encode())
                if path == "/results":
                    return self.send(200, results_page(ledger, prices, stages).encode())
                parts = path.split("/")
                done = _done(ledger)
                if len(parts) == 4 and parts[1] == "img" and parts[2] in done:
                    image = Path(done[parts[2]]["dir"]) / "render" / Path(parts[3]).name
                    if image.is_file():
                        return self.send(200, image.read_bytes(), "image/png")
                return self.send(404, b"")
            finally:
                ledger.close()

        def do_POST(self):
            if not self.local() or self.path != "/rate":
                return self.send(403, b"")
            form = parse_qs(self.rfile.read(int(self.headers.get("Content-Length", 0))).decode())
            ledger = Ledger(db_path)
            try:
                ledger.rate(form["id"][0], *(int(form[k][0]) for k, _ in CRITERIA))
            except (KeyError, ValueError):
                return self.send(400, b"")
            finally:
                ledger.close()
            self.send(303, b"", headers=[("Location", "/")])

        def log_message(self, *args):
            pass

    print(f"Galerie : http://127.0.0.1:{port}  (Ctrl-C pour quitter)")
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
