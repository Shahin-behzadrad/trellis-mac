"use strict";

Object.assign(icons, {
  sun: "M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5M17 12a5 5 0 1 1-10 0 5 5 0 0 1 10 0",
  focus:
    "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M17 12a5 5 0 1 1-10 0 5 5 0 0 1 10 0M12 12h.1",
  inbox: "M3 13l4-9h10l4 9v7H3zM3 13h5l2 3h4l2-3h5",
  play: "M6 4v16l13-8z",
  branch:
    "M6 4v12m0 0c0-6 12 0 12-9M9 19a3 3 0 1 1-6 0 3 3 0 1 1 6 0M21 4a3 3 0 1 1-6 0 3 3 0 1 1 6 0",
  bolt: "M14 2 4 14h7l-1 8 10-13h-7z",
  list: "M4 5h.2M9 5h12M4 12h.2M9 12h12M4 19h.2M9 19h12",
});
const hubs = {
  today: ["Today", "sun"],
  focus: ["My Focus", "focus"],
  inbox: ["Inbox", "inbox"],
  follow: ["Follow up", "waiting"],
};
let hub = !widget && window.nativeHost ? "today" : "";
let batch = new Set(),
  undoEdit,
  pendingUndo,
  unsavedKey,
  commandItems = [],
  highlighted = 0;
const activeBoards = () => db.projects.filter((x) => !x.hidden);
const dayAfter = (n = 1) => {
  const d = new Date();
  d.setDate(d.getDate() + n);
  return iso(d);
};
const relativeDate = (s) =>
  !s ? "" : s === today() ? "Today" : s === dayAfter() ? "Tomorrow" : fmt(s);
const keyFor = (x, t) => x.id + "/" + t.id;
const pull = (t) => t.remote?.pull || t.prData?.[0] || t.pullInfo;
const openPR = (t) =>
  t.remote?.kind === "PullRequest" && t.remote.issueState === "OPEN";
const reviewMe = (x, t) =>
  openPR(t) &&
  !!x.github?.viewer &&
  pull(t)?.reviewers.includes(x.github.viewer);
const failed = (t) =>
  /failed/i.test(t.checkState||"") || [pull(t),...(t.prData||[])].some(r=>["FAILURE","ERROR"].includes(r?.checks));
const ready = (x, t) =>
  prerequisites(t).length && prerequisites(t).every(id=>x.tasks.some(z=>z.id===id&&z.status==="done"));
const followUp = (x, t) =>
  ["waiting", "blocked"].includes(t.status) || t.remind || ready(x, t);
const due = (t) =>
  (t.date && t.date <= today()) ||
  (t.remind && t.remind <= localTime(new Date()));
const urgent = (x, t) => reviewMe(x, t) || failed(t) || ready(x, t) || ["verify","changes"].includes(t.review);
const hasNews = (x, t) => x.activity?.some((e) => e.unread && e.task === t.id);
function localTime(d) {
  return (
    iso(d) +
    "T" +
    [d.getHours(), d.getMinutes()]
      .map((n) => String(n).padStart(2, "0"))
      .join(":")
  );
}
function allRows(includeDemo = false) {
  const boards = activeBoards();
  const real = boards.some((x) => !x.demo);
  return boards
    .filter((x) => includeDemo || !x.demo || !real)
    .flatMap((x) => x.tasks.filter((t) => !t.archived).map((t) => ({ x, t })));
}
let personalOnly = stored("personalOnly", false);
function queues() {
  const all = allRows().filter(({x,t})=>onBoard(x,t)).filter(
      ({ x, t }) =>
        !personalOnly ||
        !x.github ||
        t.pinned ||
        t.remind ||
        reviewMe(x, t) ||
        searchMatch(x, t, "assigned:me"),
    ),
    open = all.filter(({ t }) => t.status !== "done");
  const inbox = all.filter(
    ({ x, t }) => (x.inbox && t.status !== "done") || hasNews(x, t) || (t.status!=="done" && (urgent(x,t) || due(t) || t.status==="blocked")),
  );
  const focus = open.filter(({ t }) => t.pinned);
  const follow = open
    .filter(({ x, t }) => followUp(x, t))
    .sort((a, b) => (a.t.remind || "z").localeCompare(b.t.remind || "z"));
  const todayRows = open.filter(
    ({ x, t }) =>
      t.pinned ||
      urgent(x, t) ||
      ((!t.snooze || t.snooze <= localTime(new Date())) &&
        (due(t) ||
          t.status === "progress" ||
          t.priority === "high" ||
          hasNews(x, t))),
  );
  return { all, open, inbox, focus, follow, today: todayRows };
}
function workspaceNav() {
  const rows = queues();
  return (
    '<div class="workspaceNav">' +
    Object.entries(hubs)
      .map(
        ([k, [name, i]]) =>
          `<button data-act="hub/${k}" class="${hub === k ? "selected" : ""}">${icon(i, 17)}${name}<span>${rows[k].length || ""}</span></button>`,
      )
      .join("") +
    "</div>"
  );
}
function showHub(k) {
  reset();
  hub = k;
  render();
}
function chooseFromHub(x) {
  p = x;
  active = p.id;
  remember();
}
function taskDetails(x, t) {
  const pr = pull(t),
    extra = [];
  if (pr) {
    if (failed(t)) extra.push("Checks failed");
    else if (pr.checks) extra.push("CI " + pr.checks.toLowerCase());
    if (pr.conflicts) extra.push("Conflicts");
    if (reviewMe(x, t)) extra.push("Your review");
    else if (pr.review)
      extra.push(pr.review.toLowerCase().replaceAll("_", " "));
  }
  if (ready(x, t)) extra.push("Dependency done");
  if (["waiting", "blocked"].includes(t.status)) {
    const since =
      t.history?.find((h) =>
        ["Moved", "Created", "Imported"].includes(h.action),
      )?.at || t.updated;
    const days = Math.floor((Date.now() - Date.parse(since)) / 86400000);
    if (days > 0) extra.push(days + "d " + states[t.status].toLowerCase());
  }
  if (t.remind)
    extra.push(
      "Reminder " +
        relativeDate(t.remind.slice(0, 10)) +
        " " +
        t.remind.slice(11),
    );
  if (t.date) extra.push(relativeDate(t.date));
  if (hasNews(x, t)) extra.push("Unread");
  if (
    t.status === "progress" &&
    Date.now() - Date.parse(t.updated) > 7 * 86400000
  )
    extra.push("Idle 7d+");
  if (pr?.deployments?.length)
    extra.push(pr.deployments[0].environment + " · " + pr.deployments[0].state);
  return extra.join(" · ");
}
function agendaRow({ x, t }, compact = false) {
  const key = keyFor(x, t);
  const info = taskDetails(x, t);
  const detail =
    hub === "follow"
      ? [t.person, t.reason].filter(Boolean).join(" · ")
      : (t.handoff || "").split("\n")[0];
  return `<div class="agenda ${t.status} ${compact ? "dense" : ""}">
    <button class="agendaTitle" data-act="jump/${key}" title="${esc(t.title)}">
      <span class="state" title="${states[t.status]}">${icon(t.status, 18)}</span>
      <span class="agendaText"><strong class="cut">${esc(t.title)}</strong>
      <span class="cut">${esc(x.name)}${detail ? " · " + esc(detail) : ""}${compact && info ? " · " + esc(info) : ""}</span></span>
    </button>
    ${!compact ? `<span title="${esc(info)}" class="when cut ${failed(t) || (t.date && t.date < today()) ? "hot" : ""}">${esc(info || states[t.status])}</span>` : ""}
    ${t.status !== "done" ? small("pinTask/" + key, "pin", t.pinned ? "Unpin from My Focus" : "Pin to My Focus").replace('class="square"', 'class="square ' + (t.pinned ? "lit" : "") + '"') : ""}
    ${t.status !== "done" ? small("work/" + key, "play", t.started ? "Resume work" : "Start working") : ""}
    </div>`;
}
function group(label, rows, compact = false, empty = "") {
  if (!rows.length && !empty) return "";
  return `<div class="group"><div class="grouphead">${esc(label)} <span>${rows.length}</span></div>
    <div class="sheet">${rows.length ? rows.map((r) => agendaRow(r, compact)).join("") : `<div class="blank">${empty}</div>`}</div></div>`;
}
const updatePreview = 5;
let updateSort =
    stored("updateSort", "updated") === "created" ? "created" : "updated",
  updateProject = "",
  updateLimit = updatePreview;

