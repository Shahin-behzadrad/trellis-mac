"use strict";

icons.sprints = "M3 11a9 9 0 1 1 3 8M3 4v7h7M12 7v5l3 2";
function workflowChoices(project, detailed = false) {
  const choices = { kanban: "Kanban", scrum: "Scrum" };
  if (!project?.github) choices.personal = "Personal";
  if (detailed) {
    choices.kanban += " · Continuous board";
    choices.scrum += project?.github
      ? " · Local sprint planning"
      : " · Separate backlog and sprint board";
    if (choices.personal) choices.personal += " · Simple local board";
  }
  return choices;
}

function workflowPicker(project) {
  return `<label class="workflowPicker">
    <span>Workflow</span>
    <select id="workflow" aria-label="Workflow" title="Switch project workflow" ${pending === "workflow" ? "disabled" : ""}>
      ${options(workflowChoices(project), project.mode || "kanban")}
    </select>
    ${icon("down", 14)}
  </label>`;
}

function changeWorkflow(picker) {
  const current = p.mode || "kanban";
  if (pending || picker.value === current) {
    picker.value = current;
    return;
  }
  picker.disabled = true;
  commit("workflow", { project: p.id, rev: db.rev, mode: picker.value });
}

const scrum = (x = p) => x?.mode === "scrum";
const activeSprint = (x = p) => x?.sprints?.find((s) => s.state === "active");
const onBoard = (x, t) =>
  scrum(x)
    ? !!t.sprint && t.sprint === activeSprint(x)?.name
    : x?.mode === "personal" || !t.backlog;
const inBacklog = (x, t) =>
  scrum(x) ? !t.sprint && t.status !== "done" : !!t.backlog;
const sprintTasks = (s) =>
  p.tasks.filter((t) => !t.archived && t.sprint === s.name);
const sprintChoices = (name = "", planned = false) =>
  Object.fromEntries([
    ["", "Backlog"],
    ...(p.sprints || [])
      .filter((s) =>
        planned
          ? s.state === "planned"
          : s.state !== "completed" || s.name === name,
      )
      .map((s) => [s.name, s.name + " · " + s.state]),
  ]);
const sprintDates = (s) =>
  s.start ? fmt(s.start) + " – " + fmt(s.end) : "Dates not set";
