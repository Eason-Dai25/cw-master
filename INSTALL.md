# Install CW Master · Agent instructions

When the user asks you to install CW Master, perform the installation for the current agent and verify it. Reply in the user's language. If the user only asks to read or explain this guide, make no changes.

## 1. Choose one destination

Use the user's explicit destination first. Otherwise use the current host's configured personal skills directory. If no override exists, use the matching row below. Expand the home directory for the current user, including on Windows.

| Host | Personal skills directory |
| --- | --- |
| Codex | `~/.agents/skills/` for a fresh setup. If the host uses its bundled skill installer, respect its configured `$CODEX_HOME/skills/` or `~/.codex/skills/`. |
| Claude Code | `~/.claude/skills/` |
| OpenCode | `~/.config/opencode/skills/` |
| Other SKILL.md hosts | Use the host's documented skills directory. Ask for the host or path only if you cannot determine it. |

The target is exactly `<skills directory>/cw-master/SKILL.md`. Check for an existing `cw-master` in the host's active skill locations before adding another copy. Never install into several hosts at once unless requested. Do not change a project, shell profile, permissions or agent configuration.

## 2. Get the verified release

- Version: `v3.7`
- Package: https://github.com/Eason-Dai25/cw-master/releases/download/v3.7/cw-master-v3.7.zip
- ZIP SHA-256: `b54afe9d172575be37b2f126b4902ba8c8a835d466b7e1b99e92c33e18c56b56`
- Source: https://github.com/Eason-Dai25/cw-master/tree/ed2c0a625eb22f6ec06a8a16f7cab06b9707e6dd/cw-master

Download the ZIP into a fresh temporary directory using the host's normal HTTPS download tools. Verify its SHA-256 **before** extracting. Stop on a mismatch. Extract only the single `cw-master/` tree into staging. Reject absolute paths, traversal and links.

If the release download is unavailable or the host requires a native installer, use the pinned source above. For example, with the bundled Codex skill installer, run this from its scripts directory, substituting a new empty staging directory for STAGING.

```sh
python install-skill-from-github.py --repo Eason-Dai25/cw-master --ref ed2c0a625eb22f6ec06a8a16f7cab06b9707e6dd --path cw-master --dest STAGING
```

Alternatively, fetch that exact commit using Git, confirm its full commit ID and export just its `cw-master/` subtree. Do not substitute a moving branch or compare a GitHub source archive against the release ZIP hash. No downloaded code, dependency installation, credentials or coursework files are needed to install this skill.

## 3. Install once and verify

1. In staging, confirm 80 regular files under `cw-master/`. Check the front matter for `name: cw-master`, the heading for `CW Master v3.7`, and the presence of `agents/openai.yaml`, both icons in `assets/`, `references/review.md`, `scripts/readiness.py` and `evals/run_tests.py`.
2. If the target is absent, create the parent if needed and copy the **whole** staged folder into it. Do not copy the repository root or create `cw-master/cw-master/`. Do not follow a target symlink or junction.
3. If the installed files already match, report “already installed” and leave them untouched. If they differ, preserve the existing folder. Only replace a known older release when the user requested an upgrade, after backing it up outside all scanned skills directories. Stop for a decision on local edits, an unknown version, a newer release or conflicting copies. Never merge directories.
4. Compare the installed relative paths and file contents against staging and reopen the installed `SKILL.md`. If verification fails, report the failure and restore any backup made for this upgrade. Do not claim the host loaded the skill based on file presence alone.
5. Report the version, installed path and verification result. Suggest a new chat or host reload if the skill is not yet visible. In Codex try `$cw-master`, in Claude Code try `/cw-master`, and in OpenCode ask the agent to load `cw-master`. Example request: “Review this draft against the rubric. Tell me what to fix first. Do not edit files.”

If network or file access is unavailable, explain the blocker and share the package link for manual installation. Do not bypass host restrictions.
