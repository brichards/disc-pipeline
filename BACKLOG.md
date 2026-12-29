# Backlog

Open items, in the order to work them. An item has no ID. The pull request that
completes an item deletes it from this file.

## Interactive identify

Show a person the evidence the agent gets and let them name each title and
pick a type, producing the `plan.json` `disc-apply` reads. `disc-apply`'s
review loop already walks items with their evidence; what is missing is a plan
with empty proposals. `evidence.py` makes the evidence with no agent.

## Support a second agent

Let a person choose a different agent for `disc-identify`, such as a local
model. `agent.py` has the prompt and the check of a plan, and `claude.py` runs
Claude Code. Test the interface with a real second agent. A local model can
lack web search, so decide how it looks up the release of a disc.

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
