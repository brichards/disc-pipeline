# disc-pipeline

A set of macOS scripts that converts your DVDs and Blu-ray discs into a digital media library, ready for any private streaming tool (e.g. Plex, Jellyfin, et al).

Insert a disc, and the pipeline rips, identifies, names, transcodes and transfers the finished files. It keeps the main feature and the extras of the disc. The audio and subtitle tracks follow your MakeMKV preferences (MakeMKV → Preferences → Advanced).

The pipeline ejects each disc after its rip, so you can insert the next disc while the earlier discs continue through the other stages. When you are ready, a manual cleanup step deletes the local files of each shipped disc, after a new check of the library copy.

## How it works

A disc moves through the stages below. Each stage does one job, records its progress in a `manifest.json` alongside the disc contents, and exits. `disc-run` reads each manifest and starts the next stage for each disc. All progress is tracked on disk, not in memory, so an interrupted pipeline continues where it stopped.

| Stage | Description |
| --- | --- |
| [`disc-watch`](#disc-watch) | Gives a new disc in the drive to a `disc-run --watch` session. |
| [`disc-run`](#disc-run) | Starts the next stage for each disc that is ready. With `--watch`, it continues until no disc can move forward. |
| [`disc-rip`](#disc-rip) | Rips each title over the minimum length, then ejects the disc. |
| [`disc-verify`](#disc-verify) | Decodes each title with read errors, to find damage. |
| [`disc-identify`](#disc-identify) | Makes contact sheets and metadata for each file, then asks an LLM for a plan to rename or reject each file. |
| [`disc-apply`](#disc-apply) | Renames or rejects each file as the plan says. If a file is uncertain, the disc waits for your review. |
| [`disc-transcode`](#disc-transcode) | Encodes the kept files. |
| [`disc-ship`](#disc-ship) | Copies the finished files to your media library, and compares checksums to validate successful transfer. |
| [`disc-status`](#disc-status) | Shows the stage of each disc, and which discs need you. |
| [`disc-cleanup`](#disc-cleanup) | Offers the local files of a shipped disc for deletion, after a new check of the library copy. You start it, and you approve each deletion. |

### Files on disk

```
~/Movies/Rips/
├── ledger.jsonl              # a record of each disc that the pipeline processed
├── overrides.json            # the playlist to rip, for each disc with a recorded choice
├── watch.log                 # one log for all discs
└── sample-movie-f49b43/      # one ripped disc
    ├── manifest.json         # the state of this disc
    ├── plan.json             # proposed names, evidence and your decisions
    ├── inventory.json        # ffprobe data for each ripped file
    ├── raw/                  # the files from MakeMKV
    ├── frames/               # contact sheets for identification
    ├── scratch/              # frames that the agent made
    ├── rejected/             # files that the review rejected, for later deletion
    ├── transcoded/           # finished output, in the layout of the media library
    └── logs/                 # MakeMKV scan output, transcripts of failed rips, the raw agent response
```

### File naming

Media files follow [Plex's naming rules](https://support.plex.tv/articles/naming-and-organizing-your-movie-media-files/). [Jellyfin](https://jellyfin.org/docs/general/server/media/movies) also recognizes them.

- Features: `Title (Year).mkv`
- Editions: `Title (Year) {edition-Name}.mkv`. Jellyfin's docs list `-`, `.`, `_` or `[ ]` as version separators and may need a different filename for an edition.
- Folders: `Title (Year)/`, only when more than one file ships (extras or a second edition). A lone feature ships as a bare file.
- Extras: `Descriptive Name-<type>.mkv` in the movie folder. The type is one of `behindthescenes`, `deleted`, `featurette`, `interview`, `scene`, `short`, `trailer` or `other` ([Plex](https://support.plex.tv/articles/local-files-for-trailers-and-extras/), [Jellyfin](https://jellyfin.org/docs/general/server/media/movies#file-suffix)).

## Current Limitations

- **Movies only.** Manifests record a media type, and `disc-ship` can send TV to `TV Shows/`. But no stage identifies episodes yet.
- **Only folders in the queue.** A stage refuses a folder outside the queue. Move the folder into the queue first.
- **Identification requires Claude Code.** `disc-identify` calls the `claude` CLI to write `plan.json`, which each later stage reads. A manual mode and support for other agents are planned.

## Requirements

macOS, Python 3.9 or later (standard library only), and these tools:

| Tool | Purpose | Used by |
| --- | --- | --- |
| [MakeMKV](https://www.makemkv.com) | Rips discs. | `disc-rip` |
| [FFmpeg](https://ffmpeg.org) | Reads and decodes video, and makes the contact sheets for identification. | `disc-rip`, `disc-verify`, `disc-identify`, `disc-transcode` |
| [transcode-video.rb](https://github.com/lisamelton/video_transcoding) | Transcodes 1080p and less. | `disc-transcode` |
| [hevc-transcode.rb](https://github.com/lisamelton/more-video-transcoding) | Transcodes 4K. | `disc-transcode` |
| [HandBrakeCLI](https://handbrake.fr) | Encodes video for the two transcoder scripts. | `disc-transcode` |
| [Claude Code](https://code.claude.com/docs/en/setup) | Identifies each file, and writes a plan to rename or reject it. | `disc-identify` |
| rsync (part of macOS) | Copies files to the media library, and compares checksums. | `disc-ship`, `disc-cleanup` |

MakeMKV must be in `/Applications/MakeMKV.app`. A Blu-ray needs a key. The beta key is free on the [MakeMKV forum](https://forum.makemkv.com/forum/viewtopic.php?t=1053), but it expires from time to time.

## Installation

Clone this repository, and add its `bin/` folder to your `PATH`. Change these commands to suit your setup:

```
git clone https://github.com/brichards/disc-pipeline.git
echo 'export PATH="$PATH:/path/to/disc-pipeline/bin"' >> ~/.zshrc
```

You can install most of the other tools with [Homebrew](https://brew.sh):

```
brew install python ffmpeg handbrake
brew install --cask makemkv claude-code
```

Install the transcoder scripts by hand, not as a gem:

```
git clone https://github.com/lisamelton/video_transcoding.git
git clone https://github.com/lisamelton/more-video-transcoding.git
chmod +x video_transcoding/*.rb more-video-transcoding/*.rb
cp video_transcoding/transcode-video.rb more-video-transcoding/hevc-transcode.rb /usr/local/bin/
```

If you installed `video_transcoding` as a gem before, run `gem uninstall video_transcoding`. This removes the older commands that the gem put on your `PATH`.

Two environment variables set the locations:

| Variable | Default | Purpose |
| --- | --- | --- |
| `DISC_PIPELINE_ROOT` | `~/Movies/Rips` | The work folder of the pipeline, for ripped discs. |
| `DISC_PIPELINE_NAS` | `/Volumes/Media` | Your media library. Movies ship to `Movies/` in it. |

You can change other settings in `discpipe/config.py`.

## Usage

### Automatic

Install the watcher one time. It is a macOS LaunchAgent that runs only when a volume mounts or unmounts under `/Volumes`.

```
disc-watch --install
```

Insert a disc. The watcher starts a `disc-run --watch` session. The session moves the disc through each stage until something needs you, and ejects the disc after its rip. A disc that was already ripped is ejected at once.

The session polls every 30 seconds, and starts each stage when the resource for that stage is free. It keeps the Mac awake, and stops when nothing is left to do. A failure posts a macOS notification. To start a session with no disc:

```
disc-run --watch
```

To see the progress of the pipeline, run `disc-status`:

```
~/Movies/Rips    150.2 GB available

   sample-movie-f49b43   applied    4/10 transcoded
                         -> disc-transcode sample-movie-f49b43
 ! another-movie-a91c4f  identified 20 file(s) proposed
                         -> disc-apply another-movie-a91c4f
```

A `!` marks each disc that needs you.

You can also follow the progress in the shared log file:

```
tail -f ~/Movies/Rips/watch.log
```

### By hand

Each stage runs on its own. A stage that acts on a disc accepts a disc slug, or a disc folder in the queue. With no target, the stage uses the current folder:

```
cd ~/Movies/Rips/sample-movie-f49b43
disc-identify
disc-apply
disc-transcode
disc-ship
```

You can also use a folder of `.mkv` files from a different rip. Move the folder into the queue, then point a stage at it. The folder becomes a tracked disc folder, and keeps its name.

A stage that you run by hand can move a disc forward. It then starts a `disc-run --watch` session for the next stages, if no session is open.

## Commands

Each command accepts `--help`.

### disc-watch

Hand a new disc in the drive to a `disc-run --watch` session. `disc-watch` is a LaunchAgent that runs each time `/Volumes` changes.

```
disc-watch --install  # install the LaunchAgent
disc-watch --status   # show whether the LaunchAgent is loaded
disc-watch            # run one check by hand
```

| Flag | Effect |
| --- | --- |
| `--install` | Write the LaunchAgent to `~/Library/LaunchAgents`, and load it. Run it again if your `PATH` or the install location changes |
| `--uninstall` | Unload and remove the LaunchAgent |
| `--status` | Show whether the LaunchAgent is loaded |

Notes:

- A disc that is already in the ledger is ejected.
- If a session is already open, the session finds the disc on its next pass.

### disc-run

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

### disc-rip

Scan the disc in the drive, rip each title over the minimum length, and eject the disc. A disc that is already in the ledger is skipped. A [decoy disc](#decoy-discs) is held for review.

```
disc-rip                      # rip the disc in the drive
disc-rip sample-movie-f49b43  # rip this disc only, if it is in the drive
disc-rip sample-movie-f49b43 --playlist 00800.mpls  # rip a decoy disc from this playlist
disc-rip --dry-run            # scan the disc, and rip nothing
disc-rip --redo               # rip each title again
```

| Flag | Effect |
| --- | --- |
| `--disc N` | MakeMKV drive index, for a Mac with more than one drive (default 0) |
| `--force` | Rip a disc that is already in the ledger |
| `--dry-run` | Scan and triage, and rip nothing |
| `--redo` | Rip again the titles that are already done |
| `--no-eject` | Keep the disc in the drive after a clean rip |
| `--wait` | Wait for the drive lock, and do not exit when another rip is in progress |
| `--playlist FILE` | Rip only this playlist, and record the choice for the disc. Needs the slug |

Notes:

- A failed title does not stop the rip of the other titles.
- A new run of `disc-rip` rips only the failed titles again. `--redo` rips each title again.
- A rip with read errors stays in the drive until `disc-verify` checks it.
- With a slug, `disc-rip` rips only that disc, and only if it is in the drive. `disc-run` uses this to retry a disc held for space, or a disc with an incomplete rip.
- A retry of a disc held for space uses the titles from the first scan, and does not scan the disc again. `--redo`, `--playlist` and `--dry-run` always scan.
- A recorded playlist applies to each later rip of the disc, and `disc-rip` skips the other titles. To rip all the titles again, remove the disc from `overrides.json`.

#### Decoy discs

Some discs list dozens of almost identical feature-length playlists, and only one of them plays correctly. `disc-rip` finds this and holds the disc for review. Find the playlist that plays correctly, then record it:

```
disc-rip sample-movie-f49b43 --playlist 00800.mpls
```

If the disc is in the drive, the rip starts at once. If not, insert the disc. `overrides.json` keeps the choice by the fingerprint of the disc, so the disc rips the same playlist if it comes back.

Studios like Lionsgate use playlist obfuscation to make Blu-ray copies more difficult. The [MakeMKV forum's Blu-ray section](https://forum.makemkv.com/forum/viewforum.php?f=8) keeps a thread for most obfuscated titles. A search for "[title] mpls site:forum.makemkv.com" usually finds the correct playlist number.

### disc-verify

Decode each title with read errors, and find out whether it is damaged. `disc-verify` exits at once when no title needs a check.

```
disc-verify sample-movie-f49b43          # check the titles with read errors
disc-verify sample-movie-f49b43 --all    # check each title
disc-verify sample-movie-f49b43 --force  # accept a title that failed only its duration check
```

| Flag | Effect |
| --- | --- |
| `--all` | Check each title, not only the titles with read errors |
| `--redo` | Check again the titles that are already verified |
| `--wait` | Wait for the CPU lock, and do not step aside |
| `--no-eject` | Keep the disc in the drive after the check |
| `--force` | Decode the titles whose rip failed only its duration check, and accept each one that decodes clean |

If a file does not decode, the disc is held for review and ejected. Clean the disc, insert it again, and run `disc-rip --redo`.

Notes:

- `--force` shows the duration mismatch that it overrides, before the decode. A clean decode shows that the file is complete. It does not show that the file is the correct title.
- `--force` never offers a title that MakeMKV failed. Such a title can be cut short, and a cut-short file can still decode clean.
- When no failed titles remain, the disc moves on to `disc-identify`.

### disc-identify

Propose a name for each ripped title, and write `plan.json`. `disc-identify` makes still frames and metadata for each title. Then an LLM proposes a [file name](#file-naming) or a rejection, and a confidence level, for each title.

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
- If an LLM response is unavailable, the disc is held as retryable.
- If the run produces an unusable plan, the disc is held for manual review.

### disc-apply

Apply the `plan.json` that `disc-identify` wrote. `disc-apply` renames the kept titles, and moves the rejected titles to `rejected/`. When `disc-run` starts it, it applies the plan only if each title is high confidence. If not, it holds the disc for your review.

```
disc-apply sample-movie-f49b43            # review the plan, then apply it
disc-apply sample-movie-f49b43 --dry-run  # show the changes, and change nothing
disc-apply sample-movie-f49b43 --revert   # put each file back
```

| Flag | Effect |
| --- | --- |
| `--yes` | Accept each proposal with no review |
| `--auto` | Apply only if each item is high confidence and no item is `unknown`. If not, keep the disc for review |
| `--reset` | Put the files back, clear your decisions, and start the review again |
| `--revert` | Put the files back under their original names |
| `--dry-run` | Show the changes, and make none |

Notes:

- The review shows each item with its evidence.
- Each decision is saved at once. You confirm the full list of changes before a file moves.
- Rejected files go to `rejected/`. They are not deleted.
- `--revert` puts each file back with its original name, in its original location.

### disc-transcode

Transcode the titles that the review kept, into `transcoded/`. `disc-transcode` uses the video_transcoding tools: `transcode-video.rb` for 1080p and less, and `hevc-transcode.rb` for 4K. The output has the [expected layout](#file-naming), and keeps all subtitle tracks.

```
disc-transcode sample-movie-f49b43            # transcode the kept titles
disc-transcode sample-movie-f49b43 --dry-run  # show the commands, and transcode nothing
```

| Flag | Effect |
| --- | --- |
| `--dry-run` | Show the commands, and transcode nothing |
| `--redo` | Transcode again the files that are already done |
| `--wait` | Wait for the CPU lock, and do not step aside |
| `--quiet` | Hide the progress output of the transcoder |

A new run transcodes only the files that are not complete. With `--redo`, it also transcodes the files that are done.

### disc-ship

Copy the transcoded output of a disc to the media library, and verify the copy. `disc-ship` copies the contents of `transcoded/` with rsync, then compares checksums. It does not run while a transcode is incomplete, or when the library volume is not mounted.

```
disc-ship sample-movie-f49b43            # copy the files to the media library
disc-ship sample-movie-f49b43 --dry-run  # show the files to copy, and copy nothing
```

| Flag | Effect |
| --- | --- |
| `--dry-run` | Show the files to copy, and copy nothing |
| `--force` | Overwrite files at the destination, and ship also if the transcode is not complete |
| `--wait` | Wait for the network lock, and do not step aside |
| `--quiet` | Hide the rsync progress |

Notes:

- A file that already exists in the media library is not overwritten. The disc is held for review.
- `--force` overwrites those files.
- If a movie folder ships and the library has that movie as a single file, `disc-ship` moves the file into the folder. It does not move the file if that causes a collision.

### disc-status

Show the stage, progress, and next command or hold reason of each disc. `disc-status` also shows the space available in the pipeline root, as Finder counts it.

```
disc-status         # show each disc
disc-status --json  # write the output as JSON
```

| Flag | Effect |
| --- | --- |
| `--json` | Show the output as JSON |

### disc-cleanup

Offer to delete the files of each shipped disc, after a new check of the library copy. `disc-cleanup` is the only command that deletes a rip, a transcode or a disc folder, and it asks before each deletion.

```
disc-cleanup                      # review each shipped disc
disc-cleanup sample-movie-f49b43  # review one disc
disc-cleanup --dry-run            # show the files to delete, and delete nothing
```

| Flag | Effect |
| --- | --- |
| `--verify-only` | Check the media library copies again, and delete nothing |
| `--dry-run` | Show the files to delete, and delete nothing |

Notes:

- For each shipped disc, it offers three things in this order: the transcoded output, the source rip, then the disc folder.
- It never offers a 4K source rip for deletion.
- It deletes only files that (1) are in the pipeline root and (2) a pipeline script made.
- At the end, it shows the space available in the pipeline root, as Finder counts it.

## Design notes

**`disc-cleanup` is the only script that deletes a rip, a transcode or a disc folder.** You must start it by hand. It deletes only the files in the pipeline root that pipeline scripts made. It asks for a separate approval for each stage of each disc.

**A clean exit is not always a clean rip.** MakeMKV reads around bad sectors and exits with 0. Thus `disc-rip` looks for read errors in the output, and marks a suspect rip. `disc-verify` decodes each suspect rip to find damage.

**`disc-rip` checks each title by its runtime, not by its index.** MakeMKV title numbers change with the minimum-length setting, so each MakeMKV call uses the same value. `disc-rip` compares each ripped file with the runtime from the scan, and fails the title on a mismatch.

## License

MIT. See [LICENSE](LICENSE).
