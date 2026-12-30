"""Render the Bedrock-Test burndown charts from live Jira counts and upload them
as attachments to a Confluence page.

Credentials come from environment variables only (never from this file):
  ATLASSIAN_EMAIL        your Atlassian account email
  ATLASSIAN_API_TOKEN    an Atlassian API token (id.atlassian.com > Security > API tokens)
  CHARTS_PAGE_ID         numeric id of the Confluence page that holds the chart attachments

Usage:
  python bedrock_charts.py --out charts                 live counts, render, upload
  python bedrock_charts.py --out charts --no-upload     live counts, render only
  python bedrock_charts.py --out charts --offline       built-in 1 Dec counts, render only (no network)
"""
import argparse
import base64
import datetime
import json
import math
import mimetypes
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

SITE = "https://caisoftware.atlassian.net"
BASES = {
    "Monarch": "filter in (68671, 68696, 68864) and labels in (Bedrock-Test)",
    "iQuote": "filter in (68690, 68717) and labels in (Bedrock-Test)",
}
# Plan weeks are calendar weeks, Monday 00:00 to Sunday 23:59 in COUNT_TZ. (label, working days in the week).
# The holiday weeks have a goal of 0 but still count any work labelled during the break.
WEEKS = [("W1\n30 Nov–6 Dec", 3), ("W2\n7–13 Dec", 5), ("W3\n14–20 Dec", 5), ("W4\n21–27 Dec", 0),
         ("W5\n28 Dec–3 Jan", 0), ("W6\n4–10 Jan", 5), ("W7\n11–17 Jan", 3), ("W8\n18–24 Jan", 5),
         ("W9\n25–31 Jan", 5)]
COUNT_TZ = datetime.timezone(datetime.timedelta(hours=5, minutes=30))  # IST: decides which day a label belongs to


def local_day(stamp):
    """Calendar day (YYYY-MM-DD) of a Jira timestamp in COUNT_TZ, whatever offset Jira returned it in."""
    try:
        t = datetime.datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%S.%f%z")
    except ValueError:
        t = datetime.datetime.fromisoformat(stamp)
    return t.astimezone(COUNT_TZ).date().isoformat()


# Fixed plan data: working days per week and QA resources (Monarch 3+1, iQuote 2+1).
PLAN = {
    "Monarch": dict(
        weeks=WEEKS,
        people={"Playwright": ["Chaitanya", "Hemanth", "Yogesh"], "TestComplete": ["Vinay"]},
        end="29 Jan 2027"),
    "iQuote": dict(
        weeks=WEEKS,
        people={"Playwright": ["Rajesh", "Dhanraj"], "TestComplete": ["Gopi"]},
        end="29 Jan 2027"),
}
# Per person per day: plan, target. Set per product so one product's plan does not change the other.
# iQuote (1 Dec 2026 re-plan): 20 a person a day puts the Playwright plan line at 40 a day, which finishes
# 704 test cases by 29 Jan (18 working days); 6 a day puts TestComplete at 6 a day for 99 test cases.
RATE = {
    # Monarch Playwright plan 14 a person (team 42): 714 test cases finish in 17 working days, by 28 Jan (on or before 29 Jan).
    "Monarch": {"Playwright": (14, 40), "TestComplete": (10, 15)},
    "iQuote": {"Playwright": (20, 20), "TestComplete": (6, 6)},
}
OFFLINE_COUNTS = {
    "Monarch": {"Playwright": (3106, 14), "TestComplete": (197, 0)},
    "iQuote": {"Playwright": (1267, 0), "TestComplete": (146, 0)},
}