function updateTime(t) {
  const remote = t.remote;
  const created = Date.parse(remote?.createdAt || t.created);
  if (updateSort === "created") return created;
  if (!remote?.updatedAt) return Date.parse(t.updated) || created;

  // GitHub imports and merges stamp t.updated with the sync time. Only
  // actual Trellis edits should compete with the issue and board dates.
  const local = t.history?.find((h) => h.by !== "GitHub");
  return Math.max(
    Date.parse(remote.updatedAt),
    Date.parse(remote.itemUpdatedAt) || 0,
    Date.parse(local?.at) || 0,
  );
}

function updateRow({ x, t, time }) {
  const date = new Date(time);
  const day = iso(date);
  const label =
    day === today()
      ? date.toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit" })
      : day === dayAfter(-1)
        ? "Yesterday"
        : fmt(day);
  const title =
    (t.remote?.number ? "#" + t.remote.number + " · " : "") + t.title;
  const when =
    (updateSort === "created" ? "Created " : "Modified ") + stamp(time);
  return `<button class="updateRow ${t.status}" data-act="jump/${keyFor(x, t)}" title="${esc(title)} · ${states[t.status]} · ${when}">
    <span class="state" aria-label="${states[t.status]}">${icon(t.status)}</span>
    <span class="cut">${esc(title)}</span>
    <time datetime="${date.toISOString()}" aria-label="${when}">${label}</time>
  </button>`;
}

function latestUpdates(rows) {
  const projects = new Map(rows.map(({ x }) => [x.id, x.name]));
  if (!projects.has(updateProject)) updateProject = "";
  const sorted = rows
    .filter(({ x }) => !updateProject || x.id === updateProject)
    .map(({ x, t }) => ({ x, t, time: updateTime(t) }))
    .filter(({ time }) => Number.isFinite(time))
    .sort((a, b) => b.time - a.time);
  // Take the newest items across the workspace before grouping by project.
  const groups = new Map();
  for (const row of sorted.slice(0, updateLimit)) {
    if (!groups.has(row.x)) groups.set(row.x, []);
    groups.get(row.x).push(row);
  }
  const picker = (id, label, choices, selected) =>
    `<label><select id="${id}" aria-label="${label}">${options(choices, selected)}</select>${icon("down", 13)}</label>`;
  const projectPicker =
    projects.size > 1
      ? picker(
          "updateProject",
          "Filter updates by project",
          { "": "All projects", ...Object.fromEntries(projects) },
          updateProject,
        )
      : "";
  const sortPicker = picker(
    "updateSort",
    "Sort latest updates",
    { updated: "Last modified", created: "Last created" },
    updateSort,
  );
  const content = [...groups]
    .map(
      ([x, items]) =>
        `<div class="updateGroup">
      <button class="updateBoard" data-act="project/${x.id}" title="Open ${esc(x.name)}">
        ${projectMark(x)}<span class="cut">${esc(x.name)}</span>
      </button>
      ${items.map(updateRow).join("")}
    </div>`,
    )
    .join("");
  return `<div class="updates">
    <div class="grouphead">Latest updates
      <div class="updateControls">${projectPicker}${sortPicker}</div>
    </div>
    <div class="sheet">${content || '<div class="blank">No updates to show.</div>'}</div>
    <div class="flex">
      ${sorted.length > updateLimit ? button("moreUpdates", "", "Show more", "subtle") : ""}
      ${updateLimit > updatePreview && sorted.length > updatePreview ? button("lessUpdates", "", "Show less", "subtle") : ""}
    </div>
  </div>`;
}

