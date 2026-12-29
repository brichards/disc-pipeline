# Backlog

Open items, in the order to work them. An item has no ID. The pull request that
completes an item deletes it from this file.

## Overhaul the output of disc-status

`disc-status` shows only the last result that a stage saved. During a rip or a
transcode, a disc still shows its old state, such as a hold for space.

- Show the step that is running on a disc, and for how long. A step counts as
  running only while its process holds its lock. Show a percentage if MakeMKV
  and HandBrake report one.
- Group the discs: running, needs you, and waiting. Hide an empty group.
- Put each fact on its own line, with a fixed indent.
- Show the correct retry command. Each retryable hold now shows `disc-rip`, but
  the hold can also come from `disc-identify` or `disc-ship`. `held_stage`
  records the stage.

## Rip a damaged disc again after disc-verify

When a title does not decode, `disc-verify` tells you to clean the disc, insert
it again, and run `disc-rip --redo`. That command does not work. The disc is
already in the ledger, so the watcher ejects it, and `disc-rip` refuses it
without `--force`. `disc-rip --redo --force` works only while the disc stays in
the drive, and it rips each title again, not only the damaged ones. A simulated
disc shows this problem. Nobody has seen it in operation.

## CONTRIBUTING

Covers running the tests and the conventions: one thought per commit, one
branch per change, the import-plus-`--help` verification, and the rules in
CLAUDE.md.

## Split disc-identify's mechanical and agentic halves

Run frame extraction and signal gathering with no agent; make the agent half
provider-agnostic so a local model can be substituted. `--frames-only` and
`--from-log` already do part of this. Find the real seam before designing an
interface.

## Interactive identify

Show a person the evidence the agent gets and let them name each title and
pick a type, producing the `plan.json` `disc-apply` reads. `disc-apply`'s
review loop already walks items with their evidence; what is missing is a plan
with empty proposals. Depends on the split of disc-identify.

## TV series support

Note the numbering trap: TheTVDB numbers per segment, Wikipedia per half-hour
block, and a disc may match either.

## Interlacing detection

Self-contained. `ffmpeg -filter:v idet` counts TFF/BFF/progressive/
undetermined frames, so source and transcode can be compared. Preventing it is
a HandBrake comb-detection question; verify how `transcode-video.rb` exposes
that before promising a flag.

## Re-evaluate the UHD routing

`hevc-transcode.rb` comes from `more-video-transcoding`, which its author has
stopped developing: "all the ratecontrol systems and behaviors here have been
rolled into the redesigned and rewritten version of `transcode-video.rb`."

So the above-1080p branch in `transcode.route()` may be routing to a
deprecated script for behavior the current `transcode-video.rb` already has.
Check what the rewritten script does with UHD before deciding. Related to
interlacing detection, since comb detection sits in the same tool.

## Stages and folders outside the queue

For discussion. A stage refuses a folder outside the queue. Two functions can
replace the refusal. A stage can have one function or the two functions
together:

- The stage moves the folder into the queue after you accept the move. The
  drainer then controls the disc.
- A stage that you run by hand can use a folder in a different location. The
  drainer ignores that folder.

For the second function, a stage must find a manifest from its folder. At this
time, `manifest.load` finds a manifest only from its slug in the queue root.

## Re-evaluate the language

Deferred until feature-complete. The original reason for Python stands until
evidence says otherwise: seven scripts repairable individually beat one binary
that fails as a unit.

## Evaluate a GUI

Parked. Swift, for people who do not want a terminal.
