"""Build the whole Bedrock Test Automation page (text, tables and charts) from live Jira
counts and publish it to one Confluence page. Reuses the chart code in bedrock_charts.py.

Environment (never stored in files):
  ATLASSIAN_EMAIL, ATLASSIAN_API_TOKEN   Atlassian account email and API token
  BEDROCK_PAGE_ID                        optional, default 3161555046 (the Daily Snapshot page)

Usage:
  python bedrock_page.py --out charts               build, upload charts, publish the page
  python bedrock_page.py --out charts --dry-run     build and write page.html only, no upload or publish
"""
import argparse
import datetime
import html
import json
import os
import re
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bedrock_charts as bc  # noqa: E402

PAGE_ID_DEFAULT = "3161555046"
CHARTS_URL = None
FILTER_LINKS = {
    "Monarch": "filter%20in%20(68671%2C%2068696%2C%2068864)%20and%20labels%20in%20(Bedrock-Test)",
    "iQuote": "filter%20in%20(68690%2C%2068717)%20and%20labels%20in%20(Bedrock-Test)",
}
# Each plan week ends on its Sunday (weeks are Monday 00:00 to Sunday 23:59, IST).
WEEK_ENDS = {p: [(datetime.date.fromisoformat(s) + datetime.timedelta(days=6)).isoformat() for s in starts]
             for p, starts in bc.WEEK_STARTS.items()}
NEW_FROM = datetime.date(2026, 12, 1)  # test cases created on or after this day count as "new" (IST calendar days)
SEED_HISTORY = {
    "2026-11-30": {"Monarch Playwright": 3091, "Monarch TestComplete": 128, "iQuote Playwright": 1267,
                   "iQuote TestComplete": 146, "automated": 14},
}
SEED_NOTE = ("30 Nov: 70 Monarch test cases had no tool label. On 1 Dec, 69 were labelled TestComplete and 1 "
             "Playwright, which is why Monarch TestComplete rose from 128 to 197.")


def e(s):
    return html.escape(str(s), quote=False)


def n(x):
    return f"{x:,}"


def fmt_date(d, deadline=None):
    if d is None:
        return ""
    s = f"{d.day} {d:%b %Y}"
    if deadline and d > deadline:
        s += f" (after {deadline.day} {deadline:%b})"
    return s


def _cell(c, bold):
    """A cell is text, or a (text, url) tuple that becomes a link."""
    if isinstance(c, tuple):
        inner = f'<a href="{html.escape(c[1], quote=True)}">{e(c[0])}</a>'
        return f"<strong>{inner}</strong>" if bold else inner
    return f"<strong>{e(c)}</strong>" if bold and c != "" else e(c)


def table(headers, rows, bold_last=False):
    out = ["<table><tbody><tr>" + "".join(f"<th>{e(h)}</th>" for h in headers) + "</tr>"]
    for i, r in enumerate(rows):
        last = bold_last and i == len(rows) - 1
        cells = "".join(f"<td>{_cell(c, last)}</td>" for c in r)
        out.append(f"<tr>{cells}</tr>")
    out.append("</tbody></table>")
    return "".join(out)


def image(name, width=1375):
    return (f'<p><ac:image ac:align="center" ac:width="{width}"><ri:attachment ri:filename="{name}" />'
            f"</ac:image></p>")


def link(url, text):
    return f'<a href="{html.escape(url, quote=True)}">{e(text)}</a>'


MAX_KEYS = 300  # above this a week's link falls back to a JQL search instead of listing every key


def jql_url(jql):
    return bc.SITE + "/issues/?jql=" + urllib.parse.quote(jql, safe="")


def count_cell(count, jql):
    """A count that opens the matching Jira search (zero counts link too, so every number is clickable)."""
    return (n(count), jql_url(jql))


def keys_in(by_date, lo, hi):
    return [k for d, ks in by_date.items() if lo <= d <= hi for k in ks]


def keys_cell(count, keys, fallback_jql, flags):
    """A count that opens the exact issues (key in (...)); falls back to a JQL search when there are too many."""
    if not count:
        return n(count)
    if keys and len(keys) <= MAX_KEYS:
        return (n(count), jql_url("key in (" + ",".join(sorted(keys)) + ") ORDER BY key"))
    flags.append(True)
    return (n(count), jql_url(fallback_jql))


def blocking_bugs(base):
    """Distinct open Bug keys that a 'Blocks' link ties to this product's blocked in-scope test cases."""
    keys, token = set(), None
    while True:
        body = {"jql": f"{base} and labels = Blocked", "fields": ["issuelinks"], "maxResults": 100}
        if token:
            body["nextPageToken"] = token
        r = bc.api("POST", "/rest/api/3/search/jql", body)
        for issue in r.get("issues", []):
            for link_ in issue["fields"].get("issuelinks", []):
                if link_["type"]["name"] != "Blocks":
                    continue
                other = link_.get("outwardIssue") or link_.get("inwardIssue") or {}
                fields = other.get("fields") or {}
                if fields.get("issuetype", {}).get("name") != "Bug":
                    continue
                if fields.get("status", {}).get("statusCategory", {}).get("key") == "done":
                    continue  # a closed bug no longer blocks anything
                keys.add(other["key"])
        token = r.get("nextPageToken")
        if not token or r.get("isLast"):
            return sorted(keys)


def blocking_cell(keys):
    """Count of distinct blocking defects; links to those bugs in Jira."""
    return keys_cell(len(keys), keys, "issuetype = Bug AND labels = Bedrock-Test", [])


def gather():
    """Live counts per product."""
    data = {}
    for product, base in bc.BASES.items():
        c = {"total": bc.jira_count(base), "p1": bc.jira_count(f"{base} and priority = P1")}
        for tool in ("Playwright", "TestComplete"):
            c[tool] = bc.jira_count(f"{base} and labels = {tool}")
            c["auto_" + tool] = bc.jira_count(f"{base} and labels = Automated and labels = {tool}")
            c["blocked_" + tool] = bc.jira_count(f"{base} and labels = Blocked and labels = {tool}")
        c["blocked"] = bc.jira_count(f"{base} and labels = Blocked")
        # In scope split by creation date: "added" = created on or after NEW_FROM; the rest is "as of NEW_FROM"
        new_q = f' and created >= "{NEW_FROM.isoformat()}"'
        c["added"] = bc.jira_count(base + new_q)
        for tool in ("Playwright", "TestComplete"):
            c["added_" + tool] = bc.jira_count(f"{base} and labels = {tool}{new_q}")
        c["automated"] = bc.jira_count(f"{base} and labels = Automated")
        c["unlabelled"] = max(0, c["total"] - c["Playwright"] - c["TestComplete"])
        c["blocking"] = blocking_bugs(base)
        data[product] = c
    return data


def load_history(path):
    if os.path.exists(path):
        return json.load(open(path, encoding="utf-8"))
    return {"rows": dict(SEED_HISTORY), "note": SEED_NOTE}