root.addEventListener("change", ({ target }) => {
  if (target.id === "updateSort") {
    updateSort = target.value;
    persist("updateSort", updateSort);
  } else if (target.id === "updateProject") {
    updateProject = target.value;
  } else return;
  updateLimit = updatePreview;
  render();
  $("#" + target.id).focus({ preventScroll: true });
});

function workspacePage() {
  const rows = queues(),
    date = new Date().toLocaleDateString("en-US", {
      weekday: "long",
      month: "long",
      day: "numeric",
    });
  const n = rows.all.filter(
    ({ t }) =>
      t.status === "done" &&
      t.history?.some(
        (h) =>
          h.status === "done" &&
          ["Moved", "Finished", "Created"].includes(h.action) &&
          iso(new Date(h.at)) === today(),
      ),
  ).length;
  const title = hubs[hub][0];
  const actions =
    button(
      "scope",
      personalOnly ? "done" : "filter",
      personalOnly ? "Assigned to me" : "All tasks",
      "glassButton",
      "Toggle assigned to me, reviews, pins and local tasks",
    ) +
    button("standup", "note", "Standup", "glassButton") +
    button("zen", "focus", "Focus mode", "glassButton")+small("banner","image","Toggle landscape");
  const header = `<div class="dayhero"><div><div class="dayline">${icon(hubs[hub][1])}${date}</div><h1>${title}</h1>
    <div class="dayline">${hub === "today" ? rows.today.length + " on your list · " + n + " completed today" : rows[hub].length + " tasks across projects"}</div></div><div class="heroactions">${actions}</div></div>`;
  let content = "";
  if (hub === "today") {
    const attention = [],
      doing = [],
      later = [];
    rows.today.forEach((r) => {
      if (r.t.pinned) return;
      if (due(r.t) || urgent(r.x, r.t)) attention.push(r);
      else if (r.t.status === "progress") doing.push(r);
      else if (!r.t.pinned) later.push(r);
    });
    attention.sort((a, b) => (a.t.date || "").localeCompare(b.t.date || ""));
    const next = rows.open
      .filter(
        (r) =>
          !rows.today.includes(r) &&
          !r.t.snooze &&
          !followUp(r.x, r.t) &&
          r.t.status === "todo",
      )
      .sort((a, b) => (a.t.date || "z").localeCompare(b.t.date || "z"));
    content = `<div class="daygrid"><div>
      ${group("Needs attention", attention)}
      ${group("In progress", doing)}
      ${group("Priority & updates", later)}
      ${!attention.length && !doing.length && !later.length ? group("Up next", next.slice(0, 5), false, "No urgent work. Capture a task or pin one to My Focus.") : ""}
      </div><div>
      ${group("My Focus", rows.focus, true, "Use the pin on a task to keep it here.")}
      ${rows.focus.length > 3 ? button("hub/focus", "", "View all focus tasks", "subtle") : ""}
      ${latestUpdates(rows.all)}
      ${group("Follow up", rows.follow.filter(r=>!rows.today.includes(r)).slice(0, 4), true, "No open follow-ups.")}
      ${rows.follow.length > 4 ? button("hub/follow", "", "View all follow-ups", "subtle") : ""}
      </div></div>`;
  } else {
    content = hub==="inbox"?actionInbox(rows.inbox):group(
      {
        focus: "Pinned tasks",
        inbox: "Private captures & unread tasks",
        follow: "Waiting, blocked & reminders",
      }[hub],
      rows[hub],
      false,
      {
        focus: "Pin a task from Today or the task editor.",
        inbox: "You’re caught up. Quick capture saves new tasks here.",
        follow: "No tasks need a follow-up.",
      }[hub],
    );
  }
  return (
    '<div class="day list"><div class="dayinner">' +
    header +
    content +
    "</div></div>"
  );
}
function standup() {
  const rows = queues(),
    lines = ["# Standup · " + today()];
  for (const [title, match] of [
    [
      "Completed today",
      (t) =>
        t.status === "done" &&
        t.history?.some(
          (h) =>
            h.status === "done" &&
            ["Created", "Moved", "Finished"].includes(h.action) &&
            iso(new Date(h.at)) === today(),
        ),
    ],
    ["In progress", (t) => t.status === "progress"],
    ["Waiting / blocked", (t) => ["waiting", "blocked"].includes(t.status)],
  ]) {
    lines.push("", "## " + title);
    const group = rows.all.filter(({ t }) => match(t));
    for (const { x, t } of group)
      lines.push(
        "- [" +
          x.name +
          "] " +
          t.title +
          (t.remote?.url ? " " + t.remote.url : ""),
      );
    if (!group.length) lines.push("–");
  }
  editing = null;
  dialog(
    "Daily standup",
    '<textarea id="brief" rows="16">' +
      esc(lines.join("\n")) +
      "</textarea><p>Generated locally from task history. Review before sharing.</p>",
    button("copyBrief", "copy", "Copy Markdown", "primary"),
  );
}
function prBadge(t) {
  const pr = pull(t);
  const text = [
    t.pinned ? "Pinned" : "",
    t.checklist ? checkProgress(t.checklist) : "",
    t.remind ? "Reminder" : "",
    t.pr ? "PR #" + t.pr.split("/").pop() : "",
    t.branch || pr?.branch,
    pr?.checks,
    pr?.review?.replaceAll("_", " "),
    pr?.conflicts ? "Conflicts" : "",
  ]
    .filter(Boolean)
    .join(" · ");
  return text ? '<div class="devline">' + esc(text) + "</div>" : "";
}
function checkProgress(text) {
  let lines = text.split("\n").filter((l) => l.trim());
  return (
    lines.filter((l) => /^\s*(?:-\s*)?\[x\]/i.test(l)).length +
    "/" +
    lines.length +
    " steps"
  );
}

