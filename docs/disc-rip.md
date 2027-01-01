# disc-rip

Scan the disc in the drive, rip each title over the minimum length, and eject the disc. A disc with nothing left to rip is skipped. A [decoy disc](#decoy-discs) is held for review.

```
disc-rip                      # rip the disc in the drive
disc-rip sample-movie-f49b43  # rip this disc only, if it is in the drive
disc-rip --titles feature     # rip only the feature
disc-rip --titles extras      # rip only the extras
disc-rip --titles 0,2         # rip only titles 0 and 2
disc-rip --titles 00800.mpls  # rip only this playlist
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
| `--titles LIST` | Rip `all`, `feature`, `extras`, or the titles in a list, and record the choice for the disc. See [Title choices](#title-choices) |

Notes:

- A failed title does not stop the rip of the other titles.
- A new run of `disc-rip` rips only the [failed titles](#failed-titles) again. `--redo` rips each title again.
- A rip with read errors stays in the drive until `disc-verify` checks it.
- With a slug, `disc-rip` rips only that disc, and only if it is in the drive. `disc-run` uses this to retry a disc held for space, or a disc with an incomplete rip.
- A retry of a disc held for space uses the titles from the first scan, and does not scan the disc again. `--redo` and `--dry-run` always scan.
- A title with no audio, such as a copyright notice, is skipped. This also skips a silent extra, such as a photo gallery. To rip it, choose it with `--titles`.
- If a Blu-ray lists a title more than once, `disc-rip` rips one copy. It prefers a copy with chapters, then the copy with the most audio and subtitle tracks. To rip a different copy, choose it with `--titles`.
- `disc-rip` shows the number and the playlist of each title. A DVD title has no playlist, so choose it by its number.
- `--titles` needs the slug only when the disc is not in the drive. `disc-rip` then records the choice, and you insert the disc to rip it.
- The choice applies to each later rip of the disc. To rip all the titles again, use `--titles all`.

## Failed titles

A title fails when MakeMKV cannot rip it, when its duration is wrong, or when `disc-verify` cannot decode it. The disc is held and ejected. To keep a damaged title as it is, see [disc-verify](disc-verify.md). To rip it again, clean the disc and insert it:

| Disc in the drive | Result |
| --- | --- |
| The same disc | Rips only the failed titles |
| A second copy of the same release | Rips only the failed titles, and keeps the good titles from the first copy |
| A different disc | Starts a new rip |

- The rip starts by itself if the [watcher](disc-watch.md) is installed or a session is open. It starts one time for each insert.
- `disc-rip` identifies a disc by the names and sizes of its files, so two copies of the same release are the same disc. To rip all the titles from a second copy, delete the disc folder before you insert the copy.

## Title choices

| Choice | Rips |
| --- | --- |
| `all` | The feature and the extras. This is the default, unless you set [`DISC_PIPELINE_TITLES`](../README.md#settings) |
| `feature` | The longest title of 60 minutes or more. If a second title is within 5% of its runtime, the disc is held for review |
| `extras` | Each title except the feature. If a second title is within 5% of the runtime of the feature, both are skipped |
| `0,2` or `00800.mpls` | The titles in a comma-separated list. The list names each title by its number or its playlist |

`all`, `feature`, and `extras` skip each title with no audio and each copy. If no title is left, the disc is held for review. A [decoy disc](#decoy-discs) is always held, unless you choose its playlist.

## Second rip

The ledger records a rip of only the feature or only the extras. Insert the disc again to rip the rest:

| Already ripped | Choice now | Result |
| --- | --- | --- |
| `feature` | `extras` or `all` | Rips the extras |
| `extras` | `feature` or `all` | Rips the feature |
| `feature` or `extras` | The same choice | Ejects the disc |
| `all`, or a list of titles | Any | Ejects the disc |

The choice is the one recorded for the disc, or else `DISC_PIPELINE_TITLES`. To change it for one disc, record the new choice before you insert the disc:

```
disc-rip sample-movie-f49b43 --titles extras
```

- The first rip must be out of the queue. If it is not, the disc is ejected. Finish the first rip with `disc-cleanup`, then insert the disc again. `disc-cleanup` does not offer a 4K source, so move that file out of `raw/` first.
- The output of the second rip goes into the movie folder of the first rip in the media library.
- A disc that was ripped before the ledger recorded this counts as `all`.

## Decoy discs

Some discs list dozens of almost identical feature-length playlists, and only one of them plays correctly. `disc-rip` finds this and holds the disc for review. Find the playlist that plays correctly, then record it:

```
disc-rip sample-movie-f49b43 --titles 00800.mpls
```

If the disc is in the drive, the rip starts at once. If not, insert the disc. `overrides.json` keeps the choice by the fingerprint of the disc, so the disc rips the same playlist if it comes back.

Studios like Lionsgate use playlist obfuscation to make Blu-ray copies more difficult. The [MakeMKV forum's Blu-ray section](https://forum.makemkv.com/forum/viewforum.php?f=8) keeps a thread for most obfuscated titles. A search for "[title] mpls site:forum.makemkv.com" usually finds the correct playlist number.

## Design notes

**A clean exit is not always a clean rip.** MakeMKV reads around bad sectors and exits with 0. Thus `disc-rip` looks for read errors in the output, and marks a suspect rip. `disc-verify` decodes each suspect rip to find damage.

**`disc-rip` checks each title by its runtime, not by its index.** MakeMKV title numbers change with the minimum-length setting, so each MakeMKV call uses the same value. `disc-rip` compares each ripped file with the runtime from the scan, and fails the title on a mismatch.

**While the screen is locked, macOS refuses a normal eject.** `loginwindow` refuses each `diskutil eject`, but not a forced eject. Thus a disc that is still in the drive after six normal attempts gets one forced eject. A forced eject does not wait for a program that has the disc open.
