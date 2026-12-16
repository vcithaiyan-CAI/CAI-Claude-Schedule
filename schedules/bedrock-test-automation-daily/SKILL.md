---
name: bedrock-test-automation-daily
description: Weekday 11:00am refresh of the Monarch & iQuote Bedrock Test Automation live status page (Confluence page 3161555046).
---

Refresh the live tracking page (Confluence page 3161555046, titled "Monarch & iQuote | Bedrock Test Automation — Live Status"). One script builds the whole page (text, tables, charts, projected finish, per-person tables, new test cases and the daily history) from live Jira and publishes it. Do not edit the page by hand and do not touch its parent 3162832933.

Run this in PowerShell. It reads credentials from the user's saved environment variables; never print them. Use this exact Python (the default python on PATH can be a different one without matplotlib):
$env:ATLASSIAN_EMAIL = [Environment]::GetEnvironmentVariable("ATLASSIAN_EMAIL","User"); $env:ATLASSIAN_API_TOKEN = [Environment]::GetEnvironmentVariable("ATLASSIAN_API_TOKEN","User"); $env:PYTHONIOENCODING="utf-8"; & "C:\Users\velmurug\AppData\Local\Programs\Python\Python313\python.exe" "C:\AI_DLC_QA_Pipeline\CAI-Claude-Schedule\tools\bedrock_page.py" --out "C:\AI_DLC_QA_Pipeline\CAI-Claude-Schedule\charts"

Success looks like: "built page.html ...", four "created:" or "updated:" lines (burndown and weekly-goal charts for Monarch and iQuote), "published version N" and a "full width:" line. The script keeps the page's current title. If it fails, report the exact error line and do nothing else; do not retry in a loop and do not fall back to editing the page manually. Then read the page with getConfluencePage (contentFormat markdown) and report in two sentences: the published version, and the Monarch and iQuote test-case totals, automated counts and the number of open defects shown on the page.
