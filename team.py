"""Planning and review invariants shared by the GUI, CLI and automation."""

import datetime as dt
import re

from workflow import require

FIELDS = {
    "epic": 100,
    "release": 80,
    "sprint": 80,
    "criteria": 6000,
    "points": 4,
    "build": 100,
    "reviewer": 100,
    "evidence": 2000,
    "kind": 20,
    "links": 4000,
    "rank": 9,
    "lane": 100,
    "assignee": 100,
}
PHASES = ("todo", "progress", "waiting", "staging", "done", "blocked")
PR = re.compile(r"https://github\.com/([\w.-]+)/([\w.-]+)/pull/(\d+)")


def lines(text):
    return list(dict.fromkeys(x.strip() for x in text.splitlines() if x.strip()))


def dependencies(t):
    return list(dict.fromkeys(filter(None, [t.get("depends"), *t.get("requires", [])])))


def validate_graph(p, task):
    graph = {t["id"]: dependencies(t) for t in p["tasks"]}
    graph[task["id"]] = dependencies(task)
    done = set()
    active = set()

    def visit(key):
        require(
            key in graph and key not in active, "Choose dependencies without a cycle."
        )
        if key in done:
            return
        active.add(key)
        for other in graph[key]:
            visit(other)
        active.remove(key)
        done.add(key)

    visit(task["id"])


def plan(p, t, a, old, when, actor):
    for k, limit in FIELDS.items():
        if k not in a:
            continue
        value = str(a[k]).strip()
        require(len(value) <= limit, k + " is too long")
        if k in ("points", "rank") and value:
            require(value.isdecimal(), "Use a whole number for " + k)
        t[k] = value
    if (
        old
        and any(t.get(key, "") != old.get(key, "") for key in ("links", "pr"))
        or old
        and "pr" in a
        and a["pr"] != old.get("pr", "")
    ):
        t.pop("prData", None)
        t.pop("checksAt", None)
    if "requires" in a:
        require(isinstance(a["requires"], list), "Invalid dependencies")
        t["requires"] = list(dict.fromkeys(a["requires"]))
    if t.get("requires") or t.get("depends"):
        validate_graph(p, t)
    for url in lines(t.get("links", "")):
        require(PR.fullmatch(url), "Use one GitHub pull request URL per line.")
    if old and t.get("status") != old["status"] and "lane" not in a:
        t.pop("lane", None)
    if t.get("lane") and p.get("lanes", {}).get(t["lane"]) != t["status"]:
        t.pop("lane")
    if t.get("release") != (old or {}).get("release") and (
        t.get("release") or (old or {}).get("release")
    ):
        record = dict(
            at=when,
            title=t["title"],
            before=(old or {}).get("release", ""),
            after=t.get("release", ""),
        )
        p["scopeLog"] = [record] + p.get("scopeLog", [])[:199]
    criteria = lines(t.get("criteria", ""))
    checked = a.get("checked", t.get("checked", []))
    require(isinstance(checked, list), "Invalid checks")
    t["checked"] = [s for s in criteria if s in checked]
    action = a.get("decision")
    if old and any(
        a.get(k, t.get(k, "")).strip() != old.get(k, "")
        for k in ("criteria", "build", "preview", "pr", "links")
    ):
        if old.get("review"):
            t["review"] = "draft"
            t["checked"] = []
    if (
        not action
        and old
        and old.get("review")
        and old.get("status") != t["status"]
        and t["status"] != "done"
    ):
        t["review"] = "draft"
        t["checked"] = []
    if action:
        require(not t["archived"], "Restore this task before reviewing.")
        require(t.get("build"), "Enter the build number or commit.")
        note = a.get("feedback", "").strip()
        require(len(note) <= 4000, "Shorten the feedback")
        label = {
            "verify": "Requested verification",
            "changes": "Requested changes",
            "accepted": "Accepted",
            "released": "Released",
            "reopen": "Reopened review",
        }
        require(action in label, "Unknown decision")
        if action in ("changes", "accepted"):
            require(
                t.get("review") == "verify",
                "Request verification for this build first.",
            )
        if action == "accepted":
            require(t["checked"] == criteria, "Verify all criteria before accepting.")
        if action == "changes":
            require(note, "Describe what needs to change.")
            t["status"] = "progress"
            t["reason"] = note[:600]
        if action in ("verify", "reopen"):
            require(t.get("reviewer"), "Name a reviewer.")
            if action == "verify" and old and old.get("review") == "changes":
                require(
                    old.get("build") != t["build"], "Enter a new build for the fix."
                )
            t["checked"] = []
            t["status"] = "staging"
            t["reason"] = t.get("evidence", "")[:600]
        if action == "released":
            require(t.get("review") == "accepted", "Accept this build first.")
            t["status"] = "done"
        if t.get("status") != (old or {}).get("status"):
            t.pop("lane", None)
        t["review"] = "verify" if action == "reopen" else action
        t["reviews"] = [
            dict(
                at=when,
                by=actor,
                build=t["build"],
                action=label[action],
                note=note,
                checked=t["checked"],
            )
        ] + t.get("reviews", [])[:99]
    if t["status"] == "done" and t.get("review") and t.get("review") != "released":
        require(
            not p.get("cycle", {}).get("signoff"),
            "Record release after accepting the build in Delivery.",
        )


