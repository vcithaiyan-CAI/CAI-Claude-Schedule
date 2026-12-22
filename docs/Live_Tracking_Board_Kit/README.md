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
