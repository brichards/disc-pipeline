# disc-status

Show the active step, or the next command, of each disc. `disc-status` also shows the space available in the pipeline root, as Finder counts it.

```
disc-status         # show each disc
disc-status --json  # write the output as JSON
```

| Flag | Effect |
| --- | --- |
| `--json` | Show the output as JSON |

The discs are in groups. An empty group is hidden:

| Group | Discs |
| --- | --- |
| `RUNNING` | A step is in progress |
| `NEEDS YOU` | The disc stops until you act |
| `WAITING` | An open `disc-run --watch` session does the next step |
| `DONE` | `disc-cleanup` is complete, and the folder is still in the queue |

Notes:

- A rip and a transcode show a percentage. The other steps do not.
- The percentage is for the current title or file. The time is for the full step.