function searchMatch(x, t, text) {
  const blob = [
    x.name,
    t.id,
    t.title,
    t.tag,
    t.branch,
    t.owners,
    t.person,
    t.notes,
    t.reason,
    t.privateNote,
    t.handoff,
    t.checklist,
    t.date,
    t.remote?.number,t.number,t.epic,t.release,t.sprint,t.assignee,t.criteria,t.evidence,t.reviewer,t.build,t.lane,
    states[t.status],
    ...(t.attachments || []).map((a) => a.name),
  ]
    .join(" ")
    .toLowerCase();
  return text
    .toLowerCase()
    .trim()
    .split(/\s+/)
    .every((word) => {
      const [key, value] = word.split(":");
      if (!value) return blob.includes(word);
      switch (key) {
        case "is":
          return (
            value === t.status ||
            (value === "pinned" && t.pinned) ||
            (value === "unread" && hasNews(x, t))
          );
        case "release": case "sprint": case "epic": case "review": return String(t[key]||"").toLowerCase().includes(value);
        case "project":
          return x.name.toLowerCase().includes(value);
        case "priority":
          return value === t.priority;
        case "due":
          return value === "today"
            ? t.date === today()
            : value === "late"
              ? t.date && t.date < today()
              : value === t.date;
        case "has":
          return value === "pr"
            ? t.pr || t.links || t.remote?.kind === "PullRequest"
            : value === "files" && t.attachments?.length;
        case "assigned":
          return (t.assignee || t.owners || t.person || "")
            .toLowerCase()
            .split(", ")
            .includes(
              value === "me" ? (x.github?.viewer || "me").toLowerCase() : value,
            );
        default:
          return blob.includes(word);
      }
    });
}
function stored(key, fallback) {
  try {
    return JSON.parse(localStorage.getItem(key)) ?? fallback;
  } catch {
    return fallback;
  }
}
function persist(key, value) {
  try {
    if (value === null) localStorage.removeItem(key);
    else localStorage.setItem(key, JSON.stringify(value));
  } catch {
    toast("Local storage unavailable");
  }
}
function paletteOpen(query = "") {
  if (modal.open || !db) return;
  editing = { kind: "commands" };
  dialog(
    "Commands",
    '<div class="cmdEntry">' +
      icon("search", 19) +
      '<input autocomplete="off" id="query" placeholder="Find tasks, projects or actions…" value="' +
      esc(query) +
      '">' +
      small("saveQuery", "pin", "Save search") +
      '</div><div id="results"></div><p>↑ ↓ Navigate · Return to select · Try is:blocked, due:today or has:pr</p>',
    "",
    "commands",
  );
  $("#query").focus();
  $("#query").oninput = commands;
  commands();
}
function commands() {
  const query = $("#query").value.trim(),
    lower = query.toLowerCase();
  commandItems = [];
  const add = (icon, title, sub, run) =>
    commandItems.push({ icon, title, sub, run });
  const action = (icon, title, run) => {
    if (title.toLowerCase().includes(lower)) add(icon, title, "Action", run);
  };
  const saved = stored("savedQueries", []);
  if (!query)
    for (const text of saved)
      add("pin", text, "Saved search", () => paletteOpen(text));
  $("#results").scrollTop = 0;
  $("#query").nextElementSibling.classList.toggle("lit", saved.includes(query));
  for (const [k, [name, i]] of Object.entries(hubs))
    action(i, name, () => showHub(k));
  action("bolt", "Quick capture", () => quickCapture());
  action("note", "Daily standup", standup);
  action("focus", "Focus mode", () => focusMode());
  action("plus", "Add project", () => projectForm());
  if (p) {
    action("plus", "New task in " + p.name, () => taskForm());
    action("folder", "Project settings · " + p.name, () => projectForm(p));
    if(!db.preview)action("claude", "Claude Code settings", connection);
    for (const name of ["Delivery","Backlog"])action(name.toLowerCase(),name,()=>{reset();view=name.toLowerCase();render()});
  }
  for (const x of activeBoards())
    if (x.name.toLowerCase().includes(lower))
      add("board", x.name, "Project", () => selectProject(x.id));
  const command = /^(start|resume|work|branch|pin|remind|stage|codex|claude) /i
    .exec(query)?.[1]
    .toLowerCase();
  const workQuery = !!command;
  const hits = allRows(true).filter(({ x, t }) =>
    searchMatch(x, t, workQuery ? query.slice(query.indexOf(" ") + 1) : query),
  );
  for (const { x, t } of hits.slice(0, 40)) {
    if (command && t.status === "done") continue;
    if (command === "pin") {
      add("pin", (t.pinned ? "Unpin" : "Pin") + " · " + t.title, x.name, () =>
        saveTask({ id: t.id, version: t.version, pinned: !t.pinned }, x.id),
      );
      continue;
    }
    if (command === "remind") {
      add("bell", "Remind tomorrow · " + t.title, x.name, () =>
        saveTask(
          { id: t.id, version: t.version, remind: dayAfter() + "T09:00" },
          x.id,
        ),
      );
      continue;
    }
    if (command === "stage") {
      if (!x.github || x.github.options.staging)
        add("staging", "Review move to staging · " + t.title, x.name, () => {
          chooseFromHub(x);
          if (!hub) render();
          taskForm(t.id, "staging");
        });
      continue;
    }
    if (!workQuery)
      add(t.status, t.title, x.name + " · " + states[t.status], () => {
        chooseFromHub(x);
        if (!hub) render();
        taskForm(t.id);
      });
    if ((workQuery || (query && hits.length < 6)) && t.status !== "done")
      add("play", "Start working · " + t.title, x.name, () => {
        workForm(x, t);
        const f = modal.querySelector("form").elements;
        if (f.mode) {
          if (command === "branch") f.mode.value = "new";
          if (["claude", "codex"].includes(command))
            f.assistant.value = command;
          updateWorkOptions();
        }
      });
  }
  if (query)
    add("plus", "Capture “" + query + "”", "Inbox", () => quickCapture(query));
  highlighted = 0;
  $("#results").innerHTML = commandItems
    .map(
      (c, i) =>
        `<button type="button" class="${i ? "" : "chosen"}" data-act="command/${i}">${icon(c.icon)}<span class="cut">${esc(c.title)}</span><small class="cut">${esc(c.sub)}</small></button>`,
    )
    .join("");
}
function runCommand(i) {
  const cmd = commandItems[i];
  if (!cmd) return;
  modal.close();
  editing = null;
  cmd.run();
}
function quickCapture(title = "", notes = "") {
  if (modal.open || !db || pending) {
    toast("Finish the open editor first");
    return;
  }
  editing = {
    kind: "capture",
    session: crypto.randomUUID(),
    files: [],
    uploads: [],
    detach: [],
    images: {},
    t: {},
  };
  const choices = { "": "Private Inbox" };
  for (const x of activeBoards().filter((x) => !x.inbox))
    choices[x.id] = x.name + (x.github ? " · Shared on GitHub" : "");
  dialog(
    "Quick capture",
    field(
      "Task",
      "title",
      title,
      256,
      'required placeholder="Fix navbar !high tomorrow"',
    ) +
      '<details><summary>Notes or error output</summary><textarea name="notes" rows="4" maxlength="65536" placeholder="Paste context here">' +
      esc(notes) +
      "</textarea></details>" +
      dropdown("Save to", "destination", choices, "") +
      '<div class="filetools">' +
      button("chooseFiles", "clip", "Attach") +
      button("pasteFiles", "paste", "Paste") +
      '<span>Drop or paste a screenshot</span></div><div id="filelist"></div>' +
      dropdown(
        "Global shortcut",
        "shortcut",
        { shift: "⌥ ⇧ Space", control: "⌃ ⌥ Space", off: "Off" },
        window.captureKey || "shift",
      ),
    submit("Capture"),
  );
  send("beginFiles", {
    session: editing.session,
    project: "",
    task: "",
    files: [],
  });
  if (notes) modal.querySelector("details").open = true;
  modal.querySelector("[name=title]").focus();
}
function shortcutChanged(key) {
  window.captureKey = key;
  const input = modal.querySelector("[name=shortcut]");
  if (input && input.value !== key) {
    input.value = key;
    toast("Shortcut unavailable. Choose another combination.");
  }
}
function capture(data) {
  const task = {
    uploads: editing.uploads,
    priority: "normal",
    date: "",
    notes: data.notes,
  };
  task.title =
    data.title
      .replace(
        /(?:^|\s)(!high|!low|today|tomorrow)(?=\s*(?:(?:!high|!low|today|tomorrow)\s*)*$)/gi,
        (_, token) => {
          const word = token.toLowerCase();
          if (word.startsWith("!")) task.priority = word.slice(1);
          else task.date = word === "today" ? today() : dayAfter();
          return "";
        },
      )
      .trim() || data.title;
  if (/^https:\/\/github\.com\/[\w.-]+\/[\w.-]+\/pull\/\d+$/.test(task.title))
    task.pr = task.title;
  if (/^https:\/\/github\.com\/[\w.-]+\/[\w.-]+\/issues\/\d+$/.test(task.title))
    task.issue = task.title;
  if (data.destination) saveTask(task, data.destination);
  else commit("capture", { task });
}
const editorChoices = {
  "": "No editor",
  Cursor: "Cursor",
  "Visual Studio Code": "Visual Studio Code",
  Xcode: "Xcode",
  Zed: "Zed",
  Finder: "Finder",
};
const agentChoices = {
  "": "No terminal",
  terminal: "Shell only",
  codex: "Codex",
  claude: "Claude Code",
  gemini: "Gemini CLI",
  custom: "Custom CLI",
};
function workPreferences(x) {
  return (
    '<div class="pair">' +
    dropdown("Editor", "editor", editorChoices, x?.editor || "") +
    dropdown(
      "Open in terminal",
      "assistant",
      agentChoices,
      x?.assistant || "",
    ) +
    "</div>" +
    dropdown(
      "Terminal app",
      "terminal",
      { Terminal: "Terminal", iTerm: "iTerm2" },
      x?.terminal || "Terminal",
    )
  );
}
function workForm(x, t) {
  if (!t || !x) return;
  editing = { kind: "work", project: x.id, t };
  const modes = { current: "Current project folder" };
  if (t.started && t.sourceFolder === x.path)
    modes.resume = t.worktree ? "Resume saved worktree" : "Resume saved branch";
  if (x.path)
    Object.assign(modes, {
      new: "Create a branch",
      switch: "Switch to a local branch",
      tree: "Create branch + isolated worktree",
    });
  const dep = x.tasks.find((a) => a.id === t.depends && a.status !== "done");
  const mode = modes.resume ? "resume" : "current";
  const branch = t.branch || "task/" + (t.remote?.number || t.id);
  dialog(
    t.started ? "Resume work" : "Start working",
    `<h2>${esc(t.title)}</h2><p class="wrap">${esc(x.name)} · ${esc(x.path || "No folder linked")}</p>` +
      '<div id="gitSummary" class="devline"></div>' +
      (dep ? '<p class="hot">Waiting on ' + esc(dep.title) + "</p>" : "") +
      (t.handoff ? "<blockquote>" + esc(t.handoff) + "</blockquote>" : "") +
      (x.path
        ? dropdown("Workspace", "mode", modes, mode) +
          '<div id="branchInput" hidden>' +
          field("Branch name", "branch", branch, 180) +
          "</div>" +
          workPreferences(x) +
          '<p id="handoffHint" hidden>The assistant receives the task title, description, checklist, handoff and development links. Private notes are excluded.</p>'
        : "<p>Link your repository in Project settings to open an editor, branch or AI assistant.</p>") +
      "<p>" +
      (t.status==="todo" && mode!=="resume" && (!x.github || x.github.options.progress)
        ? "Moves this task to In progress" +
          (x.github ? " on GitHub" : "") +
          "."
        : "Opening this workspace keeps the current status.") +
      "</p>",
    (!x.path ? button("configure/" + x.id, "folder", "Link folder") : "") +
      '<div class="grow"></div>' +
      submit(t.started ? "Resume" : "Start working"),
  );
  updateWorkOptions();
  if (window.nativeHost && x.path) send("inspect", { project: x.id, id: t.id });
}
function repoSummary(data) {
  if (
    !modal.open ||
    editing?.kind !== "work" ||
    data.id !== editing.t.id ||
    data.project !== editing.project
  )
    return;
  editing.repo = data;
  updateWorkOptions();
}
function updateWorkOptions() {
  const f = modal.querySelector("form").elements;
  if (!f.mode) return;
  const state =
    f.mode.value === "resume" ? editing.repo?.saved : editing.repo?.current;
  $("#gitSummary").textContent =
    state && state.commit
      ? [
          state.branch || "Detached HEAD",
          state.commit,
          state.changes
            ? state.changes + " changed files"
            : "Clean working tree",
        ].join(" · ")
      : "";
  $("#branchInput").hidden = ["current", "resume"].includes(f.mode.value);
  $("#handoffHint").hidden = ["", "terminal"].includes(f.assistant.value);
}
function workSummary(t) {
  const pr = pull(t);
  const bits = [
    t.branch || pr?.branch,
    t.commit || pr?.commit,
    t.started ? "Started " + stamp(t.started) : "",
    t.changes ? t.changes + " changed files" : "",
    pr?.review?.replaceAll("_", " "),
    pr?.checks ? "CI " + pr.checks : "",
    pr?.conflicts ? "Merge conflict" : "",
    pr?.files != null
      ? "+" + pr.additions + " −" + pr.deletions + " · " + pr.files + " files"
      : "",
  ].filter(Boolean);
  if (pr?.deployments?.length)
    bits.push(
      "Deployment · " +
        pr.deployments[0].environment +
        " · " +
        pr.deployments[0].state,
    );
  return bits.length
    ? '<div class="devline">' +
        icon("branch", 14) +
        esc(bits.join(" · ")) +
        "</div>"
    : "";
}
function privateFields(t) {
  const deps = { "": "None" };
  for (const item of p.tasks)
    if (item !== t && (!item.archived || t.depends === item.id))
      deps[item.id] = item.title + (item.status === "done" ? " ✓" : "");
  const area = (name, title, placeholder, len) =>
    `<label>${title}<textarea rows="3" maxlength="${len}" name="${name}" placeholder="${placeholder}">${esc(t[name])}</textarea></label>`;
  return `<details class="personal" ${t.pinned || t.remind || t.checklist || t.handoff ? "open" : ""}><summary>Personal planning & handoff · Local</summary><div class="plan">
    ${workSummary(t)}
    <div class="pair">${dropdown("My Focus", "pinned", { no: "Unpinned", yes: "Pinned" }, t.pinned ? "yes" : "no")}${dropdown("Depends on", "depends", deps, t.depends || "")}</div>
    <div class="pair">${field("Remind me", "remind", t.remind, 32, 'type="datetime-local"')}${p.github ? "" : dropdown("Repeat on completion", "repeat", { "": "Never", daily: "Daily", weekly: "Weekly", monthly: "Monthly" }, t.repeat || "")}</div>
    <input type="hidden" name="snooze" value="${esc(t.snooze)}">
    <div class="flex">${button("snooze/hour", "", "In 1 hour")}${button("snooze/day", "", "Snooze to tomorrow")}${button("snooze/clear", "", "Clear")}</div>
    ${area("checklist", "Subtasks", "One step per line", 8000)}<div id="steps"></div>
    ${area("handoff", "Session handoff", "What changed? What should happen next?", 12000)}
    ${t.checkpoints?.length ? "<details><summary>Previous checkpoints</summary>" + t.checkpoints.map((c) => "<p>" + stamp(c.at) + " " + esc(c.commit) + "</p><blockquote>" + esc(c.text) + "</blockquote>").join("") + "</details>" : ""}
    ${area("privateNote", "Private notes", "Kept out of GitHub and assistant prompts", 16000)}
    ${field("Pull request", "pr", t.pr, 300, 'placeholder="https://github.com/owner/repo/pull/42"')}
    ${field("Preview deployment", "preview", t.preview, 500, 'placeholder="https://…"')}
    <div class="flex">${pull(t)?.deployments?.[0]?.url ? button("deployLink", "open", "Deployment") : ""}${t.pr ? button("openPr", "open", "Pull request") : ""}${t.preview ? button("openPreview", "open", "Open preview") : ""}</div>
    </div></details>`;
}
function drawSteps() {
  const field = modal.querySelector("[name=checklist]");
  if (!field) return;
  $("#steps").innerHTML = field.value
    .split("\n")
    .map((line, i) => {
      const value = line.replace(/^\s*(?:-\s*)?\[[ x]\]\s*/i, "");
      const done = /^\s*(?:-\s*)?\[x\]/i.test(line);
      return value.trim()
        ? button(
            "step/" + i,
            done ? "done" : "todo",
            value,
            done ? "checked" : "",
          )
        : "";
    })
    .join("");
}
function draftKey() {
  return "draft/" + editing.project + "/" + (editing.t.id || "new");
}
function initTask() {
  drawSteps();
  const draft = stored(draftKey(), null);
  if (draft)
    modal
      .querySelector(".taskform .body")
      .insertAdjacentHTML(
        "afterbegin",
        '<div class="flex draft">Local draft available' +
          button("restoreDraft", "", "Restore") +
          button("clearDraft", "", "Discard") +
          "</div>",
      );
}
function stashDraft() {
  if (!modal.open || editing?.kind !== "task") return;
  const data = Object.fromEntries(new FormData(modal.querySelector("form")));
  persist(draftKey(), data);
}
function submitWorkspace(data) {
  if (editing.kind === "focus") return true;
  if (editing.kind === "commands") {
    runCommand(highlighted);
    return true;
  }
  if (editing.kind === "capture") {
    capture(data);
    return true;
  }
  if (editing.kind === "work") {
    commit("work", {
      ...data,
      ...(!data.mode ? { editor: "", assistant: "" } : {}),
      mode: data.mode || "current",
      project: editing.project,
      id: editing.t.id,
      version: editing.t.version,
    });
    return true;
  }
  if (editing.kind === "task") {
    data.pinned = data.pinned === "yes";
    unsavedKey = draftKey();
  }
  return false;
}

