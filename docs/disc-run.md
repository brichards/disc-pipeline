# disc-run

Start the next stage of each disc that is ready. `disc-run` reads the manifest of each disc, and starts a stage only when the resource for that stage is free. Then it exits, and does not wait for the stages. With `--watch`, it keeps the Mac awake and repeats the pass until nothing runs or starts for the grace period.

```
disc-run            # start each stage that is ready, then exit
disc-run --watch    # continue until nothing is left to do
disc-run --dry-run  # show the next stages, and start nothing
```

| Flag | Effect |
| --- | --- |
| `--watch` | Repeat the pass until no disc can move forward |
| `--interval N` | Seconds between passes (default 30) |
| `--grace N` | Idle seconds before a watch session exits (default 120) |
| `--dry-run` | Show the stages to start, and start nothing |

Notes:

- A disc in the drive with no queue entry is ripped with `disc-rip <slug>`.
- `disc-watch` starts a session when you insert a disc. A stage that you run by hand also starts one when it moves a disc forward.
- A stage that fails does not start again for that disc until the state of the disc changes. To retry sooner, start a new session.
- A disc held for a cause that can clear by itself, such as disk space, the NAS or the agent, is retried every 10 minutes. The session stays open, and keeps the Mac awake, while a disc waits.
- A disc that a stage could not eject, for example while the screen is locked, is ejected on a later pass. Each pass tries the eject one time.
