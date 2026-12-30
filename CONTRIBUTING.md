# Contributing

[BACKLOG.md](BACKLOG.md) lists the open items, in the order to work them.

## Set up

The commands use only the Python standard library. The tests need `pytest`, in a virtual environment that the commands never use:

```
git clone https://github.com/brichards/disc-pipeline.git
cd disc-pipeline
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest
```

The tests need no disc, no media library, and none of the tools in [Requirements](README.md#requirements).

### If you also use the pipeline

The watcher and your `PATH` run the commands directly from your clone, so a change there reaches a rip in progress.

- Keep that clone on `main`, and do your work in a git worktree.
- Pull `main` only when no step is active. `disc-status` shows an active step under `RUNNING`.
- To try a command, open a new terminal window, and set a different home folder, queue, and media library. The locks are in the home folder:

```
export HOME=/tmp/disc-test DISC_PIPELINE_ROOT=/tmp/disc-test/Rips DISC_PIPELINE_MOVIES=/tmp/disc-test/Movies DISC_PIPELINE_TV=/tmp/disc-test/TV
bin/disc-status
```

## Make a change

| Step | Rule |
| --- | --- |
| Branch | One branch for each change. |
| Commits | One thought for each commit. The subject says what the commit does, and the body says why. |
| Documentation | Update the page of the command in `docs/`, and `README.md` if the change applies there, in the same branch. |
| Backlog | If the change completes an item, delete the item from `BACKLOG.md`. |
| Pull request | Describe only what the change does. |

### Before you open a pull request

Run the tests. Then import each module, and run `--help` on each command. This finds errors that the tests can miss, such as a bad default argument:

```
.venv/bin/python -m pytest
python3 -c "import sys; sys.path.insert(0,'.'); import importlib, pathlib; [importlib.import_module('discpipe.'+p.stem) for p in pathlib.Path('discpipe').glob('*.py') if p.stem != '__init__']"
for s in bin/disc-*; do "$s" --help >/dev/null || echo "FAIL $s"; done
```

## Conventions

### Code

- Use only the standard library in `bin/` and `discpipe/`.
- `--redo` repeats work that is already done. `--force` overrides a refusal. Do not use a different name for either meaning.
- Write a comment only for a fact from outside the code that a reader cannot find in it, such as an undocumented MakeMKV attribute. Put the reason for a change in the commit message.

### Tests

- Write a test for a failure that has happened, or that probably will. There is no coverage target.
- Break the code that a new test covers, and make sure that the test fails.

### Documentation

- Follow the style of `README.md`: present tense, and second person for instructions.
- Put flags, requirements, and stages in tables.
- Each command page has the `--help` description, examples, the flag table, then notes. A test compares the flag table with the command.
- State what does not work in `Current Limitations`.
- Do not use emoji, hard line wraps, or a language tag on a code block.