def week_actual_remaining(product, wi, today, hist_rows, tool, live_remaining):
    """Remaining at the end of plan week wi, or the live value for the current week."""
    start = bc.WEEK_STARTS[product][wi]
    end = WEEK_ENDS[product][wi]
    today = today.isoformat()
    if today < start:
        return ""
    if today <= end:
        return n(live_remaining)
    key = f"{product} {tool}"
    rows = [d for d in hist_rows if d <= end and key in hist_rows[d]]
    return n(hist_rows[max(rows)][key]) if rows else ""


DEFECT_BASE = 'labels = "Bedrock-Test" and type = Bug'  # defects the team raised during test automation
PROJECT_KEYS = {"Monarch": "MONARCH", "iQuote": "IQUOTE"}  # Jira project per product (to split the defects)
MAX_DEFECT_ROWS = 25


def fetch_defects():
    out, token = [], None
    while True:
        body = {"jql": DEFECT_BASE + " ORDER BY created ASC", "maxResults": 100,
                "fields": ["summary", "priority", "status", "created", "updated", "resolutiondate", "assignee",
                           "labels", "project"]}
        if token:
            body["nextPageToken"] = token
        res = bc.api("POST", "/rest/api/3/search/jql", body)
        for i in res.get("issues", []):
            f = i["fields"]
            done = f["status"]["statusCategory"]["key"] == "done"
            resolved = (f.get("resolutiondate") or "")[:10]
            out.append(dict(key=i["key"], summary=f.get("summary") or "", project=f["project"]["key"],
                            priority=(f.get("priority") or {}).get("name") or "", status=f["status"]["name"],
                            done=done, owner=(f.get("assignee") or {}).get("displayName") or "Unassigned",
                            created=f["created"][:10], labels=f.get("labels", []),
                            closed=resolved or (f["updated"][:10] if done else "")))
        token = res.get("nextPageToken")
        if not token:
            break
    return out


def defect_jql(product=None, extra=""):
    return DEFECT_BASE + (f" and project = {PROJECT_KEYS[product]}" if product else "") + extra


def defect_section(defects, data, today, sec, a):
    """Defects found by automation: links, summary and by tool."""
    monday = today - datetime.timedelta(days=today.weekday())
    a(f"<h2>{sec}. Defects found by automation (live)</h2>")
    a("<p>Bugs raised during test automation: label <code>Bedrock-Test</code> and issue type Bug. Every number is a "
      "link that opens those defects in Jira.</p>")
    open_extra = " and statusCategory != Done ORDER BY priority, created"
    a("<p><strong>See the defects in Jira:</strong> " + " · ".join([
        link(jql_url(defect_jql(extra=" ORDER BY created DESC")), "All defects"),
        link(jql_url(defect_jql("Monarch", " ORDER BY created DESC")), "Monarch defects"),
        link(jql_url(defect_jql("iQuote", " ORDER BY created DESC")), "iQuote defects"),
        link(jql_url(defect_jql(extra=open_extra)), "Open defects"),
        link(jql_url(defect_jql(extra=" and statusCategory != Done and priority in (P1, P2) ORDER BY created")),
             "Open P1–P2"),
    ]) + "</p>")

    def items_of(product):
        return [d for d in defects if product is None or d["project"] == PROJECT_KEYS[product]]

    auto_by = {None: sum(c["automated"] for c in data.values())}
    auto_by.update({p: data[p]["automated"] for p in data})
    rows = []
    for label, product in (("All / Total", None), ("Monarch", "Monarch"), ("iQuote", "iQuote")):
        its = items_of(product)
        opn = [d for d in its if not d["done"]]
        p12 = [d for d in opn if d["priority"] in ("P1", "P2")]
        wk = [d for d in its if d["created"] >= monday.isoformat()]
        oldest = max(((today - datetime.date.fromisoformat(d["created"])).days for d in opn), default=None)
        per100 = f"{len(its) * 100 / auto_by[product]:.1f}" if auto_by[product] else "n/a"
        rows.append([label,
                     count_cell(len(its), defect_jql(product, " ORDER BY created DESC")),
                     count_cell(len(opn), defect_jql(product, open_extra)),
                     count_cell(len(its) - len(opn), defect_jql(product, " and statusCategory = Done ORDER BY created DESC")),
                     count_cell(len(p12), defect_jql(product, " and statusCategory != Done and priority in (P1, P2) ORDER BY created")),
                     count_cell(len(wk), defect_jql(product, f' and created >= "{monday.isoformat()}" ORDER BY created')),
                     per100])
    a(table(["Scope", "Found", "Open", "Closed", "Open P1–P2", "Found this week",
             "Found per 100 automated"], rows))

    a("<p>By tool (a bug takes the tool from its own label):</p>")
    rows = []
    for product in ("Monarch", "iQuote"):
        for tool, extra, test in (("Playwright", " and labels = Playwright", lambda d: "Playwright" in d["labels"]),
                                  ("TestComplete", " and labels = TestComplete", lambda d: "TestComplete" in d["labels"]),
                                  ("No tool label", " and labels not in (Playwright, TestComplete)",
                                   lambda d: not ({"Playwright", "TestComplete"} & set(d["labels"])))):
            its = [d for d in items_of(product) if test(d)]
            opn = [d for d in its if not d["done"]]
            rows.append([product, tool, count_cell(len(its), defect_jql(product, extra + " ORDER BY created DESC")),
                         count_cell(len(opn), defect_jql(product, extra + open_extra))])
    a(table(["Product", "Tool", "Found", "Open"], rows))

    return dict(found=len(defects), open=sum(1 for d in defects if not d["done"]),
                p12_open=sum(1 for d in defects if not d["done"] and d["priority"] in ("P1", "P2")),
                no_tool=sum(1 for d in defects if not ({"Playwright", "TestComplete"} & set(d["labels"]))))


def fetch_new(today):
    """New test cases (created on or after NEW_FROM, label Bedrock-Test): summary per product and one row per
    calendar week (Mon-Sun) from NEW_FROM to the current week. Months and weeks use Jira's (IST) calendar days."""
    outside = None
    check = scope_check_jql()  # "... AND filter not in (ids) ORDER BY ..."; rebuilt here without the status clause
    if check:
        ids = check.split("filter not in (")[1].split(")")[0]
        outside = (f"project in ({', '.join(PROJECT_KEYS.values())}) AND issuetype = Test AND labels in (Bedrock-Test) "
                   f"AND filter not in ({ids})")
    scopes = {"Monarch": bc.BASES["Monarch"], "iQuote": bc.BASES["iQuote"]}
    if outside:
        scopes["Outside"] = outside
    since = f' and created >= "{NEW_FROM.isoformat()}"'
    summary = {}
    for k, base in scopes.items():
        row = {"jql": base + since, "total": bc.jira_count(base + since)}
        if k != "Outside":
            row["auto"] = bc.jira_count(base + since + " and labels = Automated")
            row["blocked"] = bc.jira_count(base + since + " and labels = Blocked")
        summary[k] = row
    weeks = []
    m = NEW_FROM - datetime.timedelta(days=NEW_FROM.weekday())
    this_mon = today - datetime.timedelta(days=today.weekday())
    while m <= this_mon:
        lo = max(m, NEW_FROM)
        hi = m + datetime.timedelta(days=6)
        w = dict(label=f"{lo.day} {lo:%b} – {hi.day} {hi:%b}", lo=lo.isoformat(), hi=hi.isoformat(), counts={}, jql={})
        for k, base in scopes.items():
            q = f'{base} and created >= "{lo.isoformat()}" and created <= "{hi.isoformat()} 23:59"'
            w["jql"][k] = q
            w["counts"][k] = bc.jira_count(q)
        weeks.append(w)
        m += datetime.timedelta(days=7)
    return dict(summary=summary, weeks=weeks, has_outside=bool(outside))


