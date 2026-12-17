# Trellis for Mac

Trellis is a local Kanban board for people who work with Claude Code. Link a folder, capture a plan, then open a fresh Claude session in that project. Claude gets the board summary and can use a small command-line tool to inspect and update cards.

![Trellis board showing the fictional Orbit Studio project](docs/board.png)

## Install on Apple silicon

Requires macOS 14 or newer and Xcode or the Command Line Tools with Swift and `/usr/bin/python3`. Run `xcode-select --install` if you need the tools. Claude Code is optional. There are no package downloads during the build.

```sh
git clone https://github.com/Shahin-behzadrad/trellis-mac.git
cd trellis-mac
./install.sh
```

This builds and locally signs the app, installs it in `~/Applications`, and opens it. The app is ad hoc signed and has no Apple notarization. Building locally is recommended. For updates, quit Trellis, run `git pull --ff-only`, then rerun `./install.sh`. Board data stays outside the app.

## Start a board

1. **Add project** creates a personal board. Choose a folder if you want to use Claude Code there. The Orbit Studio demo is fictional and starts unlinked. Hide it in **Manage projects**.
2. **New task** opens the editor. Give it a date or use **Next year** to pick January 1 of the following year. The **Roadmap** groups work by target month. Dates are planning aids. They never trigger implementation or reminders.
3. Drag between **To do**, **In progress**, **Waiting**, **On staging**, **Done** and **Blocked**. Waiting requires a person and a reason. Blocked requires a reason. Open a card for notes, history, status reasons and cover art. Archive completed work to omit it from the handoff.
4. **Claude Code → Enable hook** opts in to the handoff. Start a new session in a linked folder. Try “Show the Trellis tasks waiting for review. Which ones are planned for next year?” In an existing session, ask Claude to run the list command below.

## Desktop widget

![Compact Trellis widget](docs/widget.png)

Drag the top handle to move it. Switch projects with the title, click a status to filter, and click a task to open it. Pin it to stay above other windows. The widget is an AppKit panel that runs while Trellis is open, including when you close the board. It lives outside the macOS widget gallery. Use the menu bar icon to show it again. Add Trellis to Login Items in System Settings if you want it to launch at sign-in.

| Shortcut | Action |
| --- | --- |
| ⌘ N | Create a task |
| ⌘ K | Search |
| ⌘ Return | Save the editor |
| ⌘ J | Show or hide the widget |
| ⌘ 0 | Open the board |
| ⌘ Q | Quit the app and widget |

## Claude Code and privacy

Trellis runs locally, with no server, analytics, GitHub sync or cloud account. The optional [SessionStart hook](https://code.claude.com/docs/en/hooks#sessionstart) adds project data to Claude Code’s model context. Only link boards whose contents you are willing to share with your configured Claude provider. Keep secrets out of cards.

- The hook matches the session working directory to the most specific linked folder, including its subfolders. Worktrees outside that folder are separate. Unlinked folders and archived projects provide no context.
- The summary contains active card IDs, states, dates, titles, people and short reasons. It prioritizes dated, unfinished work and stops around 15,000 characters. Claude can refresh the list or read notes and history on demand. A session must allow the hook, and command execution follows normal Claude Code permissions.
- Enabling the hook adds a command to `~/.claude/settings.json`. Existing hook entries are preserved. The first existing settings file is backed up as `~/.claude/settings.before-trellis.json`. Treat that copy as sensitive. Disable the hook from the same panel before removing Trellis.
- Board data is plain JSON at `~/Library/Application Support/Trellis/boards.json`. The app uses a file lock, atomic writes, per-card versions, a previous copy and up to 60 daily snapshots on days with changes. Include this folder in your backups. To restore, quit Trellis and pause CLI writes, keep a copy of the current file, then copy the desired snapshot over `boards.json`.
- Project scoping helps keep context relevant. Anyone who can access your user files can read the local store. The app does not import historical Claude chats or automatically detect deployments.

## Command line

Run inside a linked project. The tool works even while the app is closed.

```sh
T="$HOME/Applications/Trellis.app/Contents/Resources/trellis"
"$T" list
"$T" add 'Explore offline maps' --date 2030-01-15 --tag Mobile
"$T" show TASK_ID
"$T" update TASK_ID --status waiting --person Alex --reason 'Review the offline tile budget'
"$T" update TASK_ID --status staging --reason 'Preview deployed'
"$T" update --help
```

Replace `TASK_ID` with the returned ID. Pass `--version` from the last read to reject stale writes.

## Development

The Swift host in `main.swift` embeds two WKWebViews serving bundled HTML, CSS and JavaScript. The Python standard-library tool `trellis` implements persistence, validation, the CLI and the hook. The sample data lives in `example.json`. All artwork is bundled.

```sh
/usr/bin/python3 tests/test_trellis.py
./build.sh build/Trellis.app
```

Tests use an isolated temporary home. For a separate development board store, launch the executable with `TRELLIS_DATA` pointing to an empty directory. The Claude settings switch always addresses the current user's Claude configuration.

[MIT licensed](LICENSE). Independent project, unaffiliated with Anthropic, Apple or GitHub.
