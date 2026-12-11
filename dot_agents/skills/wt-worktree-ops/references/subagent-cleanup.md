# Cleaning up subagent worktrees

The Agent tool's worktree isolation creates worktrees outside wt (sibling
directories like `/path/to/repo.agent-<id>` on branches named `agent-<id>`).
Clean these up with wt too — `wt remove <branch-or-path>` works on any git
worktree of the repo and deletes the branch only if merged:

```sh
wt remove agent-a1448e26462a6531d          # by branch name
wt remove /path/to/repo.agent-a1448e26...  # or by path
```