MAX_URL = 6000  # longest Jira link we will build; longer lists fall back to a wider (not person-specific) search


def keys_jql(keys):
    """JQL that matches exactly these issue keys. Runs of consecutive numbers in one project become a range
    (key >= A and key <= B), the rest go in a key in (...) list, so even hundreds of keys give a short link."""
    by_proj = {}
    for k in keys:
        proj, num = k.rsplit("-", 1)
        by_proj.setdefault(proj, []).append(int(num))
    parts, singles = [], []
    for proj, nums in sorted(by_proj.items()):
        nums = sorted(set(nums))
        i = 0
        while i < len(nums):
            j = i
            while j + 1 < len(nums) and nums[j + 1] == nums[j] + 1:
                j += 1
            if j - i >= 2:  # three or more in a row: a range is shorter than listing them
                parts.append(f"(key >= {proj}-{nums[i]} AND key <= {proj}-{nums[j]})")
            else:
                singles += [f"{proj}-{x}" for x in nums[i:j + 1]]
            i = j + 1
    if singles:
        parts.append("key in (" + ",".join(singles) + ")")
    return " OR ".join(parts) + " ORDER BY key"


def person_table(product, act, today):
    """Test cases automated per person, one table per tool. Names come from the change history (whoever added the
    label Automated), so new names appear on their own. Rows are weeks, columns are people."""
    people = act.get("by_person") or {}
    starts = [datetime.date.fromisoformat(x) for x in bc.WEEK_STARTS[product]]
    weeks = [(w.replace(chr(10), " "), st) for (w, _), st in zip(bc.PLAN[product]["weeks"], starts) if st <= today]
    pre_hi = (starts[0] - bc.ONE).isoformat()
    out = []

    wide = []  # set when a link had to fall back to the wider search

    def cell(by_day, lo=None, hi=None, tool=None):
        keys = [k for d, ks in by_day.items() if (lo is None or lo <= d <= hi) for k in ks]
        if not keys:
            return "0"
        url = jql_url(keys_jql(keys))
        if len(url) <= MAX_URL:
            return (n(len(keys)), url)
        wide.append(True)
        since = f' and updated >= "{lo}"' if lo and not lo.startswith("0000") else ""
        return (n(len(keys)) + " *", jql_url(f"{bc.BASES[product]} and labels = Automated and labels = {tool}{since} "
                                              "ORDER BY key"))

    def merged(maps):
        m = {}
        for dm in maps:
            for d, ks in dm.items():
                m.setdefault(d, []).extend(ks)
        return m
    for tool in ("Playwright", "TestComplete"):
        out.append(f"<h3>{product} {tool}: test cases automated per person</h3>")
        by_who = {who: bt[tool] for who, bt in people.items() if bt.get(tool)}
        if not by_who:
            out.append(f"<p>No {tool} test case has the label Automated yet.</p>")
            continue
        names = sorted(by_who, key=lambda w: -sum(len(k) for k in by_who[w].values()))
        allm = merged(by_who.values())
        spans = []
        for i, (lbl, st) in enumerate(weeks):
            nxt = weeks[i + 1][1] if i + 1 < len(weeks) else None
            spans.append((lbl, st.isoformat(), ((nxt - bc.ONE) if nxt else st + datetime.timedelta(days=6)).isoformat()))
        # Today and Yesterday first, then the weeks newest first, then "Before the plan started" (always shown,
        # even when 0), then Total. Today and Yesterday are already inside their week.
        rows = []
        yday = today - bc.ONE
        for lbl, day in ((f"Today {today:%d %b}", today), (f"Yesterday {yday:%d %b}", yday)):
            dk = day.isoformat()
            rows.append([lbl] + [cell(by_who[w], dk, dk, tool) for w in names] + [cell(allm, dk, dk, tool)])
        for lbl, lo, hi in reversed(spans):
            rows.append([lbl] + [cell(by_who[w], lo, hi, tool) for w in names] + [cell(allm, lo, hi, tool)])
        rows.append(["Before the plan started"] + [cell(by_who[w], "0000-01-01", pre_hi, tool) for w in names]
                    + [cell(allm, "0000-01-01", pre_hi, tool)])
        rows.append(["Total"] + [cell(by_who[w], tool=tool) for w in names] + [cell(allm, tool=tool)])
        out.append(table(["Week (Mon–Sun)"] + names + ["Total"], rows, bold_last=True))
    out.append("<p>Names are whoever added the label <code>Automated</code> in Jira (change history), so a name can be "
               "a person or an automation account. If a test case was created with the label already on it (no "
               "label-add event), the person who created it is credited, on the day it was created. Each count is the "
               "day the label was added (IST, weeks Monday to Sunday), and every "
               "number opens those test cases in Jira.</p>")
    if wide:
        out.append("<p>* Too many test cases for an exact link: it opens all automated test cases for that tool (updated "
                   "since that week started), not only this person's.</p>")
    return "".join(out)


def all_person_table(actuals, today):
    """One table for all products and tools: weeks in rows, people in columns. Each cell is summed across Monarch and
    iQuote and across Playwright and TestComplete, with the same row order as the product tables."""
    starts = [datetime.date.fromisoformat(x) for x in bc.WEEK_STARTS["Monarch"]]
    weeks = [(w.replace(chr(10), " "), st) for (w, _), st in zip(bc.PLAN["Monarch"]["weeks"], starts) if st <= today]
    pre_hi = (starts[0] - bc.ONE).isoformat()
    people = {}  # person -> day -> keys, merged across products and tools
    for product in ("Monarch", "iQuote"):
        for who, bt in ((actuals.get(product) or {}).get("by_person") or {}).items():
            m = people.setdefault(who, {})
            for by_day in bt.values():
                for d, ks in by_day.items():
                    m.setdefault(d, []).extend(ks)
    names = sorted(people, key=lambda w: -sum(len(ks) for ks in people[w].values()))
    allm = {}
    for m in people.values():
        for d, ks in m.items():
            allm.setdefault(d, []).extend(ks)
    fallback = "(" + ") or (".join(bc.BASES.values()) + ") and labels = Automated"
    wide = []

    def cell(by_day, lo=None, hi=None):
        keys = [k for d, ks in by_day.items() if (lo is None or lo <= d <= hi) for k in ks]
        if not keys:
            return "0"
        url = jql_url(keys_jql(keys))
        if len(url) <= MAX_URL:
            return (n(len(keys)), url)
        wide.append(True)
        since = f' and updated >= "{lo}"' if lo and not lo.startswith("0000") else ""
        return (n(len(keys)) + " *", jql_url(f"{fallback}{since} ORDER BY key"))

    spans = []
    for i, (lbl, st) in enumerate(weeks):
        nxt = weeks[i + 1][1] if i + 1 < len(weeks) else None
        spans.append((lbl, st.isoformat(), ((nxt - bc.ONE) if nxt else st + datetime.timedelta(days=6)).isoformat()))
    rows = []
    yday = today - bc.ONE
    for lbl, day in ((f"Today {today:%d %b}", today), (f"Yesterday {yday:%d %b}", yday)):
        dk = day.isoformat()
        rows.append([lbl] + [cell(people[w], dk, dk) for w in names] + [cell(allm, dk, dk)])
    for lbl, lo, hi in reversed(spans):
        rows.append([lbl] + [cell(people[w], lo, hi) for w in names] + [cell(allm, lo, hi)])
    rows.append(["Before the plan started"] + [cell(people[w], "0000-01-01", pre_hi) for w in names]
                + [cell(allm, "0000-01-01", pre_hi)])
    rows.append(["Total"] + [cell(people[w]) for w in names] + [cell(allm)])
    out = [table(["Week (Mon–Sun)"] + names + ["Total"], rows, bold_last=True),
           "<p>All four tables combined: each cell is the sum of Monarch and iQuote, and of Playwright and TestComplete. "
           "A person who automates in both products appears once. The Total row matches the sum of the four product "
           "tables above.</p>"]
    if wide:
        out.append("<p>* Too many test cases for an exact link: it opens all automated test cases (updated since that "
                   "week started), not only this person's.</p>")
    return "".join(out)


