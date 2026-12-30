"""GitHub Projects v2 transport. Uses the user's existing GitHub CLI credentials."""

import hashlib
import json
import os
import re
import subprocess
from pathlib import Path
from activity import Change

STATES = {
    "todo": "Todo",
    "progress": "In progress",
    "waiting": "Waiting",
    "staging": "On staging",
    "done": "Done",
    "blocked": "Blocked",
}
KEYS = ("title", "notes", "status", "archived", "owners")
MARKER = re.compile(r"(?:\n\n)?<!-- trellis-card:([a-f0-9]{10}) -->\s*$")
SHARED = re.compile(
    r"(?:\n\n)?<!-- trellis-status -->\n\*\*Status:\*\* (.*?)\n<!-- /trellis-status -->",
    re.DOTALL,
)


def status_key(label):
    normalized = re.sub("[^a-z]", "", label.lower())
    return {
        "todo": "todo",
        "backlog": "todo",
        "progress": "progress",
        "inprogress": "progress",
        "waiting": "waiting",
        "waitingfor": "waiting",
        "staging": "staging",
        "onstaging": "staging",
        "done": "done",
        "completed": "done",
        "blocked": "blocked",
    }.get(normalized)


def options(field):
    result = {}
    for opt in field["options"]:
        key = status_key(opt["name"])
        if not key or key in result:
            raise ValueError("Unsupported or ambiguous GitHub status: " + opt["name"])
        result[key] = opt["id"]
    if "todo" not in result:
        raise ValueError("GitHub needs a Todo status")
    return result


class SlowResponse(subprocess.SubprocessError):
    """GitHub gave no answer in time. Not a rejection, so callers can try again."""


def api(query, **variables):
    import sys

    if (
        (getattr(sys, "frozen", False) or os.environ.get("TRELLIS_PREVIEW") == "1")
        and not query.lstrip().startswith("query")
        and query not in (SET_ITERATION, CLEAR_ITERATION)
    ):
        raise ValueError("This preview only reads GitHub.")
    gh = next(
        (
            str(p)
            for p in (
                Path("/opt/homebrew/bin/gh"),
                Path("/usr/local/bin/gh"),
                Path.home() / ".local/bin/gh",
            )
            if p.is_file()
        ),
        None,
    )
    if not gh:
        raise ValueError("Install GitHub CLI and sign in with project access.")
    # A timed-out write may still have reached GitHub. Only repeat reads.
    attempts = 1 if query.lstrip().startswith("mutation") else 2
    while True:
        attempts -= 1
        try:
            r = subprocess.run(
                [gh, "api", "--hostname", "github.com", "graphql", "--input", "-"],
                input=json.dumps(dict(query=query, variables=variables)),
                text=True,
                capture_output=True,
                timeout=35,
                cwd=Path.home(),
                env={
                    **os.environ,
                    "GH_PROMPT_DISABLED": "1",
                    "GH_NO_UPDATE_NOTIFIER": "1",
                },
            )
            break
        except subprocess.TimeoutExpired:
            if not attempts:
                raise SlowResponse("GitHub took too long to respond.") from None
    if r.returncode:
        raise ValueError(
            (
                r.stderr
                or "GitHub is unavailable. Check gh auth status and project access."
            )[:400]
        )
    out = json.loads(r.stdout)
    if out.get("errors"):
        raise ValueError(out["errors"][0]["message"])
    return out["data"]


def resolve(url):
    m = re.fullmatch(
        r"https://github\.com/(orgs|users)/([A-Za-z0-9-]+)/projects/(\d+)(?:/views/\d+)?/?(?:\?.*)?",
        url.strip(),
    )
    if not m:
        raise ValueError("Enter a GitHub Projects URL for an organization or user.")
    kind, owner, number = m.groups()
    field = "organization" if kind == "orgs" else "user"
    query = (
        "query($owner:String!,$number:Int!){owner:"
        + field
        + "(login:$owner){projectV2(number:$number){id url title public viewerCanUpdate items(first:1){totalCount}}}}"
    )
    return api(query, owner=owner, number=int(number))["owner"]["projectV2"]


