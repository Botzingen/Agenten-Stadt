"""Berichte als GitHub-Issues: Du antwortest per Kommentar (auch in der GitHub-App am Handy).

Sicherheit: Es zählen NUR Kommentare vom Besitzer des Projekts. Das Projekt ist öffentlich –
fremde Kommentare werden ignoriert, damit niemand deiner Stadt Befehle geben kann.
"""
import os

import requests

API = "https://api.github.com"
LABEL = "ideenbericht"


def verfuegbar():
    return bool(os.environ.get("GITHUB_TOKEN") and os.environ.get("GITHUB_REPOSITORY"))


def _h():
    return {
        "Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }


def _repo():
    return os.environ["GITHUB_REPOSITORY"]


def _besitzer():
    return (os.environ.get("GITHUB_REPOSITORY_OWNER") or _repo().split("/")[0]).lower()


def offene_berichte():
    r = requests.get(f"{API}/repos/{_repo()}/issues", headers=_h(),
                     params={"labels": LABEL, "state": "open", "per_page": 20}, timeout=30)
    r.raise_for_status()
    return [i for i in r.json() if "pull_request" not in i]


def antworten_des_besitzers(issue_nummer):
    r = requests.get(f"{API}/repos/{_repo()}/issues/{issue_nummer}/comments", headers=_h(),
                     params={"per_page": 100}, timeout=30)
    r.raise_for_status()
    return [
        {"text": c["body"], "datum": c["created_at"][:10]}
        for c in r.json()
        if (c.get("user") or {}).get("login", "").lower() == _besitzer()
        and c.get("author_association") == "OWNER"
    ]


def bericht_anlegen(titel, text):
    r = requests.post(f"{API}/repos/{_repo()}/issues", headers=_h(),
                      json={"title": titel, "body": text, "labels": [LABEL]}, timeout=30)
    r.raise_for_status()
    return r.json()["html_url"], r.json()["number"]


def abschliessen(issue_nummer, kommentar):
    requests.post(f"{API}/repos/{_repo()}/issues/{issue_nummer}/comments", headers=_h(),
                  json={"body": kommentar}, timeout=30).raise_for_status()
    requests.patch(f"{API}/repos/{_repo()}/issues/{issue_nummer}", headers=_h(),
                   json={"state": "closed"}, timeout=30).raise_for_status()


# ---------- allgemeine Helfer (z. B. für die Rückfragen des Finanzchefs) ----------
def offenes_issue(label):
    r = requests.get(f"{API}/repos/{_repo()}/issues", headers=_h(),
                     params={"labels": label, "state": "open", "per_page": 5}, timeout=30)
    r.raise_for_status()
    treffer = [i for i in r.json() if "pull_request" not in i]
    return treffer[0] if treffer else None


def issue_anlegen(titel, text, label):
    r = requests.post(f"{API}/repos/{_repo()}/issues", headers=_h(),
                      json={"title": titel, "body": text, "labels": [label]}, timeout=30)
    r.raise_for_status()
    return r.json()


def text_aendern(nummer, text):
    requests.patch(f"{API}/repos/{_repo()}/issues/{nummer}", headers=_h(),
                   json={"body": text}, timeout=30).raise_for_status()


def kommentare_besitzer(nummer, nach_id=0):
    """Kommentare des Besitzers, die neuer sind als nach_id (älteste zuerst)."""
    r = requests.get(f"{API}/repos/{_repo()}/issues/{nummer}/comments", headers=_h(),
                     params={"per_page": 100}, timeout=30)
    r.raise_for_status()
    return [
        {"id": c["id"], "text": c["body"], "datum": c["created_at"][:10]}
        for c in r.json()
        if c["id"] > nach_id
        and (c.get("user") or {}).get("login", "").lower() == _besitzer()
        and c.get("author_association") == "OWNER"
    ]


def kommentieren(nummer, text):
    requests.post(f"{API}/repos/{_repo()}/issues/{nummer}/comments", headers=_h(),
                  json={"body": text}, timeout=30).raise_for_status()
