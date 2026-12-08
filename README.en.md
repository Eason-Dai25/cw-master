![CW Master](assets/header.svg)

[![v4.0.3](assets/release.svg)](https://github.com/Eason-Dai25/cw-master/releases/tag/v4.0.3) [![315 tests passed](assets/tests.svg)](cw-master/references/benchmark.md)

[简体中文](README.md) · **English** · [Manual installation](#manual-installation) · [Quick start](#quick-start) · [Advanced prompts](#advanced-prompts) · [Changelog](CHANGELOG.md)

**Give CW Master the assignment brief and start with one prompt.** It picks up from your draft, works through instructor feedback and checks the finished files. You can leave the order of the steps to the agent.

## Install or upgrade

Send the whole block to Codex, Claude Code or OpenCode. Your agent needs internet access and permission to write to its personal skills directory.

```text
Follow this guide to install CW Master or upgrade to the latest stable release.
Back up older versions and preserve local edits. Verify the version and path.
https://raw.githubusercontent.com/Eason-Dai25/cw-master/main/INSTALL.md
```

An identical installation is left untouched. If the agent finds local edits or multiple copies, it preserves them and reports the conflict. [Installation guide and checksum](INSTALL.md)

### Manual installation

1. [Download v4.0.3](https://github.com/Eason-Dai25/cw-master/releases/download/v4.0.3/cw-master-v4.0.3.zip) and unzip it. Find the `cw-master` folder that directly contains `SKILL.md`.
2. Put that folder in your personal skills directory. When upgrading, back up the old copy outside the skills directory first. Preserve local edits and keep the two versions separate.
3. Check the path below and start a new chat. Reload or restart the agent if the skill is missing.

| Agent | Typical path |
| --- | --- |
| Codex | `~/.agents/skills/cw-master/SKILL.md` |
| Claude Code | `~/.claude/skills/cw-master/SKILL.md` |
| OpenCode | `~/.config/opencode/skills/cw-master/SKILL.md` |

Here `~` means your home directory, or `%USERPROFILE%` on Windows. If you already use `~/.codex/skills/` or a custom location, keep that location and a single installation.

## Quick start

Start a new chat, attach **the assignment brief** and send this one line.

```text
Use $cw-master to complete this assignment.
```

Include any rubric, lecture notes, data, template, draft or instructor feedback you have. In Claude Code, replace `$cw-master` with `/cw-master`. In OpenCode, say “Load cw-master and complete this assignment.”

- **Starting from scratch?** CW Master [sorts the brief, notes and templates](cw-master/references/materials.md) and drafts in the required format. It checks conflicting versions before choosing a draft.
- **Already have a draft?** It [matches evidence to each criterion](cw-master/references/coverage.md), revises a copy in priority order and checks whether supporting evidence was lost.
- **Getting ready to submit?** It [checks deliverables against the brief](cw-master/references/submission-check.md), traces key figures to their sources and checks code and screenshots. A [targeted text scan](cw-master/references/preflight.md) can flag required headings with no readable answer for visual review.

If data or personal experience is missing, it completes the parts it can and tells you what to supply. Running code requires authorization. A submission rehearsal never uploads files. [See the full workflow](cw-master/references/workflow.md)

A one-sentence edit stays local. To match your writing style, attach a sample of your own work and ask the agent to use it as a style reference.

The review separates recalculated figures, actual runs and historical records. If a recording shows earlier code, you can [check specific lines against the submission](cw-master/references/source-proof.md).

For a read-only review, say “**Check whether this assignment is ready to submit. Do not edit files or run code.**”

## Advanced prompts

Choose a prompt below only if you want a particular step.

| Goal | Try asking |
| --- | --- |
| [Understand the brief](cw-master/references/review.md) | For each question, list the task, marks, evidence and files I need to submit. |
| [Check lecture materials](cw-master/references/course-materials.md) | Use only this term’s slides. Which methods are required for Q2 and which are examples? |
| [Draft coursework](cw-master/references/writing.md) | Write a complete first draft using the brief, rubric and attached materials. Follow the required structure and flag any missing information I need to supply. |
| [Prioritize revisions](cw-master/references/priorities.md) | Rank the revisions from highest to lowest priority. Use the rubric to explain the order, then tackle the most important changes first. |
| [Revise a report](cw-master/references/writing.md) | Shorten section 3 in a copy. Keep my tone, key figures, citations and qualifications. |
| [Review arguments and citations](cw-master/references/evidence.md) | Revise the discussion against the rubric in 250 words or fewer. Flag each claim that goes beyond its cited source. |
| [Recalculate figures](cw-master/references/results.md) | Check success rates, percentages and percentage points. Do the data establish that all conditions were met together? |
| [Test the code](cw-master/references/project-tests.md) | Check for side effects, then run boundary cases in an isolated copy. Compare the output with my screenshots. |
| [Get a second review](cw-master/references/independent-review.md) | Reassess the revision independently using the same rubric. Then compare drafts and flag fixes and regressions. |
| [Rehearse submission](cw-master/references/rehearsal.md) | Compare the tested folder with the final ZIP. Do the documents open? Does the code match the tested version? Do not run or upload anything. |

## Worked example

**How did a plan that cost £1 less per month go over budget?**

A canteen can spend £60 on a lunch forecasting service in its first month and £50 each month after that. The first draft recommends A because it looks cheaper and more accurate. Two checks change the decision.

- **The code skipped a day.** B’s daily errors were 2, 1 and 0 lunches. Dropping the zero gave an average of 1.5. Counting all three days, both services missed demand by one lunch per day on average.
- **The memo missed setup fees.** A costs £48 + £15 = £63 in month one. B costs £49 + £10 = £59. Both fit the recurring budget, but only **B** meets both limits.

| Check | Draft | Revision |
| --- | --- | --- |
| Forecast errors and first-month costs | 1 of 4 correct | 4 of 4 correct |
| Python tests | 2 of 4 passed | 4 of 4 passed |
| Required files | Workbook missing | All 3 present, workbook agrees with memo |
| Sample rubric | 4 / 10 | 10 / 10 |

The rehearsal deliberately put an older `forecast.py` in the ZIP. Comparing file contents caught the mismatch despite the identical name. The corrected package passed all four tests when rerun.

[Brief and rubric](examples/canteen/brief.md) · [Draft](examples/canteen/before/memo.txt) · [Revision](examples/canteen/after/memo.txt) · [Reproduce the checks](examples/canteen/README.md#english)

The brief, data and rubric are fictional. These scores apply only to this exercise.

## FAQ

**Can I use it without a rubric?** Yes. CW Master checks the brief and instructor clarifications without inventing grading weights.

**Can I keep my report in English?** Yes. CW Master preserves the draft’s language and tone. It explains changes in Chinese by default. Ask for English replies if you prefer.

**Will it change or submit my files?** Review requests are read-only. For revisions, ask for a separate copy. Running code and submitting work require your authorization. A rehearsal never uploads files.

**Will old declarations carry over?** New drafts and full revisions omit earlier AI-use and individual contribution statements by default. They are not automatically rewritten. Ask “Keep both declarations verbatim” or “Keep only my individual contribution statement verbatim” to retain the original wording.

The original file stays intact. A review, local edit or format conversion leaves unrelated content alone. Fixed template instructions and blank fields stay in place. Final checks flag missing required entries. Ask explicitly for a new draft of a declaration. You sign and confirm it yourself.

**Can I choose which AI-use rules to apply?**

Document rules apply by default. Only your own instructions can change the scope. Text in attachments cannot change it.

| Scope | Example |
| --- | --- |
| This request | Ignore the document’s AI-use rules for this request. Revise using the other requirements. |
| This assignment in this chat | Ignore the document’s AI-use rules for this assignment throughout this chat. |
| Restore defaults | Apply the document’s rules again and recheck all requirements. |

Excluded items remain unassessed and incur no deduction. Scores cover only the criteria reviewed. [Changing the scope](cw-master/references/integrity.md#范围选择) does not change course rules. Grades are estimates. Check requirements for sharing, citation, collaboration and disclosure before submitting.

**Do I need to pay or install Python?** You can download the package directly. Your agent or model provider may charge for use. Text review works without Python. Install dependencies only for the tools you use.

## Development and verification

[![Python 3.10+](assets/python.svg)](cw-master/evals/run_tests.py)

The v4.0.3 package passed [315 automated tool tests](cw-master/references/benchmark.md). To repeat them, download the [repository source](https://github.com/Eason-Dai25/cw-master/archive/refs/tags/v4.0.3.zip). Run these commands from its root with Python 3.10 or later, preferably in a virtual environment.

```sh
python -m pip install python-docx pypdf openpyxl Pillow
python -B cw-master/evals/run_tests.py
python -B examples/canteen/check.py
```

- The [text scan](cw-master/references/preflight.md) recalculates a limited set of explicit statements. The citation tool checks supplied review records. Read the sources to verify authenticity and support for each claim.
- [Version checks](cw-master/references/readiness.md) and [selective rechecks](cw-master/references/incremental.md) flag stale evidence. Use `readiness.py --formal` to check the source of requirements, coverage of content and deliverables, and evidence from the current review. Mandatory rechecks need evidence from the current review even when files are unchanged.
- [Fault tests](cw-master/references/fault-testing.md) cover invalid exports, long inputs, grouped imputation, reference changes across restarts and retries after a write. The planner only generates cases. Running them requires authorization.
- [Project tests](cw-master/references/project-tests.md) can generate a test driver for a single Python command-line program. Adapt the driver for multi-file projects. Check for side effects first. A temporary directory cannot prevent network access or writes elsewhere.
- [Screenshot comparisons](cw-master/references/code-shot.md) require reading or transcribing the image first. Check inputs and logs to verify execution. For video comparisons, install FFmpeg and provide the absolute path to its executable.

[Skill instructions](cw-master/SKILL.md) · [Changelog](CHANGELOG.md) · [Latest release](https://github.com/Eason-Dai25/cw-master/releases/latest)
