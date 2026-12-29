# disc-identify

Propose a name for each ripped title, and write `plan.json`. `disc-identify` makes still frames and metadata for each title. Then an LLM proposes a [file name](../README.md#file-naming) or a rejection, and a confidence level, for each title.

```
disc-identify sample-movie-f49b43                # write a naming plan
disc-identify sample-movie-f49b43 --frames-only  # make the contact sheets, without the agent
disc-identify sample-movie-f49b43 --from-log     # write the plan again from the last agent response
```

| Flag | Effect |
| --- | --- |
| `--refresh-frames` | Make the contact sheets again, also if they exist |
| `--frames-only` | Make the inventory and the contact sheets, then stop. No LLM is necessary |
| `--from-log` | Make `plan.json` again from the last saved agent run, with no new LLM call |
| `--timeout N` | Seconds before the agent run stops (default 1800) |
| `--model NAME` | Model name for the agent (default: the default of the agent) |

Notes:

- Each title gets two contact sheets: 25 frames from the first 75 seconds, and 16 frames across the runtime.
- An `ffprobe` inventory records the duration, the dimensions, and the audio and subtitle streams of each title.
- A headless LLM session gets these files. It finds the release of the disc, matches each title to it, and writes `plan.json` and `logs/identify.json`.
- For each title, the plan proposes an action (`feature`, `extra`, `reject` or `unknown`), a name, a confidence level and the evidence.
- `--from-log` makes the plan again from `logs/identify.json`, with no new LLM call.
- Only one disc is identified at a time. If another run is in progress, `disc-identify` stops and changes nothing.
- If an LLM response is unavailable, the disc is held as retryable.
- `disc-identify` checks the format of each plan, and that each file in the plan is in the rip. If the plan is unusable, the disc is held for manual review.
- The agent gets the naming rules from `discpipe/agent.py`. No Claude Code skill is necessary.
