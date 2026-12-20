---
name: case-study-writer
description: Use when a data project is finished and needs to be published. Turns a project folder into a checked README, a portfolio case study, a LinkedIn post and an interview talk track, with every number traced to the project's own results.
---

# Case study writer

Turn a finished analysis into things a reader can trust. The reader is a hiring manager who has 60 seconds and will look for one weak claim.

## Before writing anything
1. Run `publish_scan` (portfolio-check MCP) on the project. Do not continue while there are "fix" findings: raw data, secrets, personal paths, notebooks with errors.
2. Read the project's results file (outputs/results.json or equivalent), its README and the notebook's final result and limits sections. These are the only source of numbers.

## Write four things, in this order
1. **README** (fix, do not rewrite from scratch): question and decision first, result table, limits, how to reproduce. Keep the author's numbers.
2. **Portfolio case study**: match the markup and length of the existing case studies on the site. Parts: kicker line, the question in one sentence, three numbers that carry the answer, what was done in two or three sentences, the main limit, links (repo, notebook).
3. **LinkedIn post**: under 1,300 characters. First line is the question or the surprising result, not "excited to share". Three findings with numbers, one limit stated plainly, link at the end. No hashtag block, no emojis, no claims of impact the project cannot show.
4. **Talk track**: a 60-second spoken answer to "tell me about this project" (question, data, method, result, limit), then the three hardest questions an interviewer could ask, each with an honest answer taken from the limits (for example "why should I believe the tax assumption?", "does this show causes?").

## Check
- Run `check_numbers` on the README, the case study text and the LinkedIn post (save them as files in the project first). Every unsupported number must be explained (an input such as a rate or date) or removed.
- Read each sentence against its number: direction words (above, below, rises), the word "robust", and any sentence that implies a cause.
- Strip filler and AI-sounding phrasing (the stop-slop skill if available).

## Rules
- Never write a number that is not in the project's results.
- Say what was measured, then what was assumed. Limits are part of the result, not an appendix.
- Do not publish, push or post anything. Give the user the exact commands or text and let them do it.
