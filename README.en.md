![CW Master](assets/header.svg)

[![v3.7](assets/release.svg)](https://github.com/Eason-Dai25/cw-master/releases/tag/v3.7) [![158 tests passed](assets/tests.svg)](cw-master/references/benchmark.md) [![Python 3.10+](assets/python.svg)](cw-master/evals/run_tests.py)

[简体中文](README.md) · **English** · [Changelog](CHANGELOG.md)

CW Master helps you review coursework against a rubric, revise a draft, and check that your code, screenshots, results and submission files agree.

[**Download v3.7**](https://github.com/Eason-Dai25/cw-master/releases/download/v3.7/cw-master-v3.7.zip)　·　[Try the example](examples/boundary/README.md)　·　[Read the skill](cw-master/SKILL.md)

## Install with your agent

Copy the entire block into Codex, Claude Code, OpenCode or another agent that supports skills.

```text
Install CW Master for the current agent. Fetch and follow the instructions below, then verify the installation.
https://raw.githubusercontent.com/Eason-Dai25/cw-master/main/INSTALL.md
```

Your agent needs network access and permission to write to its personal skills directory. The [installation guide](INSTALL.md) skips identical copies and protects local changes.

## Manual installation and first use

1. Download the ZIP above and extract it. Find the `cw-master` folder that directly contains `SKILL.md`.
2. Copy that folder into your skills directory. If you already have a copy, back it up outside the skills directory first.
3. Open a new chat and attach the brief and draft. The prompt below uses Codex. In Claude Code use `/cw-master`. In OpenCode ask the agent to load `cw-master`.

| Agent | Default location |
| --- | --- |
| Codex | `~/.agents/skills/cw-master/SKILL.md`. Keep an existing `~/.codex/skills/` or custom location if configured. |
| Claude Code | `~/.claude/skills/cw-master/SKILL.md` |
| OpenCode | `~/.config/opencode/skills/cw-master/SKILL.md` |

Here `~` means your home directory, or `%USERPROFILE%` on Windows.

> Use $cw-master to review my draft against the rubric. Reply in English. Rank the three most important gaps, cite the relevant pages or lines, and tell me what evidence is missing. Do not edit files or run code.

If there is no rubric, start with the assignment brief and the instructor’s latest clarifications. Leave unverified criteria unscored.

## v3.7 · Can I submit tonight?

Suppose a report and a screenshot both show an MAE of 1.5. If the absolute errors are 2, 1 and 0, CW Master flags both values and gives the correct mean of 1.0. It also tells you that checking the spreadsheet formula still requires the workbook.

| Try asking | What the review covers |
| --- | --- |
| Check Q2 using only the attached slides from this term. | [Locate the source page](cw-master/references/course-materials.md), check the formula and distinguish examples from requirements. |
| Follow the layout of my earlier report. | [Reuse formatting choices](cw-master/references/writing.md) while leaving out old identifiers, data and conclusions. |
| What should I fix before tonight’s deadline? | [Give the submission decision first](cw-master/references/review.md), detail the top 1–3 fixes and flag every other blocker. |
| Did my changes resolve the earlier issues? | [Track issues across drafts](cw-master/references/revision.md), including moved passages, fixes, regressions and new gaps. |

Small tasks use only the material they need. Where tools and permissions allow, independent checks can run in parallel before a single editor reconciles the results.

## Prompts for common tasks

| Goal | Example |
| --- | --- |
| Understand the brief | Use $cw-master to list the required files, marking criteria and evidence for each criterion. |
| Revise a report | Use $cw-master to shorten section 3 in a copy. Preserve the numbers, citations and qualifications, then check each one. |
| Test a program | Use $cw-master to inspect side effects, then run normal and boundary cases in an isolated copy. Show expected and actual results and locate each failure. |
| Check screenshots | Use $cw-master to compare the screenshots with the final source line by line. Flag illegible lines without reconstructing them from the source. |
| Check a submission | Use $cw-master to verify filenames, formats, archive contents and report versions. Distinguish new tests from prior evidence. Do not upload anything. |

## Worked example · Why can’t I book eight seats?

A booking may contain 1 to 8 seats, inclusive. The original program accepts 1 and 4 but rejects 8. One comparison explains the failure.

```diff
- if 1 <= seats < 8:
+ if 1 <= seats <= 8:
```

| Same seven cases | Input 8 | Passed |
| --- | --- | --- |
| Before | `OUT_OF_RANGE` | 6 / 7 |
| After | `BOOKED` | 7 / 7 |

[Run the example](examples/boundary/README.md) with the two scripts and a shared set of synthetic inputs. No student work is required.

## What the checks cover

- [Project tests](cw-master/references/project-tests.md) generate a driver for a single Python command-line script. Multi-file projects need a project-specific driver. Generation, preview and execution are separate steps.
- [Screenshot checks](cw-master/references/code-shot.md) compare an independent transcription with the source. Matching lines establish visual agreement. To verify execution, check inputs and logs too.
- [Selective rechecks](cw-master/references/incremental.md) identify affected checks. Reuse a prior result only when its evidence is available and its requirements and dependencies still hold.

Review side effects before running code. A temporary directory cannot block network access or writes elsewhere. Follow your course rules for authorship and disclosure.

## Run the tool tests

For text review, you can skip this step. To test the tools, download the [repository source](https://github.com/Eason-Dai25/cw-master/archive/refs/tags/v3.7.zip). Run the commands below from the extracted repository root, preferably in a virtual environment with Python 3.10 or later.

```sh
python -m pip install python-docx pypdf openpyxl Pillow
python -B cw-master/evals/run_tests.py
```

To compare actual videos, install FFmpeg separately and supply the absolute path to its executable.

The badge reports [158 automated tool tests](cw-master/references/benchmark.md) that passed before the v3.7 release. It makes no prediction about grades.
