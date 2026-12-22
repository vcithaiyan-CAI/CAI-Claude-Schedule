# CAI-Claude-Schedule

Scripts and prompts for the scheduled Claude tasks that keep our Confluence status pages up to date.

## Schedules

| Task id | When (local time) | What it does | Runs |
|---|---|---|---|
| `bedrock-test-automation-daily` | weekdays 11:00 | Rebuilds the "Monarch & iQuote \| Bedrock Test Automation — Live Status" page (tables, burndown charts, per-person tables, new test cases, daily history) from Jira | `tools/bedrock_page.py` |
| `bedrock-dec-defects-weekday` | weekdays 11:00 | Rebuilds the "Bedrock Defects Closed – December 2026" page from Jira | `tools/bedrock_dec_defects.py` |
| `monarch-helper-refresh-weekly` | Fridays 17:00 | Runs the helper refresh in the `monarch.desktop.automation` repo, pushes a `helpers/refresh-<date>` branch and opens a PR if anything changed | `tools\refresh_helpers.ps1` in that other repo (not stored here) |
| `qa-fullwidth-enforce-daily` | daily (time to be set) | Checks the three QA Customer Issue Analysis pages (MONARCH Nov 2026, MONARCH YTD 2026, IQUOTE YTD 2026) are full-width and resets any that changed | `tools/set_fullwidth_qa_pages.ps1` |

The prompt for each task is in `schedules/<task id>/SKILL.md`. The Claude desktop app reads the live copy from
`C:\Users\<you>\.claude\scheduled-tasks\<task id>\SKILL.md`, so after editing a prompt here, update the task in the app
as well (and the other way round).

## Layout

```
tools/      bedrock_page.py, bedrock_charts.py, bedrock_dec_defects.py, set_fullwidth_qa_pages.ps1
charts/     history.json (the daily burn log, kept); generated charts and page.html are git-ignored
docs/       Live_Tracking_Board_Kit/  guide + sanitised scripts for other teams to reuse
schedules/  one folder per scheduled task with its prompt (SKILL.md)
```

## Running by hand (PowerShell)

Credentials are read from the user environment variables `ATLASSIAN_EMAIL` and `ATLASSIAN_API_TOKEN`. Never put them
in a file or commit them.

```powershell
$env:ATLASSIAN_EMAIL = [Environment]::GetEnvironmentVariable("ATLASSIAN_EMAIL","User")
$env:ATLASSIAN_API_TOKEN = [Environment]::GetEnvironmentVariable("ATLASSIAN_API_TOKEN","User")
$env:PYTHONIOENCODING = "utf-8"
# Live status page (needs Python with matplotlib); add --dry-run to build without publishing
& "<path to python.exe>" tools\bedrock_page.py --out charts
# December defects page
python -X utf8 tools\bedrock_dec_defects.py
# QA analysis pages: full-width check (exit code 1 if any value is still wrong)
powershell -NoProfile -ExecutionPolicy Bypass -File tools\set_fullwidth_qa_pages.ps1
```

## Notes

- `charts/history.json` is the state of the daily history table. Keep it with the scripts; deleting it
  restarts the history from the seed rows in `bedrock_page.py`.
- The scripts contain Confluence page IDs, Jira filter IDs and QA names for our example. The reusable, sanitised
  version is in `docs/Live_Tracking_Board_Kit`.
- Scheduled tasks run only while the Claude desktop app is open.
