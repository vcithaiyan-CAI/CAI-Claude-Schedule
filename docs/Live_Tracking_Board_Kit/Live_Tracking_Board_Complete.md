# Live tracking board kit

This folder is a ready-to-adapt copy of the Bedrock Test Automation live board: the two scripts, a task prompt for a scheduler, and the guide below.

```
Live_Tracking_Board_Kit/
  README.md                    this guide, with the placeholder table below
  Live_Tracking_Board_Complete.md  EVERYTHING in one file: this guide, the placeholder table, both full scripts and the task prompt (easiest to share)
  Live_Tracking_Board_Guide.md the same guide without the placeholder table (for pasting elsewhere)
  scheduled_task_prompt.txt    prompt for a Claude scheduled task (or use any scheduler)
  tools/
    bedrock_charts.py          Jira counts and change history, calendar, projection, matplotlib charts, Confluence upload
    bedrock_page.py            builds the whole page body and publishes it (the entry point)
  charts/                      output: PNGs, page.html, actuals.json, history.json
```

## Before the first run, replace these placeholders

The scripts were sanitised: internal IDs and names are replaced with placeholders, so they will not work until you fill them in.

| Placeholder | Where | Replace with |
|---|---|---|
| `YOUR-SITE.atlassian.net` | `SITE` in `bedrock_charts.py`, links in `bedrock_page.py` | Your Atlassian site |
| `<FILTER_ID_A>`, `<FILTER_ID_B>`, `<FILTER_ID_C>`, `<FILTER_ID_D>` and `FILTER_ID_A` ... in `FILTER_LINKS` | `BASES`, `FILTER_LINKS` | Your own Jira filter IDs (or rewrite the JQL) |
| `YOUR_PAGE_ID` | `PAGE_ID_DEFAULT` in `bedrock_page.py` | The numeric ID of your Confluence page (or set `BEDROCK_PAGE_ID`) |
| `Person A` ... `Person G` | `PLAN`, `QA_ACCOUNTS`, info-panel text | Your team's names, and for `QA_ACCOUNTS` their Jira display names |
| Product names `Monarch` and `iQuote`, labels `Bedrock-Test`, `Playwright`, `TestComplete`, `Automated`, dates and rates | config block and page text | Your own products, labels, dates and rates |

The two products, two tools and Dec 2026 – Jan 2027 dates are example values from the original board.

Check for leftovers with a text search for `Person `, `YOUR`, `<FILTER` and `Bedrock` before you publish.

---

# Live tracking board: automation progress from Jira to Confluence

A guide to the "Bedrock Test Automation — Live Status" board, written so another team can build the same thing for their own backlog. The board is one Confluence page that rebuilds itself every day from live Jira data: progress tables, burndown charts with a projected finish date, weekly goals against actuals, and a daily history log.

The example used throughout is automating Zephyr test cases for two products (Monarch and iQuote) with two tools (Playwright and TestComplete). Everything that is specific to that example sits in a small config block at the top of two scripts, so reusing it means editing those values, not the logic.

---

## 1. What the board shows

One Confluence page, rebuilt in full on every run:

| Section | Content |
|---|---|
| Info panel | Goal, working window, per-person rates, team resources, links to the Jira searches |
| 1. Progress by track | In scope, automated, yet to automate and blocked: Total, per product, and per product and tool |
| 2, 3. One section per product | **Two charts**: a burndown ("items still to automate vs goal") with the plan line, the projected line at the current pace, today's actual, the deadline, and markers for the goal finish and the projected finish; and a weekly chart of goal vs actual. Below them: a **projected time to finish** table (goal finish, pace so far, projected finish, rate needed) and a weekly goal vs actual table per tool |
| Defects found by automation | Bugs raised during test automation (see section 4): summary table (found, open, closed, open P1–P2, found this week, oldest open, found per 100 automated), and split by tool. Every number links to Jira, and a link bar at the top opens all, open and open P1–P2 defects |
| Risks | Rows calculated from the live numbers, including open P1–P2 defects and defects with no tool label |
| Daily history | One row per day: remaining per product and tool, total automated |
| New test cases | Test cases created on or after a cut-off date: a summary per product and in total (new, automated, yet to automate, blocked, new this week) and a week-by-week table (Monday to Sunday). A "Not in any filter" column shows new scope-label test cases that match none of the scope filters. Every number links to Jira |
| Definitions | How every number is worked out |
| Scope check (last section) | Two checks that should both read "None". (1) **Not counted:** test cases that carry the scope label but match none of the scope filters, so they are missing from every number; it shows why (missing required label, component in no filter list, no component), the component, whether the item is automated, and a link to open them all in Jira. (2) **Counted but missing a tool label:** in-scope test cases with neither the Playwright nor the TestComplete label, which appear in no tool row, burndown or weekly table; it groups them by component and lists them with a bulk-edit link. Findings also add a risk row |

**Drill-down links.** The numbers in the Automated and Blocked columns (progress tables), the Actual column (weekly tables) and the Test cases and Automated columns of the two scope-check tables (per component) are links that open the matching test cases in Jira. The track and tool totals use a JQL search (scope plus the done label). The weekly Actual numbers open the exact issues whose done label was added in that week, listed as `key in (...)` from the change history; a week with more than 300 items falls back to a JQL search of all done items for that tool updated since the week started, and the page says so.

The charts are PNG images attached to the same page (four in the example: a burndown and a weekly-goal chart for each of two products). Tables are plain Confluence tables, so people can read them without any macro or plugin.

