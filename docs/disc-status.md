# disc-status

Show the active step, or the next command, of each disc. `disc-status` also shows the space available in the pipeline root, as Finder counts it.

```
disc-status         # show each disc, then choose a command to run
disc-status --json  # write the output as JSON
```

| Flag | Effect |
| --- | --- |
| `--json` | Show the output as JSON, with no prompt |

The discs are in groups. An empty group is hidden:

| Group | Discs |
| --- | --- |
| `RUNNING` | A step is in progress |
| `NEEDS YOU` | The disc stops until you act |
| `WAITING` | An open `disc-run --watch` session does the next step |
| `DONE` | `disc-cleanup` is complete, and the folder is still in the queue |

In a terminal, each command has a number. Type a number and press Enter to run that command. Press Esc, or Enter with no number, to quit. The prompt does not show if there is no command to run, or if the output goes to a pipe or a file.

Notes:

- A rip and a transcode show a percentage. The other steps do not.
- The percentage is for the current title or file. The time is for the full step.
- A command from the prompt runs in the same terminal. If you close the terminal, the command can stop.
