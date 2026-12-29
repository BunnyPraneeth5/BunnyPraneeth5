"""Fill the project list in README.md from repos tagged "featured".

To add a project: give the repo a description and the topic "featured".
If the repo has a website set, a "see it live" link is added.
Newest repo first, at most MAX_PROJECTS. If anything goes wrong, README.md is left as it was.
"""
import html
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

TOPIC = "featured"
MAX_PROJECTS = 6
START, END = "<!-- projects:start -->", "<!-- projects:end -->"
README = Path(__file__).resolve().parents[2] / "README.md"


def fetch_repos(owner, token):
    repos, page = [], 1
    while True:
        request = urllib.request.Request(
            f"https://api.github.com/users/{owner}/repos?per_page=100&page={page}",
            headers={"Accept": "application/vnd.github+json", "User-Agent": "readme-projects"}
            | ({"Authorization": f"Bearer {token}"} if token else {}),
        )
        with urllib.request.urlopen(request, timeout=30) as response:
            batch = json.load(response)
        repos += batch
        if len(batch) < 100:
            return repos
        page += 1


def display_name(repo_name):
    """kurnool-chaos -> Kurnool Chaos, SOC-Copilot -> SOC Copilot, termfps -> termfps"""
    words = re.split(r"[-_]+", repo_name)
    if len(words) == 1:
        return repo_name
    return " ".join(w if any(c.isupper() for c in w) else w.capitalize() for w in words)


def plain(text):
    """Collapse whitespace and escape anything Markdown or HTML would act on."""
    text = html.escape(" ".join(text.split()), quote=False)
    return re.sub(r"([\\`*_\[\]|~])", r"\\\1", text)


def entry(repo):
    line = f"**[{plain(display_name(repo['name']))}]({repo['html_url']})**"
    site = (repo.get("homepage") or "").strip()
    if re.fullmatch(r"https?://[^\s()<>\"]+", site) and not site.startswith("https://github.com/"):
        line += f" &nbsp;·&nbsp; [see it live]({site})"
    return f"{line}<br>\n{plain(repo['description'])}"


def choose(repos):
    chosen = []
    for repo in sorted(repos, key=lambda r: r["created_at"], reverse=True):
        if TOPIC not in repo.get("topics", []) or repo["private"] or repo["archived"]:
            continue
        if not (repo.get("description") or "").strip():
            print(f"::warning::{repo['name']} is tagged '{TOPIC}' but has no description, so it was left out.")
            continue
        chosen.append(repo)
    return chosen[:MAX_PROJECTS]


def rebuild(readme, chosen):
    if readme.count(START) != 1 or readme.count(END) != 1 or readme.index(START) > readme.index(END):
        raise ValueError(f"README.md needs exactly one {START} followed by one {END}")
    before, rest = readme.split(START)
    after = rest.split(END)[1]
    return f"{before}{START}\n" + "\n\n".join(map(entry, chosen)) + f"\n{END}{after}"


def main():
    chosen = choose(fetch_repos(os.environ["OWNER"], os.environ.get("GITHUB_TOKEN")))
    if not chosen:
        print(f"::warning::No repos are ready to list (topic '{TOPIC}' plus a description). README.md was not changed.")
        return
    old = README.read_text(encoding="utf-8")
    new = rebuild(old, chosen)
    if new == old:
        print("Already up to date.")
        return
    README.write_text(new, encoding="utf-8", newline="\n")
    print("Updated:", ", ".join(r["name"] for r in chosen))


if __name__ == "__main__":
    sys.exit(main())
