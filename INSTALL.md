# Install or update CW Master · Agent instructions

Install and verify CW Master for the current agent when requested. Replace an older copy only if the user explicitly asks to update or upgrade it, including “install or update to the latest version”. For a read, explanation or update check, make no changes. Reply in the user's language.

## 1. Choose one destination

Use the user's explicit destination first. Otherwise use the current host's configured personal skills directory. If no override exists, use the matching row below. Expand the home directory for the current user, including on Windows.

| Host | Personal skills directory |
| --- | --- |
| Codex | `~/.agents/skills/` for a fresh setup. If the host uses its bundled skill installer, respect its configured `$CODEX_HOME/skills/` or `~/.codex/skills/`. |
| Claude Code | `~/.claude/skills/` |
| OpenCode | `~/.config/opencode/skills/` |
| Other SKILL.md hosts | Use the host's documented skills directory. Ask for the host or path only if you cannot determine it. |

The target is exactly `<skills directory>/cw-master/SKILL.md`. Check all active skill locations for this host first. Reuse a single existing personal installation. If multiple copies exist, the explicit destination conflicts with the existing copy, or the path is a link or junction, stop and report the paths. Never create a second copy or change a project, shell profile, permissions or agent configuration.

## 2. Get the verified release

Before downloading, follow [GitHub Releases latest](https://github.com/Eason-Dai25/cw-master/releases/latest) or read the [latest release API](https://api.github.com/repos/Eason-Dai25/cw-master/releases/latest). Check the stable tag, ZIP name and any published SHA-256 against the pins below. If they disagree, refresh the [fixed guide URL](https://raw.githubusercontent.com/Eason-Dai25/cw-master/main/INSTALL.md) once and repeat the check using the refreshed pins. If the release cannot be confirmed or a conflict remains, stop without changing the installation. Never guess a new URL or checksum.

- Version: `v4.0.3`
- Package: https://github.com/Eason-Dai25/cw-master/releases/download/v4.0.3/cw-master-v4.0.3.zip
- ZIP SHA-256: `227793d6a68b051c900f205ec7dea1518e3906494528837ef93c27c30ef496a2`
- Source: https://github.com/Eason-Dai25/cw-master/tree/43901b311efa9107c32b43f34e662df6a7da4c1a/cw-master

Stage outside all scanned skill directories on the target volume. Download into a fresh temporary directory over HTTPS. Verify the ZIP's SHA-256 **before** extracting. Stop on a mismatch. Extract only the single `cw-master/` tree. Reject absolute paths, traversal, duplicate paths, links and special files. Apply the same checks to any older ZIP used for comparison.

If the release download is unavailable or the host requires a native installer, use the pinned source above. For example, with the bundled Codex skill installer, run this from its scripts directory, substituting a new empty staging directory for STAGING.

```sh
python install-skill-from-github.py --repo Eason-Dai25/cw-master --ref 43901b311efa9107c32b43f34e662df6a7da4c1a --path cw-master --dest STAGING
```

Alternatively, fetch that exact commit using Git, confirm its full commit ID and export just its `cw-master/` subtree. Do not substitute a moving branch or compare a GitHub source archive against the release ZIP hash. No downloaded code, dependency installation, credentials or coursework files are needed to install this skill.

## 3. Decide whether to change anything

Confirm 113 regular files in staging. Check `SKILL.md` for `name: cw-master` and `# CW Master v4.0.3`. Require `agents/openai.yaml`, `assets/icon-small.png`, `assets/logo.svg`, `references/review.md`, `scripts/readiness.py`, `scripts/check_support.py`, `scripts/check_joint.py`, `scripts/semantic_math.py` and `evals/run_tests.py`. Record all relative paths and each file's SHA-256, including hidden files. Use this full comparison for every tree check below. Never follow links or junctions.

| Installed state | Action |
| --- | --- |
| Folder absent | Install for an install request. For an update-only request, report that no installation was found. |
| Exact match with staging | Report “already installed” and leave all files untouched. |
| Older version, install-only request | Keep it and explain that the user can request an upgrade. |
| Older version, explicit upgrade request | Verify the old copy against its own release as described below. |
| Same version with differences, newer, unknown or unreadable version | Preserve the folder and report the reason. Never downgrade. |

Read the version from the installed `SKILL.md` heading. Compare numeric components, treating an omitted patch as zero. A heading alone cannot establish that a copy is unmodified. For an upgrade, obtain the matching ZIP from [this repository's releases](https://github.com/Eason-Dai25/cw-master/releases) in separate staging. Verify its published SHA-256 and check its skill name and version. For example, `cw-master-v4.0.zip` has SHA-256 `15c0835e7ab0465214d2acf9e36422e5a5060b0dda7071aecfaab21798f64076`. If the baseline is unavailable, or any installed path is added, missing or changed, stop and report the differences. Preserve all local edits.

## 4. Install, verify and recover

1. For an approved upgrade, recheck the old tree immediately before moving it. Rename the whole folder to a unique, unused backup path on the same volume outside all scanned skill directories. Verify the backup against the old release before proceeding. Keep it after success.
2. For a fresh install or verified upgrade, create the parent if needed. Move the **whole** staged folder into the vacant target using a rename that fails if the target exists. Never merge, overwrite, copy the repository root or create `cw-master/cw-master/`.
3. Compare the installed tree against the recorded staging manifest and reopen the installed `SKILL.md` to confirm the name and version. If any step after moving the old folder fails, move only this attempt's new folder aside outside the scan paths, restore the backup to the vacant target and verify it against the original manifest. For a failed fresh install, move this attempt's folder aside. If an unexpected folder appears or recovery fails, preserve everything and report the exact paths and recovery status.
4. Report the result, previous and current versions where applicable, installed path, verification and any retained backup path. File checks alone do not prove the host loaded the skill. Suggest a new chat or reload if needed. In Codex try `$cw-master`, in Claude Code try `/cw-master`, and in OpenCode ask the agent to load `cw-master`. Example request: “Review this draft against the rubric. Tell me what to fix first. Do not edit files.”

If network or file access is unavailable, explain the blocker and share the package link for manual installation. Do not bypass host restrictions.