def scope_check_jql():
    """Test cases that carry the scope label but match none of the scope filters (should be none)."""
    ids = sorted({x for s in re.findall(r"filter in \(([^)]*)\)", " ".join(bc.BASES.values()))
                  for x in re.findall(r"\d+", s)})
    if not ids:
        return None
    projects = ", ".join(PROJECT_KEYS.values())
    return (f"project in ({projects}) AND issuetype = Test AND labels in (Bedrock-Test) AND status != Closed "
            f"AND filter not in ({', '.join(ids)}) ORDER BY project, key")


def fetch_uncounted():
    jql = scope_check_jql()
    if not jql:
        return None
    out, token = [], None
    while True:
        body = {"jql": jql, "maxResults": 100,
                "fields": ["summary", "components", "labels", "status", "project"]}
        if token:
            body["nextPageToken"] = token
        res = bc.api("POST", "/rest/api/3/search/jql", body)
        for i in res.get("issues", []):
            f = i["fields"]
            labels = f.get("labels", [])
            comps = [c["name"] for c in f.get("components", [])]
            if "Regression" not in labels:
                reason = "Missing the Regression label"
            elif not comps:
                reason = "No component"
            else:
                reason = "Component is in no filter list"
            out.append(dict(key=i["key"], summary=f.get("summary") or "", project=f["project"]["key"],
                            component=", ".join(comps) or "(none)", status=f["status"]["name"], reason=reason,
                            automated="automated" in {x.lower() for x in labels},
                            tool="Playwright" if "Playwright" in labels else "TestComplete" if "TestComplete" in labels else ""))
        token = res.get("nextPageToken")
        if not token:
            break
    return dict(items=out, jql=jql, base=jql.split(" ORDER BY")[0])


def comp_clause(comp):
    """JQL for a component string as shown on the page ('(none)' or 'A, B')."""
    if comp == "(none)":
        return "component is EMPTY"
    return " AND ".join(f'component = "{c}"' for c in comp.split(", "))


def scope_not_counted_block(uncounted, a):
    a("<h3>Not counted: labelled Bedrock-Test but outside every filter</h3>")
    if uncounted is None:
        a("<p>The scope check is switched off: no scope filters were found in the configuration.</p>")
        return
    items = uncounted["items"]
    a("<p>Test cases (issue type Test, not Closed) that carry the label <code>Bedrock-Test</code> but match none of "
      "the scope filters, so they are <strong>not in any number on this page</strong>. This should be none. Click the "
      "count to open them in Jira.</p>")
    auto = sum(1 for d in items if d["automated"])
    if not items:
        a("<p><strong>None.</strong> Every Bedrock-Test test case is in scope.</p>")
        return
    a("<p><strong>Not counted:</strong> " + link(jql_url(uncounted["jql"]), f"{len(items)} test case(s)")
      + f", of which {auto} automated.</p>")
    groups = {}
    for d in items:
        g = groups.setdefault((d["reason"], d["component"]), [0, 0])
        g[0] += 1
        g[1] += d["automated"]
    rows = []
    for (reason, comp), (c, au) in sorted(groups.items(), key=lambda kv: -kv[1][0]):
        extra = (" AND labels not in (Regression)" if reason.startswith("Missing") else
                 " AND labels in (Regression)")
        base = f"{uncounted['base']} AND {comp_clause(comp)}{extra}"
        rows.append([reason, comp, count_cell(c, base + " ORDER BY key"),
                     count_cell(au, base + " AND labels = Automated ORDER BY key")])
    a(table(["Why it is not counted", "Component", "Test cases", "Automated"], rows))
    rows = [[(d["key"], f"{bc.SITE}/browse/{d['key']}"), d["summary"], d["component"], d["status"],
             "yes" if d["automated"] else "", d["tool"], d["reason"]] for d in items[:MAX_DEFECT_ROWS]]
    a(table(["Test case", "Summary", "Component", "Status", "Automated", "Tool", "Why"], rows))
    if len(items) > MAX_DEFECT_ROWS:
        a("<p>" + link(jql_url(uncounted["jql"]), f"Show all {len(items)} in Jira") + "</p>")
    a("<p><strong>How to fix:</strong> add the component to the right scope filter (the Monarch side or the iQuote "
      "side), or add the missing label (for example <code>Regression</code>). The page picks it up at the next run.</p>")


def fetch_untooled():
    """Counted test cases (in scope) that have neither the Playwright nor the TestComplete label."""
    bases = " or ".join(f"({b})" for b in bc.BASES.values())
    jql = f"({bases}) AND labels not in (Playwright, TestComplete) ORDER BY project, key"
    out, token = [], None
    while True:
        body = {"jql": jql, "maxResults": 100, "fields": ["summary", "components", "labels", "status", "project"]}
        if token:
            body["nextPageToken"] = token
        res = bc.api("POST", "/rest/api/3/search/jql", body)
        for i in res.get("issues", []):
            f = i["fields"]
            out.append(dict(key=i["key"], summary=f.get("summary") or "", project=f["project"]["key"],
                            component=", ".join(c["name"] for c in f.get("components", [])) or "(none)",
                            status=f["status"]["name"],
                            automated="automated" in {x.lower() for x in f.get("labels", [])}))
        token = res.get("nextPageToken")
        if not token:
            break
    return dict(items=out, jql=jql, base=f"({bases}) AND labels not in (Playwright, TestComplete)")


