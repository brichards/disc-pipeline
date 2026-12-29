# disc-ship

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
- By default, TV goes into `TV Shows/`, and movies go into `Movies/`. To change a folder, see [Settings](../README.md#settings).
- If the library has an episode under a different file name, such as `Show - s01e02 - Title.m4v`, the disc is also held. `--force` then keeps the two files, and you delete the one that you do not want.
- If a movie folder ships and the library has that movie as a single file, `disc-ship` moves the file into the folder. It does not move the file if that causes a collision.
