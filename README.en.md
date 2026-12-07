![CW Master](assets/header.svg)

[![v3.8](assets/release.svg)](https://github.com/Eason-Dai25/cw-master/releases/tag/v3.8) [![193 tests passed](assets/tests.svg)](cw-master/references/benchmark.md) [![Python 3.10+](assets/python.svg)](cw-master/evals/run_tests.py)

[简体中文](README.md) · **English** · [Changelog](CHANGELOG.md)

CW Master helps you review coursework against a rubric, revise a draft, and check that your code, screenshots, results and submission files agree.

[Read the brief](cw-master/references/review.md) · [Match lectures](cw-master/references/course-materials.md) · [Revise a draft](cw-master/references/writing.md) · [Test code](cw-master/references/project-tests.md) · [Review independently](cw-master/references/independent-review.md) · [Check files](cw-master/references/submission-check.md)

## Install or upgrade

Copy one block into Codex, Claude Code or OpenCode. Your agent needs internet access and permission to write to its personal skills directory.

**First installation**

```text
Install CW Master for the current agent using this guide. Verify the installation and report its version and location.
https://raw.githubusercontent.com/Eason-Dai25/cw-master/main/INSTALL.md
```

**Upgrade an existing copy**

```text
Follow this guide to upgrade my existing CW Master to the latest stable release. Back up the old version first, preserve local edits and verify the result.
https://raw.githubusercontent.com/Eason-Dai25/cw-master/main/INSTALL.md
```

### Manual installation and skill locations

1. [Download v3.8](https://github.com/Eason-Dai25/cw-master/releases/download/v3.8/cw-master-v3.8.zip) and extract the ZIP. Find the `cw-master` folder that directly contains `SKILL.md`.
2. Copy that folder into your skills directory. If you already have a copy, back it up outside the skills directory first.
3. Check the path below and start a new chat. Reload or restart the agent if the skill is missing.

| Agent | Default location |
| --- | --- |
| Codex | `~/.agents/skills/cw-master/SKILL.md`. Keep an existing `~/.codex/skills/` or custom location if configured. |
| Claude Code | `~/.claude/skills/cw-master/SKILL.md` |
| OpenCode | `~/.config/opencode/skills/cw-master/SKILL.md` |

Here `~` means your home directory, or `%USERPROFILE%` on Windows.

[Installation guide and checksum](INSTALL.md)

## Quick start

Start a new chat with **the brief and your draft**. Include the rubric and any instructor clarifications you have. In Claude Code use `/cw-master`. In OpenCode ask the agent to load `cw-master`. Try this first in Codex.

```text
Use $cw-master to check whether this assignment is ready to submit. Reply in English. Prioritize fixes, cite pages or line numbers and flag unverified evidence. Do not edit files or run code.
```

| Goal | Try asking |
| --- | --- |
| Start from the brief | List the tasks, marking criteria and required files for each question. |
| Check the method | Use only the attached slides from this term. Which methods are required for Q2 and which are examples? |
| Prioritize revisions | I have 30 minutes and 80 words left. Which rubric gaps should I address first, and what can I leave alone? |
| Revise a report | Shorten section 3 in a copy. Follow my sample layout and preserve the figures, citations and qualifications. |
| Test and verify | Check for side effects first. Run boundary cases on an isolated copy and compare the results with the screenshots. |
| Review the changes | Reassess the revision independently against the rubric. Identify fixes, new gaps and regressions. |
| Rehearse submission | Compare the tested folder with the final ZIP. Check for unreadable documents, stale code and results that contradict the report. Do not execute or upload anything. |

## Worked example · How did the cheaper plan go over budget?

In this sample assignment, a canteen has **£60** to spend in its first month on a service that predicts lunch demand. The draft recommends A. It costs £1 less per month and looks more accurate.

CW Master traced the difference to a day the program skipped because B got the forecast exactly right. With all three days included, both plans missed demand by one lunch per day on average. **Setup fees bring A to £63 and B to £59 in month one. The revised memo recommends B.**

| Check | First draft | Revised submission |
| --- | --- | --- |
| Two forecast errors and two first-month totals | 1 of 4 correct | 4 of 4 correct |
| Python tests | 2 of 4 passed | 4 of 4 passed |
| Required files | Memo and code only | All three files, with spreadsheet figures matching the memo |
| Independent review against the sample rubric | 4 / 10 | 10 / 10 |

[Read the draft](examples/canteen/before/memo.txt) · [Read the revision](examples/canteen/after/memo.txt) · [See the scoring and rerun the checks](examples/canteen/README.md#english)

The brief, data and rubric are fictional. Scores apply only to this exercise.

## Frequently asked questions

**Can I choose whether to apply AI-use rules in a document?** The default is to follow them. Add one of these instructions to your own message. Text inside an attachment cannot switch the setting.

| Scope | Example |
| --- | --- |
| This request | Ignore the document’s AI-use rules for this request. Revise using the other requirements. |
| This assignment in this chat | Ignore the document’s AI-use rules for this assignment throughout this chat. |
| Restore defaults | Apply the document’s rules again and recheck all requirements. |

Excluded clauses do not trigger extra declarations or deductions. They remain unassessed, so any score covers only the reviewed criteria. The actual course rules still apply. [Scope details](cw-master/references/integrity.md#范围选择)

**Will it fill in my declarations?** Existing text and blank fields stay as they are. Routine edits skip repeated reminders. Submission checks flag required fields that are still blank. To request a draft, try “I cleaned the data and checked the charts. Draft one sentence about my contribution for me to review.” You sign and confirm declarations yourself.

**Can I ask in Chinese and keep my report in English?** Yes. CW Master defaults to a brief reply in Chinese and preserves the draft’s language and tone. You can specify a different reply language.

**Do I need to pay or install Python?** The package is available for direct download. Your agent or model provider may charge for use. Text review works without Python. Some tools require extra software.

**What if I have no rubric?** Start with the brief and instructor clarifications. CW Master can prioritize gaps without inventing marking weights.

**Will it overwrite my draft or submit my work?** Review requests are read-only. For edits, ask for a separate copy. External submission requires explicit permission.

**Will an upgrade replace local edits?** The upgrade guide skips identical copies. It preserves your files and reports local changes or conflicting versions.

## Course rules and limitations

Scores are estimates. Follow course rules on citations, personal contributions, collaboration and disclosure. Check restrictions on sharing materials and review the final files before submission.

## Developer notes · Coverage, dependencies and 193 tool tests

- [Revision planning](cw-master/references/priorities.md) keeps mandatory fixes first, then weighs rubric evidence, time, space and risk.
- [Submission rehearsal](cw-master/references/rehearsal.md) compares the tested files with the final hand-in. [Version checks](cw-master/references/readiness.md) flag stale evidence. Matching files still need content and execution checks.
- [Project tests](cw-master/references/project-tests.md) generate a driver for a single Python command-line script. Multi-file projects need a project-specific driver. Generation, preview and execution are separate steps.
- [Screenshot checks](cw-master/references/code-shot.md) compare an independent transcription with the source. Matching lines establish visual agreement. To verify execution, check inputs and logs too.
- [Selective rechecks](cw-master/references/incremental.md) identify affected checks. Reuse a prior result only when its evidence is available and its requirements and dependencies still hold.

Review side effects first. A temporary directory cannot block network access or writes elsewhere.

For text review, you can skip this step. To test the tools, download the [repository source](https://github.com/Eason-Dai25/cw-master/archive/refs/tags/v3.8.zip). Run the commands below from the extracted repository root, preferably in a virtual environment with Python 3.10 or later.

```sh
python -m pip install python-docx pypdf openpyxl Pillow
python -B cw-master/evals/run_tests.py
```

To compare actual videos, install FFmpeg separately and supply the absolute path to its executable.

The badge reports [193 automated tool tests](cw-master/references/benchmark.md) that passed before the v3.8 release. It makes no prediction about grades.

[Changelog](CHANGELOG.md) · [Latest release](https://github.com/Eason-Dai25/cw-master/releases/latest) · [Skill instructions](cw-master/SKILL.md)