COMMENT_FIELDS = """totalCount pageInfo{hasNextPage endCursor}
 nodes{id body createdAt updatedAt url viewerDidAuthor author{login} editor{login}}"""
MORE_COMMENTS = """query($id:ID!,$cursor:String!){
 node(id:$id){...on Issue{comments(first:100,after:$cursor){COMMENTS}}
 ...on PullRequest{comments(first:100,after:$cursor){COMMENTS}}}}""".replace(
    "COMMENTS", COMMENT_FIELDS
)

QUERY = """query($id:ID!,$cursor:String){
 viewer{login}
 node(id:$id){...on ProjectV2{
 id url title public viewerCanUpdate updatedAt shortDescription readme closed
 fields(first:100){nodes{...on ProjectV2FieldCommon{id name updatedAt}}}
 views(first:100){nodes{id name updatedAt}}
 field(name:"Status"){... on ProjectV2SingleSelectField{id options{id name}}}
 items(first:80,after:$cursor,archivedStates:[ARCHIVED,NOT_ARCHIVED]){totalCount pageInfo{hasNextPage endCursor} nodes{
  id isArchived updatedAt creator{login}
  fieldValues(first:30){nodes{...on ProjectV2ItemFieldValueCommon{
    createdAt updatedAt creator{login} field{...on ProjectV2FieldCommon{name}}}}}
  status:fieldValueByName(name:"Status"){...on ProjectV2ItemFieldSingleSelectValue{optionId name}}
  area:fieldValueByName(name:"Area"){...on ProjectV2ItemFieldSingleSelectValue{name}}
  content{__typename
   ...on DraftIssue{id title body createdAt updatedAt assignees(first:10){nodes{login}}}
   ...on Issue{id title body createdAt updatedAt url number state assignees(first:10){nodes{login}} comments(first:20){COMMENTS}}
   ...on PullRequest{id title body createdAt updatedAt url number pullState:state assignees(first:10){nodes{login}} comments(first:20){COMMENTS}}
  }
 }}}}}""".replace("COMMENTS", COMMENT_FIELDS)


# Keep ordinary Projects sync available to accounts without checks access.
PR_FIELDS = """headRefName reviewDecision mergeable additions deletions changedFiles
 reviewRequests(first:30){nodes{requestedReviewer{...on User{login}}}}
 commits(last:1){nodes{commit{statusCheckRollup{state} abbreviatedOid}}} """
QUERY_PR = QUERY.replace(
    "...on PullRequest{id title", "...on PullRequest{" + PR_FIELDS + "id title"
)


DEPLOY_FIELDS = """deployments(first:5,orderBy:{field:CREATED_AT,direction:DESC}){
 nodes{environment latestStatus{state environmentUrl createdAt}}}"""
QUERY_DEPLOY = QUERY_PR.replace("abbreviatedOid", "abbreviatedOid " + DEPLOY_FIELDS)


def pr_details(content):
    commits = content.get("commits", {}).get("nodes", [])
    last = commits[-1]["commit"] if commits else {}
    deployments = []
    for deployment in (last.get("deployments") or {}).get("nodes", []):
        current = deployment.get("latestStatus") or {}
        deployments.append(
            {
                "environment": deployment["environment"],
                "state": current.get("state", "PENDING"),
                "at": current.get("createdAt", ""),
                "url": current.get("environmentUrl") or "",
            }
        )
    return dict(
        deployments=deployments,
        branch=content.get("headRefName", ""),
        review=content.get("reviewDecision"),
        conflicts=content.get("mergeable") == "CONFLICTING",
        reviewers=[
            (r.get("requestedReviewer") or {}).get("login", "")
            for r in content.get("reviewRequests", {}).get("nodes", [])
        ],
        checks=(last.get("statusCheckRollup") or {}).get("state"),
        commit=last.get("abbreviatedOid", ""),
        additions=content.get("additions"),
        deletions=content.get("deletions"),
        files=content.get("changedFiles"),
    )