def scope_missing_tool_block(untooled, a):
    a("<h3>Counted but missing a tool label (Playwright or TestComplete)</h3>")
    items = untooled["items"]
    a("<p>Test cases that are in scope and counted in the totals, but have neither the <code>Playwright</code> nor "
      "the <code>TestComplete</code> label. They appear in no tool row, burndown or weekly table. This should be none. "
      "Click the count to open them in Jira.</p>")
    if not items:
        a("<p><strong>None.</strong> Every counted test case has a tool label.</p>")
        return
    auto = sum(1 for d in items if d["automated"])
    a("<p><strong>Missing a tool label:</strong> " + link(jql_url(untooled["jql"]), f"{len(items)} test case(s)")
      + f", of which {auto} automated.</p>")
    groups = {}
    for d in items:
        g = groups.setdefault((d["project"], d["component"]), [0, 0])
        g[0] += 1
        g[1] += d["automated"]
    rows = []
    for (proj, comp), (c, au) in sorted(groups.items(), key=lambda kv: -kv[1][0]):
        base = f"{untooled['base']} AND project = {proj} AND {comp_clause(comp)}"
        rows.append([proj, comp, count_cell(c, base + " ORDER BY key"),
                     count_cell(au, base + " AND labels = Automated ORDER BY key")])
    a(table(["Project", "Component", "Test cases", "Automated"], rows))
    a("<p>The Test cases and Automated numbers are links: click one to open those test cases in Jira.</p>")
    rows = [[(d["key"], f"{bc.SITE}/browse/{d['key']}"), d["summary"], d["component"], d["status"],
             "yes" if d["automated"] else ""] for d in items[:MAX_DEFECT_ROWS]]
    a(table(["Test case", "Summary", "Component", "Status", "Automated"], rows))
    if len(items) > MAX_DEFECT_ROWS:
        a("<p>" + link(jql_url(untooled["jql"]), f"Show all {len(items)} in Jira") + "</p>")
    a("<p><strong>How to fix:</strong> add the label <code>Playwright</code> or <code>TestComplete</code> to each "
      "(open the link above and use Jira's bulk change). The page picks it up at the next run.</p>")


def scope_check_section(uncounted, untooled, sec, a):
    a(f"<h2>{sec}. Scope check</h2>")
    scope_not_counted_block(uncounted, a)
    if untooled is not None:
        scope_missing_tool_block(untooled, a)


