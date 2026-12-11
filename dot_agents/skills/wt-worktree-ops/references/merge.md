# Merge behavior — check before running

`wt merge` by default: squashes commits, rebases onto the target,
fast-forwards the target branch, removes the worktree, and runs hooks.
Flags to deviate:

- Keep individual commits: `--no-squash`
- Keep the worktree afterwards: `--no-remove`
- Merge commit instead of fast-forward: `--no-ff`

Squash-by-default changes history shape — if the branch has multiple
meaningful commits, confirm with the user (or pass `--no-squash`) rather
than silently squashing.
