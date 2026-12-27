# disc-cleanup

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
