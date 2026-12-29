# disc-install

Set up the pipeline on this Mac. `disc-install` finds the missing tools and offers to install them, asks for the settings, and offers to add the commands to your `PATH` and to install the watcher. You can run it again to change a setting.

```
disc-install          # set up the pipeline, or change a setting
disc-install --check  # list the missing tools, and change nothing
```

| Flag | Effect |
| --- | --- |
| `--check` | List the missing tools, and change nothing. The exit code is 1 if a required tool is missing |

| Step | What it does |
| --- | --- |
| Tools | Lists the missing tools and the commands that install them. One answer runs all the commands, or none |
| Settings | Asks for each [setting](../README.md#settings), and writes `~/.config/disc-pipeline/config.env` |
| `PATH` | Offers to add `bin/` to the config file of your shell: `~/.zshrc`, `~/.bash_profile`, or `~/.config/fish/config.fish`. For a different shell, it asks for the file |
| Watcher | Offers to run [`disc-watch --install`](disc-watch.md) |

Notes:

- On the first run, the default work folder is the folder you are in. In your home folder or in this project, it is `~/Movies/Rips`.
- The work folder gets a link to `config.env`, so you can edit the settings from there.
- If you change the work folder, the discs in the old one stay there. Move them yourself.
- If you change a setting, `disc-install` writes the file again, without any comments that you added.
- `transcode-video.rb` comes from its [GitHub repository](https://github.com/lisamelton/video_transcoding), and goes into the `bin/` folder of Homebrew.
- `disc-install` cannot install MakeMKV or Homebrew. It shows where to download them.

## Design notes

Homebrew disabled its MakeMKV cask in September 2026, because the app does not pass the macOS Gatekeeper check.