def configure(p, a):
    cycle = {}
    for key in (
        "name",
        "goal",
        "target",
        "sprint",
        "capacity",
        "checklist",
        "milestone",
        "developer",
        "owner",
    ):
        v = a.get(key, "").strip()
        limit = 4000 if key == "checklist" else 400 if key == "goal" else 80
        require(len(v) <= limit, key + " is too long")
        cycle[key] = v
    require(cycle["name"], "Name this release.")
    if cycle["target"]:
        dt.date.fromisoformat(cycle["target"])
    require((cycle["capacity"] or "0").isdecimal(), "Use a whole number for capacity.")
    cycle["signoff"] = bool(a.get("signoff"))
    cycle["checks"] = [s for s in lines(cycle["checklist"]) if s in a.get("checks", [])]
    if p.get("cycle"):
        p.setdefault("plans", {})[p["cycle"]["name"]] = p["cycle"]
    p["cycle"] = cycle
    p.setdefault("plans", {})[cycle["name"]] = cycle
    if "lanes" in a:
        lanes = a["lanes"]
        require(
            all(k.strip() and len(k) <= 100 and v in PHASES for k, v in lanes.items()),
            "Invalid column mapping.",
        )
        p["lanes"] = lanes
        order = a.get("laneOrder", list(lanes))
        require(
            isinstance(order, list)
            and len(order) == len(lanes)
            and set(order) == set(lanes),
            "Check the column order.",
        )
        p["laneOrder"] = order
        for t in p["tasks"]:
            lane = t.get("lane")
            if lane and (lane not in lanes or lanes[lane] != t["status"]):
                t.pop("lane")
                t["version"] += 1


def seed(p):
    def target(n):
        return str(dt.date.today() + dt.timedelta(days=n))

    p["cycle"] = dict(
        name="2.4",
        goal="Let travelers share a journey with friends, even without an account.",
        sprint="Sprint 12",
        capacity="18",
        target=target(5),
        signoff=True,
        developer="Alex",
        owner="Mina",
        milestone="Public beta",
        checklist="Verify private links\nRun the smoke suite\nPublish release notes",
        checks=[],
    )
    samples = {
        "Share trips by link": dict(
            assignee="Alex",
            reviewer="Mina",
            build="218",
            review="verify",
            number=42,
            criteria="Anyone with the link can view the trip while signed out.\nRevoking the link immediately makes the trip private.",
            evidence="View-only links are ready. Check the signed-out experience on staging.",
            sample=True,
            evidencePR=87,
            checkState="8 checks passed",
            points="5",
            priority="high",
        ),
        "Rework the photo picker": dict(
            assignee="Alex",
            points="5",
            number=51,
            evidencePR=92,
            checkState="Import order test failed",
            criteria="Preserve the order of large batches.\nKeep captions intact.",
            evidence="PhotoImportTests · Expected photo 1 first, received photo 24.",
        ),
        "Enable cloud backups": dict(
            assignee="Jules",
            points="8",
            number=58,
            criteria="Restore a journal on another device.",
        ),
        "Publish the sample journal": dict(
            assignee="Lin", points="2", number=66, review="released", build="212"
        ),
    }
    for i, t in enumerate(p["tasks"]):
        t.update(rank=str((i + 1) * 10), kind="Story", epic=t.get("tag", ""))
        if t["title"] in samples:
            t.update(release="2.4", sprint="Sprint 12", **samples[t["title"]])
            t["person"] = t["assignee"]
    p["previewDemo"] = True


def read_pr(gh, url):
    m = PR.fullmatch(url)
    require(m, "Enter a GitHub pull request URL.")
    owner, repo, number = m.groups()
    query = (
        """query($owner:String!,$repo:String!,$number:Int!){
    repository(owner:$owner,name:$repo){pullRequest(number:$number){state url """
        + gh.PR_FIELDS.replace("abbreviatedOid", "abbreviatedOid " + gh.DEPLOY_FIELDS)
        + """}}}"""
    )
    pr = gh.api(query, owner=owner, repo=repo, number=int(number))["repository"][
        "pullRequest"
    ]
    require(pr, "Pull request unavailable.")
    return dict(gh.pr_details(pr), state=pr["state"], url=url)


def import_plan(p, data, save):
    """Import a portable plan into an empty project. Never import native access or file paths."""
    require(data.get("format") == "trellis-plan-1", "Choose a Trellis plan file.")
    items = data["items"]
    require(
        isinstance(items, list) and len(items) <= 3000, "Invalid or oversized plan."
    )
    if data.get("cycle"):
        raw = data["cycle"]
        cycle = {k: v for k, v in raw.items() if isinstance(v, str)}
        cycle.update(signoff=bool(raw.get("signoff")), checks=raw.get("checks", []))
        configure(p, cycle)
    ids = {}
    fields = set(FIELDS) | {
        "title",
        "notes",
        "tag",
        "date",
        "priority",
        "status",
        "person",
        "reason",
        "checked",
        "backlog",
    }
    for row in items:
        require(row["id"] not in ids, "Duplicate task in plan.")
        task = save(p, {k: row[k] for k in fields if k in row}, "Plan import")
        ids[row["id"]] = task
        state = row.get("review")
        if state in ("verify", "accepted", "released", "changes", "draft") and task.get(
            "build"
        ):
            task["review"] = state
        feedback = row.get("feedback")
        if feedback and isinstance(feedback, str):
            task["reviews"] = [
                dict(
                    at=task["created"],
                    by="Plan import",
                    build=task.get("build", ""),
                    action="Feedback",
                    note=feedback[:4000],
                )
            ]
    for row in items:
        ids[row["id"]]["requires"] = [
            ids[k]["id"] for k in row.get("requires", []) if k in ids
        ]
    for task in p["tasks"]:
        validate_graph(p, task)
    p["tasks"].reverse()
    p.pop("scopeLog", None)
