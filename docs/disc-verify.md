# disc-verify

Decode each title with read errors, and find out whether it is damaged. `disc-verify` exits at once when no title needs a check.

```
disc-verify sample-movie-f49b43          # check the titles with read errors
disc-verify sample-movie-f49b43 --all    # check each title
disc-verify sample-movie-f49b43 --force  # accept the damage, or a wrong duration
```

| Flag | Effect |
| --- | --- |
| `--all` | Check each title, not only the titles with read errors |
| `--redo` | Check again the titles that are already verified |
| `--wait` | Wait for the CPU lock, and do not step aside |
| `--no-eject` | Keep the disc in the drive after the check |
| `--force` | Accept each damaged title as it is. Also accept each title that failed only its duration check, if it decodes clean |

If a file does not decode, the disc is held and ejected. `disc-status` shows the damaged titles, and the approximate times of the damage. You have two options:

- Clean the disc and insert it again. See [Failed titles](disc-rip.md#failed-titles).
- Keep the damage with `--force`. Play the file in `raw/` at the given times first. The disc then moves on to `disc-identify`, and no later stage stops for the damage.

Notes:

- `--force` does not accept a file that cannot be decoded to its end.
- An accepted title is not ripped again when you insert the disc. To rip it again, use `disc-rip --redo`.
- For a wrong duration, `--force` shows the duration mismatch that it overrides, before the decode. A clean decode shows that the file is complete. It does not show that the file is the correct title.
- `--force` never offers a title that MakeMKV failed. Such a title can be cut short, and a cut-short file can still decode clean.
- When no failed titles remain, the disc moves on to `disc-identify`.
