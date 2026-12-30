"""Project workflow, sprint lifecycle and reviewed GitHub iteration assignments."""

import datetime as dt
import uuid

from workflow import require
import github_sync as gh


def mode(p, value):
    require(value in ("kanban", "scrum", "personal"), "Choose a workflow.")
    require(
        value != "personal" or not p.get("github"), "Use a local project for Personal."
    )
    # Switching views must not queue future sprint drafts for publication.
    if p.get("github") and p.get("mode") != value:
        for t in p["tasks"]:
            if t.get("remote") or t["archived"]:
                continue
            if p.get("mode") == "scrum" and not gh.ready_to_publish(p, t):
                backlog = True
            elif value == "scrum" and t.get("sprint"):
                backlog = False
            else:
                continue
            if backlog != t.get("backlog", False):
                t.update(backlog=backlog, version=t["version"] + 1)
    p["mode"] = value
    if value != "scrum":
        return
    cycle = p.get("cycle", {})
    names = [cycle.get("sprint")] + [t.get("sprint") for t in p["tasks"]]
    for name in dict.fromkeys(filter(None, names)):
        if not find(p, name):
            add(
                p,
                name,
                capacity=cycle.get("capacity", "")
                if name == cycle.get("sprint")
                else "",
            )


def find(p, name):
    return next((s for s in p.get("sprints", []) if s["name"] == name), None)


def add(p, name, **values):
    require(
        name and len(name) <= 80 and not find(p, name),
        "Choose a unique sprint name up to 80 characters.",
    )
    s = dict(id=uuid.uuid4().hex[:12], name=name, state="planned")
    s.update(values)
    p.setdefault("sprints", []).append(s)
    return s


def assign(t, name, actor):
    if t.get("sprint", "") == name:
        return
    t.update(
        sprint=name,
        backlog=not name,
        version=t["version"] + 1,
        updated=dt.datetime.now().astimezone().isoformat(timespec="seconds"),
    )
    t["history"] = [
        dict(
            at=t["updated"],
            by=actor,
            action="Moved to " + (name or "backlog"),
            status=t["status"],
            person=t.get("person", ""),
            reason=t.get("reason", ""),
        )
    ] + t.get("history", [])


def manage(p, a):
    require(p.get("mode") == "scrum", "Select Scrum in project settings first.")
    action = a["action"]
    s = next((v for v in p.get("sprints", []) if v["id"] == a.get("id")), None)
    if action == "create":
        s = add(p, a["name"].strip())
    require(s and s["state"] != "completed", "Choose an open sprint.")
    if action in ("create", "edit"):
        start, end = a.get("start", ""), a.get("end", "")
        require(
            dt.date.fromisoformat(start) <= dt.date.fromisoformat(end),
            "End date must be on or after the start.",
        )
        cap = a.get("capacity", "").strip()
        goal = a.get("goal", "").strip()
        require(
            len(goal) <= 400 and (not cap or (cap.isdecimal() and len(cap) <= 6)),
            "Check your goal and capacity.",
        )
        if s.get("iteration"):
            require(
                (start, end) == (s["start"], s["end"]),
                "Change iteration dates on GitHub.",
            )
        s.update(start=start, end=end, capacity=cap, goal=goal)
    elif action == "start":
        require(
            not any(v["state"] == "active" for v in p["sprints"]),
            "Finish the current sprint first.",
        )
        s.update(state="active", started=str(dt.date.today()))
    elif action == "finish":
        require(s["state"] == "active", "Only the active sprint can be completed.")
        dest = a.get("destination", "")
        require(
            not dest or (find(p, dest) or {}).get("state") == "planned",
            "Choose the backlog or a planned sprint.",
        )
        items = [
            t for t in p["tasks"] if t.get("sprint") == s["name"] and not t["archived"]
        ]
        carry = [t for t in items if t["status"] != "done"]
        s.update(
            state="completed",
            finished=str(dt.date.today()),
            carried=len(carry),
            delivered=len(items) - len(carry),
            destination=dest,
        )
        for t in carry:
            assign(t, dest, "Sprint completion")
    else:
        raise ValueError("Unknown sprint action.")