def build_html(data, res_by_product, actuals, hist, today, defects, uncounted=None, untooled=None):
    t = today.isoformat()
    out = []
    a = out.append
    mp = data["Monarch"]
    ip = data["iQuote"]
    tot = mp["total"] + ip["total"]
    auto = mp["automated"] + ip["automated"]

    a('<ac:structured-macro ac:name="info"><ac:rich-text-body>'
      "<p><strong>Goal:</strong> automate every Bedrock-Test Zephyr test case for Monarch and iQuote, with "
      "Playwright and TestComplete.</p>"
      "<p><strong>Window:</strong> Monarch execution Tue 1 Dec 2026 – Fri 29 Jan 2027 (31 working days) · iQuote "
      "Tue 1 Dec 2026 – Fri 29 Jan 2027 (31 working days) · 3 Dec, 21 Dec – 1 Jan and 14–15 Jan not counted.</p>"
      "<p><strong>Goal rate (per person per day):</strong> Monarch: Playwright plan = the pace that finishes by 29 Jan, 40 target · TestComplete 10 plan, "
      "15 target. iQuote: Playwright plan = the pace that finishes by 29 Jan, 20 target · TestComplete 6 plan, 6 target. The plan is raised where needed so it finishes inside the window (5-6 weeks); the team pace shown in each table is the plan pace actually used.</p>"
      "<p><strong>QA resources:</strong> Monarch: Playwright Chaitanya, Hemanth, Yogesh (3), TestComplete Vinay (1) · "
      "iQuote: Playwright Rajesh, Dhanraj (2), TestComplete Gopi (1). Team rate per day (plan, raised where needed / target): "
      + " · ".join(f"{pr} {tl} {res_by_product[pr][tl]['rp']} / {res_by_product[pr][tl]['rt']}" 
                   for pr in ("Monarch", "iQuote") for tl in ("Playwright", "TestComplete")) + ".</p>"
      "<p>Every number below is <strong>live from Jira</strong> (label <code>Bedrock-Test</code>, filters below) and "
      "refreshes every weekday at 11:00. A test case is <strong>automated</strong> when it has the label "
      "<code>Automated</code>; Jira status and assignee are not used. Charts are images refreshed with the numbers."
      "</p></ac:rich-text-body></ac:structured-macro>")
    links = []
    for p in ("Monarch", "iQuote"):
        base = "https://caisoftware.atlassian.net/issues?jql=" + FILTER_LINKS[p]
        links.append(link(base, f"{p} test cases"))
        links.append(link(base + "%20and%20labels%20%3D%20Automated", f"Automated ({p})"))
    a("<p><strong>Links:</strong> " + " · ".join(links) + f" · Snapshot: {today.day} {today:%b %Y}</p>")

    a("<h2>1. Progress by track (live)</h2>")
    bases = bc.BASES
    all_scope = "(" + ") or (".join(bases.values()) + ")"
    cut = NEW_FROM.isoformat()

    def split_cells(base, c):
        """In scope as of the cut-off, added after it, and the total; each is a link to the Jira list."""
        return [count_cell(c["total"] - c["added"], f'{base} and created < "{cut}" ORDER BY key'),
                count_cell(c["added"], f'{base} and created >= "{cut}" ORDER BY created DESC'),
                count_cell(c["total"], f"{base} ORDER BY key")]
    all_added = mp["added"] + ip["added"]
    all_split = [count_cell(tot - all_added, f'({all_scope}) and created < "{cut}" ORDER BY key'),
                 count_cell(all_added, f'({all_scope}) and created >= "{cut}" ORDER BY created DESC'),
                 count_cell(tot, f"({all_scope}) ORDER BY key")]
    def pct(part, whole):
        """Share of the in-scope total that is automated, to one decimal place."""
        return f"{100 * part / whole:.1f}%" if whole else "0.0%"
    a(table(["Track", f"In scope (as of {NEW_FROM.day} {NEW_FROM:%b})", f"In scope (added after {NEW_FROM.day} {NEW_FROM:%b})",
             "In scope (Total)", "Automated", "% automated", "Yet to automate", "Blocked", "Blocking Defects"],
            [["All / Total"] + all_split + [
                count_cell(auto, f"({all_scope}) and labels = Automated ORDER BY key"),
                pct(auto, tot),
                count_cell(tot - auto, f"({all_scope}) and labels != Automated ORDER BY key"),
                count_cell(mp["blocked"] + ip["blocked"], f"({all_scope}) and labels = Blocked ORDER BY key"),
                blocking_cell(sorted(set(mp["blocking"]) | set(ip["blocking"])))],
             ["Monarch"] + split_cells(bases["Monarch"], mp) + [
                count_cell(mp["automated"], f"{bases['Monarch']} and labels = Automated ORDER BY key"),
                pct(mp["automated"], mp["total"]),
                count_cell(mp["total"] - mp["automated"], f"{bases['Monarch']} and labels != Automated ORDER BY key"),
                count_cell(mp["blocked"], f"{bases['Monarch']} and labels = Blocked ORDER BY key"),
                blocking_cell(mp["blocking"])],
             ["iQuote"] + split_cells(bases["iQuote"], ip) + [
                count_cell(ip["automated"], f"{bases['iQuote']} and labels = Automated ORDER BY key"),
                pct(ip["automated"], ip["total"]),
                count_cell(ip["total"] - ip["automated"], f"{bases['iQuote']} and labels != Automated ORDER BY key"),
                count_cell(ip["blocked"], f"{bases['iQuote']} and labels = Blocked ORDER BY key"),
                blocking_cell(ip["blocking"])]]))
    a("<p>By tool:</p>")
    rows = []
    for p, c in (("Monarch", mp), ("iQuote", ip)):
        for tool in ("Playwright", "TestComplete"):
            tool_q = f"{bases[p]} and labels = {tool}"
            rows.append([p, tool,
                         count_cell(c[tool] - c["added_" + tool], f'{tool_q} and created < "{cut}" ORDER BY key'),
                         count_cell(c["added_" + tool], f'{tool_q} and created >= "{cut}" ORDER BY created DESC'),
                         count_cell(c[tool], f"{tool_q} ORDER BY key"),
                         count_cell(c["auto_" + tool],
                                    f"{bases[p]} and labels = Automated and labels = {tool} ORDER BY key"),
                         pct(c["auto_" + tool], c[tool]),
                         count_cell(c[tool] - c["auto_" + tool],
                                    f"{tool_q} and labels != Automated ORDER BY key"),
                         count_cell(c["blocked_" + tool],
                                    f"{bases[p]} and labels = Blocked and labels = {tool} ORDER BY key")])
    a(table(["Track", "Tool", f"In scope (as of {NEW_FROM.day} {NEW_FROM:%b})",
             f"In scope (added after {NEW_FROM.day} {NEW_FROM:%b})", "In scope (Total)", "Automated",
             "% automated", "Yet to automate", "Blocked"], rows))
    a("<p>The numbers in the Automated and Blocked columns are links: click one to open those test cases in Jira. "
      "Blocked = test cases in scope with the label <code>Blocked</code>; they are still counted in Yet to automate.</p>")
    a(f"<p>Not labelled Playwright or TestComplete: Monarch {mp['unlabelled']}, iQuote {ip['unlabelled']}. They count "
      f"in the track totals but not in the burndowns. P1 test cases: Monarch {n(mp['p1'])}, iQuote {n(ip['p1'])}.</p>")

    hist_rows = hist["rows"]
    sec = 2
    for product in ("Monarch", "iQuote"):
        res = res_by_product[product]
        plan = bc.PLAN[product]
        weeks = [w.replace("\n", " ") for w, _ in plan["weeks"]]
        act = actuals.get(product, {"counts": {}, "others": [], "other_names": {}})
        a(f"<h2>{sec}. {product}: progress against goal (updated daily)</h2>")
        a(image(f"{product}_1_burndown.png"))
        a(image(f"{product}_2_weekly_goal.png"))
        deadline = bc.END_DATE[product]
        a(f"<h3>{product}: projected time to finish</h3>")
        prow = []
        for tool, r in res.items():
            pace_txt = ("after the first working day" if r["pace"] is None
                        else f"{r['pace']:.1f} a day (last {r['pace_window']} working days)")
            proj_txt = fmt_date(r["proj_finish"], deadline) if r["proj_finish"] else r["proj_note"]
            need = "" if r["needed_per_day"] is None else f"{r['needed_per_day']:.0f} a day"
            prow.append([tool, n(r["start"]), f"{r['rp']} a day", fmt_date(r["goal_finish"], deadline),
                         pace_txt, proj_txt, need])
        goals = [r["goal_finish"] for r in res.values()]
        projs = [r["proj_finish"] for r in res.values()]
        if all(p is not None for p in projs):
            overall_proj = fmt_date(max(projs), deadline)
        else:
            overall_proj = next((r["proj_note"] for r in res.values() if r["proj_finish"] is None), "")
        need_total = sum(r["needed_per_day"] or 0 for r in res.values())
        prow.append(["Overall (later of the two)", n(sum(r["start"] for r in res.values())), "",
                     fmt_date(max(goals), deadline), "", overall_proj, f"{need_total:.0f} a day"])
        a(table(["Tool", "Still to automate now", "Plan pace", "Goal finish (at plan pace)",
                 "Pace so far", "Projected finish (at current pace)",
                 f"Needed a day to finish by {deadline.day} {deadline:%b}"], prow, bold_last=True))
        a("<p>Goal finish = the date the plan line reaches 0, counting working days only (not 3 Dec, 21 Dec – 1 Jan, "
          "14–15 Jan). Pace so far = test cases whose label Automated was added, per working day, over the last up to "
          "20 working days since execution started; it shows once the first working day is complete. Projected finish = still to "
          "automate ÷ that pace, counted forward in working days.</p>")
        for tool, r in res.items():
            people = r["people"]
            who = "people" if len(people) > 1 else "person"
            a(f"<h3>{product} {tool}: automated per week vs goal</h3>")
            wk_actual = r["actual_weeks"]
            tk = act.get("tool_keys", {}).get(tool, {})
            starts = [datetime.date.fromisoformat(s) for s in bc.WEEK_STARTS[product]]
            flags = []
            fb = f"{bc.BASES[product]} and labels = Automated and labels = {tool}"  # fallback: all automated for the tool
            all_keys = []
            rows = []
            pre = r.get("prestart")
            if pre:  # work labelled before the plan started, shown first so the total matches the progress table
                pk = keys_in(tk, pre["lo"], pre["hi"])
                all_keys += pk
                rows.append([f"Before the plan started ({pre['label']})", "",
                             keys_cell(pre["actual"], pk, f"{fb} ORDER BY key", flags)])
            for wi, (gp, _) in enumerate(r["wk"]):
                actual_cell = ""
                if wk_actual[wi] is not None:
                    lo = starts[wi].isoformat()
                    hi = (starts[wi] + datetime.timedelta(days=6)).isoformat()  # Sunday
                    wk = keys_in(tk, lo, hi)
                    all_keys += wk
                    actual_cell = keys_cell(wk_actual[wi], wk, f'{fb} and updated >= "{lo}" ORDER BY key', flags)
                rows.append([weeks[wi], n(gp), actual_cell])
            total_actual = sum(x for x in wk_actual if x is not None) + (pre["actual"] if pre else 0)
            rows.append(["Total", n(sum(x for x, _ in r["wk"])),
                         keys_cell(total_actual, all_keys, f"{fb} ORDER BY key", flags)])
            a(table(["Week", "Goal (plan)", "Actual"], rows, bold_last=True))
            a("<p>The Actual numbers are links: each opens the test cases whose Automated label was added in that "
              "week" + (" (where a week has more than " + str(MAX_KEYS) + " items, the link opens all automated "
                        "test cases for this tool updated since that week started instead)" if flags else "") + ".</p>")
        a(person_table(product, act, today))
        sec += 1
    a(f"<h2>{sec}. All products: test cases automated per person</h2>")
    a(all_person_table(actuals, today))
    sec += 1

    dstat = defect_section(defects, data, today, sec, a)
    sec += 1

    pace_rows = []  # schedule risks: one row per tool that will not finish by the end date
    for product, res in res_by_product.items():
        end = bc.END_DATE[product]
        for tool, r in res.items():
            pf = r.get("proj_finish")
            if r["goal_finish"] > end:
                pace_rows.append([f"{product} {tool}: even at the plan pace the goal finish ({fmt_date(r['goal_finish'])}) "
                                  f"is after the end date ({end.day} {end:%b})",
                                  "Not complete in the window at plan pace", "Add capacity or move the end date."])
            elif pf and pf > end:
                pace_rows.append([f"{product} {tool}: at the current pace ({r['pace']:.1f} a day) the projected finish is "
                                  f"{fmt_date(pf)}, after the end date ({end.day} {end:%b}); "
                                  f"{r['needed_per_day']:.0f} a day are needed",
                                  "Will not finish in the window at the current pace",
                                  "Review weekly; add capacity or reduce scope if the pace does not rise."])
    a(f"<h2>{sec}. Risks</h2>")
    unl = mp["unlabelled"] + ip["unlabelled"]
    risk_rows = pace_rows + [
        [f"{unl} test cases have no tool label (Monarch {mp['unlabelled']}, iQuote {ip['unlabelled']})",
         "They are not in any burndown line",
         "Label each Playwright or TestComplete (list in the scope check at the bottom of the page)."],
        ["iQuote's plan rates are above its current pace", "The 29 Jan finish needs the plan rate (Playwright 40, TestComplete 6 a day for the team)", "Confirm iQuote's pace after the first full week; add capacity if it stays below the plan rate."],
    ]
    if dstat["p12_open"]:
        risk_rows.append([f"{dstat['p12_open']} open P1–P2 defect(s) found by automation",
                          "Can block stable automation runs and the schedule",
                          "Triage in the daily stand-up; use the Open P1–P2 link in the defects section."])
    if dstat["no_tool"]:
        risk_rows.append([f"{dstat['no_tool']} defect(s) have no tool label",
                          "They cannot be split by Playwright or TestComplete", "Label each defect with its tool."])
    if uncounted and uncounted["items"]:
        risk_rows.append([f"{len(uncounted['items'])} test case(s) labelled Bedrock-Test are outside every scope filter",
                          "They are missing from every number on this page",
                          "See the scope check at the bottom of the page and fix the filter or label."])
    a(table(["Risk", "Impact", "Mitigation / owner"], risk_rows))
    sec += 1
    a(f"<h2>{sec}. Daily history (burn log)</h2>")
    a("<p>Each daily run adds a row. Remaining = in scope minus automated.</p>")
    hist_rows[t] = {"Monarch Playwright": mp["Playwright"] - mp["auto_Playwright"],
                    "Monarch TestComplete": mp["TestComplete"] - mp["auto_TestComplete"],
                    "iQuote Playwright": ip["Playwright"] - ip["auto_Playwright"],
                    "iQuote TestComplete": ip["TestComplete"] - ip["auto_TestComplete"],
                    "automated": auto, "open_defects": dstat["open"], "found_defects": dstat["found"]}
    rows = []
    for d in sorted(hist_rows):
        r = hist_rows[d]
        dd = datetime.date.fromisoformat(d)
        rows.append([f"{dd.day} {dd:%b %Y}", n(r["Monarch Playwright"]), n(r["Monarch TestComplete"]),
                     n(r["iQuote Playwright"]), n(r["iQuote TestComplete"]), n(r["automated"]),
                     n(r["open_defects"]) if "open_defects" in r else "",
                     n(r["found_defects"]) if "found_defects" in r else ""])
    a(table(["Date", "Monarch Playwright", "Monarch TestComplete", "iQuote Playwright", "iQuote TestComplete",
             "Total automated", "Open defects", "Defects found to date"], rows))
    if hist.get("note"):
        a(f"<p>{e(hist['note'])}</p>")
    sec += 1
    a(f"<h2>{sec}. New test cases added since {NEW_FROM.day} {NEW_FROM:%b %Y} (live)</h2>")
    a(f"<p>Test cases (issue type Test) with the label <code>Bedrock-Test</code> that were created on or after "
      f"{NEW_FROM.day} {NEW_FROM:%b %Y}. Product comes from the same filters as the rest of the page. Weeks run "
      "Monday 00:00 to Sunday 23:59 (IST); the current week is still filling. Every number is a link to the Jira list.</p>")
    nw = fetch_new(today)
    sm = nw["summary"]
    wk_now = nw["weeks"][-1] if nw["weeks"] else None

    def lk(k, extra=""):
        return (sm[k]["jql"] + extra + " ORDER BY created DESC")

    def tot(field, extra=""):
        return sm["Monarch"][field] + sm["iQuote"][field]
    rows = []
    for label, keys in (("All / Total", ("Monarch", "iQuote")), ("Monarch", ("Monarch",)), ("iQuote", ("iQuote",))):
        def cj(extra=""):
            return "(" + ") or (".join(sm[k]["jql"] for k in keys) + ")" if len(keys) > 1 else sm[keys[0]]["jql"]
        base_j = cj()
        this_wk = sum(wk_now["counts"][k] for k in keys) if wk_now else 0
        wk_j = "(" + ") or (".join(wk_now["jql"][k] for k in keys) + ")" if wk_now else ""
        rows.append([label,
                     count_cell(sum(sm[k]["total"] for k in keys), base_j + " ORDER BY created DESC"),
                     count_cell(sum(sm[k]["auto"] for k in keys), f"({base_j}) and labels = Automated ORDER BY created DESC"),
                     count_cell(sum(sm[k]["total"] - sm[k]["auto"] for k in keys),
                                f"({base_j}) and labels not in (Automated) ORDER BY created DESC"),
                     count_cell(sum(sm[k]["blocked"] for k in keys), f"({base_j}) and labels = Blocked ORDER BY created DESC"),
                     count_cell(this_wk, wk_j + " ORDER BY created DESC")])
    a(table(["Track", f"New since {NEW_FROM.day} {NEW_FROM:%b}", "Automated", "Yet to automate", "Blocked",
             "New this week"], rows))
    a("<h3>New test cases per week</h3>")
    hdr = ["Week (Mon–Sun)", "Monarch", "iQuote", "Total"] + (["Not in any filter"] if nw["has_outside"] else [])
    rows = []
    for w in nw["weeks"]:
        mo, iq = w["counts"]["Monarch"], w["counts"]["iQuote"]
        r = [w["label"] + (" (this week so far)" if w is wk_now else ""),
             count_cell(mo, w["jql"]["Monarch"] + " ORDER BY created DESC"),
             count_cell(iq, w["jql"]["iQuote"] + " ORDER BY created DESC"),
             count_cell(mo + iq, f'({w["jql"]["Monarch"]}) or ({w["jql"]["iQuote"]}) ORDER BY created DESC')]
        if nw["has_outside"]:
            r.append(count_cell(w["counts"]["Outside"], w["jql"]["Outside"] + " ORDER BY created DESC"))
        rows.append(r)
    tr = ["Total", count_cell(sm["Monarch"]["total"], lk("Monarch")), count_cell(sm["iQuote"]["total"], lk("iQuote")),
          count_cell(tot("total"), f'({sm["Monarch"]["jql"]}) or ({sm["iQuote"]["jql"]}) ORDER BY created DESC')]
    if nw["has_outside"]:
        tr.append(count_cell(sm["Outside"]["total"], lk("Outside")))
    rows.append(tr)
    a(table(hdr, rows, bold_last=True))
    if nw["has_outside"]:
        a("<p>Not in any filter = new <code>Bedrock-Test</code> test cases in the two projects that match none of the "
          "scope filters. They are not in the Monarch, iQuote or Total numbers; fix the filter or the label (see the "
          "scope check at the bottom of the page).</p>")
    sec += 1
    a(f"<h2>{sec}. Definitions</h2><ul>"
      "<li><strong>In scope:</strong> Zephyr test cases (issue type Test) with label <code>Bedrock-Test</code> in the "
      "filters above.</li>"
      "<li><strong>Tool:</strong> the label <code>Playwright</code> or <code>TestComplete</code>.</li>"
      "<li><strong>Automated:</strong> the label <code>Automated</code>. Jira status and assignee are not used.</li>"
      "<li><strong>Yet to automate:</strong> in scope minus automated.</li>"
      "<li><strong>% automated:</strong> automated divided by In scope (Total), to one decimal place.</li>"
      f"<li><strong>In scope split:</strong> In scope (as of {NEW_FROM.day} {NEW_FROM:%b}) = created before "
      f"{NEW_FROM.day} {NEW_FROM:%b}; In scope (added after {NEW_FROM.day} {NEW_FROM:%b}) = created on or after it; "
      "the two add up to In scope (Total). These use the Jira creation date, not the date a filter or label changed.</li>"
      "<li><strong>Blocking Defects:</strong> distinct open Bug issues linked by a <code>Blocks</code> link from a blocked "
      "in-scope test case. The total counts each bug once, even if it blocks tests in both products.</li>"
      "<li><strong>New test cases:</strong> in-scope test cases (label <code>Bedrock-Test</code>, issue type Test) "
      "created on or after 1 Dec 2026, by Jira creation date in IST. Not in any filter = same test cases that match "
      "none of the scope filters; they are not in the Monarch, iQuote or Total numbers.</li>"
      "<li><strong>Blocked:</strong> in-scope test cases with the label <code>Blocked</code> (any status). They are "
      "not removed from Yet to automate or from the burndown.</li>"
      "<li><strong>Plan line:</strong> open count minus the team's daily plan rate × working days, never below 0."
      "</li><li><strong>Automated per week goal:</strong> the drop in the plan line over the week.</li>"
      "<li><strong>Week (automated counts):</strong> a calendar week, Monday 00:00 to Sunday 23:59 India time (IST). "
      "A test case counts in the week in which its <code>Automated</code> label was added, so weekend labelling "
      "counts in the week that just ended. The holiday weeks (21 Dec – 3 Jan) have a goal of 0 but still show any "
      "work labelled during the break. Work labelled before 30 Nov is shown as \"Before the plan started\".</li>"
      "<li><strong>Pace / projected finish:</strong> label Automated added per working day over the last up to 20 "
      "working days since execution started; projected finish = still to automate ÷ pace, in working days.</li>"
      "<li><strong>Defect:</strong> a Jira issue of type Bug with label <code>Bedrock-Test</code>, raised during test "
      "automation. Product = Jira project; tool = the bug's own Playwright or TestComplete label. Open = status "
      "category not Done. Found per 100 automated = defects found ÷ test cases automated × 100.</li>"
      "</ul>")
    sec += 1
    scope_check_section(uncounted, untooled, sec, a)
    return "".join(out)


