# disc-watch

Hand a new disc in the drive to a `disc-run --watch` session. `disc-watch` is a LaunchAgent that runs each time `/Volumes` changes.

```
disc-watch --install  # install the LaunchAgent
disc-watch --status   # show whether the LaunchAgent is loaded
disc-watch            # run one check by hand
```

| Flag | Effect |
| --- | --- |
| `--install` | Write the LaunchAgent to `~/Library/LaunchAgents`, and load it. Run it again if your `PATH`, a `DISC_PIPELINE_` variable, or the install location changes |
| `--uninstall` | Unload and remove the LaunchAgent |
| `--status` | Show whether the LaunchAgent is loaded |

Notes:

- A disc with nothing left to rip is ejected. A disc whose first rip is still in the queue is also ejected. See [Second rip](disc-rip.md#second-rip).
- A disc with [failed titles](disc-rip.md#failed-titles) is not ejected. The session rips those titles again.
- If a session is already open, the session finds the disc on its next pass.