The burndown chart's weekly axis runs to the later of the goal finish, the deadline and the projected finish, so a late projection is visible on the chart. Every weekly table and chart starts with a "Before the plan started" row: the test cases whose done label was added before the plan's first week. It is there for every tool, even when it is 0, so the weekly total always equals the Automated number in the progress table.

---

## 2. How it works

```
Jira (labels + saved filters)
        │  REST API: counts, issue change history
        ▼
bedrock_page.py  ──►  bedrock_charts.py  ──►  PNG charts (matplotlib)
        │                                        │
        │  builds the page body (Confluence storage format / HTML)
        ▼                                        ▼
Confluence REST API: upload chart attachments, then update the page body
        ▲
        │  once a day
Scheduler (Claude scheduled task, or Windows Task Scheduler / cron)
```

- **No database.** Jira is the source of truth. The only local state is `charts/history.json`, which keeps one row per day for the burn log. Back it up and do not delete it: deleting it resets the history table.
- **The page title is kept.** The script re-publishes the page under whatever title it currently has, so you can rename the page in Confluence at any time.
- **The page is set to full width.** Confluence pages default to a narrow, centred layout (about 760 px). After publishing, the script sets the page properties `content-appearance-published` and `content-appearance-draft` to `full-width`, so the tables and charts use the whole screen. It only changes them if they are not already set. You can also switch it by hand from the page's "•••" menu, but the script keeps it set if the page is recreated.
- **Counts, not issue lists.** Jira's `search/approximate-count` endpoint returns a number for any JQL, so the script stays fast even with thousands of issues.
- **Who did what** comes from the issue change history (`expand=changelog`), not from the assignee field.
- **The page is rebuilt from scratch every run.** Never hand-edit it: the next run overwrites your changes.

---

## 3. Prerequisites

- Jira Cloud and Confluence Cloud on the same Atlassian site.
- An Atlassian account that can read the Jira project and edit the Confluence page.
- An Atlassian API token for that account (created at `id.atlassian.com` under Security, API tokens).
- Python 3.10 or later with `matplotlib` (`pip install matplotlib`). The scripts use only the standard library otherwise (`urllib`, `json`, `datetime`).
- A scheduler that can run a command once a day (see section 8).

### Tools and utilities used

| Job | Tool | Notes |
|---|---|---|
| **Drawing the graphs** | **matplotlib** (`pip install matplotlib`, version 3.x; we used 3.11) with the headless **Agg** backend | Draws every chart to a PNG file with no screen needed, so it runs fine from a scheduler. Chart size is set in code (`figsize` × `dpi`, e.g. 19.2 × 7.6 inches at 100 dpi gives 1920 × 760 px). Uses the default DejaVu fonts, which ship with matplotlib. |
| Chart types used | Line chart with markers (burndown, plan and projected lines), vertical dotted line (deadline), grouped bar chart (weekly goal vs actual) | Step lines (`drawstyle="steps-post"`) are an option if you want weekends and holidays to show as flat steps. |
| Talking to Jira and Confluence | Python standard library only: `urllib`, `json`, `base64` | No `requests` package needed. Authentication is HTTP basic auth with email and API token. |
| Dates and calendar | Python `datetime` | Working-day maths (weekends and holidays skipped) is plain Python in the script. |
| Page content | Confluence **storage format** (XHTML) built as a string, with `<ac:image>` for the charts | No macros or plugins, so it works on any Cloud site. |
| Scheduling | Claude scheduled task, Windows Task Scheduler, or cron | Any tool that can run one command a day. |

**Alternatives for the graphs**, if your team prefers something else:

| Option | Good for | Watch out for |
|---|---|---|
| Plotly with `kaleido` | Nicer default styling, easy to export PNG | An extra dependency to install on the scheduler machine |
| Pillow (`PIL`) | Very simple charts with no big dependency | You draw the axes and labels yourself |
| Excel or Power BI | Teams that already live in Office | Harder to automate and attach to a Confluence page |
| Confluence **Jira chart macros** | Zero code, always live | Cannot draw a plan line, a projected line and actuals together, and only supports fixed chart types (created vs resolved, pie, two-dimensional) |
| Hosted chart-image services (for example QuickChart) | No local install | Your numbers leave your network. Avoid for internal data. |

---

## 4. How the work is modelled in Jira

The board needs four conventions. They are what make it work without assignees.

| Convention | Used for |
|---|---|
| A **label that scopes the work**, e.g. `Bedrock-Test`, plus saved **filters** that select the issues | "In scope" |
| A **tool label** on each item, e.g. `Playwright` or `TestComplete` | Splits progress and rates per tool |
| A **done label**, e.g. `Automated` | "Automated" (Jira status is deliberately not used) |
| The **date the done label was added** (from the change history) | Weekly actuals, pace, projected finish |

Why labels and not status or assignee: the items were not assigned to everyone, and Jira status did not reflect whether a test case was automated. If your team already has a reliable status workflow, you can swap the "automated" JQL for a status condition (see section 6).

Example JQL (Monarch):

```text
In scope:          filter in (<FILTER_A>, <FILTER_B>) and labels in (Bedrock-Test)
Per tool:          ... and labels = Playwright
Automated:         ... and labels = Automated
Automated + tool:  ... and labels = Automated and labels = Playwright
```

Tip: have people add the tool label when the item is created. Items with no tool label are counted in the totals but not in any burndown, and the board reports how many there are.

**Defects.** Bugs the team finds while automating are tracked separately from the test cases. They are found with a JQL of their own (`DEFECT_BASE`: the scope label plus `type = Bug`), split by Jira project, and by the bug's own tool label. Ask people to put the scope label and the tool label on every defect they raise; the board reports defects with no tool label.

---