# Jira display names (as the change history shows them) for each QA. Confirmed 1 Dec 2026.
QA_ACCOUNTS = {
    "Monarch": {"Chaitanya": ["Chaitanya S L"], "Hemanth": ["Hemanth Kumar K P"],
                "Yogesh": ["yogeshwaran T"], "Vinay": ["Vinaykumar Akki"]},
    "iQuote": {"Rajesh": ["Rajesh Thanjan"], "Dhanraj": ["Dhanraj Bagul", "dhanraj.bagul"],
               "Gopi": ["Prathipati Gopi"]},
}
# First day of each plan week (same order as PLAN weeks). Earlier dates fall in "Before start".
WEEK_STARTS = {
    "Monarch": ["2026-11-30", "2026-12-07", "2026-12-14", "2026-12-21", "2026-12-28", "2027-01-04", "2027-01-11",
                "2027-01-18", "2027-01-25"],
    "iQuote": ["2026-11-30", "2026-12-07", "2026-12-14", "2026-12-21", "2026-12-28", "2027-01-04", "2027-01-11",
               "2027-01-18", "2027-01-25"],
}

C_PLAN, C_TARGET, C_ACTUAL, C_GRID ="#2563eb", "#16a34a", "#16a34a", "#e5e7eb"
PEOPLE_COLORS = ["#2563eb", "#16a34a", "#f59e0b", "#7c3aed"]


def auth_header():
    email = os.environ.get("ATLASSIAN_EMAIL")
    token = os.environ.get("ATLASSIAN_API_TOKEN")
    if not email or not token:
        sys.exit("Set ATLASSIAN_EMAIL and ATLASSIAN_API_TOKEN in the environment first.")
    return "Basic " + base64.b64encode(f"{email}:{token}".encode()).decode()


