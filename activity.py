"""Attribute snapshot changes using GitHub's issue and PR event history."""

import datetime as dt
import re
import subprocess
from typing import NamedTuple


class Change(NamedTuple):
    text: str
    kind: str = ""
    login: str = ""

    def summary(self):
        if self.login and self.text in ("Commented", "Edited a comment"):
            return "@" + self.login + " " + self.text.lower()
        return self.text


# Fetch only for changed cards and saved activity predating sender information.
# GitHub exposes project events on the underlying issue/PR, across ALL projects.
EVENTS = """
 editor{login} lastEditedAt
 userContentEdits(first:30){nodes{editedAt editor{login}}}
 timelineItems(last:40,itemTypes:[ADDED_TO_PROJECT_V2_EVENT REMOVED_FROM_PROJECT_V2_EVENT
 PROJECT_V2_ITEM_STATUS_CHANGED_EVENT ASSIGNED_EVENT UNASSIGNED_EVENT CLOSED_EVENT
 REOPENED_EVENT RENAMED_TITLE_EVENT COMMENT_DELETED_EVENT$types]){
 nodes{__typename
 ...on AddedToProjectV2Event{actor{login} createdAt project{id} wasAutomated}
 ...on RemovedFromProjectV2Event{actor{login} createdAt project{id} wasAutomated}
 ...on ProjectV2ItemStatusChangedEvent{actor{login} createdAt project{id} wasAutomated status}
 ...on AssignedEvent{actor{login} createdAt}
 ...on UnassignedEvent{actor{login} createdAt}
 ...on ClosedEvent{actor{login} createdAt}
 ...on ReopenedEvent{actor{login} createdAt}
 ...on RenamedTitleEvent{actor{login} createdAt}
 ...on CommentDeletedEvent{actor{login} createdAt}
 $extra
 }}"""
HISTORY = (
    "query($ids:[ID!]!){nodes(ids:$ids){...on Issue{id "
    + EVENTS.replace("$types", "").replace("$extra", "")
    + "} ...on PullRequest{id "
    + EVENTS.replace("$types", " MERGED_EVENT").replace(
        "$extra", "...on MergedEvent{actor{login} createdAt}"
    )
    + "}}}"
)


def legacy(message):
    for text in message.split(" · "):
        match = re.fullmatch(r"@([\w\[\]-]+) (commented|edited a comment)", text)
        if match:
            yield Change(match[2].capitalize(), login=match[1])
            continue
        kind = {
            "Added to board": "AddedToProjectV2Event",
            "Removed from board": "RemovedFromProjectV2Event",
            "Edited description": "body",
            "Edited title": "RenamedTitleEvent",
            "State changed to closed": "ClosedEvent",
            "State changed to open": "ReopenedEvent",
            "State changed to merged": "MergedEvent",
            "Comment removed": "CommentDeletedEvent",
            "Unassigned": "UnassignedEvent",
        }.get(text, "")
        if " → " in text:
            kind = "ProjectV2ItemStatusChangedEvent"
        if text.startswith("Assigned to "):
            kind = "AssignedEvent"
        yield Change(text, kind)


def history(project, changes, api):
    needed = {key for key, items in changes.items() if any(c.kind for c in items)}
    for entry in project.get("activity", []):
        if "parts" not in entry and any(c.kind for c in legacy(entry["message"])):
            needed.add(entry["task"])
    ids = {
        t["id"]: t["remote"]["content"]
        for t in project["tasks"]
        if t["id"] in needed
        and t.get("remote", {}).get("kind") in ("Issue", "PullRequest")
    }
    result = {}
    unique = list(set(ids.values()))
    for i in range(0, len(unique), 40):
        try:
            nodes = api(HISTORY, ids=unique[i : i + 40])["nodes"]
        except (ValueError, OSError, KeyError, TypeError, subprocess.SubprocessError):
            # Attribution is optional. Never hold up sync or permanently mark
            # entries as resolved when the timeline service is unavailable.
            break
        result.update(dict.fromkeys(unique[i : i + 40], {}))
        result.update({n["id"]: n for n in nodes if n})
    return {key: result.get(value) for key, value in ids.items()}


def timestamp(value):
    return dt.datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()


def sender(change, node, project, start, end, status_key):
    if change.login:
        return "@" + change.login
    if not node or not change.kind:
        return ""
    if change.kind == "body":
        events = list((node.get("userContentEdits") or {}).get("nodes") or [])
        if node.get("lastEditedAt"):
            events.append(
                dict(editedAt=node["lastEditedAt"], editor=node.get("editor"))
            )
    else:
        events = (node.get("timelineItems") or {}).get("nodes") or []
    matches = []
    for event in events:
        if not event or event.get("__typename", "body") != change.kind:
            continue
        if "project" in event and (event["project"] or {}).get("id") != project:
            continue
        if "status" in event and status_key(event["status"] or "") != status_key(
            change.text.split(" → ")[-1]
        ):
            continue
        time = event.get("createdAt") or event.get("editedAt")
        if not time:
            continue
        when = timestamp(time)
        if start <= when <= end:
            actor = event.get("actor") or event.get("editor") or {}
            name = "@" + actor["login"] if actor.get("login") else ""
            matches.append(
                (when, "GitHub automation" if event.get("wasAutomated") else name)
            )
    if not matches:
        return ""
    latest = max(t for t, _ in matches)
    names = {name for t, name in matches if t == latest}
    return names.pop() if len(names) == 1 else ""


class Attribution:
    def __init__(self, project, changes, matches, github, since, observed):
        self.project = project["github"]["id"]
        self.history = history(project, changes, github.api)
        self.fields = {
            key: row.get("initialFields") for key, (row, _, _) in matches.items() if row
        }
        self.status_key = github.status_key
        self.since = since
        self.observed = observed

    def attribute(self, entry, changes=None):
        task = entry["task"]
        if task in self.history and self.history[task] is None:
            return
        fields = self.fields.get(task)
        if changes is None:
            changes = legacy(entry["message"])
            end = timestamp(entry["at"])
            # Backfill only nearby events. Older entries lack a last sync time.
            start = end - 300
        else:
            # Exclude changes made after our snapshot, including local pushes.
            end = timestamp(self.observed)
            start = timestamp(self.since) - 5 if self.since else end - 300
        parts = []
        for change in changes:
            name = sender(
                change,
                self.history.get(task),
                self.project,
                start,
                end,
                self.status_key,
            )
            if fields and not name:
                key = (
                    "Area"
                    if change.text == "Changed area"
                    else change.text.removeprefix("Updated ")
                )
                if key != change.text and key in fields:
                    created, login = fields[key]
                    if start <= timestamp(created) <= end:
                        name = "@" + login
            if parts and parts[-1]["actor"] == name:
                parts[-1]["message"] += " · " + change.text
            else:
                parts.append(dict(actor=name, message=change.text))
        entry["parts"] = parts