def publish(page_id, body_html):
    # v1 GET/PUT content is retired (410) on this site; use the v2 pages API.
    cur = bc.api("GET", f"/wiki/api/v2/pages/{page_id}")
    payload = {"id": page_id, "status": "current", "title": cur["title"],
               "version": {"number": cur["version"]["number"] + 1, "message": "Daily snapshot (page builder)"},
               "body": {"representation": "storage", "value": body_html}}
    res = bc.api("PUT", f"/wiki/api/v2/pages/{page_id}", payload)
    return res["version"]["number"]


def ensure_full_width(page_id):
    """Set the page to Confluence's full-width layout (page properties, published and draft). Returns what changed."""
    changed = []
    for key in ("content-appearance-published", "content-appearance-draft"):
        path = f"/wiki/rest/api/content/{page_id}/property/{key}"
        try:
            cur = bc.api("GET", path)
        except SystemExit as exc:  # bc.api exits on an HTTP error; a 404 just means the property is not set yet
            if "404" not in str(exc.code):
                raise
            cur = None
        if cur is None:
            bc.api("POST", f"/wiki/rest/api/content/{page_id}/property", {"key": key, "value": "full-width"})
            changed.append(key + " created")
        elif cur.get("value") != "full-width":
            bc.api("PUT", path, {"key": key, "value": "full-width",
                                 "version": {"number": cur["version"]["number"] + 1}})
            changed.append(key + " updated")
    return changed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="charts")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    page_id = os.environ.get("BEDROCK_PAGE_ID", PAGE_ID_DEFAULT)
    today = datetime.date.today()
    data = gather()
    counts = {p: {tool: (data[p][tool], data[p]["auto_" + tool]) for tool in ("Playwright", "TestComplete")}
              for p in data}
    actuals = bc.fetch_actuals()
    with open(os.path.join(args.out, "actuals.json"), "w", encoding="utf-8") as fh:
        json.dump(actuals, fh, indent=2)
    snap = f"Source: Jira, label Bedrock-Test, {today:%d %b %Y}"
    res_by_product, files = {}, []
    hist_path = os.path.join(args.out, "history.json")
    hist = load_history(hist_path)
    for product in bc.PLAN:
        res = bc.compute(product, counts)
        bc.add_projection(product, res, actuals.get(product), today)
        res_by_product[product] = res
        files += [bc.chart_burndown(args.out, product, res, snap, today), bc.chart_weekly(args.out, product, res, snap)]
    defects = fetch_defects()
    uncounted = fetch_uncounted()
    untooled = fetch_untooled()
    body = build_html(data, res_by_product, actuals, hist, today, defects, uncounted, untooled)
    with open(os.path.join(args.out, "page.html"), "w", encoding="utf-8") as fh:
        fh.write(body)
    with open(hist_path, "w", encoding="utf-8") as fh:
        json.dump(hist, fh, indent=2)
    print("built page.html,", len(body), "chars; charts:", ", ".join(os.path.basename(f) for f in files))
    if args.dry_run:
        return
    for f in files:
        name, action, _ = bc.upload(page_id, f)
        print(f"{action}: {name}")
    print("published version", publish(page_id, body))
    print("full width:", ensure_full_width(page_id) or "already set")


if __name__ == "__main__":
    main()
