---
name: monarch-helper-refresh-weekly
description: Weekly helper refresh: runs tools\refresh_helpers.ps1 in the automation repo with -JiraId MONARCH-60750, pushes helpers/refresh-<date> and opens a PR if there are changes.
---

Run the weekly Monarch helper refresh in the automation repo at C:\AI_DLC_QA_Pipeline\monarch.desktop.automation.

1. From that folder, run exactly: powershell -NoProfile -ExecutionPolicy Bypass -File tools\refresh_helpers.ps1 -JiraId MONARCH-60750
2. Do not edit any files in the working copy, do not hand-edit generated helper files, and do not merge the PR.
3. When it finishes, read the newest log in %LOCALAPPDATA%\monarch-helper-refresh\ (refresh-<date>.log) and report: whether it was a scoped or full run, whether "no changes" was logged, the pushed branch name, and the PR URL if one was opened.
4. If the log ends in FAILED, report the failure message from the log and stop. Do not retry.