const nextDate = (day, n) => {
  const d = new Date(day + "T12:00:00");
  d.setDate(d.getDate() + n);
  return iso(d);
};
function sprintForm(s) {
  const from =
    s?.start ||
    (!s && activeSprint()?.end >= today()
      ? nextDate(activeSprint().end, 1)
      : today());
  const dateProps = 'type="date" required' + (s?.iteration ? " readonly" : "");
  teamDialog(
    s ? "edit" : "create",
    s ? s.name : "New sprint",
    (s
      ? ""
      : field(
          "Sprint name",
          "name",
          "",
          80,
          'required placeholder="Sprint 13"',
        )) +
      areaField("Goal", "goal", s?.goal, 2, 400) +
      `<div class="pair">${field("Start", "start", from, 10, dateProps)}${field("End", "end", s?.end || nextDate(from, 13), 10, dateProps)}</div>${field("Capacity in points", "capacity", s?.capacity, 6, 'type="number" min="0" max="999999"')}<p>${s?.iteration ? "GitHub controls iteration dates. Goal and capacity stay on this Mac." : "This sprint stays on your Mac. Start it when the team is ready."}</p>`,
    s ? "Save sprint" : "Create sprint",
    s,
  );
}
function sprintAction(a, id) {
  const s = p?.sprints?.find((v) => v.id === id);
  switch (a) {
    case "newSprint":
      sprintForm();
      break;
    case "editSprint":
      sprintForm(s);
      break;
    case "startSprint": {
      const rows = sprintTasks(s);
      teamDialog(
        "start",
        "Start " + s.name + "?",
        `<p>${rows.length} tasks · ${total(rows)} points${s.capacity ? " of " + esc(s.capacity) + " planned" : ""}</p><p>Only this sprint’s work will appear on the board. ${p.github ? "New tasks in this sprint will sync to GitHub as shared drafts." : "You can still add tasks from the backlog."}</p>`,
        "Start sprint",
        s,
      );
      break;
    }
    case "finishSprint": {
      const rows = sprintTasks(s),
        left = rows.filter((t) => t.status !== "done");
      teamDialog(
        "finish",
        "Complete " + s.name + "?",
        `<p>${rows.length - left.length} completed tasks will stay in sprint history.</p>` +
          (left.length
            ? dropdown(
                "Move " +
                  left.length +
                  " unfinished tasks · " +
                  total(left) +
                  " pts",
                "destination",
                sprintChoices("", true),
                "",
              )
            : "") +
          "<p>This closes the sprint on this Mac. The next sprint starts when you choose.</p>",
        "Complete sprint",
        s,
      );
      break;
    }
    case "scheduleTask": {
      const t = p.tasks.find((t) => t.id === id);
      if (!(p.sprints || []).some((s) => s.state !== "completed")) {
        sprintForm();
        break;
      }
      teamDialog(
        "scheduleTask",
        "Schedule work",
        `<p>${esc(t.title)}</p>` +
          dropdown(
            "Sprint",
            "sprint",
            sprintChoices(t.sprint),
            t.sprint ||
              activeSprint()?.name ||
              p.sprints.find((s) => s.state === "planned")?.name,
          ) +
          "<p>Only tasks in the active sprint appear on the board.</p>" + (p.github && !t.remote ? "<p>Adding this task to the active sprint will share it on GitHub.</p>" : ""),
        "Move task",
        t,
      );
      break;
    }
    case "checkIterations":
      toast("Checking GitHub iterations…");
      commit("iterations", { project: p.id, rev: db.rev });
      break;
    case "iterationPush":
    case "iterationPull": {
      const t = p.tasks.find((t) => t.id === id),
        src = p.iterationSource,
        push = a === "iterationPush";
      teamDialog(
        a,
        push ? "Update GitHub iteration?" : "Use GitHub assignment?",
        `<p>${esc(src.url)} · ${esc(src.label)}</p><h3>${esc(t.title)}</h3><p>${assignmentLabels(t, src.items[id])}</p><p>${push ? "This changes the iteration of this item on GitHub. All other fields stay unchanged." : "This replaces the local sprint assignment on your Mac."}</p>`,
        push ? "Update GitHub" : "Use GitHub",
        t,
      );
      editing.expected = src.items[id].remote;
      break;
    }
    default:
      return false;
  }
  return true;
}
function submitSprint(data) {
  const { sheet, project, rev, t, expected } = editing;
  if (["start", "finish", "edit", "create"].includes(sheet))
    commit("sprint", { ...data, action: sheet, project, rev, id: t?.id || "" });
  else if (sheet === "scheduleTask") modify(t, { sprint: data.sprint });
  else if (sheet === "iterationPush" || sheet === "iterationPull") {
    const push = sheet === "iterationPush";
    commit("iterations", {
      project,
      rev,
      expected,
      id: t.id,
      direction: push ? "push" : "pull",
      confirm: push ? "publish" : "",
    });
  } else return false;
  return true;
}
function assignmentLabels(t, link) {
  const local = p.sprints?.find((s) => s.name === t.sprint);
  const remote = link.remote
    ? p.sprints?.find((s) => s.iteration === link.remote)?.githubTitle
    : "Backlog";
  return esc(
    "Mac · " +
      (local?.githubTitle || t.sprint || "Backlog") +
      "   /   GitHub · " +
      (remote || "Unavailable"),
  );
}
function iterationReview() {
  const src = p.iterationSource;
  if (!src) return "";
  const changes = p.tasks
    .filter((t) => !t.archived && src.items[t.id])
    .map((t) => {
      const link = src.items[t.id],
        local = t.sprint
          ? p.sprints?.find((s) => s.name === t.sprint)?.iteration
          : "";
      if (link.remote === null)
        return `<p>${esc(t.title)} · Unavailable on GitHub</p>`;
      if (link.remote === undefined || link.remote === local) return "";
      return `<div class="sprintLine"><span><strong>${esc(t.title)}</strong><small>${link.base !== link.remote ? "Conflict · " : ""}${assignmentLabels(t, link)}</small></span>${button("iterationPull/" + t.id, "", "Use GitHub…", "secondary")}${link.writable && local !== undefined ? button("iterationPush/" + t.id, "", "Update GitHub…", "secondary") : ""}</div>`;
    })
    .join("");
  return `<div class="sprintBlock"><div class="sprintLine"><span><strong>GitHub · ${esc(src.label)}</strong><small>${src.checked ? "Checked " + esc(stamp(src.checked)) + " · " : ""}Check to pull unchanged items’ assignments and review differences. Local tasks and local sprints stay private.</small></span>${button("checkIterations", "sync", "Check iterations", "secondary")}</div>${changes}</div>`;
}
function drawSprints(rows) {
  const all = p.sprints || [],
    active = activeSprint(),
    backlog = p.tasks.filter(
      (t) => !t.archived && !t.sprint && t.status !== "done",
    );
  const blocks = ["active", "planned", "completed"]
    .flatMap((state) =>
      all
        .filter((s) => s.state === state)
        .sort(
          (a, b) =>
            (a.start || "").localeCompare(b.start || "") *
            (state === "completed" ? -1 : 1),
        ),
    )
    .map((s) => {
      const tasks = sprintTasks(s),
        points = total(tasks),
        done = tasks.filter((t) => t.status === "done"),
        closed = s.state === "completed",
        inFlight = s.state === "active";
      const items = sorted(rows.filter((t) => t.sprint === s.name));
      return `<article class="sprintBlock ${s.state}"><div class="sprintLine"><span><small class="sprintState">${inFlight ? "Active" : closed ? "Completed" : "Planned"} · ${sprintDates(s)}${s.iteration && p.iterationSource ? " · GitHub" : ""}</small><h3>${esc(s.name)}</h3></span>
 ${closed ? "" : small("editSprint/" + s.id, "edit", "Edit sprint")}
 ${inFlight ? button("view/board", "board", "Board", "secondary") + button("finishSprint/" + s.id, "done", "Complete…", "secondary") : !closed && !active ? button("startSprint/" + s.id, "progress", "Start sprint", "primary") : ""}</div>
 ${s.goal ? `<p>${esc(s.goal)}</p>` : ""}
 <div class="cycleStats"><span class="teamProgress"><i style="width:${tasks.length ? (100 * done.length) / tasks.length : 0}%"></i></span>
 ${done.length} of ${tasks.length} done <b class="${s.capacity && points > +s.capacity ? "warm" : ""}">${points}${s.capacity ? " / " + esc(s.capacity) : ""} pts</b>${s.carried ? " · " + s.carried + " moved to " + esc(s.destination || "backlog") : ""}</div>
 ${items.length ? `<details ${closed ? "" : "open"}><summary>${items.length} tasks</summary>${items.map((t) => `<div class="sprintLine taskLine"><button data-act="task/${t.id}">${icon(t.status)}<span>${esc(t.title)}</span></button><small>${esc(ownerOf(t))} · ${score(t)} pts</small>${closed ? "" : small("scheduleTask/" + t.id, "date", "Move to sprint or backlog")}</div>`).join("")}</details>` : !closed ? `<p>${tasks.length ? "No matching tasks." : "Schedule work from the backlog."}</p>` : ""}
 </article>`;
    })
    .join("");
  const el = $("#content"),
    top = el.querySelector(".sprintStack")?.scrollTop || 0;
  el.innerHTML = `<div class="teamShell"><div class="teamTop"><div class="teamIntro"><h2>Sprints</h2><p>${active ? "The board shows " + esc(active.name) + "." : "Start a sprint to put its tasks on the board."}</p></div><div class="teamControls">${button("view/backlog", "backlog", "Backlog · " + backlog.length, "secondary")}${button("newSprint", "plus", "New sprint", "primary")}</div></div><div class="sprintStack">${iterationReview()}${blocks || '<div class="teamEmpty">Create your first sprint, then schedule work from the backlog.</div>'}</div></div>`;
  $(".sprintStack").scrollTop = top;
}