def discussion(content):
    page = content.get("comments")
    result = []
    if not page:
        return result
    expected = page["totalCount"]
    while True:
        result.extend(page["nodes"])
        info = page["pageInfo"]
        if not info["hasNextPage"]:
            break
        page = api(MORE_COMMENTS, id=content["id"], cursor=info["endCursor"])["node"][
            "comments"
        ]
    if len(result) != expected or len({c["id"] for c in result}) != expected:
        raise ValueError("Discussion changed while loading. Retrying shortly.")
    return result


def metadata(project):
    # Store only fingerprints of board settings, not the board README or filters.
    def digest(value):
        return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()

    return {
        "description": digest([project.get("shortDescription"), project.get("readme")]),
        "fields": digest(project.get("fields")),
        "views": digest(project.get("views")),
        "closed": project.get("closed", False),
    }


def decode(item, opts):
    content = item.get("content")
    if not content:
        raise ValueError(
            "A GitHub item is inaccessible. Check your repository access. Sync paused."
        )
    status = (item.get("status") or {}).get("optionId")
    key = next((k for k, v in opts.items() if v == status), None)
    if status and not key:
        raise ValueError("GitHub status changed during sync. Retry.")
    body = (content.get("body") or "").replace("\r\n", "\n")
    meta = dict(
        item=item["id"],
        itemUpdatedAt=item["updatedAt"],
        createdAt=content["createdAt"],
        updatedAt=content["updatedAt"],
        addedBy=(item.get("creator") or {}).get("login", ""),
        comments=discussion(content),
        issueState=content.get("pullState", content.get("state")),
        fields={
            v["field"]["name"]: v["updatedAt"]
            for v in item.get("fieldValues", {}).get("nodes", [])
            if (v.get("field") or {}).get("name")
            and v["field"]["name"] not in {"Status", "Area", "Assignees", "Title"}
        },
        content=content["id"],
        kind=content["__typename"],
        url=content.get("url", ""),
        number=content.get("number"),
        area=(item.get("area") or {}).get("name", ""),
        assignees=[x["login"] for x in content["assignees"]["nodes"]],
        unassigned=not status,
    )
    if content["__typename"] == "PullRequest" and "headRefName" in content:
        meta["pull"] = pr_details(content)
    return dict(
        meta=meta,
        # A field value's creator only identifies its initial assignment.
        # Subsequent edits can be made by someone else.
        initialFields={
            v["field"]["name"]: (v["createdAt"], v["creator"]["login"])
            for v in item.get("fieldValues", {}).get("nodes", [])
            if v.get("creator")
            and (v.get("field") or {}).get("name")
            and v.get("createdAt")
            and v["createdAt"] == v.get("updatedAt")
        },
        **split(body),
        title=content["title"],
        owners=", ".join(sorted(meta["assignees"], key=str.lower)),
        status=key or "todo",
        archived=item["isArchived"],
    )


