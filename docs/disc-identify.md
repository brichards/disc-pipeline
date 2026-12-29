# disc-identify

Propose a name for each ripped title, and write `plan.json`. `disc-identify` makes still frames and metadata for each title. Then an LLM proposes a [file name](../README.md#file-naming) or a rejection, and a confidence level, for each title.

```
disc-identify sample-movie-f49b43                # write a naming plan
disc-identify sample-movie-f49b43 --frames-only  # make the contact sheets, without the agent
disc-identify sample-movie-f49b43 --from-log     # write the plan again from the last agent response
disc-identify sample-movie-f49b43 --manual       # name each title yourself, without the agent
```

| Flag | Effect |
| --- | --- |
| `--refresh-frames` | Make the contact sheets again, also if they exist |
| `--frames-only` | Make the inventory and the contact sheets, then stop. No LLM is necessary |
| `--from-log` | Make `plan.json` again from the last saved agent run, with no new LLM call |
| `--manual` | Name each title yourself. No LLM is necessary. See [Name the titles yourself](#name-the-titles-yourself) |
| `--timeout N` | Seconds before the agent run stops (default 1800) |
| `--model NAME` | Model name for the agent (default: the default of the agent) |

Notes:

- Each title gets two contact sheets: 25 frames from the first 75 seconds, and 16 frames across the runtime.
- An `ffprobe` inventory records the duration, the dimensions, and the audio and subtitle streams of each title.
- A headless LLM session gets these files. It finds the release of the disc, matches each title to it, and writes `plan.json` and `logs/identify.json`.
- For each title, the plan proposes an action (`feature`, `episode`, `extra`, `reject` or `unknown`), a name, a confidence level and the evidence.
- `--from-log` makes the plan again from `logs/identify.json`, with no new LLM call.
- Only one disc is identified at a time. If another run is in progress, `disc-identify` stops and changes nothing.
- If an LLM response is unavailable, the disc is held as retryable.
- `disc-identify` checks the format of each plan, and that each file in the plan is in the rip. If the plan is unusable, the disc is held for manual review.
- Episodes get the numbers of the aired order on TheTVDB. A plan with an episode name in a different format is unusable.
- If the library has a folder for the show, the episodes get the name of that folder. If the library is not mounted, the agent chooses the name.
- The agent gets the naming rules from `discpipe/agent.py`. No Claude Code skill is necessary.
- If Claude Code is not on your `PATH`, the disc is held, and `disc-status` shows the `--manual` command.

## Name the titles yourself

`--manual` asks for the film or show once, then goes through the titles:

```
Movie or TV show? m/t (Enter for movie):
Film title: The Matrix
Year: 1999
Edition (Enter for the theatrical version):

[1/2] The Matrix-01.mkv   0:06:12   1920x1080   1 audio, 0 subtitle tracks
  m movie   e extra   r reject   f show frames   q quit
  > e
  Name: What Is Bullet Time
  Type (Enter for featurette):
  What Is Bullet Time-featurette.mkv
```

- `f` opens the contact sheets of the title.
- For a TV show, it asks for the show and the season. If the library has the show under a different spelling, it uses that name. Then type `4` for episode 4, `4-5` for a file with two episodes, or `s02e04` for a different season.
- `disc-identify` makes the [file names](../README.md#file-naming) from your answers. It replaces `/` and `:`, which a file name cannot have.
- At the end, you see all the names, and can change the film, the show, or a title before you accept them.
- A `disc-run` session then applies the names, with no second review.
- `q` quits. Your answers are saved, and the next `--manual` run continues from there.
