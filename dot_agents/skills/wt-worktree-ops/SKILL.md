---
name: wt-worktree-ops
description: Create, switch, list, merge, and remove git worktrees through the wt (worktrunk) CLI. Use before creating, switching to, merging, or removing a worktree, and in place of `git worktree add` / `git worktree remove` / `git branch -d`.
---

# Worktree operations via wt (worktrunk)

This machine manages worktrees with worktrunk (`wt`). Raw `git worktree` /
`git branch -d` bypass wt's hooks (post-start, post-merge, etc.), its branch
cleanup logic, and its worktree layout — leaving inconsistent state. Always
prefer the wt equivalent.

## Command mapping

| Task                                          | Use                                  | Not                                                   |
| --------------------------------------------- | ------------------------------------ | ----------------------------------------------------- |
| Create worktree + branch                      | `wt switch --create <branch>`        | `git worktree add`                                    |
| Switch to existing worktree                   | `wt switch <branch>`                 | `cd` by hand                                          |
| List worktrees                                | `wt list`                            | `git worktree list`                                   |
| Merge branch into default branch and clean up | `wt merge` (run inside the worktree) | `git merge` + `git worktree remove` + `git branch -d` |
| Remove worktree (branch deleted if merged)    | `wt remove [branch-or-path]`         | `git worktree remove` + `git branch -d`               |

`wt switch --create` prints the new worktree path.

## Existing remote branches

To open an existing remote branch, use `wt switch origin/<branch>`; fetch that
remote first if its tracking ref is missing. Herdr's picker accepts the same
remote-qualified name. Reserve `--create` for a new branch: it starts at `--base`
or the default branch even when a same-named remote branch exists.

With v0.76+, `wt switch --create foo --base origin/foo` tracks `origin/foo`,
while `--create bar --base origin/foo` has no upstream. The global sync hook
has been removed, so a same-named remote does not override an explicit base.

New worktrees copy local settings from the primary worktree only when its
`.worktreeinclude` exists. Files must be both ignored and included; existing
destinations are preserved. Existing worktrees do not recopy on switch.
If copying fails, fix the cause and run `wt step copy-ignored --require-include`
in the new worktree before resuming startup. The checkout and partial copies remain.

## Removing

Unmerged branch that should still be deleted: `wt remove -D <branch>`.
Dirty worktree: removal fails without `-f` — inspect the changes before
forcing; they may be work the user wants.

## More

- Before `wt merge`: read [references/merge.md](references/merge.md). It squashes and removes the worktree by default.
- Before `wt step`, `wt list --format=json`, or pruning stale worktrees: read [references/inspect.md](references/inspect.md).
- Cleaning up `<repo>.agent-*` worktrees left by subagents: read [references/subagent-cleanup.md](references/subagent-cleanup.md).

## When raw git worktree is acceptable

Only when wt itself cannot do the job (e.g. `wt` is not installed in the
environment, or repairing state wt refuses to touch). Say so explicitly
when falling back.
