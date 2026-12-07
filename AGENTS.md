# Repository agent policy

These instructions apply to both research models and future agent sessions.

## Branches and Production

- `main` is the stable public Production branch and the source of truth.
- Do not create a branch for an experiment, algorithm, or ordinary task.
- Use the single `develop` branch only when parallel work genuinely requires
  isolation. Do not create multiple `develop` branches. Keep the intended branch
  limit to `main` and at most one `develop`.
- Work serially on `main` by default. Before starting, check `git status`, the
  current branch, and active worktrees. Do not switch branches over uncommitted
  work.

## Completing a task

- A task is ready for `main` only after its implementation/results are complete,
  relevant checks pass, documentation and experiment records are updated, and
  privacy and distribution rights are clear.
- Commit and push completed work to `main` at the end of the task. If work is
  being done on the one `develop` branch, finish the same checks and integrate
  the completed work into `main`; do not leave completed work stranded there.
- Do not put incomplete experiments, failing code, unreviewed outputs, or
  materials with unclear publication rights on `main`.
- Preserve historical versions with commits and annotated tags. Do not overwrite
  tags, force-push, or rewrite public history.
- Run relevant tests and checks, record their results, and provide reproduction
  instructions when a task adds research code or metrics.

## Data and privacy

- Keep private/raw source texts, row-level labels or predictions, matching keys,
  credentials, and unapproved data out of Git. Prefer aggregate, non-identifying
  results when distribution is allowed.
- Follow the task's frozen split rules. Do not open or use Test data unless the
  user explicitly authorizes it.
- An annotated tag is still public content. Never use tags to expose material
  that cannot be committed to the public repository.

## Legacy branch retirement

- The repository may contain legacy branches/worktrees from earlier research.
  Do not create more branches while they are being reconciled.
- Before deleting any legacy ref or worktree, inspect status, untracked files,
  unique commits, and privacy/rights constraints. Preserve eligible public work
  in `main` or a safe annotated tag first. Never remove uncommitted work.
- If branch cleanup would lose work or expose restricted material, keep it intact,
  document the blocker, and continue with independent safe work.
