# disc-apply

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
