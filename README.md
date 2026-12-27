# disc-pipeline

A set of macOS scripts that converts your DVDs and Blu-ray discs into a digital media library, ready for any private streaming tool (e.g. Plex, Jellyfin, et al).

Insert a disc, and the pipeline rips, identifies, names, transcodes and transfers the finished files. It keeps the main feature and the extras of the disc. The audio and subtitle tracks follow your MakeMKV preferences (MakeMKV → Preferences → Advanced).

The pipeline ejects each disc after its rip, so you can insert the next disc while the earlier discs continue through the other stages. When you are ready, a manual cleanup step deletes the local files of each shipped disc, after a new check of the library copy.

## How it works

A disc moves through the stages below. Each stage does one job, records its progress in a `manifest.json` alongside the disc contents, and exits. `disc-run` reads each manifest and starts the next stage for each disc. All progress is tracked on disk, not in memory, so an interrupted pipeline continues where it stopped.

| Stage | Description |
| --- | --- |
| [`disc-watch`](docs/disc-watch.md) | Gives a new disc in the drive to a `disc-run --watch` session. |
| [`disc-run`](docs/disc-run.md) | Starts the next stage for each disc that is ready. With `--watch`, it continues until no disc can move forward. |
| [`disc-rip`](docs/disc-rip.md) | Rips each title over the minimum length, then ejects the disc. |
| [`disc-verify`](docs/disc-verify.md) | Decodes each title with read errors, to find damage. |
| [`disc-identify`](docs/disc-identify.md) | Makes contact sheets and metadata for each file, then asks an LLM for a plan to rename or reject each file. |
| [`disc-apply`](docs/disc-apply.md) | Renames or rejects each file as the plan says. If a file is uncertain, the disc waits for your review. |
| [`disc-transcode`](docs/disc-transcode.md) | Encodes the kept files. |
| [`disc-ship`](docs/disc-ship.md) | Copies the finished files to your media library, and compares checksums to validate successful transfer. |
| [`disc-status`](docs/disc-status.md) | Shows the stage of each disc, and which discs need you. |
| [`disc-cleanup`](docs/disc-cleanup.md) | Offers the local files of a shipped disc for deletion, after a new check of the library copy. You start it, and you approve each deletion. |

Each command accepts `--help`.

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

## Design notes

**`disc-cleanup` is the only script that deletes a rip, a transcode or a disc folder.** You must start it by hand. It deletes only the files in the pipeline root that pipeline scripts made. It asks for a separate approval for each stage of each disc.

**A clean exit is not always a clean rip.** MakeMKV reads around bad sectors and exits with 0. Thus `disc-rip` looks for read errors in the output, and marks a suspect rip. `disc-verify` decodes each suspect rip to find damage.

**`disc-rip` checks each title by its runtime, not by its index.** MakeMKV title numbers change with the minimum-length setting, so each MakeMKV call uses the same value. `disc-rip` compares each ripped file with the runtime from the scan, and fails the title on a mismatch.

## License

MIT. See [LICENSE](LICENSE).