function workspaceAction(action, id, other, target) {
  const x = () => db.projects.find((x) => x.id === id && !x.hidden);
  const t = () => x()?.tasks.find((t) => t.id === other);
  switch (action) {
    case "hub":
      showHub(id);
      break;
    case "jump":
      if (t()) {
        chooseFromHub(x());
        taskForm(other);
      }
      break;
    case "pinTask":
      if (t())
        saveTask({ id: other, version: t().version, pinned: !t().pinned }, id);
      break;
    case "work":
      workForm(x(), t());
      break;
    case "configure":
      projectForm(x());
      break;
    case "plan": {
      const plan = $(".personal");
      plan.open = true;
      plan.scrollIntoView({ block: "start" });
      break;
    }
    case "startEditor": {
      if (editing.uploads.length || editing.detach.length || editing.dirty) {
        toast("Save your edits before starting work.");
        break;
      }
      send("endFiles");
      workForm(p, editing.t);
      break;
    }
    case "zen":
      focusMode();
      break;
    case "focusLink":
      send("visit", { url: editing.t.remote.url });
      break;
    case "focusEdit":
      chooseFromHub(editing.x);
      if (!hub) render();
      taskForm(editing.t.id);
      break;
    case "focusWork":
      workForm(editing.x, editing.t);
      break;
    case "focusStep": {
      const lines = editing.checklist.split("\n");
      const line = lines[Number(id)],
        done = /^\s*(?:-\s*)?\[x\]/i.test(line);
      lines[Number(id)] =
        (done ? "- [ ] " : "- [x] ") +
        line.replace(/^\s*(?:-\s*)?\[[ x]\]\s*/i, "");
      editing.checklist = lines.join("\n");
      modal.querySelector("[data-act=focusWork]").disabled = true;
      modal.querySelector("[data-act=focusEdit]").disabled = true;
      modal.querySelector("[name=focusSelection]").disabled = true;
      target.classList.toggle("checked", !done);
      target.querySelector("svg").outerHTML = icon(done ? "todo" : "done");
      modal.querySelector("[data-act=focusSave]").disabled = false;
      break;
    }
    case "focusSave":
      saveTask(
        {
          id: editing.t.id,
          version: editing.t.version,
          checklist: editing.checklist,
        },
        editing.x.id,
      );
      break;
    case "moreUpdates":
      updateLimit += 10;
      render();
      break;
    case "lessUpdates":
      updateLimit = updatePreview;
      render();
      $(".updates").scrollIntoView({ block: "nearest" });
      break;
    case "scope":
      updateLimit = updatePreview;
      personalOnly = !personalOnly;
      persist("personalOnly", personalOnly);
      render();
      break;
    case "standup":
      standup();
      break;
    case "copyBrief":
      send("copy", { text: $("#brief").value });
      toast("Copied standup");
      break;
    case "copyTask": {
      const f = modal.querySelector("form").elements;
      send("copy", {
        text:
          "# " +
          f.title.value +
          "\n\n" +
          f.notes.value +
          (editing.t.remote?.url ? "\n\n" + editing.t.remote.url : ""),
      });
      toast("Copied title and description");
      break;
    }
    case "capture":
      quickCapture();
      break;
    case "commands":
      paletteOpen(q);
      break;
    case "command":
      runCommand(Number(id));
      break;
    case "saveQuery": {
      const query = $("#query").value.trim();
      if (!query) {
        toast("Enter a search to save");
        break;
      }
      const saved = stored("savedQueries", []);
      persist(
        "savedQueries",
        saved.includes(query)
          ? saved.filter((q) => q !== query)
          : [query, ...saved].slice(0, 12),
      );
      commands();
      $("#query").focus();
      break;
    }
    case "deployLink":
      send("markdownLink", { url: pull(editing.t).deployments[0].url });
      break;
    case "capturedIssue":
      send("visit", { url: editing.t.issue });
      break;
    case "openPr":
      send("visit", { url: editing.t.pr });
      break;
    case "openPreview":
      send("markdownLink", { url: editing.t.preview });
      break;
    case "step": {
      const field = modal.querySelector("[name=checklist]"),
        lines = field.value.split("\n");
      const line = lines[Number(id)],
        done = /^\s*(?:-\s*)?\[x\]/i.test(line);
      lines[Number(id)] =
        (done ? "- [ ] " : "- [x] ") +
        line.replace(/^\s*(?:-\s*)?\[[ x]\]\s*/i, "");
      field.value = lines.join("\n");
      drawSteps();
      editing.dirty = true;
      stashDraft();
      break;
    }
    case "snooze": {
      const d = new Date(Date.now() + 3600000);
      if (id === "day") {
        d.setTime(Date.now());
        d.setDate(d.getDate() + 1);
        d.setHours(9, 0, 0, 0);
      }
      modal.querySelector("[name=remind]").value =
        id === "clear" ? "" : localTime(d);
      modal.querySelector("[name=snooze]").value =
        id === "day" ? localTime(d) : "";
      editing.dirty = true;
      stashDraft();
      break;
    }
    case "restoreDraft": {
      const f = modal.querySelector("form").elements;
      for (const [k, v] of Object.entries(stored(draftKey(), {})))
        if (f.namedItem(k)) f.namedItem(k).value = v;
      editing.dirty = true;
      updateStatus();
      drawSteps();
      notesMode(false);
      $(".draft").remove();
      break;
    }
    case "clearDraft":
      persist(draftKey(), null);
      $(".draft").remove();
      break;
    case "template": {
      const f = modal.querySelector("form").elements;
      const templates = {
        bug: [
          "Steps to reproduce\n\nExpected\n\nActual",
          "Reproduce\nAdd regression test\nVerify fix",
        ],
        feature: ["Goal\n\nAcceptance criteria", "Implement\nTest\nDocument"],
        release: [
          "Version\n\nRelease notes",
          "Run tests\nVerify build\nPublish\nSmoke test",
        ],
      };
      if (f.notes.value || f.checklist.value) {
        toast("Use a template on an empty description and checklist");
        break;
      }
      [f.notes.value, f.checklist.value] = templates[id];
      drawSteps();
      editing.dirty = true;
      stashDraft();
      break;
    }
    case "selectRow":
      batch.has(id) ? batch.delete(id) : batch.add(id);
      paint();
      break;
    case "batch": {
      const tasks = p.tasks
        .filter((t) => batch.has(t.id))
        .map((t) => ({
          id: t.id,
          version: t.version,
          ...(id === "archive"
            ? { archived: true }
            : id === "high"
              ? { priority: "high" }
              : id === "today"
                ? { date: today() }
                : { status: id }),
        }));
      if (tasks.length) commit("batch", { project: p.id, tasks });
      break;
    }
    default:
      return false;
  }
  return true;
}
function listPage(rows) {
  const ids = new Set(rows.map((t) => t.id));
  batch = new Set([...batch].filter((id) => ids.has(id)));
  const controls = batch.size
    ? `<div class="bulk flex">${batch.size} selected ${button("batch/high", "flag", "High")}${button("batch/today", "date", "Today")}${laneStates().done ? button("batch/done", "done", "Done") : ""}${button("batch/archive", "archive", "Archive")}</div>`
    : "";
  return (
    '<div class="list compactList">' +
    controls +
    rows
      .map(
        (t) => `<div class="flex ${t.status}">
    ${small("selectRow/" + t.id, batch.has(t.id) ? "done" : "todo", batch.has(t.id) ? "Deselect" : "Select")}
    <button class="row" data-act="task/${t.id}"><span class="state">${icon(t.status)}${states[t.status]}</span><strong class="cut">${esc(t.title)}</strong><span class="cut">${esc(t.owners || t.person || t.tag)}</span><span>${relativeDate(t.date)}</span></button>
    ${small("work/" + keyFor(p, t), "play", "Start working")}</div>`,
      )
      .join("") +
    (rows.length ? "" : '<div class="empty">No matching tasks</div>') +
    "</div>"
  );
}
document.addEventListener("keydown", (e) => {
  if (widget || pending) return;
  if (modal.open && editing?.kind === "commands") {
    if (["ArrowDown", "ArrowUp"].includes(e.key)) {
      e.preventDefault();
      highlighted =
        (highlighted + (e.key === "ArrowUp" ? -1 : 1) + commandItems.length) %
        commandItems.length;
      [...$("#results").children].forEach((el, i) =>
        el.classList.toggle("chosen", i === highlighted),
      );
      $("#results .chosen")?.scrollIntoView({ block: "nearest" });
    } else if (e.key === "Enter" && !e.isComposing && e.target.id === "query") {
      e.preventDefault();
      runCommand(highlighted);
    }
  } else if (
    !modal.open &&
    e.metaKey &&
    e.key === "z" &&
    undoEdit &&
    !e.target.matches("input,textarea")
  ) {
    e.preventDefault();
    const { project, task } = undoEdit;
    undoEdit = null;
    commit("save", { project, task });
  }
});
modal.addEventListener("input", (e) => {
  if (editing?.kind === "task") {
    editing.dirty = true;
    if (e.target.name === "checklist") drawSteps();
    if (e.target.name === "remind")
      modal.querySelector("[name=snooze]").value = "";
    stashDraft();
  }
});
modal.addEventListener("change", (e) => {
  if (editing?.kind === "work") updateWorkOptions();
  if (e.target.name === "focusSelection") focusMode(e.target.value);
  if (e.target.name === "destination") {
    const shared = db.projects.find((x) => x.id === e.target.value)?.github;
    modal.querySelector("[type=submit]").textContent = shared
      ? "Create GitHub draft"
      : "Capture";
  }
  if (e.target.name === "shortcut") send("shortcut", { value: e.target.value });
});
if (!widget) {
  let minute = localTime(new Date());
  setInterval(() => {
    const now = localTime(new Date());
    if (now !== minute) {
      minute = now;
      if (!modal.open && !pending && hub) render();
    }
  }, 15000);
}