## 5. What you need to configure

All in `tools/bedrock_charts.py` and `tools/bedrock_page.py`.

| Setting | Where | Meaning |
|---|---|---|
| `SITE` | `bedrock_charts.py` | Your Atlassian site, e.g. `https://yourteam.atlassian.net` |
| `BASES` | `bedrock_charts.py` | The JQL base that selects each product's items |
| `PLAN[product]["weeks"]` | `bedrock_charts.py` | The plan weeks: label and number of working days in each |
| `PLAN[product]["people"]` | `bedrock_charts.py` | People per tool (only the count drives the rates; names are labels) |
| `RATE` | `bedrock_charts.py` | Plan rate per person per day for each tool |
| `QA_ACCOUNTS` | `bedrock_charts.py` | Jira display names for each person (only needed if you show per-person actuals) |
| `WEEKS` | `bedrock_charts.py` | The plan weeks as calendar weeks (Monday to Sunday): label and number of working days. Holiday weeks stay in the list with 0 working days, so work done during a break is still counted |
| `WEEK_STARTS` (and `WEEK_ENDS`, derived as start + 6 days) | `bedrock_charts.py`, `bedrock_page.py` | The Monday each plan week starts. One entry per week in `WEEKS` |
| `COUNT_TZ` | `bedrock_charts.py` | Time zone that decides which day a label belongs to (the example uses India time, +05:30) |
| `NON_WORKING` | `bedrock_charts.py` | Holidays and shutdowns that do not count as working days |
| `EXEC_START`, `END_DATE` | `bedrock_charts.py` | When work starts and the deadline, per product |
| `FILTER_LINKS` | `bedrock_page.py` | Links shown on the page |
| `NEW_FROM` | `bedrock_page.py` | Cut-off date for "new test cases": created on or after this day. Weeks in the new-test-cases table start from it |
| `DEFECT_BASE`, `PROJECT_KEYS` | `bedrock_page.py` | The JQL that finds the defects (here: scope label plus issue type Bug) and the Jira project key for each product, used to split them. Set `DEFECT_BASE` to your own defect query |
| `PAGE_ID_DEFAULT` | `bedrock_page.py` | The Confluence page that gets rebuilt (or set `BEDROCK_PAGE_ID`) |
| `OFFLINE_COUNTS` | `bedrock_charts.py` | Built-in counts used only by the `--offline` smoke test |
| `image(name, width=1375)` | `bedrock_page.py` | How wide each chart is shown on the page, in pixels. The PNGs are 1920 px wide, so anything up to that stays sharp. Use a larger value on a full-width page |
| Page text | `build_html` in `bedrock_page.py` | Goal, window, resource sentences in the info panel, risks, definitions |

