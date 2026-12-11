#!/usr/bin/env python3
"""Met à jour data/data.json du site et pousse sur GitHub.

Utilisation (par l'agent Hermes) :

  python3 update_site.py job  --title "Stage data analyst" --company "Acme" \
        --url https://... --location Paris --type stage --source LinkedIn --note "Match 85%"
  python3 update_site.py sent --company "Acme" --job-title "Stage data analyst" \
        --subject "Candidature stage" --summary "Mail + CV envoyés" --url https://...
  python3 update_site.py status --url https://... --status interview
  python3 update_site.py run  --found 12 --sent 3 --summary "3 candidatures envoyées"
  python3 update_site.py push            # commit + push seulement

Ajoute --no-push pour ne pas pousser (utile pour enchaîner plusieurs ajouts,
puis finir par un seul `push`).
Statuts : new, applied, replied, interview, rejected
"""
import argparse, json, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "data.json"
STATUSES = {"new", "applied", "replied", "interview", "rejected"}


def now():
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def load():
    try:
        d = json.loads(DATA.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        d = {}
    for k in ("jobs", "sent", "runs"):
        d.setdefault(k, [])
    return d


def save(d):
    d["updated"] = now()
    DATA.parent.mkdir(exist_ok=True)
    tmp = DATA.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(DATA)


def git(*args):
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True)


def push():
    git("add", "-A")
    if git("diff", "--cached", "--quiet").returncode == 0:
        print("Rien à pousser.")
        return 0
    c = git("commit", "-m", f"MAJ agent {now()}")
    if c.returncode:
        print(c.stderr, file=sys.stderr)
        return 1
    git("pull", "--rebase", "--autostash")
    p = git("push")
    if p.returncode:
        print(p.stderr, file=sys.stderr)
        return 1
    print("Site mis à jour.")
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-push", action="store_true")
    sub = ap.add_subparsers(dest="cmd", required=True)

    j = sub.add_parser("job")
    j.add_argument("--title", required=True)
    j.add_argument("--company", required=True)
    j.add_argument("--url", default="")
    j.add_argument("--location", default="")
    j.add_argument("--type", choices=["stage", "emploi"], default="")
    j.add_argument("--source", default="")
    j.add_argument("--note", default="")
    j.add_argument("--status", choices=sorted(STATUSES), default="new")

    s = sub.add_parser("sent")
    s.add_argument("--company", required=True)
    s.add_argument("--job-title", default="")
    s.add_argument("--subject", default="")
    s.add_argument("--summary", default="")
    s.add_argument("--url", default="")

    st = sub.add_parser("status")
    st.add_argument("--url", required=True)
    st.add_argument("--status", required=True, choices=sorted(STATUSES))
    st.add_argument("--note", default="")

    r = sub.add_parser("run")
    r.add_argument("--found", type=int, default=0)
    r.add_argument("--sent", type=int, default=0)
    r.add_argument("--summary", default="")

    sub.add_parser("push")

    a = ap.parse_args()
    if a.cmd == "push":
        return push()

    d = load()
    if a.cmd == "job":
        known = {x.get("url") for x in d["jobs"] if x.get("url")}
        if a.url and a.url in known:
            print("Offre déjà connue, ignorée.")
            return 0
        d["jobs"].append({"title": a.title, "company": a.company, "url": a.url,
                          "location": a.location, "type": a.type, "source": a.source,
                          "note": a.note, "status": a.status, "found_at": now()})
    elif a.cmd == "sent":
        d["sent"].append({"company": a.company, "job_title": a.job_title,
                          "subject": a.subject, "summary": a.summary,
                          "url": a.url, "sent_at": now()})
        for x in d["jobs"]:
            if a.url and x.get("url") == a.url and x.get("status") == "new":
                x["status"] = "applied"
    elif a.cmd == "status":
        hit = [x for x in d["jobs"] if x.get("url") == a.url]
        if not hit:
            print("URL introuvable.", file=sys.stderr)
            return 1
        for x in hit:
            x["status"] = a.status
            if a.note:
                x["note"] = a.note
    elif a.cmd == "run":
        d["runs"].append({"at": now(), "found": a.found, "sent": a.sent, "summary": a.summary})

    save(d)
    print("Données enregistrées.")
    return 0 if a.no_push else push()


if __name__ == "__main__":
    sys.exit(main())
