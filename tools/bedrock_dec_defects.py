"""Rebuild the 'Bedrock Defects Closed - December 2026' Confluence page.

For each day from 1 Dec 2026 to today it counts Bedrock defects (label Bedrock, type Bug, statusCategory Done)
per Jira project, by resolution date.

A defect counts as FIXED when it first reached a Done status (Closed or Ready for Integration) from a testing
status: Acceptance Testing, Ready for QA or Ready for Integration. Defects that reached Done from Open, Blocked,
In Progress or TRIAGE REQUIRED are closed without a fix and are shown in the "No-fix closed" column, not counted.

The person credited is the one who moved the defect into Done (from the Jira changelog). Where Jira Automation
made that move, the person who set the issue to Done just before it is credited. Each name links to a Jira
search for that person's fixed defects that day.

Run once a weekday at 11:00 (see the scheduled task). Environment variables:
  ATLASSIAN_EMAIL, ATLASSIAN_API_TOKEN   Atlassian account email and API token
  BEDROCK_DEC_PAGE_ID                    optional, default 3181248538
Usage:  python -X utf8 tools/bedrock_dec_defects.py [--dry-run]   (--dry-run prints the HTML, does not publish)
"""
import argparse
import base64
import collections
import datetime
import html
import json
import os
import urllib.parse
import urllib.request

BASE = "https://caisoftware.atlassian.net"
PAGE_ID_DEFAULT = "3181248538"
START = datetime.date(2026, 12, 1)
PROJECTS = [("Monarch", "MONARCH"), ("iQuote", "IQUOTE")]
DONE_STATUSES = {"Closed", "Ready for Integration"}
FIX_FROM_STATUSES = {"Acceptance Testing", "Ready for QA", "Ready for Integration"}
AUTOMATION = {"Automation for Jira"}
DEFECT_BASE = 'labels = "Bedrock" and type = Bug and statusCategory = Done'


def auth_header():
    email, token = os.environ["ATLASSIAN_EMAIL"], os.environ["ATLASSIAN_API_TOKEN"]
    return "Basic " + base64.b64encode(f"{email}:{token}".encode()).decode()


def api(method, path, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method, headers={
        "Authorization": auth_header(), "Accept": "application/json", "Content-Type": "application/json"})
    with urllib.request.urlopen(req) as r:
        return json.load(r)


def search(jql):
    """All issues for a JQL query, with changelog."""
    issues, token = [], None
    while True:
        params = {"jql": jql, "fields": "summary,resolutiondate,project,status,labels",
                  "expand": "changelog", "maxResults": 100}
        if token:
            params["nextPageToken"] = token
        data = api("GET", "/rest/api/3/search/jql?" + urllib.parse.urlencode(params))  # fields include labels
        issues += data.get("issues", [])
        token = data.get("nextPageToken")
        if not token or data.get("isLast"):
            break
    return issues


def done_moves(issue):
    """Status changes into a Done status, oldest first: (author, created, to, from)."""
    moves = []
    for h in sorted(issue["changelog"]["histories"], key=lambda h: h["created"]):
        for it in h["items"]:
            if it.get("field") == "status" and it.get("toString") in DONE_STATUSES:
                moves.append((h["author"]["displayName"], h["created"], it["toString"], it.get("fromString")))
    return moves


def is_fixed(issue):
    moves = done_moves(issue)
    return bool(moves) and moves[0][3] in FIX_FROM_STATUSES


