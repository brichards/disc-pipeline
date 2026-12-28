# disc-pipeline

`BACKLOG.md` holds the open items, in the order to work them. An item has no ID.
The pull request that completes an item deletes it from `BACKLOG.md`.

## Documentation

`README.md` is the style reference. Match it rather than describing it back.
Each command has its own page, `docs/<command>.md`.

- Tables carry detail: flags, requirements, stages. Prose covers only what a table cannot.
- Each command page is the `--help` description, then examples, then flag table, then `Notes:` bullets if needed.
- Declarative present tense. Second person for instructions.
- Cross-reference by anchor, e.g. `[Decoy discs](#decoy-discs)`.
- Plain ``` fences, no language tag. No emoji. No hard wrap.
- State what does not work in `Current Limitations`, not in a footnote.
- Rationale belongs in `Design notes` at the end of the command page, and only for facts about external tools.

Any change to a command or feature updates its `docs/` page, and `README.md` if it
applies there, in the same branch.

## Comments

Default to none. A comment earns its place by explaining something outside this
codebase that the reader cannot derive: MakeMKV's undocumented attribute IDs,
macOS leaving mount points behind after ejection, Blu-ray never carrying AAC.

Why a threshold is 240 rather than 300, what incident prompted a change, what
was considered and rejected — these go in the commit message.

No comment restates the code or a name.

Comments and tests stay evergreen. Neither one justifies a choice or tells a
history.

## Tests

pytest, a development dependency. The runtime stays standard library only, so
tests run from a venv the scripts never touch:

```
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest
```

A test earns its place by catching a failure that has happened or plausibly
will. Judge each one by whether it would be written first if there were no
tests at all. No coverage targets.

Before trusting a new test, break the code it covers and confirm it fails. A
test that passes against a mutated codebase is testing something else.

## Flags

Two meanings, one name each:

- `--redo` repeats work already marked done.
- `--force` overrides a refusal.

A renamed flag gets no alias, because the project has no outside users yet.

## This checkout runs the pipeline

`PATH` and the `disc-watch` LaunchAgent run `bin/` from this directory, and
`disc-run` starts every stage from it while a session is open. Anything changed
here reaches a running pipeline.

- Keep this checkout on `main`. Do branch work in a git worktree, and remove it
  once the branch merges.
- Mutate code to check a test in a worktree, never here.
- Pull `main` only when no stage is running: no `bin/disc-*`, `makemkvcon` or
  `HandBrakeCLI` process.

## Git

- One thought per commit, one branch per change.
- Merge with `--no-ff`, then delete the branch.
- Non-verbose subject lines. Body carries the reasoning.
- A commit subject has no item ID.

## Verifying a change

`py_compile` does not evaluate default arguments, which has hidden a crash
before. Import every module and run `--help` on every script:

```
python3 -c "import sys; sys.path.insert(0,'.'); import importlib, pathlib; [importlib.import_module('discpipe.'+p.stem) for p in pathlib.Path('discpipe').glob('*.py') if p.stem != '__init__']"
for s in bin/disc-*; do "$s" --help >/dev/null || echo "FAIL $s"; done
```
