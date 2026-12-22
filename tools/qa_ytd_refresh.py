"""Pull the year-to-date customer-reported Jira records for MONARCH and IQUOTE and print the headline counts.

Writes one TSV per product to charts\\qa_ytd\\ and prints a summary. It does not publish anything:
the Confluence YTD pages are updated from this summary (see schedules\\qa-ytd-refresh-weekly\\SKILL.md).

Environment (never stored in files):
  ATLASSIAN_EMAIL, ATLASSIAN_API_TOKEN   Atlassian account email and API token

Usage:
  python -X utf8 tools\\qa_ytd_refresh.py
"""
import base64
import collections
import datetime
import json
import os
import pathlib
import sys
import urllib.request

SITE = "https://caisoftware.atlassian.net"
START = "2026-01-01"
CUSTOMER = ('("Salesforce Case Number[Short text]" IS NOT EMPTY OR '
            '"Salesforce Case Number(EFI_Legacy_Case_Number)[Short text]" IS NOT EMPTY OR '
            '"CRM_Case Count" > 0)')
PROJECTS = {
    "MONARCH": ["Bug", "Service Request", "Design Flaw", "Custom Programming Request"],
    "IQUOTE": ["Bug", "Service Request", "Design Flaw"],
}
FIELDS = ["summary", "issuetype", "status", "priority", "created", "resolution", "components"]
OUT_DIR = pathlib.Path(__file__).resolve().parent.parent / "charts" / "qa_ytd"


def auth_header():
    email = os.environ.get("ATLASSIAN_EMAIL")
    token = os.environ.get("ATLASSIAN_API_TOKEN")
    if not email or not token:
        sys.exit("Set ATLASSIAN_EMAIL and ATLASSIAN_API_TOKEN in the environment first.")
    return "Basic " + base64.b64encode(f"{email}:{token}".encode()).decode()


def search(jql):
    """All issues for a JQL query, following nextPageToken."""
    out, token = [], None
    while True:
        body = {"jql": jql, "fields": FIELDS, "maxResults": 100}
        if token:
            body["nextPageToken"] = token
        req = urllib.request.Request(
            SITE + "/rest/api/3/search/jql", data=json.dumps(body).encode(), method="POST",
            headers={"Authorization": auth_header(), "Accept": "application/json",
                     "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=120) as resp:
            r = json.loads(resp.read().decode("utf-8"))
        out.extend(r.get("issues", []))
        token = r.get("nextPageToken")
        if not token or r.get("isLast"):
            return out


def row(issue):
    f = issue["fields"]
    comps = ";".join(c["name"] for c in f.get("components", []))
    return [
        issue["key"].split("-")[0],
        issue["key"],
        f["issuetype"]["name"],
        f["status"]["name"],
        f["priority"]["name"] if f.get("priority") else "",
        f["created"][:10],
        f["resolution"]["name"] if f.get("resolution") else "",
        comps,
        f["summary"].replace("\t", " ").replace("\n", " "),
        f["status"]["statusCategory"]["key"],  # "done" when the workflow status is a closed state
    ]


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    today = datetime.date.today().isoformat()
    all_rows = []
    for project, types in PROJECTS.items():
        jql = (f'project = {project} AND created >= "{START}" AND issuetype in ('
               + ", ".join(f'"{t}"' for t in types) + f") AND {CUSTOMER} ORDER BY created DESC")
        issues = search(jql)
        rows = [row(i) for i in issues]
        all_rows.extend(rows)
        path = OUT_DIR / f"{project}_ytd_{today}.tsv"
        path.write_text("\n".join("\t".join(r) for r in rows) + "\n", encoding="utf-8")
        print(f"== {project}: {len(rows)} records -> {path}")
        print("  types:", dict(collections.Counter(r[2] for r in rows)))
        print("  status:", dict(collections.Counter(r[3] for r in rows).most_common()))
        print("  priority:", dict(collections.Counter(r[4] for r in rows)))
        not_closed = [r for r in rows if r[9] != "done"]
        print(f"  not closed (status category not done): {len(not_closed)}")
        print("  created by month:", dict(sorted(collections.Counter(r[5][:7] for r in rows).items())))
        print("  data-correction titles:", sum(1 for r in rows if "data correction" in r[8].lower()))
        print("  test titles:", sum(1 for r in rows if " test" in r[8].lower()))
        print("  placeholder component:", sum(1 for r in rows if "Component" in r[7].split(";")))
        print("  no component:", sum(1 for r in rows if not r[7]))
    print(f"== total: {len(all_rows)} records")


if __name__ == "__main__":
    main()