def actor_for_done(issue):
    """(name, moved-at, to-status) of the person credited with the fix.

    The credit goes to the person who passed the defect (the first Done move, from a testing status, e.g.
    Acceptance Testing -> Ready for Integration). If someone else later closed it, the closer is not credited.
    Automation passes fall back to the closing logic below.
    """
    moves = done_moves(issue)
    if not moves:
        return None
    first = moves[0]
    if first[0] not in AUTOMATION and first[3] in FIX_FROM_STATUSES:
        return first[:3]
    last = moves[-1]
    if last[0] not in AUTOMATION:
        return last[:3]
    human = [m for m in moves[:-1] if m[0] not in AUTOMATION]
    if human:
        return human[-1][:3]
    # Automation moved it and no earlier Done move by a person: credit the last human status change before it.
    cands = []
    for h in sorted(issue["changelog"]["histories"], key=lambda h: h["created"]):
        if h["created"] > last[1]:
            break
        if h["author"]["displayName"] in AUTOMATION:
            continue
        for it in h["items"]:
            if it.get("field") == "status":
                cands.append((h["author"]["displayName"], h["created"], it.get("toString")))
    return cands[-1] if cands else last[:3]


_TEST_CACHE = {}


def test_jiras(key):
    """Bedrock-Test test JIRAs whose summary starts with the defect key, e.g. 'MONARCH-38107_SCE#1: ...'."""
    if key not in _TEST_CACHE:
        jql = 'text ~ "' + key + '" and labels in (Bedrock-Test)'
        r = api("GET", "/rest/api/3/search/jql?" + urllib.parse.urlencode({"jql": jql, "fields": "summary"}))
        _TEST_CACHE[key] = sorted(i["key"] for i in r.get("issues", [])
                                  if i["fields"]["summary"].startswith(key + "_"))
    return _TEST_CACHE[key]


def is_not_automatable(labels):
    return "NotAutomatable" in labels or any(lb.startswith("NoAuto") for lb in labels)


def window_clause(day, today):
    if day == today:
        return "resolutiondate >= startOfDay()"
    nxt = day + datetime.timedelta(days=1)
    return f'resolutiondate >= "{day.isoformat()}" and resolutiondate < "{nxt.isoformat()}"'


def jira_url(jql):
    return "https://caisoftware.atlassian.net/issues/?jql=" + urllib.parse.quote(jql)


def gather(today):
    """{day: {'Monarch': {...}, 'iQuote': {...}, 'auto': {...}}}"""
    out = {}
    day = START
    while day <= today:
        out[day] = {}
        for product, project in PROJECTS:
            jql = f'{DEFECT_BASE} and {window_clause(day, today)} and project = {project}'
            issues = search(jql)
            fixed = [i for i in issues if is_fixed(i)]
            people = collections.defaultdict(list)
            for iss in fixed:
                a = actor_for_done(iss)
                people[a[0] if a else "Unknown"].append(iss["key"])
            nofix_keys = [i["key"] for i in issues if not is_fixed(i)]
            out[day][product] = {"count": len(fixed), "nofix": len(nofix_keys), "nofix_keys": nofix_keys,
                                 "fixed_keys": [i["key"] for i in fixed],
                                 "fixed_labels": {i["key"]: i["fields"].get("labels", []) for i in fixed},
                                 "people": dict(people), "url": jira_url(jql)}
        auto_jql = f'{DEFECT_BASE} and {window_clause(day, today)} and labels = Automated'
        auto_fixed = [i for i in search(auto_jql) if is_fixed(i)]
        out[day]["auto"] = {"count": len(auto_fixed), "url": jira_url(auto_jql),
                            "keys": [i["key"] for i in auto_fixed]}
        auto_keys = {i["key"] for i in auto_fixed}
        out[day]["notauto_keys"] = [k for product, _ in PROJECTS for k in out[day][product]["fixed_keys"]
                                    if k not in auto_keys]
        labels = {}
        for product, _ in PROJECTS:
            labels.update(out[day][product]["fixed_labels"])
        out[day]["test_keys"] = {k: test_jiras(k) for k in out[day]["notauto_keys"]}
        out[day]["not_automatable"] = [k for k in out[day]["notauto_keys"]
                                       if is_not_automatable(labels.get(k, []))]
        out[day]["auto_people"] = {}
        for product, project in PROJECTS:
            people = collections.defaultdict(list)
            for iss in auto_fixed:
                if iss["fields"]["project"]["key"] != project:
                    continue
                a = actor_for_done(iss)
                people[a[0] if a else "Unknown"].append(iss["key"])
            out[day]["auto_people"][product] = dict(people)
        day += datetime.timedelta(days=1)
    return out