def attach(p, config, rows):
    fields = [f for f in config.get("iterations", []) if "configuration" in f]
    field = next(
        (f for f in fields if f["name"].lower() == "iteration"),
        fields[0] if len(fields) == 1 else None,
    )
    if not field:
        return
    p["iterationSource"] = dict(
        project=config["id"],
        field=field["id"],
        label=field["name"],
        url=config["url"],
        items={},
    )
    refresh(p, field)
    for t, row in zip(p["tasks"], rows):
        value = row.get("iterations", {}).get(field["id"], "")
        p["iterationSource"]["items"][t["id"]] = dict(
            item=row["meta"]["item"], base=value
        )
        t["sprint"] = iteration_name(p, value)
        t["backlog"] = not value
    mode(p, "scrum")


def iteration_name(p, ident):
    if not ident:
        return ""
    for s in p.get("sprints", []):
        if s.get("iteration") == ident:
            return s["name"]
    raise ValueError("Unknown GitHub iteration. Refresh the project.")


def refresh(p, field):
    config = field["configuration"]
    for past, group in ((True, "completedIterations"), (False, "iterations")):
        for record in config[group]:
            ident = record["id"]
            start = dt.date.fromisoformat(record["startDate"])
            end = start + dt.timedelta(days=record["duration"] - 1)
            s = next(
                (v for v in p.get("sprints", []) if v.get("iteration") == ident), None
            )
            if not s:
                name = record["title"].strip()[:80] or "Iteration"
                if find(p, name):
                    name = name[:60] + " · " + ident[:16]
                state = "completed" if past else "planned"
                if (
                    not p.get("mode")
                    and not past
                    and start <= dt.date.today() <= end
                    and not any(v["state"] == "active" for v in p.get("sprints", []))
                ):
                    state = "active"
                s = add(p, name, iteration=ident, state=state)
            s.update(start=str(start), end=str(end), githubTitle=record["title"])


def compare(p, a, fresh):
    """Read fresh values before publishing. A conflicting edit needs an explicit choice."""
    source = p.get("iterationSource")
    require(
        source and p.get("mode") == "scrum",
        "Import a GitHub project with an iteration field first.",
    )
    field, remote, writable = fresh
    refresh(p, field)
    valid = {v["id"] for group in field["configuration"].values() for v in group}
    target = a.get("id")
    matched = False
    for t in p["tasks"]:
        link = source["items"].get(t["id"])
        if not link or t["archived"]:
            continue
        item = link["item"]
        local = (
            (find(p, t.get("sprint")) or {}).get("iteration") if t.get("sprint") else ""
        )
        value = remote.get(item)
        link.update(
            remote=value,
            writable=writable and local is not None and (not local or local in valid),
        )
        if value is None:
            continue
        name = iteration_name(p, value)
        if target == t["id"]:
            matched = True
            require(value == a["expected"], "GitHub changed. Check iterations again.")
            if a["direction"] == "push":
                require(
                    link["writable"]
                    and a.get("confirm") == "publish"
                    and value != local,
                    "Choose a GitHub iteration and confirm the change.",
                )
                gh.set_iteration(source, item, local)
                link.update(base=local, remote=local)
            else:
                require(a["direction"] == "pull", "Choose a direction.")
                assign(t, name, "GitHub")
                link.update(base=value)
        elif local == value:
            link["base"] = value
        elif not target and local == link["base"]:
            assign(t, name, "GitHub")
            link["base"] = value
    require(
        not target or matched, "The GitHub item is unavailable. Check iterations again."
    )
    source["checked"] = dt.datetime.now().astimezone().isoformat(timespec="seconds")