**Dates live in several places. Change them all together** when a start date, end date or holiday moves: `EXEC_START` and `END_DATE`, the weeks in `WEEKS` (add or remove a week there; one `WEEK_STARTS` Monday per week; `WEEK_ENDS` is derived), `COUNT_TZ` if the team works in another time zone, and the window sentence and the Definitions text in the page text (the risk rows read the dates from `END_DATE`). Missing one gives charts and text that disagree (this happened when one product's start date moved by a week). The holiday list `NON_WORKING` is shared by all products; if products have different calendars you need to make it per product.

One rule in `compute()` raises the plan rate when the stated rate could not finish the work inside the window (`rate = max(rate, ceil(open ÷ working days left, counted from today or the start date, whichever is later, to the end date))`), so the goal finish lands on the end date and does not drift as days pass. Remove it if you want the plan to use the stated rate as is.

---

## 6. Setup, step by step

1. **Copy the scripts.** Put `bedrock_charts.py` and `bedrock_page.py` in a `tools/` folder, and make an empty `charts/` folder next to it (output, history and chart images go there).
2. **Install Python and matplotlib.** Note the full path to the Python that has matplotlib. On some machines the Python on `PATH` is a different one (for example one bundled with another tool), so call the right one by full path in the scheduler.
3. **Create the Confluence page.** Create an empty page where the board will live and note its numeric ID (from the page URL). Set `PAGE_ID_DEFAULT` or the `BEDROCK_PAGE_ID` environment variable.
4. **Edit the config** from section 5 for your products, tools, people, dates and JQL.
5. **Create an API token** and store credentials as environment variables only, never in a file or in chat:

   ```powershell
   [Environment]::SetEnvironmentVariable("ATLASSIAN_EMAIL", "you@yourcompany.com", "User")
   [Environment]::SetEnvironmentVariable("ATLASSIAN_API_TOKEN", "<your token>", "User")
   ```

   Restart your terminal (or the app that launches the job) so the variables are picked up.
6. **Smoke test, then dry run.** First check that Python and matplotlib work, with no network and no credentials:

   ```powershell
   python tools/bedrock_charts.py --offline --out charts
   ```

   Then build the page and charts from live Jira without uploading or publishing:

   ```powershell
   python tools/bedrock_page.py --out charts --dry-run
   ```

   Open `charts/page.html` and the PNGs and check the numbers against Jira.
7. **Publish.** Run the same command without `--dry-run`. You should see one "created" or "updated" line per chart, "published version N", and a "full width:" line (which lists what it set the first time and says "already set" after that).
8. **Schedule it** (next section).

---

## 7. How the numbers are worked out

| Term | Calculation |
|---|---|
| In scope | Count of items matching the scope JQL |
| Automated | Items with the done label |
| Yet to automate | In scope minus automated (per tool: tool in scope minus tool automated) |
| Blocked | In-scope test cases carrying the label `Blocked` (per tool: also carrying the tool label). Any status. They stay in Yet to automate and in the burndown; the column only makes the blocked ones visible. The number links to the matching Jira list. Shows 0 until someone applies the label |
| Plan rate (team) | Rate per person × people on that tool |
| Plan line | Open count today minus plan rate × working days, never below 0 |
| Goal finish | The date the plan line reaches 0, counting working days only |
| Pace so far | Done labels added per working day over the last up to 20 working days (from the change history, any account). It counts from the start of execution; if labelling begins before the start date, it counts from the first labelled day. **Today counts as a working day once something was automated today.** |
| Projected finish | Open count ÷ pace, counted forward in working days |
| Needed a day to finish by the deadline | Open count ÷ working days left to the deadline |
| Weekly actual | Done labels added to items of that tool in that calendar week (Monday 00:00 to Sunday 23:59 in the time zone set by `COUNT_TZ`), any account. The day a label was added is taken in that time zone, not in UTC, so a late-evening label lands on the right day. Weekend labelling counts in the week that just ended. Labels dated before the first plan week are shown as "Before the plan started" |
| Defects found / open / closed | Found = all defects matching the defect JQL; open = status category not Done; closed = status category Done |
| Found per 100 automated | Defects found ÷ test cases automated × 100, per product and in total (`n/a` while nothing is automated) |
| Oldest open (days) | Today minus the created date of the oldest open defect |

Working days exclude weekends and everything in `NON_WORKING`.

**Before there is a pace.** Until the first test case of a tool is automated, the projected finish reads "after the first test case is automated" and the projected line is not drawn. If the pace is 0 after work has started, it reads "no progress yet". Work labelled before the plan started is shown as its own "Before the plan started" row in the weekly table and chart. It counts as automated in the progress table, but it is not part of the pace, and the burndown starts from the work that is still open.

**The burndown axis.** The weekly axis starts today and runs to the later of the goal finish, the deadline and the projected finish. With a very low pace the projection can be months out, so the chart labels every few weeks and keeps all the points.

---

## 8. Running it every day

Any scheduler works. The command is the same:

```powershell
$env:ATLASSIAN_EMAIL = [Environment]::GetEnvironmentVariable("ATLASSIAN_EMAIL","User")
$env:ATLASSIAN_API_TOKEN = [Environment]::GetEnvironmentVariable("ATLASSIAN_API_TOKEN","User")
$env:PYTHONIOENCODING = "utf-8"
& "<full path to python.exe>" "<path>\tools\bedrock_page.py" --out "<path>\charts"
```

- **Claude scheduled task (what we use).** A recurring task whose prompt runs the command above, checks for "published version N" and one "created" or "updated" line per chart (four in the example), and reports the version and totals. Tell it not to edit the page by hand and not to retry in a loop on failure. It runs only while the desktop app is open, and starts a few minutes after the set time. Update the expected number of chart lines in the prompt whenever you add or remove a chart.
- **Windows Task Scheduler / cron.** A daily trigger running the command. The machine must be on and the variables must be visible to the scheduled account.

---

## 9. Lessons learned (read before you rebuild it)

- **Run a dry run after every change** and look at the generated HTML and PNGs before publishing. Several bugs only showed up in the output.
- **Pin the Python.** A scheduled run failed once because the default `python` on `PATH` pointed to a copy without matplotlib. Use the full path.
- **Jira label history cannot be queried with JQL** (`labels CHANGED ...` is rejected). Read it from the issue change history instead (`expand=changelog` on the search).
- **Per-person actuals only work if each person labels from their own account.** If one account or a pipeline applies labels, all the work shows under that account. The board has a line for "automated by someone not listed", which made this visible. We later removed the fixed per-person tables (they used a hard-coded list of names). They came back in a dynamic form: the names are read from the label history, so nothing has to be configured, and an automation account shows up as its own row.
- **Do not use status or assignee** unless your team keeps them accurate. Labels were the one thing everyone could keep consistent.
- **The whole page is overwritten each run.** Keep notes and discussion on another page.
- **Bulk-created items distort the weekly trend.** The new-test-cases table shows when this happens, for example hundreds of cases created in one week. Many new test cases can also arrive already labelled as automated; the summary shows both numbers.
- **A single early pace is noisy.** With one day of data the projected finish is a rough guide: three test cases in two days projected a finish five months out. The 20-working-day window smooths it as data accumulates.
- **Count today, or new work is invisible.** The first version of the pace only counted completed days, so a tool whose first test cases were labelled today showed "no progress yet". Counting today once something has been automated fixed it.
- **Check that the done label is scoped.** One product had over a thousand issues with the done label that were outside the tracked scope, so "automated" looked large in Jira but was 0 on the board. Always count the done label inside the scope filters.
- **Dates move.** A product's start date changed by a week after the first build. See the note in section 5: update every place a date appears, then dry run.
- **Keep `history.json`.** It is the only local state. Without it the daily history table starts again.
- **The Claude Atlassian connector cannot upload attachments.** That is why the scripts use the REST API with an API token to attach the chart images.
- **Page titles.** Confluence restricts some characters in titles, but renaming through the REST API is easy: read the page, then PUT it back with the new title and the same body.
- **Every number should be a link.** Readers immediately ask "which ones?". Count cells link to a JQL search; weekly cells link to the exact issue keys (`key in (...)`), capped at 300 keys per link because very long URLs break.
- **Defects need the same labels as the test cases.** A defect with no scope label is invisible to the board, and one with no tool label cannot be split by tool. The board reports defects with no tool label so someone can fix them.
- **Long lists and links.** A link that lists every issue key breaks down at a few hundred keys (the address gets too long). Compress runs of consecutive keys into ranges, and keep a wider fallback search for the rare list that is still too long, marked so readers know it is not exact.
- **Label spelling.** Jira's search treated `Automated` and `automated` as the same label, so the progress numbers counted both, but a script that reads the change history and compares exact text counts only one spelling. The script now compares labels without case (the done label and the tool labels), so both spellings are attributed to the right person and week. Before that fix, 37 of 38 items were credited to the creation date and a placeholder name instead of the person who added the label. If the weekly total and the progress-table total ever differ, check the spelling first.
- **Show work done before the plan started.** Items labelled before the plan's first week count as automated in the progress table but fall in no plan week, which made one tool look like "zero results". A "Before the plan started" row in the weekly table fixes that and makes the weekly total equal the progress total.
- **A new section needs a new chart line in the scheduler's success check.** When the defects chart was added, the scheduled task's expected output changed from four to five chart lines.
- **Plan rate versus calendar.** If the plan rate is derived from "open ÷ days in the window" and the goal finish is counted from today, the goal finish can land a day after the deadline. Decide which one you want to be authoritative.
- **Confluence charts:** Confluence Jira chart macros cannot draw plan, projected and actual lines together, which is why the charts are images attached to the page.
- **Tokens:** treat the API token like a password. Keep it in environment variables, rotate it if it is ever shared, and never paste it into a chat, a ticket or a file in version control.

---

## 10. Adapting it for your team: checklist

- [ ] Agree the labels: scope label, tool labels, done label.
- [ ] Create saved Jira filters (or write the JQL) for each product or stream.
- [ ] Decide the plan: working window, holidays, people per tool, rate per person per day.
- [ ] Create the Confluence page and note its ID.
- [ ] Create an API token for a suitable account and set the environment variables.
- [ ] Edit the config block and the page text.
- [ ] Dry run, compare against Jira, publish.
- [ ] Schedule the daily run with the full Python path.
- [ ] Tell the team: how to label items, that the page is rebuilt daily, and where to leave comments.

---

## 11. Specification of the example board (requirements and decisions)

This is what the finished board does, and the decisions that shaped it. Use it as a starting spec for your own board.

**Data rules**

- Scope: Zephyr test cases (issue type Test) with the scope label, selected by saved filters, one set per product.
- "Automated" means the item has the done label. Jira status and assignee are not used, because items were not assigned to everyone.
- The tool (Playwright or TestComplete) is a label on each item. Items without a tool label are counted in totals only, and reported.
- Defects: Jira issues of type Bug with the scope label, raised by the team while automating. Product is the Jira project; tool is the bug's own tool label; "open" is status category not Done. "Found per 100 automated" = defects found ÷ test cases automated × 100.

**Targets and resources (example values)**

- Plan rate per person per day: Playwright 30, TestComplete 10. A higher "target" rate (40 and 15) was part of the first design and is no longer drawn in the progress sections.
- Team size: one product has 3 Playwright people and 1 TestComplete; the other has 2 and 1. The plan rate is raised where the stated rate could not finish inside the window.
- Window and calendar: each product has a start and an end date, with shared holidays excluded (see section 5).

**Page layout (in order)**

1. Info panel: goal, window, rates, resources, links.
2. Progress by track: Total, per product, then per product and tool, with In scope split into three columns (as of the cut-off date, added after it, and In scope Total), then Automated, Yet to automate, Blocked and Blocking Defects. The split uses the Jira creation date (`NEW_FROM`), so the first two columns add up to the Total. The Automated and Blocked numbers link to the Jira lists. Blocking Defects counts the distinct open Bug issues that a `Blocks` link ties to a blocked in-scope test case, and links to those bugs. The All / Total row counts each bug once.
3. One section per product:
   - burndown chart ("items still to automate vs goal"), weekly axis running to the projected finish
   - weekly-goal chart (goal vs actual)
   - projected time to finish table
   - weekly goal vs actual table per tool, with the Actual numbers linking to the exact issues
   - two "test cases automated per person" tables, one per tool: rows are Today and Yesterday, then the plan weeks so far newest first, then "Before the plan started" (always shown, even when 0), then Total; columns are the people found in the label history (whoever added the label Automated), plus a Total column. Today and Yesterday are already inside their week, so only the week rows and "Before the plan started" add up to Total; totals equal the by-tool progress numbers
4. Defects found by automation: a link bar to the defects in Jira, the summary table, and the by-tool table.
5. Risks (including open P1–P2 defects and uncounted test cases), daily history (with open defects and defects found to date), new test cases since the cut-off date (summary and per week), definitions.
6. Scope check (last section), two checks: (a) any test case labelled with the scope label that is outside every scope filter (the filters are read from `BASES`, and the check uses `filter not in (...)`); (b) any counted test case with no tool label, found with `labels not in (Playwright, TestComplete)` inside the scope.

**Behaviour**

- Everything is rebuilt once a weekday at 11:00 (cron `0 11 * * 1-5`, local time) and published to one page; the page is full width and the charts are shown at 1375 px.
- Projected finish uses the pace of the last up to 20 working days; it appears once the first test case is automated.
- The weekly goal table and chart start with a "Before the plan started" row (work labelled before the first plan week), so the weekly total matches the progress table.
- Charts are drawn with matplotlib (see section 3) and attached to the page; the page body is Confluence storage format.

**Things we tried and removed**

- Per-person (per-QA) chart with a fixed name list: replaced by the dynamic per-person table. The table depends on each person labelling from their own account; work labelled by an automation account shows under that account's name. If an item was created with the label already on it, the history has no label-add event; the creator is credited, on the day it was created.
- Separate "burndown to the finish date" chart: merged into the burndown chart by extending its weekly axis to the projected finish.
- Target lines and target columns in the progress sections.
- A separate charts page: the charts now live on the board page itself.
- A list of open defects (key, summary, priority, status, owner, age). It was built, then removed because the summary table and the "Open defects" and "Open P1–P2" links were enough. Easy to bring back if a team wants the detail on the page.

**Ideas not built yet**

- Link each defect to the test case that found it (Jira issue links), to show which automated tests are blocked by open defects.
- Flag defects that breach a target age (for example P1 fixed within a set number of days).

**How the example board evolved (change log, Dec 2026)**

| Step | What was added or changed |
|---|---|
| 1 | One page with progress tables and weekly goals, rebuilt daily from Jira with a script; charts drawn with matplotlib and attached to the page |
| 2 | Burndown with a plan line and a projected finish date from the current pace; the weekly axis runs to the projected end |
| 3 | Every Automated and Actual number became a link to the matching test cases in Jira |
| 4 | Page set to full width; charts shown at 1375 px |
| 5 | Defects found by automation: link bar, summary, by tool (a found-vs-closed-per-week chart and table was added at first, then removed in step 11) |
| 6 | Scope check at the bottom: test cases outside every filter, and counted test cases with no tool label, with linked counts |
| 7 | "Before the plan started" row in each weekly table and chart, so weekly totals equal the progress table |
| 8 | The open-defects list was removed (summary table and links were enough) |
| 9 | End date moved from the third week of January to the last Friday of January: one more plan week added, 31 working days, plan rate now uses the working days left, and the risk rows are built from the data (they list each tool whose goal or projected finish is after the end date) |
| 10 | Weekly counts became calendar weeks (Monday 00:00 to Sunday 23:59) in a set time zone (India time). Week 1 starts Monday 30 Nov; the holiday break became two weeks with a goal of 0 (9 plan weeks); the label day is converted to the set time zone instead of reading the date part of the Jira timestamp |
| 11 | The found-vs-closed-per-week chart and table were removed from the defects section; it keeps the link bar, the summary table and the by-tool table |
| 12 | A Blocked column was added to both progress tables: in-scope test cases with the label `Blocked`, with a link to the Jira list |
| 13 | The "test cases created per week" section was replaced by "New test cases added since <cut-off date>": created on or after the cut-off date (1 Dec 2026 in the example), a summary per product and total with automated / yet to automate / blocked / new this week, and a Monday-to-Sunday weekly table with a "Not in any filter" column |
| 14 | Per-person tables, one per product and tool (four in the example), show test cases automated per person. Names are not configured: they are whoever added the label Automated in the change history. Rows are weeks, columns are people. Counts link to the issues and reconcile with the progress table |
| 15 | The per-person tables were turned around: weeks in the rows, people in the columns, and a separate table for each tool |
| 16 | The change-history check became case-insensitive for the done label and the tool labels, so items labelled in lowercase (for example by a pipeline) are credited to the person and the week of the label, not to "(label from creation)" and the creation date |
| 17 | Every non-zero count in the per-person and new-test-cases tables became a link. Large lists (hundreds of keys) used to show as plain numbers; the link now compresses consecutive keys into ranges (`key >= A and key <= B`) so it stays short, and only falls back to a wider search (marked with *) if it would still be too long. The Yet to automate count in the new-test-cases summary became a link too |
| 18 | The refresh moved from every day at 09:30 to weekdays at 11:00 (cron `0 11 * * 1-5`). The daily history gets no Saturday or Sunday rows; a weekend's changes show in Monday's run |
| 19 | Items created with the done label already on them (no label-add event in the history) are credited to their creator, on the created day, instead of a "(label from creation)" row |
| 20 | Per-person tables: "Before the plan started" is always the first row (even when 0), followed by Today and Yesterday rows, then the weeks |
| 21 | Per-person tables: Today and Yesterday rows first, then the weeks newest first, then "Before the plan started" (above Total) |
| 22 | Progress by track: In scope is split into three columns, "as of 1 Dec" (created before the cut-off), "added after 1 Dec" (created on or after it) and "In scope (Total)"; the same split is in the by-tool table. The cut-off is the single `NEW_FROM` setting |
| 23 | Progress by track: a last column, "Blocking Defects", counts distinct open Bug issues linked by a `Blocks` link from the blocked in-scope test cases (other link types such as Relates or Bonfire Testing are not counted). It links to those bugs in Jira |
| 24 | New section at the end of the product sections: "All products: test cases automated per person", one table with weeks in rows and people in columns, summed across Monarch and iQuote and across Playwright and TestComplete. Rows and totals follow the same rules as the product tables, and the Total row equals the sum of the four product tables |
| 25 | Progress by track: a "% automated" column sits after Automated. It is Automated divided by In scope (Total), to one decimal place, for All / Total, Monarch and iQuote |
| 26 | Progress by track, by-tool table: a "% automated" column sits after Automated, using the same rule for each product and tool (tool Automated divided by tool In scope (Total)) |
| 27 | Progress by track: the Yet to automate numbers, in both tables, are links to the in-scope test cases that do not have the label Automated |

---

## 12. Troubleshooting: "it is marked automated but the board does not show it"

Work through these in order. The last one is the most common.

1. **Is the item in scope?** It must match the scope filters and carry the scope label. Test it in Jira with a search like `key = ABC-123 and filter in (<your filters>) and labels in (<scope label>)`. If it returns nothing, the board correctly ignores it. (We found over a thousand items in one project with the done label that were outside the tracked scope.)
   **If your scope filters list components by hand** (for example to split one project between two products), every new component falls outside them until someone adds it. The board now runs this check itself and shows the result in its last section ("Scope check"), so a gap is visible the day it appears. The check is: `project in (<projects>) AND issuetype = Test AND labels in (<scope label>) AND status != Closed AND filter not in (<all scope filters>)`. Use `filter not in (...)`: wrapping `filter in (...)` in `NOT (...)` returned wrong results in our tests. Typical causes are a new component, a component spelled slightly differently from the filter's list ("Account Receivable" vs "Accounts Receivable"), and a missing label that the filters require (for example `Regression`).
2. **Is the done label spelled exactly right?** The board counts the label `Automated` as written. A different spelling or an item still marked "automated" only in a spreadsheet or in Zephyr is not counted.
3. **Does it have a tool label?** Without `Playwright` or `TestComplete` the item counts in the track totals but not in the per-tool rows, burndown or weekly tables, and the board reports how many items have no tool label.
4. **When was the label added?** The board shows the state as of its last run. A label added after the last run appears after the next run (the daily one, or run the script yourself). In our case nine test cases were labelled eight minutes after the 09:57 build, so the page showed 0 until the next build.
5. **Which week does it count in?** The weekly Actual numbers use the date the label was added, from the change history, not the date the test was written. Labels added before the plan starts show in the "Before the plan started" row, not in a plan week (for example 22 iQuote TestComplete test cases were labelled the week before the plan began, so the plan weeks read 0 while the progress table reads 22).
6. **Still wrong?** Run a dry run (`--dry-run`) and open `charts/page.html`, then compare its progress table with a Jira search for the same scope and labels. If the dry run is right and the page is wrong, the page is stale: publish again.

**Information that is not in Jira cannot be shown.** For example, which test run or set an item belongs to ("Set 1", "Set 2") is not tracked unless it is a label or a field. If you want it on the board, agree a label such as `Set-1`, and the script can group by it.

---

## Appendix: API calls used

All with HTTP basic auth (email and API token).

| Purpose | Call |
|---|---|
| Count issues for a JQL | `POST /rest/api/3/search/approximate-count` with `{"jql": "..."}` |
| Issues with change history | `POST /rest/api/3/search/jql` with `{"jql": "...", "fields": ["labels","created"], "expand": "changelog", "maxResults": 100}` and `nextPageToken` for paging |
| Defects with their dates, priority and labels | `POST /rest/api/3/search/jql` with `{"jql": "<defect JQL> ORDER BY created ASC", "fields": ["summary","priority","status","created","updated","resolutiondate","assignee","labels","project"], "maxResults": 100}` and `nextPageToken` for paging |
| Read page version | `GET /wiki/rest/api/content/{id}?expand=version` |
| Upload a chart | `POST /wiki/rest/api/content/{id}/child/attachment` (multipart, header `X-Atlassian-Token: no-check`) |
| Replace an existing chart | `POST /wiki/rest/api/content/{id}/child/attachment/{attachmentId}/data` |
| Set full width | `GET /wiki/rest/api/content/{id}/property/content-appearance-published` (and `-draft`); if missing, `POST /wiki/rest/api/content/{id}/property` with `{"key": "...", "value": "full-width"}`; if different, `PUT` the same path with the next version number |
| Publish the page body | `PUT /wiki/rest/api/content/{id}` with the next version number and the body in storage format; charts are embedded as `<ac:image><ri:attachment ri:filename="..." /></ac:image>` |

---

## Appendix: the complete files

If you only have this one file, copy each block below into a file with the name shown, in the folder layout from the top of this document. Replace the placeholders first (see the table at the top).

### tools/bedrock_charts.py

```python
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

SITE = "https://YOUR-SITE.atlassian.net"
BASES = {
    "Monarch": "filter in (<FILTER_ID_A>, <FILTER_ID_B>) and labels in (Bedrock-Test)",
    "iQuote": "filter in (<FILTER_ID_C>, <FILTER_ID_D>) and labels in (Bedrock-Test)",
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
        people={"Playwright": ["Person A", "Person B", "Person C"], "TestComplete": ["Person D"]},
        end="29 Jan 2027"),
    "iQuote": dict(
        weeks=WEEKS,
        people={"Playwright": ["Person E", "Person F"], "TestComplete": ["Person G"]},
        end="29 Jan 2027"),
}
RATE = {"Playwright": (30, 40), "TestComplete": (10, 15)}  # per person per day: plan, target
OFFLINE_COUNTS = {
    "Monarch": {"Playwright": (3106, 14), "TestComplete": (197, 0)},
    "iQuote": {"Playwright": (1267, 0), "TestComplete": (146, 0)},
}

# Jira display names (as the change history shows them) for each QA. Confirmed 1 Dec 2026.
QA_ACCOUNTS = {
    "Monarch": {"Person A": ["Person A Jira Display Name"], "Person B": ["Person B Jira Display Name"],
                "Person C": ["Person C Jira Display Name"], "Person D": ["Person D Jira Display Name"]},
    "iQuote": {"Person E": ["Person E Jira Display Name"], "Person F": ["Person F Jira Display Name", "Person F Alternate Display Name"],
               "Person G": ["Person G Jira Display Name"]},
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
        rp, rt = RATE[tool][0] * n, RATE[tool][1] * n
        # The plan must finish by the end date: raise the rate if needed, using the working days still left.
        left = len(work_days(max(datetime.date.today(), EXEC_START[product]), END_DATE[product])) or 1
        rp = max(rp, math.ceil(start / left))
        rt = max(rt, rp)
        res[tool] = dict(start=start, rp=rp, rt=rt, people=people,
                         bp=burn(start, rp, days), bt=burn(start, rt, days))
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
        gp = [x for x, _ in r["bp"]]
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
        parts = [split(x, len(r["people"])) for x, _ in r["bp"]]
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
        parts = [split(x, len(r["people"])) for x, _ in r["bp"]]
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
```

### tools/bedrock_page.py

```python
"""Build the whole Bedrock Test Automation page (text, tables and charts) from live Jira
counts and publish it to one Confluence page. Reuses the chart code in bedrock_charts.py.

Environment (never stored in files):
  ATLASSIAN_EMAIL, ATLASSIAN_API_TOKEN   Atlassian account email and API token
  BEDROCK_PAGE_ID                        optional, default YOUR_PAGE_ID (the Confluence page to rebuild)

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

PAGE_ID_DEFAULT = "YOUR_PAGE_ID"
CHARTS_URL = None
FILTER_LINKS = {
    "Monarch": "filter%20in%20(FILTER_ID_A%2C%20FILTER_ID_B)%20and%20labels%20in%20(Bedrock-Test)",
    "iQuote": "filter%20in%20(FILTER_ID_C%2C%20FILTER_ID_D)%20and%20labels%20in%20(Bedrock-Test)",
}
# Each plan week ends on its Sunday (weeks are Monday 00:00 to Sunday 23:59, IST).
WEEK_ENDS = {p: [(datetime.date.fromisoformat(s) + datetime.timedelta(days=6)).isoformat() for s in starts]
             for p, starts in bc.WEEK_STARTS.items()}
NEW_FROM = datetime.date(2026, 12, 1)  # test cases created on or after this day count as "new" (IST calendar days)
SEED_HISTORY = {}
SEED_NOTE = ""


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
      "<p><strong>Goal rate (per person per day):</strong> Playwright 30 plan, 40 target · TestComplete 10 plan, "
      "15 target. The plan is raised where needed so it finishes inside the window (5-6 weeks); the team pace shown in each table is the plan pace actually used.</p>"
      "<p><strong>QA resources:</strong> Monarch: Playwright Person A, Person B, Person C (3), TestComplete Person D (1) · "
      "iQuote: Playwright Person E, Person F (2), TestComplete Person G (1). Team rate per day (plan, raised where needed / target): "
      + " · ".join(f"{pr} {tl} {res_by_product[pr][tl]['rp']} / {res_by_product[pr][tl]['rt']}" 
                   for pr in ("Monarch", "iQuote") for tl in ("Playwright", "TestComplete")) + ".</p>"
      "<p>Every number below is <strong>live from Jira</strong> (label <code>Bedrock-Test</code>, filters below) and "
      "refreshes every weekday at 11:00. A test case is <strong>automated</strong> when it has the label "
      "<code>Automated</code>; Jira status and assignee are not used. Charts are images refreshed with the numbers."
      "</p></ac:rich-text-body></ac:structured-macro>")
    links = []
    for p in ("Monarch", "iQuote"):
        base = "https://YOUR-SITE.atlassian.net/issues?jql=" + FILTER_LINKS[p]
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
            for wi, (gp, _) in enumerate(r["bp"]):
                actual_cell = ""
                if wk_actual[wi] is not None:
                    lo = starts[wi].isoformat()
                    hi = (starts[wi] + datetime.timedelta(days=6)).isoformat()  # Sunday
                    wk = keys_in(tk, lo, hi)
                    all_keys += wk
                    actual_cell = keys_cell(wk_actual[wi], wk, f'{fb} and updated >= "{lo}" ORDER BY key', flags)
                rows.append([weeks[wi], n(gp), actual_cell])
            total_actual = sum(x for x in wk_actual if x is not None) + (pre["actual"] if pre else 0)
            rows.append(["Total", n(sum(x for x, _ in r["bp"])),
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
        ["Rates are Monarch's", "iQuote's plan may be wrong", "Confirm iQuote's pace after the first full week."],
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
    if not page_id.isdigit():
        sys.exit("Set BEDROCK_PAGE_ID (the numeric Confluence page id) or edit PAGE_ID_DEFAULT.")
    for f in files:
        name, action, _ = bc.upload(page_id, f)
        print(f"{action}: {name}")
    print("published version", publish(page_id, body))
    print("full width:", ensure_full_width(page_id) or "already set")


if __name__ == "__main__":
    main()
```

### scheduled_task_prompt.txt

```text
Refresh the live tracking page (Confluence page <PAGE_ID>). One script builds the whole page (text, tables, charts, projected finish and the daily history) from live Jira and publishes it. Do not edit the page by hand.

Run this in PowerShell. It reads credentials from the user's saved environment variables; never print them. Use the exact Python that has matplotlib installed (the default python on PATH can be a different one):
$env:ATLASSIAN_EMAIL = [Environment]::GetEnvironmentVariable("ATLASSIAN_EMAIL","User"); $env:ATLASSIAN_API_TOKEN = [Environment]::GetEnvironmentVariable("ATLASSIAN_API_TOKEN","User"); $env:PYTHONIOENCODING="utf-8"; & "<FULL PATH TO python.exe>" "<PATH>\Live_Tracking_Board_Kit\tools\bedrock_page.py" --out "<PATH>\Live_Tracking_Board_Kit\charts"

Success looks like: "built page.html ...", one "created:" or "updated:" line per chart (four charts: burndown and weekly-goal for each of two products), and "published version N". If it fails, report the exact error line and do nothing else; do not retry in a loop and do not fall back to editing the page manually. Then report in two sentences: the published version, and the totals and automated counts shown on the page.
```