def jira_link(keys):
    return jira_url("key in (" + ",".join(sorted(keys)) + ")")


def value_cell(keys, value):
    if not keys:
        return f"<td><p>{value}</p></td>"
    return f'<td><p><a href="{html.escape(jira_link(keys))}">{value}</a></p></td>'


def total_cell(keys, value):
    if not keys:
        return f"<th><p>{value}</p></th>"
    return f'<th><p><a href="{html.escape(jira_link(keys))}">{value}</a></p></th>'


def nofix_cell(keys):
    if not keys:
        return "<td><p>0</p></td>"
    return f'<td><p><a href="{html.escape(jira_link(keys))}">{len(keys)}</a></p></td>'


def people_cell(people):
    if not people:
        return "<p>No fixed defects</p>"
    parts = []
    for name in sorted(people, key=str.casefold):
        keys = people[name]
        parts.append(f'<p><a href="{html.escape(jira_link(keys))}">{html.escape(name)} ({len(keys)})</a></p>')
    return "".join(parts)


def person_totals(data):
    """{name: {'Monarch': n, 'iQuote': n, 'Monarch_auto': n, 'iQuote_auto': n}} from 1 Dec to the last day in data.
    Counts are fixed defects, and fixed defects that also carry the label Automated (the *_auto keys)."""
    tot = {}
    keys_all = ["Monarch", "iQuote", "Monarch_auto", "iQuote_auto"]
    for day in data:
        for product in ("Monarch", "iQuote"):
            for name, keys in data[day][product]["people"].items():
                tot.setdefault(name, dict.fromkeys(keys_all, 0))[product] += len(keys)
            for name, keys in data[day]["auto_people"][product].items():
                tot.setdefault(name, dict.fromkeys(keys_all, 0))[product + "_auto"] += len(keys)
    return tot


PRODUCT_COLOR = {"Monarch": "#2563eb", "iQuote": "#f59e0b"}


