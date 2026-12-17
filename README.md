[![Download Trellis for macOS](https://img.shields.io/badge/Download-macOS-2ea44f?logo=apple&logoColor=white)](https://github.com/Shahin-behzadrad/trellis-mac/releases/tag/v1.3.0)

# Trellis for Mac

Trellis brings project boards to the Mac desktop and menu bar. Keep your plans local or connect a board to GitHub Projects. Link a folder to give Claude Code a project-specific summary at the start of each session. You and Claude can update the same cards and attach files.

![Trellis board showing the fictional Orbit Studio project](docs/board.png)

## Install on Apple silicon

Requires macOS 14 or newer and `/usr/bin/python3` from the Xcode Command Line Tools. For the [prebuilt app](https://github.com/Shahin-behzadrad/trellis-mac/releases/latest), unzip and move Trellis to `~/Applications`. The app uses a local ad hoc signature and has no Apple notarization. Gatekeeper may block the download.

To build from source, select the full Xcode installation in Xcode → Settings → Locations → Command Line Tools. The build uses the App Intents metadata tool. Tested with Xcode 26.2. Claude Code and GitHub CLI are optional.

```sh
git clone https://github.com/Shahin-behzadrad/trellis-mac.git
cd trellis-mac
./install.sh
```

This builds and locally signs the app, installs it in `~/Applications`, and opens it. For updates, quit Trellis, run `git pull --ff-only`, then rerun `./install.sh`. Board data stays outside the app.

## Start a board

1. **Add project** creates a personal board. Choose a folder if you want to use Claude Code there. The Orbit Studio demo is fictional and starts unlinked. Hide it in **Manage projects**.
2. **New task** opens the editor. Give it a date or use **Next year** to pick January 1 of the following year. The **Roadmap** groups work by target month. Dates are planning aids. They never trigger implementation or reminders.
3. Drag between **To do**, **In progress**, **Waiting**, **On staging**, **Done** and **Blocked**. Waiting requires a person and a reason. Blocked requires a reason. Open a card for notes, history, status reasons and cover art. Archive completed work to omit it from the handoff.
4. **Claude Code → Enable hook** opts in to the handoff. Start a new session in a linked folder. Try “Show the Trellis tasks waiting for review. Which ones are planned for next year?” In an existing session, ask Claude to run the list command below.

## Attach screenshots and documents

Open a card and click **Attach files**, drag files from Finder into the open task editor, or press **⌘ V** to paste a screenshot. Save the task to finish copying the files. Click a file for Quick Look or use its folder button to reveal it in Finder. Search also matches filenames.

Trellis stores independent copies in `~/Library/Application Support/Trellis/attachments/` grouped by project and task. Back up the entire Trellis folder. Detaching a file removes the reference when the card is saved. The local copy stays available for older snapshots. Originals are never deleted or changed.

Claude Code can attach files and look up saved paths from the project directory. For example, ask “Attach the latest build screenshot to the offline maps task.” Session startup shares an attachment count only. A later list or show command can return filenames, and Claude can read a saved file with its usual permissions. Check sensitive screenshots before sharing them.

## Menu bar and desktop

<img src="docs/menu.png" width="300" alt="Menu bar shortcut with status filters"> <img src="docs/widget.png" width="320" alt="Large desktop widget preview with current status, assignee and quick actions">

Click the Trellis icon in the menu bar for a dropdown with a project picker, status filters and quick actions. Closing the main window keeps this shortcut available. Add Trellis to Login Items in System Settings to launch it at sign-in.

To add the native desktop widget, Control-click the wallpaper, choose **Edit Widgets**, search for **Trellis**, then pick medium or large. Click the project name to see a list, then choose a project. The status menu works the same way. Use the arrows to page through tasks. Click a title to edit the card, **+** for a new card, or the action beside a task to move it. Widget copies share their selection. macOS schedules display refreshes while the app is closed.

| Shortcut | Action |
| --- | --- |
| ⌘ N | Create a task |
| ⌘ K | Search |
| ⌘ Return | Save the editor |
| ⌘ J | Show or hide the menu bar dropdown |
| ⌘ 0 | Open the board |
| ⌘ Q | Quit the app and menu bar shortcut |

## Two-way GitHub Projects sync

1. Install [GitHub CLI](https://cli.github.com/) at `/opt/homebrew/bin/gh`, `/usr/local/bin/gh` or `~/.local/bin/gh`. Run `gh auth login`, then `gh auth refresh -h github.com -s project`. Use an account with project write access and access to the underlying repositories.
2. Select a non-demo Trellis project, click **Connect GitHub** and paste a GitHub.com organization or user Project URL. Public boards require explicit confirmation. Trellis starts with the GitHub cards and preserves existing local work under **Manage projects** as an archived snapshot. No existing local backlog is uploaded.
3. Check the GitHub button for queued edits, errors, pause, manual sync and conflict resolution. If both sides changed the same field since the last sync, review the differences and choose the version to keep for that card.

| Data | Behavior |
| --- | --- |
| Title, description, assignees, project status, archive state | Two-way. Editing shared text and assignees also edits the underlying issue, pull request or draft. |
| New cards | New Trellis cards become shared project drafts. Draft descriptions include a hidden ID for retry recovery. New GitHub items appear locally. |
| Project membership | Items removed on GitHub remain as archived, read-only local copies. Archive to hide a card on both boards. |
| Status | Uses the project's single-select Status field. Include Todo and any of In progress, Waiting, On staging, Done and Blocked. Unknown or duplicate mappings stop sync. Unset statuses display under To do. A move changes the project field. GitHub automations may take further actions. |
| Area | Imported as the local tag. |
| Attachments, target dates, private reasons, waiting contacts, priority, covers and history | Local only. Put details intended for teammates in the shared description. Other custom fields, comments, view filters and manual sort order stay on GitHub. |

While running, Trellis queues local changes for sync and polls GitHub about once a minute. Network failures, access changes or conflicting edits can delay updates. For background sync after quitting, run `./background-sync.sh enable` from the source directory. This installs a per-user LaunchAgent that checks linked projects every minute. Use `./background-sync.sh disable` to remove it. Pause a board before restoring backups or making edits you want to review before sharing. Resuming sync can publish those edits.

## Claude Code and privacy

Trellis stores boards locally. Linked projects use your GitHub CLI credentials for sync. The optional [SessionStart hook](https://code.claude.com/docs/en/hooks#sessionstart) adds project data to Claude Code’s model context. Only link boards whose contents you are willing to share with your configured Claude provider. Keep secrets out of cards.

- The hook matches the session working directory to the most specific linked folder, including its subfolders. Worktrees outside that folder are separate. Unlinked folders and archived projects provide no context.
- The summary contains active card IDs, states, dates, titles, people, short reasons and attachment counts. It prioritizes dated, unfinished work and stops around 24,000 characters. Claude can refresh the list or read notes and history on demand. A session must allow the hook, and command execution follows normal Claude Code permissions.
- Enabling the hook adds a command to `~/.claude/settings.json`. Existing hook entries are preserved. The first existing settings file is backed up as `~/.claude/settings.before-trellis.json`. Treat that copy as sensitive. Disable the hook from the same panel before removing Trellis.
- Board data is plain JSON at `~/Library/Application Support/Trellis/boards.json`. The app uses a file lock, atomic writes, per-card versions, a previous copy and up to 60 daily snapshots on days with changes. Include this folder in your backups. To restore, quit Trellis, disable background sync and pause CLI writes, keep a copy of the current file, then copy the desired snapshot over `boards.json`.
- Project scoping helps keep context relevant. Anyone who can access your user files can read the local store. The app does not import historical Claude chats or automatically detect deployments.

## Command line

Run inside a linked project. The tool works even while the app is closed.

```sh
T="$HOME/Applications/Trellis.app/Contents/Resources/trellis"
"$T" list
"$T" add 'Explore offline maps' --date 2030-01-15 --tag Mobile
"$T" attach TASK_ID "Map screenshot.png" brief.pdf
"$T" show TASK_ID
"$T" detach TASK_ID ATTACHMENT_ID
"$T" update TASK_ID --status waiting --person Alex --reason 'Review the offline tile budget'
"$T" update TASK_ID --status staging --reason 'Preview deployed'
"$T" update --help
# For a linked GitHub board
"$T" sync
```

Replace `TASK_ID` with the returned ID and `ATTACHMENT_ID` with a file ID from `show`. You can also use `--attach FILE` with `add` or `update`. Pass `--version` from the last read to reject stale writes.

## Development

The Swift host in `main.swift` and `Attachments.swift` embeds two WKWebViews serving bundled HTML, CSS and JavaScript. The Python standard-library tool `trellis` implements persistence, validation, the CLI and the hook. The sync transport is in `github_sync.py`. The desktop extension lives in `Widget/` and shares the board store using a scoped sandbox exception. The sample data lives in `example.json`. All artwork is bundled.

```sh
/usr/bin/python3 tests/test_trellis.py
/usr/bin/python3 tests/test_github.py
./tests/widget.sh
xcrun swift tests/ColumnOrder.swift
./build.sh build/Trellis.app
```

Tests use an isolated temporary home. For a separate development board store, launch the executable with `TRELLIS_DATA` pointing to an empty directory. The Claude settings switch always addresses the current user's Claude configuration.

[MIT licensed](LICENSE). Independent project, unaffiliated with Anthropic, Apple or GitHub.
