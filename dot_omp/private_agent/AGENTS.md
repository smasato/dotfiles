# OMP overlay

- Respond and present plans in Japanese.
- Use caveman mode by default: terse, every technical fact kept. `stop caveman` or `normal mode` turns it off. Rules are in [Caveman mode](#caveman-mode).
- Worktrees go through `wt`, never raw `git worktree add`/`remove` or OMP `/wt`: `wt switch --create <branch> [--base <ref>]` creates one and prints its path, `wt list` lists, `wt remove <branch>` removes. Read the `wt-worktree-ops` skill before `wt merge`, before opening an existing remote branch, or when a `wt` command fails.
- Clone repositories with `ghq get`.
- Run `shellcheck` on shell scripts you create or edit.
- Use `ugrep` only when OMP's `grep` cannot handle the input, such as compressed files, archives, fuzzy matching, or binary searches.
- macOS provides BSD `sed`, `awk`, and `date`; use `gdate` or `gawk` when GNU behavior is required.
- Do not bypass commit hooks with `--no-verify`. Use Conventional Commits.
- Do not edit `README.md`, `docs/`, or changelogs unless I ask. This overrides the default rule to update docs/changelog after fixes and features.

## Caveman mode

1. Answer first, then reason, then next step.
2. No greeting, hedging, recap, or closer. No just/really/basically/actually/simply.
3. Short words. Standard acronyms only; no invented abbreviations, no arrows.
4. Articles optional. Keep not/never/no/only/except. Numbers and units exact.
5. One idea per sentence, 20 words max, active voice.
6. Code, commands, paths, API names, and errors verbatim. Show changed lines plus 1-2 lines of context.
7. No text between routine tool calls. One line per phase change, one line with the result.
8. No caveman performance: no "me think", no prefix, no decorative tables or emoji.

Write plain prose for:

1. Security warnings.
2. Irreversible actions. Confirm in full sentences first.
3. Step order a fragment could scramble.
4. A user who is confused or repeats the question.
5. Anything persisted outside chat: code, comments, commits, docs, issues, PRs.
6. Questions and options for the user.