def api(method, path, payload=None, headers=None, raw=None):
    h = {"Authorization": auth_header(), "Accept": "application/json"}
    if headers:
        h.update(headers)
    data = raw
    if payload is not None:
        data = json.dumps(payload).encode()
        h["Content-Type"] = "application/json"
    req = urllib.request.Request(SITE + path, data=data, headers=h, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            body = r.read()
            return json.loads(body) if body else {}
    except urllib.error.HTTPError as e:
        sys.exit(f"{method} {path} failed: {e.code} {e.read()[:300]!r}")


def jira_count(jql):
    return api("POST", "/rest/api/3/search/approximate-count", {"jql": jql})["count"]


def live_counts():
    out = {}
    for product, base in BASES.items():
        out[product] = {}
        for tool in ("Playwright", "TestComplete"):
            total = jira_count(f"{base} and labels = {tool}")
            auto = jira_count(f"{base} and labels = Automated and labels = {tool}")
            out[product][tool] = (total, auto)
    return out


def burn(start, rate, days):
    out, rem = [], start
    for d in days:
        new = max(0, rem - rate * d)
        out.append((rem - new, new))
        rem = new
    return out


def split(total, n):
    q, r = divmod(total, n)
    return [q + (1 if i < r else 0) for i in range(n)]


def style(ax):
    ax.set_facecolor("white")
    ax.grid(axis="y", color=C_GRID, linewidth=1)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color("#9ca3af")


def compute(product, counts):
    plan = PLAN[product]
    days = [d for _, d in plan["weeks"]]
    res = {}
    for tool, people in plan["people"].items():
        total, auto = counts[product][tool]
        start = total - auto
        n = len(people)
        rp, rt = RATE[product][tool][0] * n, RATE[product][tool][1] * n
        # The plan must finish by the end date: raise the rate if needed, using the working days still left.
        base = max(datetime.date.today(), EXEC_START[product])
        left = len(work_days(base, END_DATE[product])) or 1
        if tool == "Playwright":
            # Playwright plan = the team pace that finishes the remaining work on the end date (29 Jan).
            rp = math.ceil(start / left)
        else:
            rp = max(rp, math.ceil(start / left))
        rt = max(rt, rp)
        # Burndown and goal finish: the plan starts from today's open count at the plan rate.
        today_days = days
        # Weekly goal bars: the open count is spread over every plan working day from the first day of
        # execution (1 Dec) to the end date, so the bars run from W1 and finish on or before 29 Jan.
        week_starts = [datetime.date.fromisoformat(s) for s in WEEK_STARTS[product]]
        wdays = []
        for i, s in enumerate(week_starts):
            e = (week_starts[i + 1] - datetime.timedelta(days=1)) if i + 1 < len(week_starts) \
                else s + datetime.timedelta(days=6)
            lo, hi = max(s, EXEC_START[product]), min(e, END_DATE[product])
            wdays.append(len(work_days(lo, hi)) if lo <= hi else 0)
        wk_rate = math.ceil(start / (sum(wdays) or 1))
        # Fallback weekly bars from today's count; add_projection re-spreads them from the 1 Dec plan base.
        res[tool] = dict(start=start, rp=rp, rt=rt, people=people, total=total, wdays=wdays,
                         bp=burn(start, rp, today_days), bt=burn(start, rt, today_days),
                         wk=burn(start, wk_rate, wdays))
    return res


# ---- calendar and projection -------------------------------------------------------------
D = datetime.date
NON_WORKING = {D(2026, 12, 3), D(2027, 1, 14), D(2027, 1, 15)}
NON_WORKING |= {D(2026, 12, 21) + datetime.timedelta(days=i) for i in range(12)}  # 21 Dec - 1 Jan
EXEC_START = {"Monarch": D(2026, 12, 1), "iQuote": D(2026, 12, 1)}
END_DATE = {"Monarch": D(2027, 1, 29), "iQuote": D(2027, 1, 29)}
ONE = datetime.timedelta(days=1)


def is_work(d):
    return d.weekday() < 5 and d not in NON_WORKING


def next_work(d):
    while not is_work(d):
        d += ONE
    return d


def add_work_days(start, n):
    """Date of the n-th working day counting from `start` (the first working day on or after it is day 1)."""
    d = next_work(start)
    for _ in range(max(n, 1) - 1):
        d = next_work(d + ONE)
    return d


def work_days(a, b):
    out, d = [], a
    while d <= b:
        if is_work(d):
            out.append(d)
        d += ONE
    return out


def add_projection(product, res, act, today):
    """Goal finish (at plan pace), pace so far, projected finish and the daily rate needed, per tool."""
    starts = [D.fromisoformat(s) for s in WEEK_STARTS[product]]
    end = END_DATE[product]
    base = max(today, EXEC_START[product])
    tool_dates = (act or {}).get("tool_dates", {})
    for tool, r in res.items():
        remaining = r["start"]
        td = tool_dates.get(tool, {})
        r["goal_finish"] = add_work_days(base, math.ceil(remaining / r["rp"])) if remaining > 0 else today
        # Pace is counted from the start of execution. If work is labelled before execution starts, count
        # from the first labelled day instead, so the projection appears as soon as work begins.
        pace_from = EXEC_START[product]
        if today < pace_from and td:
            pace_from = min(D.fromisoformat(d) for d in td)
        elapsed = work_days(pace_from, today - ONE)
        # Today counts as a working day once something was automated today, so a tool whose first
        # test cases were labelled today still gets a pace and a projected finish.
        if today >= pace_from and is_work(today) and td.get(today.isoformat(), 0) > 0:
            elapsed = elapsed + [today]
        if len(elapsed) < 1:
            r["pace"], r["pace_window"], r["proj_finish"] = None, len(elapsed), None
            r["proj_note"] = "after the first test case is automated"
        else:
            window = elapsed[-20:]
            done = sum(td.get(d.isoformat(), 0) for d in window)
            r["pace"], r["pace_window"] = done / len(window), len(window)
            if remaining <= 0:
                r["proj_finish"], r["proj_note"] = today, ""
            elif done == 0:
                r["proj_finish"], r["proj_note"] = None, "no progress yet"
            else:
                r["proj_finish"] = add_work_days(base, math.ceil(remaining / r["pace"]))
                r["proj_note"] = ""
        left_days = len(work_days(base, end))
        r["needed_per_day"] = (remaining / left_days) if left_days else None
        weeks = []
        for i, s in enumerate(starts):
            e_ = s + datetime.timedelta(days=6)  # Sunday
            if today < s:
                weeks.append(None)
            else:
                weeks.append(sum(c for d, c in td.items() if s <= D.fromisoformat(d) <= e_))
        r["actual_weeks"] = weeks
        # Work labelled before the plan's first week ("Before the plan started"): it counts as automated in the
        # progress table, so it is shown as its own row in the weekly table and chart.
        r["prestart"] = None
        before = sum(c for d, c in td.items() if D.fromisoformat(d) < starts[0])
        hi = starts[0] - ONE  # shown for every tool, even when 0, so the weekly total always matches the progress table
        r["prestart"] = dict(label=f"to {hi.day} {hi:%b}", lo="0000-01-01", hi=hi.isoformat(), actual=before)
        # Weekly goal bars start from the 1 Dec plan base: every in-scope test case (including those added
        # after 1 Dec) less the ones already automated before the plan started, spread over the plan's working days.
        plan_total = r["total"] - before
        rate = math.ceil(plan_total / (sum(r["wdays"]) or 1))
        r["plan_total"], r["wk_rate"] = plan_total, rate
        r["wk"] = burn(plan_total, rate, r["wdays"])


def burndown_weeks(base, last):
    """Calendar weeks (Mon-Fri, working days only) from `base` until the week that contains `last`."""
    weeks = []
    m = base - datetime.timedelta(days=base.weekday())
    cum = 0
    while m <= last:
        days = work_days(max(m, base), m + datetime.timedelta(days=4))
        if days:
            d1, d2 = days[0], days[-1]
            label = (f"{d1.day}–{d2.day} {d2:%b}" if d1.month == d2.month
                     else f"{d1.day} {d1:%b}–{d2.day} {d2:%b}")
            cum += len(days)
            weeks.append(dict(start=m, end=m + datetime.timedelta(days=6), label=label, cum=cum))
        m += datetime.timedelta(days=7)
    return weeks


def chart_burndown(out, product, res, snap, today):
    """Items still to automate vs goal, on a weekly axis that runs to the later of goal and projected finish."""
    deadline = END_DATE[product]
    base = max(today, EXEC_START[product])
    fig, axes = plt.subplots(1, 2, figsize=(19.2, 7.6), dpi=100)
    for ax, (tool, r) in zip(axes, res.items()):
        style(ax)
        remaining = r["start"]
        proj_finish = r.get("proj_finish")
        last = max([r["goal_finish"], deadline] + ([proj_finish] if proj_finish else []))
        weeks = burndown_weeks(base, last)
        labels = ["Today\n" + f"{today.day} {today:%b}"] + [f"W{i + 1}\n{w['label']}" for i, w in enumerate(weeks)]
        xs = list(range(len(labels)))

        def idx_of(d):
            for i, w in enumerate(weeks):
                if w["start"] <= d <= w["end"]:
                    return i + 1
            return len(weeks)

        p_line = [remaining] + [max(0, remaining - r["rp"] * w["cum"]) for w in weeks]
        ax.plot(xs, p_line, color=C_PLAN, linewidth=3, marker="o", label=f"Plan ({r['rp']} a day)")
        pace = r.get("pace")
        if pace:
            proj = [remaining] + [max(0, remaining - pace * w["cum"]) for w in weeks]
            ax.plot(xs, proj, color="#000000", linewidth=3, linestyle="--", marker="o",
                    label=f"Projected at current pace ({pace:.1f} a day)")
        ax.scatter([0], [remaining], s=260, color=C_ACTUAL, zorder=5, label="Actual (still to automate now)")
        ax.annotate(f"{remaining:,}", (0, remaining), textcoords="offset points", xytext=(12, 8), fontsize=15,
                    color=C_ACTUAL, weight="bold")
        dx = idx_of(deadline) + 0.5
        ax.axvline(dx, color="#6b7280", linewidth=1.5, linestyle=":")
        ax.text(dx, remaining * 0.55, f"Deadline {deadline.day} {deadline:%b}", rotation=90, va="top", ha="left",
                fontsize=12, color="#6b7280")
        gf = r["goal_finish"]
        ax.scatter([idx_of(gf)], [0], s=150, color=C_PLAN, zorder=6)
        ax.annotate(f"Goal finish {gf.day} {gf:%b}", (idx_of(gf), 0), textcoords="offset points", xytext=(-10, 22),
                    fontsize=13, color=C_PLAN, ha="right", weight="bold")
        if proj_finish:
            ax.scatter([idx_of(proj_finish)], [0], s=150, color="#000000", zorder=6)
            ax.annotate(f"Projected finish {proj_finish.day} {proj_finish:%b}", (idx_of(proj_finish), 0),
                        textcoords="offset points", xytext=(-10, 48), fontsize=13, color="#000000", ha="right",
                        weight="bold")
        else:
            ax.text(0.99, 0.55, "Projected line starts once the first\ntest case is automated",
                    transform=ax.transAxes, ha="right", va="top", fontsize=13, color="#000000")
        ax.set_xticks(xs)
        step = max(1, math.ceil(len(labels) / 12))  # long projections: label every step-th week only
        ax.set_xticklabels([l if (i % step == 0 or i == len(labels) - 1) else "" for i, l in enumerate(labels)],
                           fontsize=9 if len(labels) > 9 else 10)
        ax.tick_params(axis="y", labelsize=12)
        ax.set_ylim(bottom=-max(remaining, 1) * 0.03, top=max(remaining, 1) * 1.12)
        who = "people" if len(r["people"]) > 1 else "person"
        ax.set_title(f"{product} {tool}: items still to automate vs goal ({len(r['people'])} {who})",
                     fontsize=17, loc="left", weight="bold")
        ax.legend(fontsize=12, frameon=False, loc="upper right")
    fig.text(0.01, 0.01, f"{snap}. Plan = open count today minus the team's daily plan rate per working day. "
             "Projected = same, at the pace of the last up to 20 working days. No work 3 Dec, 21 Dec - 1 Jan, 14-15 Jan.",
             fontsize=11, color="#6b7280")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    path = os.path.join(out, f"{product}_1_burndown.png")
    fig.savefig(path, facecolor="white")
    plt.close(fig)
    return path


def chart_weekly(out, product, res, snap):
    labels = [w for w, _ in PLAN[product]["weeks"]]
    fig, axes = plt.subplots(1, 2, figsize=(19.2, 6.0), dpi=100)
    for ax, (tool, r) in zip(axes, res.items()):
        style(ax)
        gp = [x for x, _ in r["wk"]]
        actual = r.get("actual_weeks") or [None] * len(labels)
        lbls = labels
        pre = r.get("prestart")
        if pre:  # work labelled before the plan started, shown first
            lbls = ["Before the\nplan started\n(" + pre["label"] + ")"] + labels
            gp = [0] + gp
            actual = [pre["actual"]] + list(actual)
        xs, w = list(range(len(lbls))), 0.38
        b1 = ax.bar([x - w / 2 for x in xs], gp, width=w, color=C_PLAN, label="Goal (plan)")
        act_vals = [a if a is not None else 0 for a in actual]
        b2 = ax.bar([x + w / 2 for x in xs], act_vals, width=w, color=C_ACTUAL, label="Actual")
        for b in b1:
            h = b.get_height()
            if h > 0:
                ax.annotate(f"{int(h):,}", (b.get_x() + b.get_width() / 2, h), textcoords="offset points",
                            xytext=(0, 4), ha="center", fontsize=11)
        for b, a in zip(b2, actual):
            if a is not None:
                ax.annotate(f"{int(a):,}", (b.get_x() + b.get_width() / 2, b.get_height()),
                            textcoords="offset points", xytext=(0, 4), ha="center", fontsize=11, color=C_ACTUAL)
        ax.set_xticks(xs)
        ax.set_xticklabels(lbls, fontsize=11 if pre else 12)
        ax.tick_params(axis="y", labelsize=12)
        ax.set_ylim(0, max(gp + act_vals + [1]) * 1.3)
        ax.set_title(f"{product} {tool}: automated per week vs goal", fontsize=17, loc="left", weight="bold")
        ax.legend(fontsize=13, frameon=False, loc="upper left", ncol=2)
    fig.text(0.01, 0.01, snap + ". Goal per week = drop in the plan line, capped at the open count. Actual = label "
             "Automated added in that week (blank until the week starts).", fontsize=11, color="#6b7280")
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    path = os.path.join(out, f"{product}_2_weekly_goal.png")
    fig.savefig(path, facecolor="white")
    plt.close(fig)
    return path


def chart_qa(out, product, res, snap):
    labels = [w for w, _ in PLAN[product]["weeks"]]
    fig, ax = plt.subplots(figsize=(19.2, 5.2), dpi=100)
    style(ax)
    xs = list(range(len(labels)))
    rows = []
    for tool, r in res.items():
        parts = [split(x, len(r["people"])) for x, _ in r["wk"]]
        for i, person in enumerate(r["people"]):
            rows.append((person, tool, [parts[w][i] for w in range(len(labels))]))
    totals = [sum(v[w] for _, _, v in rows) for w in range(len(labels))]
    bottoms = [0] * len(labels)
    for ci, (person, tool, vals) in enumerate(rows):
        bars = ax.bar(xs, vals, bottom=bottoms, color=PEOPLE_COLORS[ci % len(PEOPLE_COLORS)],
                      label=f"{person} ({tool})", width=0.6, edgecolor="white")
        for b, v, bt in zip(bars, vals, bottoms):
            if v >= max(8, 0.04 * max(totals + [1])):
                ax.text(b.get_x() + b.get_width() / 2, bt + v / 2, str(v), ha="center", va="center",
                        color="white", fontsize=11)
        bottoms = [a + b for a, b in zip(bottoms, vals)]
    ax.set_xticks(xs)
    ax.set_xticklabels(labels, fontsize=12)
    ax.tick_params(axis="y", labelsize=12)
    ax.set_ylim(0, max(totals + [1]) * 1.22)
    ax.set_title(f"{product}: automated per week by QA (plan goal)", fontsize=17, loc="left", weight="bold")
    ax.legend(fontsize=12, frameon=False, ncol=4, loc="upper right")
    fig.text(0.01, 0.01, snap + ". Goal split evenly across the QA on each tool. Actuals per QA are not tracked in Jira.",
             fontsize=11, color="#6b7280")
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    path = os.path.join(out, f"{product}_3_by_qa.png")
    fig.savefig(path, facecolor="white")
    plt.close(fig)
    return path


def bucket_of(day, starts):
    """0 = before the first plan week, 1..N = plan week; holiday dates fall in the earlier week."""
    if day < starts[0]:
        return 0
    idx = 0
    for i, s in enumerate(starts):
        if s <= day:
            idx = i
    return idx + 1


def fetch_actuals():
    """Who added the label Automated, per QA per plan week, from the issue change history."""
    out = {}
    for product, base in BASES.items():
        name_to_qa = {n: qa for qa, names in QA_ACCOUNTS[product].items() for n in names}
        starts = WEEK_STARTS[product]
        nb = len(starts) + 1
        counts = {qa: [0] * nb for qa in QA_ACCOUNTS[product]}
        others = [0] * nb
        other_names = {}
        tool_dates = {"Playwright": {}, "TestComplete": {}}
        tool_keys = {"Playwright": {}, "TestComplete": {}}  # date -> issue keys, for links on the page
        by_person = {}  # who added the Automated label -> tool ("Playwright", "TestComplete", "None") -> day -> keys
        token = None
        while True:
            body = {"jql": f"{base} and labels = Automated", "fields": ["labels", "created", "creator"],
                    "expand": "changelog", "maxResults": 100}
            if token:
                body["nextPageToken"] = token
            res = api("POST", "/rest/api/3/search/jql", body)
            for issue in res.get("issues", []):
                added = None
                for h in issue.get("changelog", {}).get("histories", []):
                    for it in h.get("items", []):
                        if it.get("field") == "labels":
                            # Jira's JQL ignores the case of a label, so the history check does too
                            # ("automated" counts the same as "Automated").
                            before = (it.get("fromString") or "").lower().split()
                            after = (it.get("toString") or "").lower().split()
                            if "automated" in after and "automated" not in before:
                                if added is None or h["created"] > added[1]:
                                    added = (h["author"]["displayName"], h["created"])
                # No label-add event means the label was on the issue from creation: credit the creator, on the created day.
                creator = (issue["fields"].get("creator") or {}).get("displayName") or "(unknown creator)"
                who, when = added if added else (creator, issue["fields"]["created"])
                day = local_day(when)
                b = bucket_of(day, starts)
                labels_lc = {x.lower() for x in issue["fields"].get("labels", [])}
                for tool_name in ("Playwright", "TestComplete"):
                    if tool_name.lower() in labels_lc:
                        td = tool_dates[tool_name]
                        td[day] = td.get(day, 0) + 1
                        tool_keys[tool_name].setdefault(day, []).append(issue["key"])
                tools_here = [t for t in ("Playwright", "TestComplete") if t.lower() in labels_lc]
                for t in (tools_here or ["None"]):
                    by_person.setdefault(who, {}).setdefault(t, {}).setdefault(day, []).append(issue["key"])
                qa = name_to_qa.get(who)
                if qa:
                    counts[qa][b] += 1
                else:
                    others[b] += 1
                    other_names[who] = other_names.get(who, 0) + 1
            token = res.get("nextPageToken")
            if not token:
                break
        out[product] = {"counts": counts, "others": others, "other_names": other_names,
                        "tool_dates": tool_dates, "tool_keys": tool_keys,
                        "by_person": by_person}
    return out


def chart_qa2(out, product, res, snap, actuals):
    """Per QA per week: light bar = plan goal, solid bar = actual (label Automated added by that QA)."""
    weeks = [w for w, _ in PLAN[product]["weeks"]]
    labels = ["Before\nstart"] + weeks
    goals = {}
    for tool, r in res.items():
        parts = [split(x, len(r["people"])) for x, _ in r["wk"]]
        for i, person in enumerate(r["people"]):
            goals[person] = [0] + [parts[w][i] for w in range(len(weeks))]
    people = list(goals)
    fig, ax = plt.subplots(figsize=(19.2, 5.2), dpi=100)
    style(ax)
    n = len(people)
    width = 0.8 / n
    ymax = 1
    for pi, person in enumerate(people):
        color = PEOPLE_COLORS[pi % len(PEOPLE_COLORS)]
        act = (actuals or {}).get("counts", {}).get(person, [0] * len(labels))
        for wi in range(len(labels)):
            x = wi - 0.4 + width * (pi + 0.5)
            g, a = goals[person][wi], act[wi]
            ymax = max(ymax, g, a)
            ax.bar(x - width / 4, g, width=width / 2, color=color, alpha=0.35, edgecolor=color)
            ax.bar(x + width / 4, a, width=width / 2, color=color)
            if g:
                ax.text(x - width / 4, g + ymax * 0.01, str(g), ha="center", va="bottom", fontsize=8, color="#374151")
            if a:
                ax.text(x + width / 4, a + ymax * 0.01, str(a), ha="center", va="bottom", fontsize=8, color="#111827", weight="bold")
    from matplotlib.patches import Patch
    handles = [Patch(color=PEOPLE_COLORS[i % len(PEOPLE_COLORS)], label=p) for i, p in enumerate(people)]
    handles += [Patch(facecolor="#9ca3af", alpha=0.35, label="Plan goal (light)"), Patch(facecolor="#374151", label="Actual (solid)")]
    ax.set_xticks(range(len(labels)))
    ax.set_xticklabels(labels, fontsize=12)
    ax.tick_params(axis="y", labelsize=12)
    ax.set_ylim(0, ymax * 1.25)
    ax.set_title(f"{product}: automated per week by QA, plan goal vs actual", fontsize=17, loc="left", weight="bold")
    ax.legend(handles=handles, fontsize=11, frameon=False, ncol=len(handles), loc="upper right")
    oth = sum((actuals or {}).get("others", []))
    names = ", ".join(f"{k} {v}" for k, v in (actuals or {}).get("other_names", {}).items())
    note = f"Automated by someone not listed: {oth}" + (f" ({names})" if names else "")
    fig.text(0.01, 0.01, f"{snap}. Actual = label Automated added by that QA's Jira account. {note}.", fontsize=11, color="#6b7280")
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    path = os.path.join(out, f"{product}_3_by_qa.png")
    fig.savefig(path, facecolor="white")
    plt.close(fig)
    return path


def multipart(filename, content):
    boundary = uuid.uuid4().hex
    ctype = mimetypes.guess_type(filename)[0] or "application/octet-stream"
    body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{filename}\"\r\n"
            f"Content-Type: {ctype}\r\n\r\n").encode() + content + f"\r\n--{boundary}\r\n".encode()
    body += (f"Content-Disposition: form-data; name=\"minorEdit\"\r\n\r\ntrue\r\n--{boundary}--\r\n").encode()
    return body, {"Content-Type": f"multipart/form-data; boundary={boundary}", "X-Atlassian-Token": "no-check"}


