---
name: create-pr
allowed-tools: Bash(git status:*), Bash(git diff:*), Bash(find:*), Bash(gh pr create:*), Bash(gh pr checks:*), Bash(rm ./PULL_REQUEST.md)
description: Create a pull request to GitHub. Use when the user asks to create a PR or open a pull request.
---

# Create a pull request to GitHub

Create the PR in one pass, without a confirmation step. The base branch is the one the user names, otherwise the repository's default branch.

1. Check `git status` and `git diff`. On the base branch, create a branch that follows the repository's naming convention.
2. Commit the changes that belong to this PR and push the branch.
3. Write the PR body to `./PULL_REQUEST.md`.
   - Start from the repository's template when `find . -maxdepth 2 -type f -iname "PULL_REQUEST_TEMPLATE.md"` finds one.
   - Leave the title out: `gh` uses the file verbatim as the body.
   - The file is a draft. Keep it out of every commit.
4. Create the PR: `gh pr create -t <title> --body-file ./PULL_REQUEST.md --assignee @me --base <base branch>`. Write the title in semantic commit format from the branch's commit messages.
5. `rm ./PULL_REQUEST.md`
6. Watch CI with `gh pr checks --watch` and report the result. When a check fails, report which one and ask how to proceed before pushing a fix.
