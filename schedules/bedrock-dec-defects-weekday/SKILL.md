---
name: bedrock-dec-defects-weekday
description: Weekday 11:00am rebuild of the Bedrock Defects Closed December 2026 Confluence page (page 3181248538) from Jira.
---

Refresh the Confluence page "Bedrock Defects Closed – December 2026" (page ID 3181248538) by running the repo script. Do not edit the page by hand.

1. Run this command from the repo root, "C:\AI_DLC_QA_Pipeline\CAI-Claude-Schedule":
   python -X utf8 tools/bedrock_dec_defects.py
   The script needs the environment variables ATLASSIAN_EMAIL and ATLASSIAN_API_TOKEN. Do not print their values.
2. Success is one line starting with "Published page 3181248538 as version N". Report that line.
3. If the command fails, report the error text. Do not retry in a loop.
4. Do not change the page's width setting or title.