def chart_by_person(data, path, product):
    """Horizontal bar chart, one bar per person, fixed defects for one product."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    tot = person_totals(data)
    names = [n for n in tot if tot[n][product] or tot[n][product + "_auto"]]
    names.sort(key=lambda n: (tot[n][product], tot[n][product + "_auto"]), reverse=True)
    fixed = [tot[n][product] for n in names]
    auto = [tot[n][product + "_auto"] for n in names]
    x = list(range(len(names)))
    w = 0.38
    fig, ax = plt.subplots(figsize=(10, 5.5), dpi=120)  # same size for every product so the page shows them equally
    ax.bar([i - w / 2 for i in x], fixed, width=w, color=PRODUCT_COLOR[product], label="Fixed closed")
    ax.bar([i + w / 2 for i in x], auto, width=w, color="#16a34a", label="Automated")
    for i in x:
        ax.text(i - w / 2, fixed[i] + 0.15, str(fixed[i]), ha="center", va="bottom", fontsize=9)
        ax.text(i + w / 2, auto[i] + 0.15, str(auto[i]), ha="center", va="bottom", fontsize=9)
    ax.set_xticks(x)
    ax.set_xticklabels(names, rotation=30, ha="right")
    ax.set_ylabel("Defects")
    ax.set_title(f"{product}: fixed Bedrock defects and automated, by person, 1 Dec 2026 to today")
    ax.set_facecolor("white")
    ax.grid(axis="y", color="#e5e7eb")
    ax.set_axisbelow(True)
    ax.set_ylim(0, max(fixed + auto + [0]) + 1.5)
    ax.legend(loc="upper right")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, facecolor="white")
    plt.close(fig)
    return path


def person_table_html(data, product):
    """Per-person table (A-Z) for one product: fixed closed, automated, not automated, no test cases.
    Every count links to the Jira issues behind it."""
    fixed_by, auto_by = collections.defaultdict(list), collections.defaultdict(list)
    test_map = {}
    for day in data:
        for name, keys in data[day][product]["people"].items():
            fixed_by[name] += keys
        for name, keys in data[day]["auto_people"][product].items():
            auto_by[name] += keys
        test_map.update(data[day]["test_keys"])
    names = sorted((n for n in fixed_by if fixed_by[n] or auto_by[n]), key=str.casefold)
    rows, allf, alla, alln, allt = [], [], [], [], []
    for n in names:
        fixed = fixed_by[n]
        auto = auto_by[n]
        notauto = [k for k in fixed if k not in set(auto)]
        notest = [k for k in notauto if not test_map.get(k)]
        allf += fixed
        alla += auto
        alln += notauto
        allt += notest
        rows.append(f"<tr><td><p>{html.escape(n)}</p></td>"
                    + value_cell(fixed, len(fixed)) + value_cell(auto, len(auto))
                    + value_cell(notauto, len(notauto)) + value_cell(notest, len(notest)) + "</tr>")
    return ("<table><thead><tr><th><p>Person</p></th><th><p>Fixed closed</p></th><th><p>Automated</p></th>"
            "<th><p>Not automated</p></th><th><p>No Test JIRA Created</p></th></tr></thead><tbody>" + "".join(rows)
            + "<tr><th><p>Total</p></th>" + total_cell(allf, len(allf)) + total_cell(alla, len(alla))
            + total_cell(alln, len(alln)) + total_cell(allt, len(allt)) + "</tr></tbody></table>")


def build_html(data, today, chart_names=None):
    chart_names = chart_names or {}
    rows = []
    totals = {"Monarch": 0, "iQuote": 0, "auto": 0, "notauto": 0, "tests": 0, "na": 0, "nofix": 0}
    keys = {"Monarch": [], "iQuote": [], "auto": [], "notauto": [], "tests": [], "tests_def": [], "na": [],
            "nofix": []}
    for day in sorted(data, reverse=True):
        m, q, a = data[day]["Monarch"], data[day]["iQuote"], data[day]["auto"]
        totals["Monarch"] += m["count"]
        totals["iQuote"] += q["count"]
        totals["auto"] += a["count"]
        totals["notauto"] += len(data[day]["notauto_keys"])
        totals["nofix"] += m["nofix"] + q["nofix"]
        keys["Monarch"] += m["fixed_keys"]
        keys["iQuote"] += q["fixed_keys"]
        keys["auto"] += a["keys"]
        keys["notauto"] += data[day]["notauto_keys"]
        keys["nofix"] += m["nofix_keys"] + q["nofix_keys"]
        notauto_html = nofix_cell(data[day]["notauto_keys"])
        tests_def = [k for k in data[day]["notauto_keys"] if data[day]["test_keys"][k]]
        tests = [t for k in tests_def for t in data[day]["test_keys"][k]]
        na = data[day]["not_automatable"]
        totals["tests"] += len(tests_def)
        totals["na"] += len(na)
        keys["tests"] += tests
        keys["tests_def"] += tests_def
        keys["na"] += na
        tests_html = value_cell(tests, len(tests_def))
        na_html = value_cell(na, len(na))
        label = day.strftime("%a %d %b %Y").replace(" 0", " ")
        if day == today:
            label += " (today)"
        nofix_html = nofix_cell(m["nofix_keys"] + q["nofix_keys"])
        rows.append(
            "<tr>"
            f"<td><p>{html.escape(label)}</p></td>"
            f'<td><p><a href="{html.escape(m["url"])}">{m["count"]}</a></p></td>'
            f'<td><p><a href="{html.escape(q["url"])}">{q["count"]}</a></p></td>'
            f"<td><p>{m['count'] + q['count']}</p></td>"
            f'<td><p><a href="{html.escape(a["url"])}">{a["count"]}</a></p></td>'
            f"{notauto_html}"
            f"{tests_html}"
            f"{na_html}"
            f"{nofix_html}"
            f"<td>{people_cell(m['people'])}</td>"
            f"<td>{people_cell(q['people'])}</td>"
            "</tr>")
    total = totals["Monarch"] + totals["iQuote"]
    return (
        "<p>Daily count of Bedrock defects (label <code>Bedrock</code>, type Bug) that were fixed and reached a Done "
        "status (Closed or Ready for Integration), by Jira project. A defect counts as fixed when it reached Done "
        "from Acceptance Testing, Ready for QA or Ready for Integration. Defects closed straight from Open, Blocked, "
        "In Progress or TRIAGE REQUIRED are shown as <strong>No-fix closed</strong> and are not counted. Counts use "
        "the resolution date. Latest day is listed first. <strong>Automated</strong> counts the fixed "
        "defects that also carry the label Automated. Each name links to the Jira search for that person's fixed "
        "defects that day. <strong>Test JIRA Created</strong> counts the not-automated defects of that day that have a "
        "Bedrock-Test test JIRA whose summary starts with the defect key; the link opens those test JIRAs. "
        "<strong>Not Automatable</strong> counts not-automated defects labelled NotAutomatable or NoAuto_*.</p>"
        "<table><thead><tr><th><p>Date</p></th><th><p>Monarch</p></th><th><p>iQuote</p></th><th><p>Total</p></th>"
        "<th><p>Automated</p></th><th><p>Not automated</p></th><th><p>Test JIRA Created</p></th>"
        "<th><p>Not Automatable</p></th><th><p>No-fix closed</p></th>"
        "<th><p>Monarch by person</p></th><th><p>iQuote by person</p></th></tr></thead><tbody>"
        + "".join(rows)
        + "<tr><th><p>Total</p></th>"
        + total_cell(keys["Monarch"], totals["Monarch"])
        + total_cell(keys["iQuote"], totals["iQuote"])
        + total_cell(keys["Monarch"] + keys["iQuote"], total)
        + total_cell(keys["auto"], totals["auto"])
        + total_cell(keys["notauto"], totals["notauto"])
        + total_cell(keys["tests"], totals["tests"])
        + total_cell(keys["na"], totals["na"])
        + total_cell(keys["nofix"], totals["nofix"])
        + "<th><p></p></th><th><p></p></th></tr></tbody></table>"
        + "".join(
            f'<h2>{product}: closed and automated by person, 1 Dec to today</h2>'
            f'<p><ac:image ac:width="900"><ri:attachment ri:filename="{html.escape(name)}" /></ac:image></p>'
            + person_table_html(data, product)
            for product, name in chart_names.items())
        + "<p>Notes: Per-person counts come from the Jira changelog: the person who moved each fixed defect to Done. "
        "Where Jira Automation made that move, the person who set the issue to Done just before it is counted. "
        "Zephyr PASS marks are not included. Last refreshed "
        f"{datetime.datetime.now():%d %b %Y %H:%M}; refreshed automatically at 11:00 on weekdays.</p>")


def publish(page_id, body):
    cur = api("GET", f"/wiki/api/v2/pages/{page_id}")
    payload = {"id": page_id, "status": "current", "title": cur["title"],
               "body": {"representation": "storage", "value": body},
               "version": {"number": cur["version"]["number"] + 1, "message": "Scheduled weekday refresh"}}
    res = api("PUT", f"/wiki/api/v2/pages/{page_id}", payload)
    return res["version"]["number"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    today = datetime.date.today()
    data = gather(today)
    page_id = os.environ.get("BEDROCK_DEC_PAGE_ID", PAGE_ID_DEFAULT)
    if args.dry_run:
        print(build_html(data, today))
        return
    import bedrock_charts  # tools/ folder, same as this script
    chart_names = {}
    for product, _ in PROJECTS:
        chart = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "charts",
                                              f"dec_closed_by_person_{product.lower()}.png"))
        chart_by_person(data, chart, product)
        bedrock_charts.upload(page_id, chart)
        chart_names[product] = os.path.basename(chart)
    body = build_html(data, today, chart_names=chart_names)
    version = publish(page_id, body)
    print(f"Published page {page_id} as version {version} for {today.isoformat()}")


if __name__ == "__main__":
    main()
