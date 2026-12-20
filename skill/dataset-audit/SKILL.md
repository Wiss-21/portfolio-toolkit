---
name: dataset-audit
description: Use before analysing any new dataset (files, scraped price lists, bank or retail tables). Runs a fixed first-pass audit of keys, duplicates, dates, units, cross-source consistency, join coverage and licence, and writes down what the data cannot answer.
---

# Dataset audit

Run this before any analysis on data you did not create. Compute every number; never describe a file from its name.

## 1. Provenance and permission
- Where did the data come from, who collected it, and on what date(s)? List every date separately if files differ.
- Licence or terms. If unknown or restrictive, mark "do not republish raw data" and plan to share code plus a download script instead.
- Is it a sample, a full extract, or a scrape? A scrape can silently miss whole sections of the source.

## 2. Shape and keys
- Rows and columns per file; the column that identifies one record; whether it is unique (count duplicates, do not assume).
- Missing values per column, and whether "missing" is coded as 0, "N.A.", empty text or a placeholder.
- Date range and time granularity. Check for gaps.

## 3. Units and meaning
- Currency, tax treatment (with or without VAT or sales tax), scaling (are prices rescaled or anonymised?), time zone.
- Category labels: list the distinct values per file. Labels often differ between sources for the same thing (spelling, plural, language) and must be mapped before comparing.
- Verify any code meaning in documentation. If it cannot be verified, call it "assumed" in every later write-up.

## 4. Cross-checks
- Recompute any derived column from the raw ones (for example a stored euro price against local price divided by a reference exchange rate) and report the difference.
- Totals against any published total. Counts against any stated count.
- Look for impossible values (negative prices, dates in the future, rates above 100%).

## 5. Joining files
- Join key match rate in both directions (share of A found in B and of B found in A). State who is missing and guess why.
- A comparison built on matched records only describes the matched subset; run the result on a common subset to see if the conclusion moves.

## 6. What the data cannot answer
Write 3 to 5 plain sentences: no quantities (so no demand), no causes, one snapshot, selection into the dataset, anything anonymised. These go into the final write-up as limits.

## Output
A short audit table (check, result, number, action) followed by the limits paragraph. Stop and tell the user before analysing if a check fails in a way that changes the question.

## Rules
- Report numbers, not impressions ("0.4% of rows" not "very few").
- Any assumption made to continue is listed by name with the check that would confirm it.
- Do not clean away an oddity before reporting it.
