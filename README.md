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
| [`disc-identify`](docs/disc-identify.md) | Makes contact sheets and metadata for each file, then asks an LLM for a plan to rename or reject each file. Names from [TheDiscDb](https://thediscdb.com) help if it has the disc. |
| [`disc-apply`](docs/disc-apply.md) | Renames or rejects each file as the plan says. If a file is uncertain, the disc waits for your review. |
| [`disc-transcode`](docs/disc-transcode.md) | Encodes the kept files. |
| [`disc-ship`](docs/disc-ship.md) | Copies the finished files to your media library, and compares checksums to validate successful transfer. |
| [`disc-status`](docs/disc-status.md) | Shows the stage of each disc, and which discs need you. |
| [`disc-cleanup`](docs/disc-cleanup.md) | Offers the local files of a shipped disc for deletion, after a new check of the library copy. You start it, and you approve each deletion. |

Each command accepts `--help`.

### Files on disk

```
~/Movies/Rips/
├── config.env                # a link to the settings
├── ledger.jsonl              # a record of each disc that the pipeline processed
├── overrides.json            # the titles to rip, for each disc with a recorded choice
├── watch.log                 # one log for all discs
└── sample-movie-f49b43/      # one ripped disc
    ├── manifest.json         # the state of this disc
    ├── plan.json             # proposed names, evidence and your decisions
    ├── manual.json           # your answers so far, when you name the titles yourself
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
- Editions: `Title (Year) {edition-Name}.mkv`, only for a version that is not the theatrical one. Jellyfin's docs list `-`, `.`, `_` or `[ ]` as version separators and may need a different filename for an edition.
- Folders: `Title (Year)/`, for an extra or a second edition. A lone feature ships as a bare file.
- Episodes: `Show/Show - s01e02.mkv`, with no season folder. Specials are season `00`. A file with two episodes is `Show - s01e02-e03.mkv`. See [Plex's rules for TV](https://support.plex.tv/articles/naming-and-organizing-your-tv-show-files/).
- Extras: `Descriptive Name-<type>.mkv` in the movie or show folder. An extra of one episode is `Show - s01e02 - Descriptive Name-<type>.mkv`. The type is one of `behindthescenes`, `deleted`, `featurette`, `interview`, `scene`, `short`, `trailer` or `other` ([Plex](https://support.plex.tv/articles/local-files-for-trailers-and-extras/), [Jellyfin](https://jellyfin.org/docs/general/server/media/movies#file-suffix)).

## Current Limitations

- **Short episodes.** `disc-rip` skips each title under 4 minutes, so it does not rip very short episodes.
- **A "play all" title on a TV disc.** `disc-rip` also rips a title that plays all the episodes, and it needs the space. Identification rejects it. Do not set `DISC_PIPELINE_TITLES=feature` for TV, because it can select only that title.
- **Only folders in the queue.** A stage refuses a folder outside the queue. Move the folder into the queue first.
- **Automatic identification requires Claude Code.** Without it, name the titles yourself with [`disc-identify --manual`](docs/disc-identify.md#name-the-titles-yourself). Support for other agents is planned.

## Requirements

macOS, Python 3.9 or later (standard library only), and these tools:

| Tool | Purpose | Used by |
| --- | --- | --- |
| [MakeMKV](https://www.makemkv.com) | Rips discs. | `disc-rip` |
| [FFmpeg](https://ffmpeg.org) | Reads and decodes video, and makes the contact sheets for identification. | `disc-rip`, `disc-verify`, `disc-identify`, `disc-transcode` |
| [transcode-video.rb](https://github.com/lisamelton/video_transcoding) | Transcodes each title. | `disc-transcode` |
| [HandBrakeCLI](https://handbrake.fr) | Encodes video for `transcode-video.rb`. | `disc-transcode` |
| [Claude Code](https://code.claude.com/docs/en/setup) | Identifies each file, and writes a plan to rename or reject it. Optional: you can name the files yourself. | `disc-identify` |
| rsync (part of macOS) | Copies files to the media library, and compares checksums. | `disc-ship`, `disc-cleanup` |

MakeMKV must be in `/Applications/MakeMKV.app`. A Blu-ray needs a key. The beta key is free on the [MakeMKV forum](https://forum.makemkv.com/forum/viewtopic.php?t=1053), but it expires from time to time.

## Installation

Install [MakeMKV](https://www.makemkv.com/download/) and [Homebrew](https://brew.sh). Then clone this repository, and run `disc-install`:

```
git clone https://github.com/brichards/disc-pipeline.git
disc-pipeline/bin/disc-install
```

[`disc-install`](docs/disc-install.md) installs the other tools, asks for the settings, adds the commands to your `PATH`, and installs the watcher. It asks before each change.

To install the tools yourself:

```
brew install ffmpeg handbrake
brew install --cask claude-code
git clone https://github.com/lisamelton/video_transcoding.git
cp video_transcoding/transcode-video.rb "$(brew --prefix)/bin/"
chmod +x "$(brew --prefix)/bin/transcode-video.rb"
```

If you installed `video_transcoding` as a gem before, run `gem uninstall video_transcoding`. This removes the older commands that the gem put on your `PATH`.

### Settings

The settings are in `~/.config/disc-pipeline/config.env`, one `NAME=value` on each line. All the commands and the watcher read this file. To change a setting, edit the file or run `disc-install` again:

```
DISC_PIPELINE_ROOT=~/Movies/Rips
DISC_PIPELINE_TV=/Volumes/Media/TV Shows
```

| Setting | Default | Purpose |
| --- | --- | --- |
| `DISC_PIPELINE_ROOT` | `~/Movies/Rips` | The work folder of the pipeline, for ripped discs. |
| `DISC_PIPELINE_MOVIES` | `/Volumes/Media/Movies` | The library folder for finished movies. |
| `DISC_PIPELINE_TV` | `/Volumes/Media/TV Shows` | The library folder for finished TV shows. |
| `DISC_PIPELINE_TITLES` | `all` | The [titles to rip](docs/disc-rip.md#title-choices) from each disc: `all`, `feature`, or `extras`. |

A new command or session uses the new value. A session that is already open keeps the old one. An environment variable with the same name overrides the file.

You can change other settings in `discpipe/config.py`.

## Usage

### Automatic

`disc-install` offers to install the watcher. You can also install it by hand. It is a macOS LaunchAgent that runs only when a volume mounts or unmounts under `/Volumes`.

```
disc-watch --install
```

Insert a disc. The watcher starts a `disc-run --watch` session. The session moves the disc through each stage until something needs you, and ejects the disc after its rip. A disc with nothing left to rip is ejected at once.

The session polls every 30 seconds, and starts each stage when the resource for that stage is free. It keeps the Mac awake, and stops when nothing is left to do. A failure posts a macOS notification. To start a session with no disc:

```
disc-run --watch
```

To see the progress of the pipeline, run `disc-status`:

```
~/Movies/Rips    150.2 GB available

RUNNING
  sample-movie-f49b43
    Transcoding file 5 of 10, 34%, 2 h 12 min so far

NEEDS YOU
  another-movie-a91c4f
    Review the names
    20 file(s) proposed
    [1] disc-apply another-movie-a91c4f

Run a command [1], or press Esc to quit:
```

Type the number of a command to run it. See [disc-status](docs/disc-status.md).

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

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT. See [LICENSE](LICENSE).