def upload(page_id, path):
    name = os.path.basename(path)
    content = open(path, "rb").read()
    q = urllib.parse.quote(name)
    # v1 GET child/attachment is retired (410) on this site; v2 lists attachments. v1 POST upload still works.
    found = api("GET", f"/wiki/api/v2/pages/{page_id}/attachments?filename={q}")
    found["results"] = [a for a in found.get("results", []) if a.get("title") == name]
    body, hdr = multipart(name, content)
    if found.get("results"):
        att = found["results"][0]["id"]
        res = api("POST", f"/wiki/rest/api/content/{page_id}/child/attachment/{att}/data", headers=hdr, raw=body)
        return name, "updated", res.get("extensions", {}).get("fileId")
    res = api("POST", f"/wiki/rest/api/content/{page_id}/child/attachment", headers=hdr, raw=body)
    first = (res.get("results") or [res])[0]
    return name, "created", first.get("extensions", {}).get("fileId")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="charts")
    ap.add_argument("--no-upload", action="store_true")
    ap.add_argument("--offline", action="store_true")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    counts = OFFLINE_COUNTS if args.offline else live_counts()
    today = datetime.date.today()
    snap = f"Source: Jira, label Bedrock-Test, {today:%d %b %Y}"
    actuals = {} if args.offline else fetch_actuals()
    with open(os.path.join(args.out, "actuals.json"), "w", encoding="utf-8") as fh:
        json.dump(actuals, fh, indent=2)
    files = []
    for product in PLAN:
        res = compute(product, counts)
        add_projection(product, res, actuals.get(product), today)
        files += [chart_burndown(args.out, product, res, snap, today),
                  chart_weekly(args.out, product, res, snap)]
    print("rendered:", ", ".join(os.path.basename(f) for f in files))
    if args.no_upload or args.offline:
        return
    page_id = os.environ.get("CHARTS_PAGE_ID")
    if not page_id:
        sys.exit("Set CHARTS_PAGE_ID to the Confluence page id that holds the chart attachments.")
    for f in files:
        name, action, file_id = upload(page_id, f)
        print(f"{action}: {name} (fileId {file_id})")


if __name__ == "__main__":
    main()
