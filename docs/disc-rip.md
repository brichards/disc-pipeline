# disc-rip

Scan the disc in the drive, rip each title over the minimum length, and eject the disc. A disc that is already in the ledger is skipped. A [decoy disc](#decoy-discs) is held for review.

```
disc-rip                      # rip the disc in the drive
disc-rip sample-movie-f49b43  # rip this disc only, if it is in the drive
disc-rip sample-movie-f49b43 --playlist 00800.mpls  # rip only this playlist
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

## Decoy discs

Some discs list dozens of almost identical feature-length playlists, and only one of them plays correctly. `disc-rip` finds this and holds the disc for review. Find the playlist that plays correctly, then record it:

```
disc-rip sample-movie-f49b43 --playlist 00800.mpls
```

If the disc is in the drive, the rip starts at once. If not, insert the disc. `overrides.json` keeps the choice by the fingerprint of the disc, so the disc rips the same playlist if it comes back.

Studios like Lionsgate use playlist obfuscation to make Blu-ray copies more difficult. The [MakeMKV forum's Blu-ray section](https://forum.makemkv.com/forum/viewforum.php?f=8) keeps a thread for most obfuscated titles. A search for "[title] mpls site:forum.makemkv.com" usually finds the correct playlist number.

## Design notes

**A clean exit is not always a clean rip.** MakeMKV reads around bad sectors and exits with 0. Thus `disc-rip` looks for read errors in the output, and marks a suspect rip. `disc-verify` decodes each suspect rip to find damage.

**`disc-rip` checks each title by its runtime, not by its index.** MakeMKV title numbers change with the minimum-length setting, so each MakeMKV call uses the same value. `disc-rip` compares each ripped file with the runtime from the scan, and fails the title on a mismatch.
