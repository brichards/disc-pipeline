# disc-transcode

Transcode the titles that the review kept, into `transcoded/`. `disc-transcode` uses the video_transcoding tools: `transcode-video.rb` for 1080p and less, and `hevc-transcode.rb` for 4K. The output has the [expected layout](../README.md#file-naming), and keeps all subtitle tracks.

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
