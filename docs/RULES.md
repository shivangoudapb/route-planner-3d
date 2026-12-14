# Rules

These rules apply when implementation starts. Planning documents do not by themselves create a repository or a commit.

## Repository

- This folder is not a git repository until implementation starts.
- Do not run `git init` until implementation is requested.
- Do not add a remote.
- Do not push. The remote and any push are done separately, later, outside this work.
- Do not force-push.
- Do not rebase unless that is explicitly requested.
- Do not change git config. Do not set `user.name`, `user.email`, or any other git setting.

The existing global identity, if Git uses it, is the author: `shivangoudapb` / `bhavihalshivu@gmail.com`. Do not replace that identity.

## Commit messages

- Every implementation commit is made locally, one slice at a time, in the order in [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md).
- The message is a short imperative subject and, when needed, a body that states why.
- The message contains only that subject and body.
- Do not add a `Co-authored-by` trailer.
- Do not add the assistant’s name or email as an author or co-author.
- Do not create an empty commit.
- Do not skip hooks (`--no-verify`, `--no-gpg-sign`, or similar) unless that is explicitly requested.
- Do not commit `.env`, API keys, or other credentials. `.env.example` has empty placeholders only.

## Co-authored-by check

After each commit, read the message:

```text
git log -1 --format=%B
```

If a `Co-authored-by` trailer is present, remove it with `git commit --amend` only when all of the following are true:

- the commit was just created in this work,
- `git status` shows the branch has not been pushed (no upstream, or not ahead of a remote that received it),
- the only change is deleting that trailer.

Do not amend for any other reason. Do not use amend to add files, reword anything else, or change the author.

## What is not committed during planning

Writing these planning files is not an implementation commit. Do not initialize the repository or commit solely because the planning files exist.