def fetch(ident, retries=2, snapshot=False):
    first = None
    cursor = None
    rows = {}
    queries = [QUERY_DEPLOY, QUERY_PR, QUERY]
    if snapshot:
        extra = """priority:fieldValueByName(name:"Priority"){...on ProjectV2ItemFieldSingleSelectValue{name}}
        target:fieldValueByName(name:"Target date"){...on ProjectV2ItemFieldDateValue{date}}
        iteration:fieldValueByName(name:"Iteration"){...on ProjectV2ItemFieldIterationValue{title}}
        estimate:fieldValueByName(name:"Estimate"){...on ProjectV2ItemFieldNumberValue{number}}
        """
        queries = [
            q.replace("status:fieldValueByName", extra + "status:fieldValueByName")
            .replace(
                "nodes{...on ProjectV2FieldCommon{id name updatedAt}",
                "nodes{"
                + ITERATION_FIELDS
                + " ...on ProjectV2FieldCommon{id name updatedAt}",
            )
            .replace(
                "fieldValues(first:30){nodes{",
                "fieldValues(first:100){pageInfo{hasNextPage} nodes{...on ProjectV2ItemFieldIterationValue{iterationId field{...on ProjectV2IterationField{id}}} ",
            )
            for q in queries
        ]
    while True:
        while True:
            try:
                response = api(queries[0], id=ident, cursor=cursor)
                break
            except ValueError:
                if len(queries) == 1:
                    raise
                queries.pop(0)
        project = response["node"]
        if not project or not project.get("field"):
            raise ValueError(
                "Project unavailable or missing a single-select Status field."
            )
        field = project["field"]
        lanes = {}
        if snapshot:
            for opt in field["options"]:
                name = opt["name"]
                lanes[name] = status_key(name) or (
                    "waiting" if "review" in name.lower() else "todo"
                )
            opts = {str(i): o["id"] for i, o in enumerate(field["options"])}
        else:
            opts = options(field)
        items = project["items"]
        stamp = (project.get("updatedAt"), items["totalCount"])
        if first is None:
            first = stamp
        if first != stamp:
            if retries:
                return fetch(ident, retries - 1, snapshot)
            raise ValueError("Board changed during pagination. Retrying shortly.")
        for item in items["nodes"]:
            row = decode(item, opts)
            if snapshot:
                name = (item.get("status") or {}).get("name", "")
                row["status"] = lanes.get(name, "todo")
                priority = (item.get("priority") or {}).get("name", "").lower()
                points = (item.get("estimate") or {}).get("number")
                values = item.get("fieldValues", {})
                if values.get("pageInfo", {}).get("hasNextPage"):
                    raise ValueError(
                        "Too many fields to safely import iteration assignments."
                    )
                row["iterations"] = {
                    v["field"]["id"]: v["iterationId"]
                    for v in values.get("nodes", [])
                    if v.get("iterationId")
                }
                row["planning"] = dict(
                    lane=name,
                    rank=str(10 * (len(rows) + 1)),
                    priority="high"
                    if priority in ("p0", "p1", "high", "urgent")
                    else "low"
                    if priority in ("p3", "low")
                    else "normal",
                    sprint=(item.get("iteration") or {}).get("title", ""),
                    date=(item.get("target") or {}).get("date", ""),
                    points=str(int(points))
                    if points is not None
                    and 0 <= points <= 9999
                    and int(points) == points
                    else "",
                )
            rows[item["id"]] = row
        if not items["pageInfo"]["hasNextPage"]:
            break
        cursor = items["pageInfo"]["endCursor"]
    if len(rows) != items["totalCount"]:
        if retries:
            return fetch(ident, retries - 1, snapshot)
        raise ValueError("Incomplete project listing. Retry before merging.")
    return dict(
        id=ident,
        title=project["title"],
        viewer=response["viewer"]["login"],
        metadata=metadata(project),
        url=project["url"],
        public=project["public"],
        field=field["id"],
        options=opts,
        lanes=lanes,
        iterations=[
            f
            for f in project.get("fields", {}).get("nodes", [])
            if f and "configuration" in f
        ],
        # Keep GitHub's option sequence across Swift and WebKit dictionary conversions.
        statusOrder=list(opts),
        writable=project["viewerCanUpdate"],
    ), rows


def body(notes, marker, shared=""):
    if shared:
        notes += (
            "\n\n<!-- trellis-status -->\n**Status:** "
            + shared
            + "\n<!-- /trellis-status -->"
        )
    return notes + ("\n\n<!-- trellis-card:" + marker + " -->" if marker else "")


def split(text):
    """Separate a GitHub description from the parts Trellis adds to it."""
    marker = MARKER.search(text)
    text = MARKER.sub("", text)
    shared = SHARED.search(text)
    return dict(
        marker=marker.group(1) if marker else "",
        shared=shared.group(1) if shared else "",
        notes=SHARED.sub("", text),
    )


