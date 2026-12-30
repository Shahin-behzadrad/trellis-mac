[![Download Trellis for macOS](https://img.shields.io/badge/Download-macOS-2ea44f?logo=apple&logoColor=white)](https://github.com/Shahin-behzadrad/trellis-mac/releases/latest)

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

This builds and locally signs the app, installs it in `~/Applications`, and opens it. Board data stays outside the app.

### Update Trellis

Trellis 2.0.3 checks for releases at launch and about once a day while running. Versions 1.5.3 through 1.6.4 checked about every 30 seconds. After connection failures, checks back off and resume automatically. This works with local boards and sends no board data or GitHub credentials. When a newer stable Apple silicon build is available, click **Update** near the bottom of the sidebar (in the header if collapsed). Trellis downloads the app, checks the archive against the SHA-256 digest published by GitHub, verifies the bundle ID, version and local code signature, and restarts. The updater trusts this repository’s releases. The ad hoc signature does not establish a developer identity.

Choose **Trellis → Check for Updates…** to check immediately. Starting with 1.6.2, when a new version is available, choose **Update** in the dialog to install it and restart Trellis. Choose **Cancel** to keep working. The **Update** button stays available in the sidebar.

In 1.5.5 and later, you can also click the **Trellis** logo and version below **Manage projects** in the sidebar and choose **Check for Updates…**.

Versions 1.5.0 and 1.5.1 check every four hours. Quit and reopen Trellis to check immediately from either version.

The app folder must be writable. To update older builds or rebuild from source, quit Trellis, run `git pull --ff-only` and rerun `./install.sh`.

## Planning and delivery in 2.0.3

Existing boards open in Kanban. Use the **Workflow** dropdown in the project header to switch directly between **Kanban**, **Scrum** and **Personal**. Changes save immediately for that project. Personal is available only on local boards. The **…** button still opens Project settings.

- **Kanban** keeps work added from Backlog off the board until you select **Add to board**. Change **Placement** in the task editor to move work back to the backlog. Existing cards stay on the board.
- **Scrum** keeps unscheduled work in Backlog. Create a sprint under **Sprints**, assign tasks, then start the sprint to see its work on the board. When completing a sprint, choose the backlog or a planned sprint for unfinished work. List and Roadmap cover the whole project.
- **Delivery** brings together the developer and product owner views. Track acceptance criteria, verification requests, feedback, build numbers and release decisions. Use **Brief** to export a local team plan. Review the content before sharing.
- **Personal** gives a local project a simpler board. **Preferences** controls appearance, spacing, covers and the Today landscape.
- **Import a copy** creates a separate project from a local board, a plan file or a GitHub Project URL. For an imported board with an Iteration field, use **Sprints → Check iterations** to pull assignments and review differences. Confirm each update to GitHub separately. New local tasks and sprint definitions stay on the Mac.
- On **live GitHub connections**, Trellis keeps new backlog and future sprint tasks on this Mac until they reach the board. Moving an already shared task back to Backlog hides it on the Trellis board while it continues to sync on GitHub. Sprint planning and build reviews are local. GitHub views are independent of Trellis.

## Developer workspace in 1.6.1

![Today with fictional Orbit Studio and Northwind tasks](docs/today.png)

Trellis opens on **Today**. The glass sidebar uses AppKit on macOS 26 and later, with a translucent material on older systems. The board and dialogs use WebKit. Reduce Transparency is supported.

- **Today** pulls together unfinished work across active boards, including deadlines, priorities, personal reminders, completed dependencies, and GitHub attention items. The demo drops out once you have another active board. **All tasks** switches to **Assigned to me**, which keeps local boards, personal pins, reminders and review requests in view.
- **Latest updates** on Today shows the five most recent tasks and GitHub items, including completed work, grouped by project. Choose **Last modified** or **Last created**, filter to one project, or select **Show more** to go further back. Click an item to edit it or its project name to open the board. After sync, GitHub items use their original creation dates. Last modified includes issue edits, project changes and local edits.
- **My Focus** collects pinned tasks. The first three appear on Today. **Focus mode** shows one task, its links, handoff and steps. Use **Standup** for an editable, local Markdown summary of today’s completions, current work and blockers.
- **Inbox** combines private captures with unread task activity. **Follow up** collects waiting, blocked and reminder tasks, plus tasks with completed dependencies.
- **⌥ ⇧ Space** opens Quick Capture while Trellis runs. Change or disable the shortcut in that dialog. **File → Quick Capture** works even if the global shortcut is taken. Try `Fix navbar !high tomorrow`. Trailing `today`, `tomorrow`, `!high` and `!low` set the date or priority. Paste a screenshot, drop a file, paste a GitHub item URL, or choose **Services → Capture in Trellis** on selected text in a compatible app. The default destination creates a local Inbox board on first use. Choosing a GitHub project creates a shared draft on sync.
- **⌘ K** opens the command palette. Try `is:waiting`, `priority:high due:today`, `project:orbit`, `assigned:me`, `has:pr` or `is:pinned`. Pin a query to save it locally. Try `start navbar`, `codex navbar`, `branch navbar`, `pin navbar`, `remind navbar` or `stage navbar`. Branch and stage commands open a review step.
- Inside a project, drag within a column to reorder locally. **List** supports multi-select for priority, date, completion and archiving. **⌘ Z** outside the editor undoes the last ordinary single-card edit or move when the version still matches. Attachments, batches, recurrence and Git operations are excluded.
- **Plan & handoff** in a task holds local pins, one prerequisite, subtasks, reminders, private notes, preview links and handoffs. Use one step per line. Local tasks can repeat on completion. Due dates alone never send alerts. Allow macOS notifications for scheduled reminders. Dependency alerts require Trellis to be running. Reopen an unsaved task to restore its text fields from local WebKit storage. Files need to be attached again.

### Start and resume development

Open the **…** beside a project title to link the repository and set editor, terminal and assistant defaults. Select **▶** beside a task or **Start working** in its editor. Review the current branch and uncommitted file count before continuing. Choose the active folder, create or switch a local branch, or create a separate worktree from HEAD. Branch switching requires a clean working tree. Trellis-created worktrees live under `~/Library/Application Support/Trellis/worktrees/` and remain on disk until you remove them with Git. Resume verifies the saved branch. Starting moves the task to In progress where available, including on connected GitHub boards.

The default opens no external tools. Choose Terminal or iTerm2 and an installed Claude Code, Codex or Gemini CLI, or provide an absolute path to a trusted custom executable that accepts a prompt as its first argument. Trellis opens an interactive session with selected task data, including the description, checklist and latest handoff. A custom executable receives the same data. The separate Claude startup hook can add board context. Private notes stay out of automatic prompts. They remain readable by local tools with access to the board store. **Resume** uses saved handoffs and Git state. It does not import AI chat transcripts or infer test results.

From a linked folder, the bundled CLI can record sessions without opening an editor.

```sh
T="$HOME/Applications/Trellis.app/Contents/Resources/trellis"
"$T" start TASK_ID
"$T" start TASK_ID --mode tree --branch task/my-feature
"$T" checkpoint TASK_ID --note "Fixed validation. Next, run the integration suite."
"$T" resume TASK_ID
"$T" finish TASK_ID
```

An optional local MCP server runs over stdio with the command `trellis mcp` from a linked folder. Configure your client with the absolute executable path above and argument `mcp`. It exposes `list_tasks`, `show_task` and `checkpoint` for that project. No client configuration is modified automatically.

### GitHub development status

Pull requests on connected GitHub Projects show available branch, review, merge conflict, changed file, check and deployment information. The latest commit supplies the combined checks and up to five recent deployments. Trellis falls back to simpler queries if permissions are insufficient. Manually entered PR and preview links are bookmarks.

**Automatic GitHub moves** in project settings defaults to **Off**. Review rules move newly imported open PRs awaiting review to Waiting and newly requested changes to In progress. Deployment rules use the newest applicable successful deployment to `staging` or `production` on the PR head commit to move cards to On staging or Done. These changes queue for shared sync. Rules skip missing columns, blocked or completed work, conflicting edits and concurrent status moves.


## Start a board

1. **Add project** creates a personal board. Choose a folder if you want to use Claude Code there. The Orbit Studio demo is fictional and starts unlinked. Hide it in **Manage projects**.
2. **New task** opens the editor. Give it a date or use **Next year** to pick January 1 of the following year. The **Roadmap** groups work by target month. Dates are planning aids. They never trigger implementation or reminders.
3. Drag between **To do**, **In progress**, **Waiting**, **On staging**, **Done** and **Blocked**. Waiting requires a person and a reason. Blocked requires a reason. That reason is cleared when the card leaves the status. Other moves keep the reason. Open a card for notes, history, status reasons and cover art. Archive completed work to omit it from the handoff.
4. **Claude Code → Enable hook** opts in to the handoff. Start a new session in a linked folder. Try “Show the Trellis tasks waiting for review. Which ones are planned for next year?” In an existing session, ask Claude to run the list command below.

To personalize a board, open **Project settings → Choose picture** and save. The picture appears in the sidebar, board header, menu bar board and desktop widget. Use **Change picture** or **Remove** to switch pictures or return to the project’s initial. Trellis keeps a small copy with the local board data.

## Use multiple Claude Code accounts

1. Open **Claude Code → Add Claude account** in Trellis and name the additional account. Repeat for each additional account you need. **Default account** uses Claude Code’s standard `~/.claude` profile.
2. Link a folder in each board’s **Project settings** and choose its **Claude account**. Multiple boards can use the same account.
3. Choose **Claude Code → Open Claude Code** on the board. Trellis opens Terminal in the linked folder with the assigned account’s profile. Follow Claude’s browser sign-in prompts the first time you use a new profile.

From a terminal already in a linked folder, use `trellis claude` through the bundled CLI below. A plain `claude` command follows your shell’s Claude Code setup. Use `trellis claude -- --continue` to resume from the assigned profile’s history. Named profiles use separate Claude Code configuration directories under `~/Library/Application Support/Trellis/claude-profiles/`. Claude Code manages sign-in and session history in each profile.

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
| ⌘ K | Command palette and cross-project search |
| ⌘ ⇧ N | Quick capture |
| ⌥ ⇧ Space | Global quick capture while running |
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
| New cards | New Trellis cards become shared project drafts once they reach the Kanban board or active sprint. Draft descriptions include a hidden ID for retry recovery. New GitHub items appear locally. |
| Project membership | Items removed on GitHub remain as archived, read-only local copies. Archive to hide a card on both boards. Restore it from either side. Items archived on GitHub before you connected are not imported. |
| Status | Uses the project's single-select Status field. Include Todo and any of In progress, Waiting, On staging, Done and Blocked. Unknown or duplicate mappings stop sync. Unset statuses display under To do. A move changes the project field. GitHub automations may take further actions. |
| Area | Imported as the local tag. |
| Status reasons | Private by default. **Project settings → Status reasons on GitHub** can add the current reason below the description of draft cards. This is one-way and includes existing reasons. Issues and pull requests never receive reasons. Switching back to private removes the text Trellis added. |
| Attachments, target dates, waiting contacts, priority, covers and history | Local only. Put details intended for teammates in the shared description. Edit custom field values, view filters and manual sort order on GitHub. |

While running, Trellis queues local changes for sync and polls GitHub about once a minute. Network failures, access changes or conflicting edits can delay updates. If GitHub is slow to respond, Trellis tries again and shows a sync error only after two slow syncs in a row. For background sync after quitting, run `./background-sync.sh enable` from the source directory. This installs a per-user LaunchAgent that checks linked projects every minute. Use `./background-sync.sh disable` to remove it. Pause a board before restoring backups or making edits you want to review before sharing. Resuming sync can publish those edits.

## Discussions and activity

![Issue editor with a fictional GitHub discussion](docs/discussion.png)

Open a synced GitHub issue or pull request to see **Comments** beside the task editor, even when the thread is empty. Local tasks, saved issue links and GitHub project drafts have no synced conversation. If a draft becomes an issue on GitHub, the panel appears on the next sync. The refresh button runs a board sync, including queued edits. New comments appear without replacing your draft. Select the arrow beside a comment to open its permalink, or **Reply on GitHub** to join the conversation. Inline code review threads stay on GitHub.

Comments render Markdown locally, including headings, bold text, nested lists, checklists, code, tables, quotes and issue references. Existing cards open in **Preview**, even with an empty description. New cards start in **Write**. Choose **Write** to edit the Markdown source, including task checkboxes, and **Preview** to check your draft. Both modes save the same source text. Raw HTML is shown as text and linked images open on request. Trellis asks before opening web links outside GitHub.

Click the bell on the board or in the menu bar dropdown for the last 150 updates in that project. Open a card to clear its unread dot or choose **Mark all read**. The first sync loads prior comments quietly. Subsequent checks flag new comments by others, comment edits and removals, title and description changes, status moves, assignments, archive changes, item additions and removals, issue state and changes to board settings. Trellis also checks timestamps for supported custom fields among the first 30 values per item and the first 100 board fields and views.

Each action shows the GitHub username when available. Choose a username from **All users** to see just their notifications. **Mark shown read** clears only the displayed notifications. If two people changed the same card between syncs, their actions can appear on separate lines in one notification. Trellis checks saved activity against recent GitHub events when upgrading. This preserves read status and sends no repeat alerts. **User unavailable** means the change could not be matched reliably, for example when someone edits an existing custom field or a board setting.

Allow Trellis in **System Settings → Notifications** for Mac alerts. Click an alert to open its card. More than three updates together produce one project summary. The background sync option above keeps alerts working after Quit. Notifications can show project names, issue titles, usernames and change summaries. Adjust notification previews in macOS for privacy.

Trellis compares snapshots about once a minute. Changes between checks can be combined or missed if reversed. Your own Trellis pushes and new comments you authored are suppressed. Other edits made directly on GitHub can trigger alerts even when you made them, since the board snapshot does not reliably identify the editor. Activity times reflect detection on this Mac. Comment timestamps come from GitHub.

Comments and activity are stored with your local board and backups. Comment bodies are available via the CLI’s `show` command and are excluded from the Claude session startup summary.

## Claude Code and privacy

Trellis stores boards locally. Linked projects use your GitHub CLI credentials for sync. The optional [SessionStart hook](https://code.claude.com/docs/en/hooks#sessionstart) adds project data to Claude Code’s model context. Only link boards whose contents you are willing to share with your configured Claude provider. Keep secrets out of cards.

- The hook matches the session working directory to the most specific linked folder, including its subfolders. Trellis-created worktrees are associated with their project. Other external worktrees are separate. Unlinked folders and archived projects provide no context.
- The summary contains active card IDs, states, dates, titles, people, short reasons and attachment counts. It prioritizes dated, unfinished work and stops around 24,000 characters. Claude can refresh the list or read notes and history on demand. A session must allow the hook, and command execution follows normal Claude Code permissions.
- Enabling the hook adds a command to `~/.claude/settings.json`. Trellis applies the setting to named profiles when launching them. Boards assigned to a named account only share startup context with its profile when the hook is enabled. Existing hooks are preserved. The first existing settings file in each location is backed up as `settings.before-trellis.json`. Treat that copy as sensitive. Disable the hook from the same panel before removing Trellis.
- Board data is plain JSON at `~/Library/Application Support/Trellis/boards.json`. The app uses a file lock, atomic writes, per-card versions, a previous copy and up to 60 daily snapshots on days with changes. Include this folder in your backups. To restore, quit Trellis, disable background sync and pause CLI writes, keep a copy of the current file, then copy the desired snapshot over `boards.json`.
- Project scoping helps keep context relevant. Anyone who can access your user files can read the local store. The app does not import historical Claude chats.

## Command line

Run inside a linked project. The tool works even while the app is closed.

```sh
T="$HOME/Applications/Trellis.app/Contents/Resources/trellis"
"$T" claude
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

The Swift host in `main.swift`, `Workspace.swift` and `Attachments.swift` embeds two WKWebViews serving bundled HTML, CSS and JavaScript. The Python standard-library tool `trellis` implements persistence, validation, the CLI and the hook. `workflow.py` handles local planning, Git workspaces, assistant handoffs and MCP. Planning and review logic lives in `team.py` and `sprints.py`. The sync transport is in `github_sync.py` and event attribution is in `activity.py`. Native alerts are in `Notifications.swift`. The updater in `Updater.swift` expects a stable GitHub release tagged `vX.Y.Z` with a `Trellis-X.Y.Z-arm64.zip` asset containing `Trellis.app` at its root. The desktop extension lives in `Widget/` and shares the board store using a scoped sandbox exception. The sample data lives in `example.json`. All artwork is bundled. The packaged Markdown renderer uses [markdown-it](https://github.com/markdown-it/markdown-it) with [third-party notices](ui/vendor/NOTICES.txt).

```sh
/usr/bin/python3 tests/test_trellis.py
/usr/bin/python3 tests/test_workflow.py
/usr/bin/python3 tests/test_team.py
/usr/bin/python3 tests/test_sprints.py
xcrun swift tests/Delivery.swift
QA_PREVIEW=0 xcrun swift tests/Delivery.swift
xcrun swift tests/Workspace.swift
/usr/bin/python3 tests/test_github.py
./tests/widget.sh
xcrun swift tests/ColumnOrder.swift
xcrun swift tests/Markdown.swift
xcrun swift tests/Activity.swift
./build.sh build/Trellis.app
xcrun swiftc -swift-version 5 Updater.swift tests/UpdateCheck.swift -o build/update-test
build/update-test
```

Tests use an isolated temporary home. For a separate development board store, launch the executable with `TRELLIS_DATA` pointing to an empty directory. The Claude settings switch always addresses the current user's Claude configuration.

[MIT licensed](LICENSE). Independent project, unaffiliated with Anthropic, Apple or GitHub.