function focusMode(selection) {
  const { focus, today, open } = queues();
  const choices = new Map(
    [...focus, ...today, ...open].map((r) => [keyFor(r.x, r.t), r]),
  );
  if (!choices.size) {
    toast("Add a task to start focusing.");
    return;
  }
  const { x, t } = choices.get(selection) || choices.values().next().value;
  const checklist = t.checklist || "";
  editing = { kind: "focus", x, t, checklist };
  dialog(
    "Focus mode",
    dropdown(
      "Current task",
      "focusSelection",
      Object.fromEntries(
        [...choices].map(([key, row]) => [
          key,
          row.x.name + " · " + row.t.title,
        ]),
      ),
      keyFor(x, t),
    ) +
      "<h2>" +
      esc(t.title) +
      "</h2>" +
      '<div class="state ' +
      t.status +
      '">' +
      icon(t.status) +
      states[t.status] +
      (t.date ? " · " + relativeDate(t.date) : "") +
      "</div>" +
      (t.reason ? "<p>" + esc(t.reason) + "</p>" : "") +
      (t.remote?.url
        ? button("focusLink", "github", "Open on GitHub", "secondary")
        : "") +
      workSummary(t) +
      (t.handoff ? "<blockquote>" + esc(t.handoff) + "</blockquote>" : "") +
      (t.notes
        ? '<div class="markdown">' +
          renderMarkdown(t.notes, t.remote?.url) +
          "</div>"
        : "") +
      checklist
        .split("\n")
        .map((line, i) => {
          const value = line.replace(/^\s*(?:-\s*)?\[[ x]\]\s*/i, "");
          const done = /^\s*(?:-\s*)?\[x\]/i.test(line);
          return value.trim()
            ? button(
                "focusStep/" + i,
                done ? "done" : "todo",
                value,
                done ? "checked" : "",
              )
            : "";
        })
        .join(""),
    button("focusEdit", "edit", "Edit task") +
      '<div class="grow"></div>' +
      (checklist
        ? button("focusSave", "done", "Save steps", "secondary")
        : "") +
      button(
        "focusWork",
        "play",
        t.started ? "Resume" : "Start working",
        "primary",
      ),
    "freeFocus",
  );
  if (checklist) modal.querySelector("[data-act=focusSave]").disabled = true;
}

function captureSelection(text) {
  if (!db) {
    queuedSelection = text;
    return;
  }
  const title = text.trim().split("\n")[0].slice(0, 200);
  quickCapture(title, title === text.trim() ? "" : text);
}
let queuedSelection;