def reason_change(p, t, kind):
    """The reason to show on GitHub, or None if nothing changed on this Mac.

    Reasons are private unless the board shares them. Issues and pull requests
    can be visible to more people than the board, so only drafts receive them.
    """
    sent = t.get("sharedReason", "")
    if kind != "DraftIssue":
        return None
    if p.get("shareReasons") != "on":
        wanted = ""
    elif t["archived"]:
        return None
    else:
        wanted = t["reason"]
    return wanted if wanted != sent else None


def create(g, t):
    result = api(
        """mutation($project:ID!,$title:String!,$body:String!){
      addProjectV2DraftIssue(input:{projectId:$project,title:$title,body:$body}){projectItem{id content{... on DraftIssue{id}}}}}""",
        project=g["id"],
        title=t["title"],
        body=body(t["notes"], t["id"]),
    )["addProjectV2DraftIssue"]["projectItem"]
    meta = dict(
        item=result["id"],
        content=result["content"]["id"],
        kind="DraftIssue",
        number=None,
        url="",
        area="",
        assignees=[],
        unassigned=True,
    )
    return dict(
        meta=meta,
        marker=t["id"],
        title=t["title"],
        notes=t["notes"],
        owners="",
        status="todo",
        archived=False,
    )


def names(raw):
    logins = sorted(
        {name.strip().lstrip("@") for name in raw.split(",") if name.strip()},
        key=str.lower,
    )
    if len(logins) > 10 or not all(
        re.fullmatch(r"[a-zA-Z0-9_-]{1,100}", name) for name in logins
    ):
        raise ValueError("Use up to ten GitHub usernames separated by commas.")
    return logins


def push(g, r, changes, shared=None):
    m = r["meta"]
    if "status" in changes and changes["status"] not in g["options"]:
        raise ValueError(
            "Add " + STATES[changes["status"]] + " to GitHub before syncing this move."
        )
    if changes.get("archived") is False:
        archive(g, m, False)
    text = {}
    if "title" in changes:
        text["title"] = changes["title"]
    if "notes" in changes or shared is not None:
        text["body"] = body(
            changes.get("notes", r["notes"]),
            r["marker"],
            r.get("shared", "") if shared is None else shared,
        )
    if "owners" in changes:
        accounts = names(changes["owners"])
        text["assigneeIds"] = [
            api("query($login:String!){user(login:$login){id}}", login=login)["user"][
                "id"
            ]
            for login in accounts
        ]
        m["assignees"] = accounts
    if text:
        operation, ident = {
            "Issue": ("Issue", "id"),
            "DraftIssue": ("ProjectV2DraftIssue", "draftIssueId"),
            "PullRequest": ("PullRequest", "pullRequestId"),
        }[m["kind"]]
        text[ident] = m["content"]
        api(
            "mutation($input:Update"
            + operation
            + "Input!){update"
            + operation
            + "(input:$input){clientMutationId}}",
            input=text,
        )
    if "status" in changes:
        api(
            """mutation($input:UpdateProjectV2ItemFieldValueInput!){updateProjectV2ItemFieldValue(input:$input){clientMutationId}}""",
            input={
                "projectId": g["id"],
                "itemId": m["item"],
                "fieldId": g["field"],
                "value": {"singleSelectOptionId": g["options"][changes["status"]]},
            },
        )
        m["unassigned"] = False
    if changes.get("archived"):
        archive(g, m, True)


def archive(g, m, flag):
    action = "archive" if flag else "unarchive"
    api(
        "mutation($project:ID!,$item:ID!){"
        + action
        + "ProjectV2Item(input:{projectId:$project,itemId:$item}){clientMutationId}}",
        project=g["id"],
        item=m["item"],
    )


def values(t):
    return {k: t[k] for k in KEYS}


def ready_to_publish(p, t):
    """Only create a shared draft once local work has reached the board."""
    if t["archived"] or t.get("backlog"):
        return False
    if p.get("mode") != "scrum":
        return True
    return any(
        s["state"] == "active" and s["name"] == t.get("sprint")
        for s in p.get("sprints", [])
    )


def pending(p):
    for t in p["tasks"]:
        r = t.get("remote")
        if (not r and ready_to_publish(p, t)) or (
            r
            and not r.get("removed")
            and (
                r["base"] != values(t) or reason_change(p, t, r.get("kind")) is not None
            )
        ):
            return True
    return False


def reconcile(g, t, r, p=None):
    """Three-way merge. Never replace a concurrently changed field without a choice."""
    remote = t.get("remote", {})
    base = remote.get("base", values(r))
    changes = {}
    conflicts = {}
    for k in KEYS:
        if t[k] == r[k]:
            continue
        if t[k] == base[k] and remote:
            continue
        if r[k] != base[k]:
            conflicts[k] = r[k]
        else:
            changes[k] = t[k]
    if not remote and r["meta"]["unassigned"]:
        changes["status"] = t["status"]
    if conflicts:
        return conflicts
    shared = reason_change(p, t, r["meta"].get("kind")) if p else None
    if shared is not None:
        r["sent"] = shared
        # Someone else's text can only be replaced, never removed.
        if shared == r.get("shared", "") or (
            not shared and r.get("shared") != t.get("sharedReason")
        ):
            shared = None
    if changes or shared is not None:
        push(g, r, changes, shared)
        r.update(changes)
    return {}


def board_changes(before, after):
    changes = []
    if before["title"] != after["title"]:
        changes.append("Renamed board to " + after["title"])
    if before.get("statusOrder") != after.get("statusOrder"):
        changes.append("Changed status columns")
    old, new = before.get("metadata", {}), after.get("metadata", {})
    for key in ("description", "fields", "views", "closed"):
        if key in old and old[key] != new.get(key):
            if key == "closed":
                changes.append("Closed board" if new[key] else "Reopened board")
            else:
                changes.append("Updated board " + key)
    return changes


def incoming(t, row, viewer):
    """Compare GitHub's last observed state before pushing any Trellis edits."""
    old, meta = t["remote"], row["meta"]
    base = t.get("conflict", old["base"])
    changes = []
    # Copies marked removed by versions that never listed archived items.
    if old.get("removed") and not row["archived"]:
        changes.append(Change("Restored to board", "AddedToProjectV2Event"))
    for key in KEYS:
        if base[key] == row[key] or t[key] == row[key]:
            continue
        if key == "archived" and old.get("removed"):
            continue
        if key == "status":
            changes.append(
                Change(
                    STATES[base[key]] + " → " + STATES[row[key]],
                    "ProjectV2ItemStatusChangedEvent",
                )
            )
        elif key == "owners":
            added = set(row[key].split(", ")) - set(base[key].split(", ")) - {""}
            changes.append(
                Change(
                    "Assigned to " + row[key] if row[key] else "Unassigned",
                    "AssignedEvent" if added else "UnassignedEvent",
                )
            )
        elif key == "archived":
            changes.append(Change("Archived" if row[key] else "Unarchived"))
        else:
            changes.append(
                Change("Edited description", "body")
                if key == "notes"
                else Change("Edited title", "RenamedTitleEvent")
            )
    if old.get("area") != meta.get("area"):
        changes.append(Change("Changed area"))
    if "issueState" in old and old["issueState"] != meta.get("issueState"):
        state = str(meta.get("issueState")).lower()
        changes.append(
            Change(
                "State changed to " + state,
                {
                    "closed": "ClosedEvent",
                    "open": "ReopenedEvent",
                    "merged": "MergedEvent",
                }.get(state, ""),
            )
        )
    if old.get("pull") and meta.get("pull"):
        before, after = old["pull"], meta["pull"]
        if (
            after.get("checks") in ("FAILURE", "ERROR")
            and before.get("checks") != after["checks"]
        ):
            changes.append(Change("Pull request checks failed"))
        if after.get("review") and before.get("review") != after["review"]:
            changes.append(
                Change("Review: " + after["review"].lower().replace("_", " "))
            )
        if (
            viewer
            and viewer in after.get("reviewers", [])
            and viewer not in before.get("reviewers", [])
        ):
            changes.append(Change("Requested your review"))
    if "fields" in old:
        current = meta.get("fields", {})
        for key in sorted(old["fields"].keys() | current.keys()):
            if old["fields"].get(key) != current.get(key):
                changes.append(Change("Updated " + key))
    # The first fetch after upgrading establishes a silent baseline.
    if "comments" in old:
        prior = {c["id"]: c for c in old["comments"]}
        for c in meta.get("comments", []):
            previous = prior.pop(c["id"], None)
            author = (c["author"] or {}).get("login", "")
            if previous is None:
                if not c["viewerDidAuthor"]:
                    changes.append(Change("Commented", login=author))
            elif previous["body"] != c["body"]:
                editor = (c.get("editor") or {}).get("login")
                if not editor or editor != viewer:
                    changes.append(
                        Change("Edited a comment", login=editor)
                        if editor
                        else Change("Comment edited")
                    )
        if prior:
            changes.append(Change("Comment removed", "CommentDeletedEvent"))
    return changes


ITERATION_FIELDS = """...on ProjectV2IterationField{id name configuration{
 iterations{id title startDate duration} completedIterations{id title startDate duration}}}"""
ITERATION_QUERY = """query($id:ID!,$cursor:String,$name:String!){
 node(id:$id){...on ProjectV2{viewerCanUpdate updatedAt
 field(name:$name){FIELDS}
 items(first:100,after:$cursor){totalCount pageInfo{hasNextPage endCursor}
 nodes{id isArchived iteration:fieldValueByName(name:$name){
 ...on ProjectV2ItemFieldIterationValue{iterationId}}}}}}}""".replace(
    "FIELDS", ITERATION_FIELDS
)
SET_ITERATION = """mutation($project:ID!,$item:ID!,$field:ID!,$value:String!){
 updateProjectV2ItemFieldValue(input:{projectId:$project,itemId:$item,fieldId:$field,value:{iterationId:$value}}){projectV2Item{id}}}"""
CLEAR_ITERATION = """mutation($project:ID!,$item:ID!,$field:ID!){
 clearProjectV2ItemFieldValue(input:{projectId:$project,itemId:$item,fieldId:$field}){projectV2Item{id}}}"""


def iterations(source):
    cursor = None
    seen = set()
    values = {}
    stamp = None
    while True:
        project = api(
            ITERATION_QUERY, id=source["project"], name=source["label"], cursor=cursor
        )["node"]
        if not project or (project.get("field") or {}).get("id") != source["field"]:
            raise ValueError(
                "Iteration field unavailable or changed. Import a fresh copy."
            )
        page = project["items"]
        if stamp and stamp != project["updatedAt"]:
            raise ValueError("GitHub changed during the check. Try again.")
        stamp = project["updatedAt"]
        for item in page["nodes"]:
            seen.add(item["id"])
            if not item["isArchived"]:
                value = item["iteration"]
                values[item["id"]] = value["iterationId"] if value else ""
        if not page["pageInfo"]["hasNextPage"]:
            break
        cursor = page["pageInfo"]["endCursor"]
    if len(seen) != page["totalCount"]:
        raise ValueError("Incomplete iteration list. Try again.")
    return project["field"], values, project["viewerCanUpdate"]


def set_iteration(source, item, value):
    params = dict(project=source["project"], field=source["field"], item=item)
    if value:
        response = api(SET_ITERATION, value=value, **params)[
            "updateProjectV2ItemFieldValue"
        ]
    else:
        response = api(CLEAR_ITERATION, **params)["clearProjectV2ItemFieldValue"]
    if not response or (response.get("projectV2Item") or {}).get("id") != item:
        raise ValueError("GitHub did not confirm the change. Check iterations again.")
