"use strict";
const $ = (s) => document.querySelector(s),
  root = $("#root"),
  modal = $("#modal");
const states = {
  todo: "To do",
  progress: "In progress",
  waiting: "Waiting",
  staging: "On staging",
  done: "Done",
  blocked: "Blocked",
};
const colors = [
  "#bab1ff",
  "#73d8cb",
  "#ffa477",
  "#95bafa",
  "#f098b4",
  "#d4db8b",
];
const icons = {
  image: "M3 4h18v16H3zM3 16l5-5 4 4 3-3 6 6M16 8h.1",
  chat: "M5 4h14a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H9l-5 4v-4a2 2 0 0 1-1-2V6a2 2 0 0 1 2-2Z",
  bell: "M6 9a6 6 0 1 1 12 0c0 6 3 6 3 8H3c0-2 3-2 3-8Zm4 11a2 2 0 0 0 4 0M12 1v2",
  github:
    "M9 21v-4c-4 1-4-2-6-2m12 6v-4q0-1-.8-1.6C19 15 21 13 21 9a6 6 0 0 0-1.6-4A5 5 0 0 0 19 2l-4 2a12 12 0 0 0-6 0L5 2a5 5 0 0 0-.4 3A6 6 0 0 0 3 9c0 4 2 6 6.8 6.4Q9 16 9 17",
  sync: "M3 11a9 9 0 0 1 16-5l2 3M21 4v5h-5M21 13a9 9 0 0 1-16 5l-2-3M3 20v-5h5",
  clip: "M8 12.5 15 5.5a3 3 0 1 1 4.24 4.24l-9.2 9.2a5 5 0 0 1-7.07-7.07l9.1-9.1M6.5 14l9.3-9.3M7 13.5a1.5 1.5 0 0 0 2.12 2.12l7.2-7.2",
  paste: "M8 5H5v16h14V5h-3M8 3h8v4H8zM9 13h6m-3-3v6",
  plus: "M12 5v14M5 12h14",
  close: "M6 6l12 12M6 18L18 6",
  down: "m6 9 6 6 6-6",
  board: "M3 4h18v16H3zM9 4v16m6-16v16",
  archive: "M3 4h18v5H3zM5 9v11h14V9M10 13h4",
  search: "M18 10a7.5 7.5 0 1 1-15 0 7.5 7.5 0 1 1 15 0Zm-2 6 5 5",
  date: "M5 5h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V7q0-2 2-2ZM3 10h18M8 3v4m8-4v4",
  widget: "M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
  folder: "M2 7V5q0-1 2-1h5l3 3h8q2 0 2 2v9q0 2-2 2H4q-2 0-2-2Z",
  edit: "m4 16 12-12q1-1 2 0l2 2q1 1 0 2L8 20l-5 1ZM14 6l4 4",
  todo: "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0Z",
  progress: "M12 3a9 9 0 1 1-9 9M12 7a5 5 0 1 1 0 10Z",
  waiting: "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0ZM12 7v5l3 2",
  staging: "m12 3 10 5-10 5L2 8ZM2 12l10 5 10-5M2 16l10 5 10-5",
  done: "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0ZM8 12l3 3 5-6",
  blocked: "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0ZM6 6l12 12",
  flag: "M5 21V4q4-3 7 0t7 0v10q-4 3-7 0t-7 0",
  pin: "M9 3h6M10 3l-2 9-3 3h14l-3-3-2-9M12 15v7",
  open: "M14 3h7v7M21 3 10 14M10 5H5q-2 0-2 2v12q0 2 2 2h12q2 0 2-2v-5",
  filter: "M3 6h6m4 0h8M3 18h10m4 0h4M9 4v4h4V4zM13 16v4h4v-4z",
  note: "M4 5h16M4 10h16M4 15h11M4 20h7",
  sidebar: "M3 4h18v16H3zM10 4v16",
  copy: "M9 9h12v12H9zM5 15H3V3h12v2",
  more: "M5 12h.2M12 12h.2M19 12h.2",
  claude: Array.from({ length: 14 }, (_, i) => {
    let a = (i * Math.PI) / 7;
    return (
      "M12 12l" +
      Math.cos(a) * (i % 3 ? 10 : 8) +
      " " +
      Math.sin(a) * (i % 3 ? 10 : 8)
    );
  }).join(""),
};
function icon(k, n = 16) {
  return (
    '<svg aria-hidden="true" width="' +
    n +
    '" height="' +
    n +
    '" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="' +
    (k === "more" ? 4 : k === "claude" ? 2.4 : 1.75) +
    '" stroke-linecap="round" stroke-linejoin="round"><path d="' +
    icons[k] +
    '"/></svg>'
  );
}
const esc = (s) =>
  String(s ?? "").replace(
    /[&<>"']/g,
    (k) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        k
      ],
  );
const button = (act, ico, label, cls = "", title = label) =>
  '<button type="button" class="' +
  cls +
  '" data-act="' +
  act +
  '" title="' +
  esc(title) +
  '" aria-label="' +
  esc(title) +
  '">' +
  (ico ? icon(ico) : "") +
  esc(label) +
  "</button>";
const small = (a, i, t) => button(a, i, "", "square", t);
const send = (op, extra = {}) =>
  window.webkit.messageHandlers.native.postMessage({ op, ...extra });
const iso = (d) =>
  [
    d.getFullYear(),
    String(d.getMonth() + 1).padStart(2, "0"),
    String(d.getDate()).padStart(2, "0"),
  ].join("-");
const today = () => iso(new Date());
const fmt = (s) =>
  new Date(s + "T12:00:00").toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: s.slice(0, 4) === today().slice(0, 4) ? undefined : "numeric",
  });
const stamp = (s) =>
  new Date(s).toLocaleString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
const covers = [
  "",
  "dusk",
  "forest",
  "dunes",
  "orbit",
  "ocean",
  "bloom",
  "alpine",
  "night",
];
let db,
  p,
  active,
  view = "board",
  q = "",
  filter = "",
  miniFilter = "",
  collapsed = false,
  projectsMenu = false,
  pending = false,
  editing,
  dragId,
  timeout,
  queued;
const widget = !!window.widget;
document.body.classList.toggle("mini", widget);
function remember() {
  try {
    localStorage.setItem(widget ? "mini" : "board", p?.id || "");
  } catch {}
}
function receive(data, mine) {
  if (data.error) {
    const picker = $("#workflow");
    if (pending === "workflow" && picker) {
      picker.value = p.mode || "kanban";
      picker.disabled = false;
    }
    pendingUndo = unsavedKey = null;
    pending = false;
    toast(data.error);
    return;
  }
  if (db && data.rev < db.rev && !mine) return;
  if (data.selected) {
    active = data.selected;
    reset();
  }
  if (db && data.rev < db.rev) data = db;
  if (!db) {
    if (data.preview && !widget) { hub=""; view="delivery"; }
    try {
      active = localStorage.getItem(widget ? "mini" : "board");
    } catch {}
  }
  if (data.sources) { if(!widget)sourceDialog(data.sources);return; }
  db = data;
  if(mine && data.selected && data.preview) {view="delivery";panel="overview";showAll=false;}
  delete db.selected;
  const profileAdded = mine && editing?.kind === "claudeProfile";
  if (mine) {
    if (unsavedKey) persist(unsavedKey, null);
    unsavedKey = null;
    undoEdit = pendingUndo;
    pendingUndo = null;
    batch.clear();
    if (modal.open && editing?.kind === "capture") {
      if (!modal.querySelector("[name=destination]")?.value) hub="inbox";
      else {active=modal.querySelector("[name=destination]").value; reset()}
    }
    const checked = pending === "sync";
    pending = false;
    if (modal.open && editing?.kind === "project" && !editing.id) {
      active = db.projects.at(-1)?.id;
      reset();
    }
    modal.close();
    editing = null;
    const justSynced = data.projects.find((x) => x.id === active)?.github;
    toast(
      justSynced?.error
        ? "GitHub sync needs attention"
        : checked && justSynced?.timeouts
          ? "GitHub is slow to respond. Trying again shortly."
        : justSynced?.pending
          ? "Saved · Changes queued"
          : "Saved",
    );
  }
  let available = db.projects.filter((x) => !x.hidden);
  p =
    available.find((x) => x.id === active) ||
    available.find((x) => x.github) ||
    (widget ? available.find((x) => x.path) : null) ||
    available[0];
  active = p?.id;
  remember();
  render();
  if (profileAdded) connection();
  if(queuedSelection){captureSelection(queuedSelection);queuedSelection=null}
  if (modal.open && p?.github) {
    if ($("#events")) drawActivity();
    drawDiscussion();
  }
  if (queued) {
    let a = queued;
    queued = null;
    openBoard(a);
  }
}
function reset() {
  hub="";
  batch.clear();
  view = "board";
  q = filter = miniFilter = "";
  projectsMenu = false;
}
function selectProject(id) {
  active = id;
  reset();
  if(db.preview && !widget) {view="delivery";panel="overview";showAll=false;}
  receive(db, false);
}
function openBoard(a) {
  if (installing) return;
  if (!db) {
    queued = a;
    return;
  }
  if (modal.open) {
    toast("Finish the open editor first");
    return;
  }
  if (a.id && db.projects.some((x) => x.id === a.id && !x.hidden))
    selectProject(a.id);
  else if (a.id) return;
  if (a.activity && p?.github) showActivity();
  if (a.task) taskForm(a.task);
  if (a.add) newTask();
}
function toast(text) {
  let e = $("#toast");
  (modal.open ? modal : document.body).append(e);
  e.textContent = text;
  e.className = "visible";
  clearTimeout(timeout);
  timeout = setTimeout(() => (e.className = ""), 3200);
}
function projectMark(x) {
  const picture = projectPictureImage(x.picture);
  return (
    '<span class="mark" style="--c:' +
    colors[x.color] +
    '">' +
    (picture || esc(x.name[0].toUpperCase())) +
    "</span>"
  );
}
function projectPictureImage(picture) {
  return picture && /^[A-Za-z0-9+/]+={0,2}$/.test(picture)
    ? '<img alt="" src="data:image/png;base64,' + picture + '">'
    : "";
}
function demo(x) {
  return x.demo ? '<span class="demo">Demo</span>' : "";
}
function projects() {
  return db.projects
    .filter((x) => !x.hidden)
    .map(
      (x) =>
        '<button data-act="project/' +
        x.id +
        '" class="project ' +
        (p === x && !hub ? "sel" : "") +
        '">' +
        projectMark(x) +
        '<span class="cut">' +
        esc(x.name) +
        "</span>" +
        demo(x) +
        "</button>",
    )
    .join("");
}
function laneStates() {
  if (!p?.github) return states;
  return Object.fromEntries(
    (p.github.statusOrder ?? Object.keys(states))
      .filter((k) => states[k] && Object.hasOwn(p.github.options, k))
      .map((k) => [k, states[k]]),
  );
}
function syncLabel(g) {
  if (!g) return "Connect GitHub";
  if (g.paused) return "Sync paused";
  if (g.error) return "Sync error";
  if (g.conflicts) return "Review changes";
  if (g.pending) return "Changes queued";
  return "GitHub synced";
}
function githubPanel() {
  const g = p.github;
  editing = { kind: "github", project: p.id, rev: db.rev };
  if (!g) {
    dialog(
      "Connect GitHub Projects",
      '<div class="info"><h3>' +
        esc(p.name) +
        "</h3><p>Paste a Project URL. The GitHub board becomes this project’s starting point. Existing local tasks stay in a separate archived project. They won’t be uploaded.</p></div>" +
        field(
          "Project URL",
          "url",
          "",
          500,
          'required type="url" placeholder="https://github.com/orgs/your-team/projects/1"',
        ) +
        '<label class="public"><input type="checkbox" name="allowPublic"> Allow a public board</label>' +
        "<p>Future title, description, status, assignee and archive changes sync both ways. New tasks become shared drafts when they reach the board. Existing GitHub items stay shared in the backlog. Attachments, status reasons, dates, priority and covers stay on this Mac. You can share reasons on drafts later in Project settings.</p>",
      submit("Connect and sync"),
    );
    return;
  }
  const conflicts = p.tasks
    .filter((t) => t.conflict)
    .map((t) => {
      const diff = Object.keys(t.conflict)
        .filter((k) => (t.conflictKeys || Object.keys(t.conflict)).includes(k) && t.conflict[k] !== t[k])
        .map(
          (k) =>
            '<div class="compare"><b>' +
            esc(k) +
            "</b><p>Trellis · " +
            esc(t[k]) +
            "</p><p>GitHub · " +
            esc(t.conflict[k]) +
            "</p>"+dropdown("Keep", "resolve-"+t.id+"-"+k,{remote:"GitHub",local:"Trellis"},"remote")+"</div>",
        )
        .join("");
      return (
        '<div class="conflict"><strong>' +
        esc(t.title) +
        "</strong>" +
        diff +
        '<div class="flex">' +
        button("resolveFields/" + t.id, "", "Apply choices", "secondary") +
        "</div></div>"
      );
    })
    .join("");
  dialog(
    "GitHub Projects",
    '<div class="info"><h3>' +
      esc(g.title) +
      "</h3><p>" +
      esc(g.url) +
      "</p><p>" +
      syncLabel(g) +
      " · Last checked " +
      stamp(g.last) +
      "</p>" +
      (g.error ? '<p class="danger">' + esc(g.error) + "</p>" : "") +
      "<p>Every minute while Trellis runs, it checks for remote edits. Changes to shared tasks queue immediately. New tasks become drafts when they reach the board. Editing a title, description or assignee updates the underlying GitHub item.</p><p>Attachments, dates, priority and covers stay local. Status reasons " +
      (p.shareReasons === "on" ? "are shared on draft cards" : "stay local") +
      ". Archiving hides the item on both boards.</p></div>" +
      button("visit", "open", "Open GitHub board", "secondary") +
      conflicts,
    button("pause", "", g.paused ? "Resume sync" : "Pause sync") +
      '<div class="grow"></div>' +
      button("cancel", "", "Close") +
      (g.paused ? "" : button("sync", "sync", "Sync now", "primary")),
  );
}
function assignee(t) {
  return (p.github ? t.owners : t.person) || "Unassigned";
}
let updateVersion = "", appVersion = "", installing = false;
function updateState(version, busy, error, current = appVersion) {
  updateVersion = version;
  appVersion = current;
  installing = busy;
  root.inert = busy;
  render();
  if (error) toast(error);
}
function updateButton() {
  if (!updateVersion) return "";
  return button("installUpdate", "sync", installing ? "Updating…" : "Update",
    "appUpdate", "Install Trellis " + updateVersion + " and restart");
}
function startUpdate(version) {
  if (widget || installing) return;
  if (!version || version !== updateVersion) {
    toast("The available update changed. Check for updates again.");
    return;
  }
  if (pending || modal.open) {
    toast("Finish your edits and close the dialog before updating.");
    return;
  }
  updateState(version, true);
  send("installUpdate", { version });
}
function appMenu(open) {
  return '<details id="appMenu" class="appMenu"' + (open ? ' open' : '') + '>' +
    '<summary id="appIdentity" class="appIdentity">' +
    '<i class="logo" aria-hidden="true"><b></b><b></b><b></b></i>' +
    '<span class="appLabel"><strong>Trellis</strong>' +
    (appVersion ? '<span class="appVersion">' + esc(appVersion) + '</span>' : '') +
    '</span>' + icon("more", 15) + '</summary>' +
    '<div class="appActions">' + button("checkForUpdates", "sync", "Check for Updates…") +
    '</div></details>';
}
let macAlerts = "";
function alertState(state) {
  macAlerts = state;
  if (modal.open && $("#alert-settings")) refreshAlertSettings();
}
function refreshAlertSettings() {
  $("#alert-settings").innerHTML = button(
    "alertSettings", "bell",
    macAlerts === "off" ? "Mac alerts off · Settings" :
    macAlerts === "on" ? "Mac alerts on" : "Notification settings",
    macAlerts === "off" ? "warn" : "",
  );
}
function unread(task) {
  return (p.activity || []).filter(e => e.unread && (!task || task === e.task));
}
function markRead(task) {
  const actor = task ? "" : $("#activityActor")?.value;
  const ids = unread(task).filter(e => !actor || e.parts?.some(part => part.actor === actor)).map(e => e.id);
  if (ids.length) send("seen", {project:p.id, ids});
}
function activityButton() {
  const count = unread().length;
  return button("activity","bell", count ? String(count) : "", "alerts" +
    (count ? " hasNews" : ""), "GitHub activity" + (count ? " · " + count + " unread" : ""));
}
function showActivity() {
  editing = null;
  dialog("GitHub activity", '<div id="events"></div>',
    '<div id="alert-settings"></div><div class="grow"></div>' +
    button("readAll","","Mark all read","secondary"), "activityForm");
  refreshAlertSettings();
  drawActivity();
}
function drawActivity() {
  const entries = p.activity || [];
  const actors = [...new Set(entries.flatMap(e => (e.parts || []).map(x => x.actor)).filter(Boolean))].sort();
  const selected = $("#activityActor")?.value;
  const actor = actors.includes(selected) ? selected : "";
  const visible = actor ? entries.filter(e => e.parts?.some(x => x.actor === actor)) : entries;
  const count = visible.filter(e => e.unread).length;
  const content = visible.map(e => {
    const details = (e.parts || [{message:e.message}]).map(part =>
      '<p><b class="sender' + (part.actor ? "" : " unknown") + '">' +
      esc(part.actor || "User unavailable") + '</b> · ' + esc(part.message) + '</p>'
    ).join("");
    return '<button type="button" class="event ' + (e.unread ? "unread" : "") +
      '" data-act="event/' + esc(e.id) + '"><i></i><div><strong>' +
      esc(e.title) + '</strong>' + details + '<small>' +
      stamp(e.at) + '</small></div>' + icon("open",14) + '</button>';
  }).join("");
  const picker = actors.length ? '<select id="activityActor" aria-label="Filter by GitHub user">' +
    options({"":"All users", ...Object.fromEntries(actors.map(x => [x,x]))}, actor) + '</select>' : "";
  $("#events").innerHTML = '<div class="activityTop"><strong class="cut">' + esc(p.name) +
    '</strong><span>' + count + ' unread</span>' + picker + '</div>' +
    (content || '<div class="noDiscussion">' + icon("bell",24) +
      '<strong>No new activity</strong><p>New comments and board changes will appear here after sync.</p></div>');
  if (picker) $("#activityActor").onchange = drawActivity;
  const read = $('[data-act="readAll"]');
  read.disabled = !count;
  read.textContent = read.title = actor ? "Mark shown read" : "Mark all read";
  read.setAttribute("aria-label", read.title);
}
function drawDiscussion() {
  if (!modal.open || editing?.kind !== "task" || !p?.github || editing.project !== p.id) return;
  const task = editing.t.id ? p.tasks.find(t => t.id === editing.t.id) : editing.t;
  if (!task) return;
  const remote = task.remote;
  const hasThread = remote && remote.kind !== "DraftIssue" &&
    (remote.kind === "Issue" || remote.kind === "PullRequest" || remote.number || remote.url);
  const label = remote?.number ? "GitHub #" + remote.number :
    hasThread ? (remote.kind === "PullRequest" ? "GitHub pull request" : "GitHub issue") : "GitHub draft";
  const scheduled = modal.querySelector('[name=sprint]')?.value;
  const held = !remote && (scrum() ? !scheduled || scheduled !== activeSprint()?.name : modal.querySelector('[name=placement]')?.value === "backlog");
  const shared = held ? icon("backlog") + "<span>Local task · Will sync to GitHub when added to the board</span>" :
    icon("github") + "<span>" + esc(label) + " · Shared with project members" +
    (task.id && !hasThread ? "<br>Comments are available on issues and pull requests." : "") +
    "</span>" + (remote?.url ? small("issue/" + task.id, "open", "Open on GitHub") : "");
  if (editing.shared !== shared) {
    modal.querySelector(".shared").innerHTML = shared;
    editing.shared = shared;
  }
  // A sync can turn a draft into an issue while the editor is open.
  // Insert the thread beside the form fields without rebuilding the draft.
  let panel = $("#discussion");
  if (!hasThread) {
    panel?.remove();
    editing.thread = null;
    return;
  }
  if (!panel) {
    panel = document.createElement("div");
    panel.id = "discussion";
    modal.querySelector(".body").after(panel);
  }
  const comments = remote.comments;
  const state = p.github.error ? (comments ? "Sync error · Showing saved comments" : "Sync error") :
    p.github.paused ? "Sync paused" : p.github.last ? "Checked " + stamp(p.github.last) : "Waiting for GitHub sync";
  const html = '<div class="threadHead flex">' + icon("chat",17) +
    '<strong>Comments</strong><span>' + (comments?.length ?? "…") +
    '</span><div class="grow"></div>' +
    (p.github.paused ? "" : small("refreshDiscussion","sync","Sync GitHub now")) +
    '</div><div class="threadStatus">' + esc(state) + '</div>' +
    '<div class="threadList">' +
    (comments?.length ? comments.map((c,i) => {
      const author = c.author?.login || "Ghost";
      return '<div class="comment"><div class="flex"><b>' + esc(author[0].toUpperCase()) +
        '</b><strong class="cut">@' + esc(author) + '</strong><div class="grow"></div>' +
        small("comment/" + i, "open", "Open comment on GitHub") +
        '</div><small>' + stamp(c.createdAt) + (c.updatedAt !== c.createdAt ? " · edited" : "") +
        '</small><div class="markdown" dir="auto">' +
        renderMarkdown(c.body, task.remote.url) + '</div></div>';
    }).join("") : '<div class="noDiscussion">' + icon("chat",24) +
      '<strong>' + (comments ? "No comments yet" : "Waiting for GitHub sync") +
      '</strong></div>') +
    '</div>' + (remote.url ? button("issue/" + task.id, "open", "Reply on GitHub", "reply") : "");
  const list = panel.querySelector(".threadList");
  const atBottom = list && list.scrollHeight - list.scrollTop - list.clientHeight < 12;
  const top = list?.scrollTop || 0;
  if (editing.thread === html) return;
  editing.thread = html;
  panel.innerHTML = html;
  const next = panel.querySelector(".threadList");
  next.scrollTop = atBottom ? next.scrollHeight : top;
}
function ghStatus() {
  if (p.demo || p.inbox || p.mode==="personal" || p.iterationSource) return "";
  const g = p.github,
    attention = g && (g.error || g.conflicts || g.paused);
  return (
    (g ? activityButton() : "") +
    '<button data-act="github" class="gh ' +
    (attention ? "attention" : "") +
    '" title="' +
    esc(g ? g.title + " · " + stamp(g.last) : "Connect a GitHub Project") +
    '">' +
    icon("github", 17) +
    syncLabel(g) +
    (g
      ? '<span class="light ' +
        (!attention && !g.pending ? "connected" : "") +
        '"></span>'
      : "") +
    "</button>"
  );
}

function summary(tasks) {
  let done = tasks.filter((t) => t.status === "done").length;
  return (
    '<div class="summary"><div class="meter">' +
    Object.keys(laneStates())
      .map(
        (k) =>
          '<i class="' +
          k +
          '" style="flex:' +
          tasks.filter((t) => t.status === k).length +
          '"></i>',
      )
      .join("") +
    "</div><span>" +
    done +
    " of " +
    tasks.length +
    " done</span></div>"
  );
}
function render() {
  if (!db) return;
  let tasks = p?.tasks.filter((t) => !t.archived) || [];
  if (widget) {
    renderMini(tasks.filter(t=>onBoard(p,t)));
    return;
  }
  if(view==="sprints" && !scrum() || p?.mode==="personal" && ["delivery","backlog"].includes(view)) view="board";
  if(view==="board") tasks=tasks.filter(t=>onBoard(p,t));
  const previousDay = $(".day")?.scrollTop || 0;
  let old = $(".lanes"),
    scroll = old?.scrollLeft || 0,
    tops = new Map(
      Array.from(document.querySelectorAll(".pile,.list"), (el) => [
        el.closest("[data-lane]")?.dataset.lane ?? "list",
        el.scrollTop,
      ]),
    );
  let focus = $("#search") === document.activeElement;
  const menu = $("#appMenu");
  const menuFocus = menu?.contains(document.activeElement) ? document.activeElement.dataset.act : null;
  const identityFocus = document.activeElement?.id === "appIdentity";
  applyAppearance();
  root.className = collapsed ? "reduced" : "";
  root.innerHTML =
    '<aside><div class="brand" data-drag><i class="logo"><b></b><b></b><b></b></i>Trellis'+(db.preview?'<span class="previewMark">Preview</span>':"")+'</div>'+
    workspaceNav()+'<div class="sidehead" data-drag>Projects' +
    small("create", "plus", "New project") +
    "</div><nav>" +
    projects() +
    "</nav>" +
    button("create", "plus", "Add project", "addproject") +
    '<div class="foot">' +
    (!collapsed ? updateButton() : "") +
    button("sources","folder","Import a copy")+
    button("preferences", "filter", "Preferences") +
    button("manage", "folder", "Manage projects") +
    (db.preview?'<div class="localNote">2.0.2 · Mac preview</div>':appMenu(menu?.open)) +
    "</div></aside>" +
    "<section><header data-drag>" +
    small("sidebar", "sidebar", "Toggle sidebar") +
    (collapsed ? updateButton() : "") +
    '<div class="crumb">' +
    (hub ? icon(hubs[hub][1]) + "Workspace" : p
      ? projectMark(p) +
        '<span class="cut">' +
        esc(p.name) +
        "</span>" +
        demo(p)
      : "Projects") +
    '</div><div class="grow"></div>' +
    (hub ? button("commands","search","Search or run a command","search") : '<label class="search">' +
    icon("search") +
    '<input id="search" autocomplete="off" placeholder="Search tasks" value="' +
    esc(q) +
    '"></label>') + button("commands","","⌘ K","keycap","Command palette") +
    small("widget", "widget", "Show menu bar board") +
    button(hub?"capture":"new", "plus", "New task", "primary") +
    "</header>" +
    (hub ? workspacePage() : p
      ? '<div class="heading"><div><h1>' +
        esc(p.name) +
        small("settings", "more", "Project settings") +
        "</h1>" +
        (scrum()&&view==="board"&&activeSprint()?button("view/sprints","sprints",activeSprint().name+" · "+sprintDates(activeSprint()),"softLink"):"") +
        summary(tasks) +
        "</div>" +
        '<div class="integrations">' +
        (db.preview?"":ghStatus()) +
        workflowPicker(p) +
        (p.mode==="personal"?"":roleSwitcher()) + "</div></div>" +
        '<div class="tools">' +
        [
          ...(p.mode==="personal"?[]:[["delivery","Delivery"],["backlog","Backlog"]]),
          ...(scrum()?[["sprints","Sprints"]]:[]),["board", "Board"],
          ["list", "List"],
          ["date", "Roadmap"],
          ["archive", "Archive"],
        ]
          .map(([k, t]) =>
            button("view/" + k, k, t, view === k ? "tab current" : "tab"),
          )
          .join("") +
        '<div class="grow"></div>' +
        (p.github
          ? '<button class="remoteopen" data-act="visit">' +
            esc(p.github.title) +
            icon("open", 13) +
            "</button>"
          : "") +
        (p.source
          ? '<span class="source" title="Local snapshot from docs/first-customer-checklist.md">' +
            esc(p.source) +
            " · Snapshot</span>"
          : "") +
        '<label class="filter">' +
        icon("filter") +
        '<select id="filter" aria-label="Filter tasks">' +
        options(
          {
            "": "Filter",
            high: "High priority",
            future: "Planned ahead",
            late: "Overdue",
            ...Object.fromEntries(
              [
                ...new Set(
                  p.tasks
                    .flatMap((t) =>
                      p.github ? assignee(t).split(", ") : [t.assignee||t.person],
                    )
                    .filter(Boolean),
                ),
              ].map((x) => ["P" + x, x]),
            ),
            ...Object.fromEntries(
              [...new Set(p.tasks.map((t) => t.tag).filter(Boolean))].map(
                (x) => ["T" + x, x],
              ),
            ),
          },
          filter,
        ) +
        '</select></label></div><div id="content"></div>'
      : '<div class="empty"><h1>Your projects</h1>' +
        button("create", "plus", "Add a project", "primary") +
        button("manage", "folder", "Archived projects") +
        "</div>") +
    "</section>";
  if (p && !hub) paint();
  if (hub) $(".day").scrollTop = previousDay;
  if ($(".lanes")) $(".lanes").scrollLeft = scroll;
  document
    .querySelectorAll(".pile,.list")
    .forEach((el) => {
      const key = el.closest("[data-lane]")?.dataset.lane ?? "list";
      el.scrollTop = tops.get(key) ?? 0;
    });
  if (focus) $("#search")?.focus();
  if (identityFocus) $("#appIdentity").focus();
  if (menuFocus === "checkForUpdates" && menu?.open) {
    $('#appMenu [data-act="checkForUpdates"]').focus();
  }
}
function options(obj, val) {
  return Object.entries(obj)
    .map(
      ([v, t]) =>
        '<option value="' +
        esc(v) +
        '" ' +
        (v === val ? "selected" : "") +
        ">" +
        esc(t) +
        "</option>",
    )
    .join("");
}
function matches(t) {
  return (
    t.archived === (view === "archive") &&
    (view!=="board" || onBoard(p,t)) &&
    (view!=="backlog" || inBacklog(p,t)) &&
    searchMatch(p,t,q) &&
    (!filter ||
      (filter === "high" && t.priority === "high") ||
      (filter === "future" && t.date > today() && t.status !== "done") ||
      (filter === "late" &&
        t.date &&
        t.date < today() &&
        t.status !== "done") ||
      (filter.startsWith("P") &&
        (p.github ? assignee(t).split(", ") : [t.assignee||t.person]).includes(
          filter.slice(1),
        )) ||
      filter === "T" + t.tag)
  );
}
function paint() {
  const rows = p.tasks.filter(matches);
  if (view==="sprints") return drawSprints(rows);
  if (view==="board" && scrum() && !activeSprint()) {
    $("#content").innerHTML = `
      <div class="teamEmpty sprintEmpty">
        <h2>No active sprint</h2>
        <p>Start a sprint to see its work on the board. New tasks go to the backlog.</p>
        <div class="teamControls">
          ${button("view/sprints", "sprints", "Plan a sprint", "primary")}
          ${button("view/backlog", "backlog", "Backlog", "secondary")}
        </div>
      </div>`;
    return;
  }
  if (["delivery","backlog"].includes(view)) { drawTeam(rows);return }
  if (view==="list") {$("#content").innerHTML=listPage(rows);return}
  if(view==="board" && p.laneOrder?.length){customBoard(rows);return}
  if (view === "board") {
    $("#content").innerHTML =
      '<div class="lanes" style="--lanes:' +
      Object.keys(laneStates()).length +
      '">' +
      Object.keys(laneStates())
        .map((k) => {
          let arr = rows.filter((t) => t.status === k);
          return (
            '<article data-lane="' +
            k +
            '" class="' +
            k +
            '"><div class="laneheader">' +
            icon(k, 17) +
            states[k] +
            '<span class="count">' +
            arr.length +
            "</span>" +
            small("new/" + k, "plus", "Add to " + states[k]) +
            '</div><div class="pile">' +
            arr.map(card).join("") +
            button("new/" + k, "plus", "Add task", "add") +
            "</div></article>"
          );
        })
        .join("") +
      "</div>";
    return;
  }
  let last = "",
    out = "";
  rows.sort((a, b) =>
    view === "archive"
      ? b.updated.localeCompare(a.updated)
      : (a.date || "z").localeCompare(b.date || "z"),
  );
  for (let t of rows) {
    let month = t.date
      ? new Date(t.date + "T12:00:00").toLocaleDateString("en-US", {
          month: "long",
          year: "numeric",
        })
      : "Unscheduled";
    if (month !== last && view === "date") out += "<h3>" + month + "</h3>";
    last = month;
    out +=
      '<button class="row ' +
      t.status +
      '" data-act="task/' +
      t.id +
      '"><span class="when">' +
      (t.date ? fmt(t.date) : "No date") +
      '</span><strong class="cut">' +
      esc(t.title) +
      '</strong><span class="cut">' +
      esc(p.github ? assignee(t) : t.person || t.tag) +
      '</span><span class="state">' +
      icon(t.status) +
      states[t.status] +
      "</span></button>";
  }
  $("#content").innerHTML =
    '<div class="list">' +
    (out ||
      '<div class="empty">' +
        (view === "archive" ? "No archived tasks" : "No matching tasks") +
        "</div>") +
    "</div>";
}
const palette = {
  Design: 0,
  Mobile: 1,
  API: 2,
  Content: 3,
  Web: 4,
  Brand: 5,
  Legal: 0,
  Deployment: 3,
  Vendors: 2,
  Product: 1,
};
function card(t) {
  let tag = t.tag
    ? '<span class="tag" style="--tag:' +
      colors[palette[t.tag] ?? t.tag.length % 6] +
      '">' +
      esc(t.tag) +
      "</span>"
    : "";
  let priority =
    t.priority === "high"
      ? '<span title="High priority" class="hot">' +
        icon("flag", 14) +
        "</span>"
      : t.priority === "low"
        ? '<span class="quiet">Low</span>'
        : "";
  let meta =
    (t.date
      ? '<span class="' +
        (t.date < today() && t.status !== "done" ? "hot" : "") +
        '">' +
        icon("date", 13) +
        fmt(t.date) +
        "</span>"
      : "") +
    (t.notes ? icon("note", 14) : "") +
    (t.remote?.comments?.length
      ? '<span class="commentCount" title="GitHub comments">' +
        icon("chat", 14) + t.remote.comments.length + "</span>" : "") +
    (t.attachments?.length
      ? '<span class="paper">' +
        icon("clip", 14) +
        t.attachments.length +
        "</span>"
      : "") +
    (t.person || p.github
      ? '<span class="owners">' +
        assignee(t)
          .split(", ")
          .map((name) => {
            const tone =
              colors[
                Array.from(name).reduce((a, c) => a + c.charCodeAt(0), 0) %
                  colors.length
              ];
            return (
              '<span class="person" title="' +
              esc(name) +
              '"><b style="background:' +
              tone +
              '">' +
              esc(name[0]) +
              '</b><span class="cut">' +
              esc(name) +
              "</span></span>"
            );
          })
          .join("") +
        "</span>"
      : "");
  return (
    '<button class="card" draggable="true" data-act="task/' +
    t.id +
    '">' +
    (covers.includes(t.cover) && t.cover
      ? '<img alt="" draggable="false" src="' + t.cover + '.jpg">'
      : "") +
    '<div class="pad">' +
    (t.remote?.number
      ? '<div class="issueid">' + (unread(t.id).length ? '<i class="newsDot"></i>' : "") + '#' +
        t.remote.number +
        (t.conflict ? " · Conflict" : "") +
        "</div>"
      : "") +
    (tag || priority
      ? '<div class="tagrow">' + tag + priority + "</div>"
      : "") +
    '<strong dir="auto">' +
    esc(t.title) +
    "</strong>" +
    (t.reason || t.notes
      ? '<p dir="auto">' +
        esc((t.reason || t.notes).split("\n")[0].replace(/[*`]/g, "")) +
        "</p>"
      : "") +
    prBadge(t) +
    (meta ? '<div class="meta">' + meta + "</div>" : "") +
    "</div></button>"
  );
}
function nextState(t) {
  if (t.status === "progress" && !laneStates().staging) return ["done", "Done"];
  return (
    {
      todo: ["progress", "Start"],
      progress: ["staging", "Stage"],
      staging: ["done", "Done"],
      done: ["todo", "Reopen"],
    }[t.status] || ["progress", "Resume"]
  );
}
function renderMini(tasks) {
  if (!p) {
    root.innerHTML =
      "" +
      button("open", "open", "Open Trellis") +
      button("hide", "close", "Close menu");
    return;
  }
  const order = ["progress", "blocked", "waiting", "staging", "todo", "done"];
  let rows = tasks
    .filter((t) => !miniFilter || miniFilter === t.status)
    .sort(
      (a, b) =>
        order.indexOf(a.status) - order.indexOf(b.status) ||
        (a.date || "z").localeCompare(b.date || "z"),
    );
  const lastTop = $(".minilist")?.scrollTop || 0;
  root.innerHTML =
    '<div class="minihead"><button class="switch" data-act="switch">' +
    projectMark(p) +
    '<b class="cut">' +
    esc(p.name) +
    "</b>" +
    icon("down", 15) +
    '</button><div class="grow"></div>' +
    (p.github ? activityButton() : "") +
    small("open", "open", "Open project") +
    small("hide", "close", "Close menu") +
    "</div>" +
    (projectsMenu ? '<nav class="chooser">' + projects() + "</nav>" : "") +
    summary(tasks) +
    '<div class="strip">' +
    Object.keys(laneStates())
      .map(
        (k) =>
          '<button title="' +
          states[k] +
          '" class="' +
          k +
          (miniFilter === k ? " chosen" : "") +
          '" data-act="mini/' +
          k +
          '">' +
          icon(k, 15) +
          tasks.filter((t) => t.status === k).length +
          "</button>",
      )
      .join("") +
    "</div>" +
    '<div class="minititle">' +
    (miniFilter ? states[miniFilter] : "All tasks") +
    (miniFilter ? button("mini", "", "Show all") : "") +
    '</div><div class="minilist">' +
    (rows
      .map(
        (t) =>
          '<div class="quickrow"><button class="minirow ' +
          t.status +
          '" data-act="task/' +
          t.id +
          '">' +
          icon(t.status, 17) +
          '<div><strong class="cut">' +
          esc(t.title) +
          '</strong><span class="miniowners"><b>' +
          esc(states[t.status]) +
          "</b> · " +
          esc(assignee(t)) +
          "</span></div>" +
          (t.attachments?.length ? icon("clip", 14) : "") +
          (t.date ? "<small>" + fmt(t.date) + "</small>" : "") +
          "</button>" +
          button(
            "advance/" + t.id,
            "",
            nextState(t)[1],
            "advance",
            "Move to " + states[nextState(t)[0]],
          ) +
          "</div>",
      )
      .join("") || '<div class="empty">No tasks here yet</div>') +
    "</div>" +
    button("new", "plus", "New task", "miniadd");
  $(".minilist").scrollTop = lastTop;
}
function dialog(title, content, foot = "", kind = "") {
  if (modal.contains($("#toast"))) document.body.append($("#toast"));
  modal.innerHTML =
    '<form class="' +
    kind +
    '"><div class="dialoghead"><h2>' +
    esc(title) +
    "</h2>" +
    small("cancel", "close", "Close") +
    '</div><div class="body">' +
    content +
    "</div>" +
    (foot ? "<footer>" + foot + "</footer>" : "") +
    "</form>";
  if (!modal.open) modal.showModal();
}
const field = (label, key, value = "", max = 100, extra = "") =>
  "<label>" +
  label +
  '<input autocomplete="off" name="' +
  key +
  '" maxlength="' +
  max +
  '" value="' +
  esc(value) +
  '" ' +
  extra +
  "></label>";
const dropdown = (label, key, obj, v) =>
  "<label>" +
  label +
  '<select name="' +
  key +
  '">' +
  options(obj, v) +
  "</select></label>";
const submit = (t) =>
  button("cancel", "", "Cancel") +
  '<button class="primary" type="submit">' +
  t +
  "</button>";
function newTask(status = "todo") {
  if (!installing && !modal.open) {
    if (hub) quickCapture();
    else if (p) taskForm(null, status);
    else projectForm();
  }
}
function notesMode(preview) {
  const editor = $("#notesEditor");
  const rendered = $("#notesPreview");
  const mode = preview ? "preview" : "write";
  for (const tab of modal.querySelectorAll(".noteModes button")) {
    tab.setAttribute("aria-pressed", String(tab.dataset.act === "notes/" + mode));
  }
  editor.hidden = preview;
  rendered.hidden = !preview;
  if (preview) {
    rendered.innerHTML = renderMarkdown(editor.value, editing.t.remote?.url) ||
      '<span class="quiet">Nothing to preview yet</span>';
  }
}
function taskForm(id, status) {
  const t = id
    ? p.tasks.find((x) => x.id === id)
    : { status: status || "todo", cover: "", priority: "normal", history: [] };
  if (!t) return;
  editing = {
    kind: "task",
    t,
    project: p.id,
    session: crypto.randomUUID(),
    files: [...(t.attachments || [])],
    uploads: [],
    detach: [],
    images: {},
  };
  const history = t.history
    .map(
      (h) =>
        '<li><span class="' +
        h.status +
        '">' +
        icon(h.status, 14) +
        "</span><div>" +
        esc(h.action) +
        (h.filesAdded ? " · " + h.filesAdded + " attached" : "") +
        (h.filesRemoved ? " · " + h.filesRemoved + " detached" : "") +
        " · " +
        states[h.status] +
        (h.person ? " · " + esc(h.person) : "") +
        "<small>" +
        stamp(h.at) +
        " · " +
        esc(h.by) +
        "</small>" +
        (h.reason ? "<p>" + esc(h.reason) + "</p>" : "") +
        "</div></li>",
    )
    .join("");
  dialog(
    (id ? "Edit task" : "New task") + "  /  " + p.name,
    (id ? '<div class="flex workbar">'+(!t.archived?button("startEditor","play",t.started?"Resume work":"Start working","secondary"):"")+button("plan","pin","Plan & handoff")+small("copyTask","copy","Copy as Markdown")+'</div>':
      '<div class="flex templates">Templates'+["bug","feature","release"].map(k=>button("template/"+k,"",k)).join("")+"</div>")+
    '<label>Task<textarea name="title" rows="2" maxlength="256" required placeholder="What needs to happen?">' +
      esc(t.title) +
      "</textarea></label>" +
      placementField(t) +
      (p.github
        ? '<div class="shared"></div>' +
          field(
            "GitHub assignees",
            "owners",
            t.owners,
            500,
            'placeholder="Comma-separated GitHub usernames" list="accounts"',
          ) +
          '<datalist id="accounts">' +
          [
            ...new Set(
              p.tasks
                .flatMap((x) => (x.owners || "").split(", "))
                .filter(Boolean),
            ),
          ]
            .map((x) => '<option value="' + esc(x) + '">')
            .join("") +
          "</datalist>"
        : "") +
      '<div class="noteArea"><div class="flex noteHeader"><label for="notesEditor">' +
      (p.github ? (t.remote ? "GitHub description · Shared" : "Draft description") : "Notes") +
      '</label><div class="noteModes">' +
      button("notes/write", "", "Write") + button("notes/preview", "", "Preview") +
      '</div></div><textarea id="notesEditor" name="notes" rows="5" maxlength="65536" placeholder="Context, acceptance criteria, links and decisions…">' +
      esc(t.notes) +
      '</textarea><div id="notesPreview" class="markdown" dir="auto" tabindex="0" hidden></div></div>' +
      (t.issue?button("capturedIssue","github","Open captured issue","secondary"):"")+
      teamFields(t)+privateFields(t)+
      '<div class="attachments"><div class="filetools">' +
      button("chooseFiles", "clip", "Attach files") +
      button("pasteFiles", "paste", "Paste") +
      '<span>Drop files here or ⌘ V</span></div><div id="filelist"></div></div>' +
      '<div class="pair">' +
      dropdown(p.github && t.remote?"Status · Shared":"Status", "status", laneStates(), status || t.status) +
      dropdown(
        p.github?"Priority · Local":"Priority",
        "priority",
        { normal: "Normal", high: "High", low: "Low" },
        t.priority,
      ) +
      "</div>" +
      '<div class="pair">' +
      field(
        '<span id="who">Owner</span>',
        "person",
        t.status==="waiting"?t.person:t.assignee||t.person,
        100,
        'placeholder="Name"',
      ) +
      field("Label", "tag", t.tag, 40, 'placeholder="Design, API…"') +
      "</div>" +
      field(
        '<span id="why">Reason</span>',
        "reason",
        t.reason,
        600,
        'placeholder="Why is this in its current state?"',
      ) +
      '<div class="target">' +
      field(
        p.github?"Target date · Local":"Target date",
        "date",
        t.date,
        10,
        'type="date" min="0001-01-01" max="9999-12-31"',
      ) +
      button("tomorrow", "", "Tomorrow", "secondary") +
      button("clear", "", "Clear") +
      "</div>" +
      '<label>Cover</label><div class="covers">' +
      covers
        .map(
          (c) =>
            '<label title="' +
            (c || "No cover") +
            '"><input type="radio" name="cover" value="' +
            c +
            '" ' +
            (c === t.cover ? "checked" : "") +
            ">" +
            (c
              ? '<img alt="' + c + '" src="' + c + '.jpg">'
              : icon("blocked")) +
            "</label>",
        )
        .join("") +
      "</div>" +
      (history
        ? "<details><summary>History · " +
          t.history.length +
          "</summary><ul>" +
          history +
          "</ul></details>"
        : ""),
    (id
      ? button("archive", "archive", t.archived ? "Restore" : "Archive")
      : "") +
      '<div class="grow"></div>' +
      submit(id ? "Save changes" : "Create task"),
    "taskform",
  );
  initTask();
  notesMode(Boolean(id));
  drawDiscussion();
  if (p.github && id) markRead(id);
  drawFiles();
  send("beginFiles", {
    session: editing.session,
    task: t.id || "",
    project: editing.project,
    files: editing.files,
  });
  updateStatus();
  modal
    .querySelector(
      '[name="' +
        (status && id
          ? status === "waiting"
            ? "person"
            : "reason"
          : "title") +
        '"]',
    )
    .focus();
}
function formatBytes(n) {
  if (n < 1024) return n + " B";
  if (n < 1048576) return (n / 1024).toFixed(1) + " KB";
  return (n / 1048576).toFixed(1) + " MB";
}
function drawFiles() {
  const list = $("#filelist");
  if (!list || !["task","capture"].includes(editing?.kind)) return;
  list.innerHTML = editing.files
    .map((f) => {
      const removed = editing.detach.includes(f.id);
      const preview = editing.images[f.id]
        ? '<img alt="" src="data:image/png;base64,' +
          editing.images[f.id] +
          '">'
        : icon("note", 20);
      return (
        '<div class="fileitem ' +
        (removed ? "removed" : "") +
        '"><button type="button" class="filepreview" title="Quick Look" data-act="preview/' +
        esc(f.id) +
        '">' +
        preview +
        '<div><strong class="cut" dir="auto">' +
        esc(f.name) +
        "</strong><small>" +
        formatBytes(f.bytes) +
        (removed
          ? " · Detached on save"
          : editing.uploads.includes(f.id)
            ? " · Added on save"
            : " · Quick Look") +
        "</small></div></button>" +
        small("reveal/" + esc(f.id), "folder", "Show in Finder") +
        (removed
          ? button("detach/" + esc(f.id), "", "Undo")
          : small("detach/" + esc(f.id), "close", "Detach file")) +
        "</div>"
      );
    })
    .join("");
}
function stageFiles(token, items) {
  if (!modal.open || editing?.session !== token || pending) return;
  editing.files.push(...items);
  editing.uploads.push(...items.map((x) => x.id));
  drawFiles();
  const el = $("#filelist");
  el.scrollTop = el.scrollHeight;
  el.scrollIntoView({ block: "nearest" });
}
function showThumb(token, key, image) {
  if (!modal.open || editing?.session !== token) return;
  editing.images[key] = image;
  drawFiles();
}
function detachFile(id) {
  if (editing.uploads.includes(id)) {
    editing.uploads = editing.uploads.filter((x) => x !== id);
    editing.files = editing.files.filter((x) => x.id !== id);
  } else if (editing.detach.includes(id))
    editing.detach = editing.detach.filter((x) => x !== id);
  else editing.detach.push(id);
  drawFiles();
}
modal.addEventListener("close", () => {
  if (!modal.open && !widget) {
    send("endFiles");
    if(!pending)editing=null;
  }
});
function updateStatus() {
  const f = modal.querySelector("form").elements,
    s = f.status.value,
    wait = s === "waiting",
    why = wait || s === "blocked",
    t = editing.t;
  $("#who").textContent = wait ? "Waiting for *" : "Owner";
  $("#why").textContent = why ? "Reason *" : "Status reason";
  f.person.required = wait;
  f.person.closest("label").hidden = !!p.github && !wait;
  f.reason.required = why;
  if (t.id && t.status !== s) {
    // Waiting and blocked need their own reason. Other moves keep the explanation.
    const own = why || ["waiting", "blocked"].includes(t.status);
    if (own && f.reason.value === t.reason) {
      f.reason.value = "";
      editing.reasonCleared = true;
    } else if (!own && editing.reasonCleared && !f.reason.value) {
      f.reason.value = t.reason;
    }
    if (f.person.value === t.person && t.status === "waiting") f.person.value = t.assignee||"";
    if (wait && t.status!=="waiting" && f.person.value===(t.assignee||t.person))f.person.value="";
  }
}
function projectPictureControls(picture) {
  return '<span class="picturePreview">' + (projectPictureImage(picture) || icon("image", 22)) +
    '</span><div class="pictureActions"><span>Project picture</span><div class="flex">' +
    button("chooseProjectPicture", "", picture ? "Change picture" : "Choose picture", "secondary") +
    (picture ? button("removeProjectPicture", "", "Remove") : "") + "</div></div>";
}
function projectPicturePicked(token, picture, error) {
  if (!modal.open || editing?.kind !== "project" || editing.pictureRequest !== token) return;
  delete editing.pictureRequest;
  modal.querySelector('[type="submit"]').disabled = false;
  modal.querySelector('[data-act="chooseProjectPicture"]').disabled = false;
  const remove = modal.querySelector('[data-act="removeProjectPicture"]');
  if (remove) remove.disabled = false;
  if (picture !== null) {
    editing.picture = picture;
    $("#projectPicture").innerHTML = projectPictureControls(picture);
  }
  if (error) toast(error);
  modal.querySelector('[data-act="chooseProjectPicture"]').focus();
}
function projectForm(x) {
  editing = { kind: "project", id: x?.id, rev: db.rev };
  dialog(
    x ? "Project settings" : "New project",
    field("Project name", "name", x?.name, 60, "required") +
      dropdown("Workflow", "mode", workflowChoices(x, true), x?.mode || "kanban") +
      "<p>Scrum shows only the active sprint on the board. Switching workflows keeps your tasks.</p>" +
      '<div id="projectPicture" class="projectPicture">' +
      projectPictureControls(x?.picture) + "</div>" +
      '<label>Project color</label><div class="colors">' +
      colors
        .map(
          (c, i) =>
            '<label style="background:' +
            c +
            '"><input type="radio" name="color" value="' +
            i +
            '" ' +
            (i === (x?.color ?? db.projects.length % 6) ? "checked" : "") +
            "></label>",
        )
        .join("") +
      "</div>" +
      field(
        "Project folder",
        "path",
        x?.path,
        4096,
        'readonly placeholder="No folder linked"',
      ) +
      '<div class="flex">' +
      button("folder", "folder", "Choose folder", "secondary") +
      button("unlink", "", "Unlink") +
      "</div>" +
      workPreferences(x)+
      field("Custom assistant executable (optional)","customCLI",x?.customCLI,4096,'placeholder="/absolute/path/to/assistant"')+
      (x?.github?dropdown("Automatic GitHub moves","rules",{off:"Off",review:"Review changes only",deploy:"Successful deployments only",both:"Review and deployment changes"},x.rules||"off")+
        "<p>These moves sync to GitHub. New open PRs go to Waiting, requested changes to In progress, successful staging to On staging and production to Done.</p>"+
        dropdown("Status reasons on GitHub","shareReasons",{off:"Private, on this Mac",on:"Shared on draft cards"},x.shareReasons||"off")+
        "<p>Sharing adds each card’s current reason below its GitHub draft description, where everyone with access to the board can read it. This includes reasons you already wrote. Issues and pull requests never receive reasons. Switching back to private removes the text Trellis added. GitHub may keep earlier versions.</p>":"")+

      dropdown("Claude account", "claudeProfile", Object.fromEntries([
        ["", "Default account"],
        ...(db.claudeProfiles || []).map(({id, name}) => [id, name]),
      ]), x?.claudeProfile || "") +
      "<p>Link a folder to launch Claude Code with this account. Add accounts in the Claude Code panel.</p>" +
      (x?.demo
        ? "<p>This board contains examples. Use a new project for your own work.</p>"
        : ""),
    (x
      ? button(
          "hideProject",
          "archive",
          x.hidden ? "Restore project" : "Archive project",
        )
      : "") +
      '<div class="grow"></div>' +
      submit(x ? "Save" : "Add project"),
  );
  modal.querySelector("[name=name]").focus();
}
function picked(path, name) {
  let f = modal.querySelector("form").elements;
  f.path.value = path;
  if (!f.name.value) f.name.value = name;
}
function connection() {
  editing = null;
  const account = db.claudeProfiles?.find(x => x.id === p?.claudeProfile)?.name;
  dialog(
    "Claude Code",
    '<div class="info"><h3>' +
      icon("claude", 23) +
      (db.hook ? "Session hook enabled" : "Session hook off") +
      "</h3><p>When a Claude Code session starts or resumes in a linked folder, Trellis adds that project’s task titles, dates, people, statuses and short reasons to Claude’s context. Archived tasks are excluded. Claude can read notes and update the board using the local command.</p>" +
      "<p>The hook follows the linked folder and its assigned account. Keep sensitive information out of linked boards.</p>" +
      (p
        ? "<h3>" +
          esc(p.name) +
          "</h3><p>" +
          esc(p.path || "No project folder linked") + "</p><p>" +
          esc(account || "Default account") + "</p><div class=\"flex\">" +
          (p.path ? button("openClaude", "open", "Open Claude Code", "primary") : "") +
          button("settings", "folder", "Project settings", "secondary") + "</div>"
        : "") +
      "<h3>Claude accounts</h3><p>Add an account and choose it in Project settings. Open Claude Code from Trellis and sign in when Claude prompts you. Projects can share an account.</p>" +
      button("addClaudeProfile", "plus", "Add Claude account", "secondary") +
      "<h3>Try in Claude Code</h3><blockquote>Show my Trellis board. What is waiting for someone, and what is planned for next year?</blockquote>" +
      button("copy", "copy", "Copy refresh command", "secondary") +
      "</div>",
    button("cancel", "", "Close") +
      button(
        "toggleHook",
        "claude",
        db.hook ? "Disable hook" : "Enable hook",
        "primary",
      ),
  );
}
function claudeProfileForm() {
  editing = {kind: "claudeProfile"};
  dialog("Add Claude account",
    field("Account name", "name", "", 60, 'required placeholder="Work"') +
      "<p>Use a name you’ll recognize when assigning this account to projects.</p>",
    button("connect", "", "Back") + '<div class="grow"></div>' +
      '<button class="primary" type="submit">Add account</button>',
  );
  modal.querySelector("[name=name]").focus();
}
function manage() {
  editing = null;
  dialog(
    "Manage projects",
    '<div class="manage">' +
      db.projects
        .map(
          (x) =>
            '<button data-act="edit/' +
            x.id +
            '">' +
            projectMark(x) +
            '<span class="cut">' +
            esc(x.name) +
            "</span>" +
            (x.hidden ? "Archived" : "") +
            icon("edit") +
            "</button>",
        )
        .join("") +
      "</div><p>Archiving a project hides it from the widget and stops its Claude handoff. You can restore it here.</p>",
    button("files", "folder", "Show local data") +
      '<div class="grow"></div>' +
      button("create", "plus", "New project", "primary"),
  );
}
function commit(op, data) {
  if (pending) return;
  pending = op;
  send(op, data);
}
function saveTask(task, project = p.id) {
  const old = db.projects.find(x=>x.id===project)?.tasks.find(t=>t.id===task.id);
  if(old && !task.decision && !task.uploads?.length && !task.detach?.length && !old.repeat){
    const inverse={id:old.id,version:old.version+1};
    for (const k of ["status","reason","person","archived","title","notes","date","priority","tag","cover","owners","privateNote","checklist","handoff","snooze","remind","depends","pr","preview","repeat","pinned","epic","criteria","release","sprint","backlog","points","rank","kind","build","reviewer","evidence","links","requires","checked","lane","assignee"])
      if(k in task || ["reason","person","remind","snooze","pinned"].includes(k))inverse[k]=old[k]??(["pinned","backlog"].includes(k)?false:["requires","checked"].includes(k)?[]:"");
    pendingUndo={project,task:inverse};
  }
  commit("save", { project, task });
}
modal.onsubmit = (e) => {
  e.preventDefault();
  if (!editing) return;
  let data = Object.fromEntries(new FormData(e.target));
  if (submitTeam(data,e.target)) return;
  if (submitWorkspace(data)) return;
  if (editing.kind === "claudeProfile") {
    commit("claudeProfile", {name: data.name});
    return;
  }
  if (editing?.kind === "github") {
    if (!p.github) {
      toast("Connecting to GitHub…");
      commit("link", {
        project: editing.project,
        rev: editing.rev,
        url: data.url,
        allowPublic: !!data.allowPublic,
      });
    }
    return;
  }
  if (editing.kind === "project") {
    if (editing.pictureRequest) return;
    if (editing.picture !== undefined) data.picture = editing.picture;
    commit("project", {
      ...data,
      id: editing.id || "",
      rev: editing.rev,
      hidden: !!db.projects.find((x) => x.id === editing.id)?.hidden,
    });
  } else {
    let t = editing.t;
    saveTask(
      {
        ...data,
        id: t.id || "",
        version: t.version || 0,
        uploads: editing.uploads,
        detach: editing.detach,
      },
      editing.project,
    );
  }
};
modal.oncancel = (e) => {
  if (pending) e.preventDefault();
};
document.addEventListener("click", (e) => {
  const menu = $("#appMenu");
  if (menu?.open && !menu.contains(e.target)) menu.open = false;
  let target = e.target.closest("[data-act]");
  if (target?.dataset.act === "markdownLink") e.preventDefault();
  if (!target || pending) return;
  let [a, id, other] = target.dataset.act.split("/");
  if(!widget && sprintAction(a,id)) return;
  if(!widget && teamAction(a,id,other,target)) return;
  if (!widget && workspaceAction(a,id,other,target)) return;
  if (widget && ["open", "new", "task"].includes(a)) {
    send("open", { id: p?.id || "", task: id || "", add: a === "new" });
    return;
  }
  switch (a) {
    case "markdownLink":
      send("markdownLink", {url: target.href});
      break;
    case "notes":
      notesMode(id === "preview");
      if (id === "write") $("#notesEditor").focus();
      break;
    case "installUpdate":
      startUpdate(updateVersion);
      break;
    case "checkForUpdates":
      if (!widget && !installing) {
        menu.open = false;
        $("#appIdentity").focus();
        send("checkForUpdates");
      }
      break;
    case "activity":
      if (widget) send("open", {id:p.id, activity:true});
      else showActivity();
      break;
    case "alertSettings":
      send("alertSettings");
      break;
    case "event": {
      const entry = p.activity.find(e => e.id === id);
      if (entry?.task) taskForm(entry.task);
      else if (entry) {
        send("seen", {project:p.id, ids:[entry.id]});
        send("visit", {url:p.github.url});
      }
      break;
    }
    case "readAll":
      markRead();
      break;
    case "refreshDiscussion":
      send("refreshDiscussion", {project:p.id});
      toast("Checking GitHub…");
      break;
    case "comment": {
      const c = p.tasks.find(t => t.id === editing?.t?.id)?.remote?.comments?.[Number(id)];
      if (c?.url) send("visit", {url:c.url});
      break;
    }
    case "github":
      githubPanel();
      break;
    case "pause":
      commit("pause", { project: p.id, paused: !p.github.paused });
      break;
    case "visit":
      send("visit", { url: p.github.url });
      break;
    case "issue":
      send("visit", { url: p.tasks.find((t) => t.id === id).remote.url });
      break;
    case "sync":
      toast("Checking GitHub…");
      commit("sync", { project: p.id });
      break;
    case "take":
    case "keep": {
      const t = p.tasks.find((t) => t.id === id);
      commit("resolve", {
        project: p.id,
        task: id,
        version: t.version,
        remote: t.conflict,
        choice: a === "take" ? "remote" : "local",
      });
      break;
    }
    case "detach":
      detachFile(id);
      break;
    case "chooseFiles":
    case "pasteFiles":
      send(a);
      break;
    case "preview":
    case "reveal":
      send(a, { id });
      break;
    case "advance": {
      const t = p.tasks.find((t) => t.id === id);
      if (t)
        saveTask({
          id: t.id,
          version: t.version,
          status: nextState(t)[0],
          person: t.status === "waiting" ? "" : t.person,
        });
      break;
    }
    case "widget":
      send("showWidget");
      break;
    case "hide":
    case "folder":
    case "files":
      send(a);
      break;
    case "mini":
      miniFilter = miniFilter === id ? "" : id || "";
      projectsMenu = false;
      render();
      break;
    case "switch":
      projectsMenu = !projectsMenu;
      render();
      break;
    case "project":
      selectProject(id);
      break;
    case "sidebar":
      collapsed = !collapsed;
      if(window.nativeHost)send("sidebar",{collapsed});
      render();
      break;
    case "view":
      view = id;batch.clear();
      render();
      break;
    case "manage":
      manage();
      break;
    case "connect":
      connection();
      break;
    case "addClaudeProfile":
      claudeProfileForm();
      break;
    case "openClaude":
      if (p?.path) send("openClaude", {project: p.id});
      break;
    case "toggleHook":
      commit("connection", { enabled: !db.hook });
      break;
    case "copy":
      send("copy", {
        text: "~/Applications/Trellis.app/Contents/Resources/trellis list",
      });
      toast("Command copied");
      break;
    case "settings":
      projectForm(p);
      break;
    case "chooseProjectPicture": {
      if (editing?.kind !== "project" || editing.pictureRequest) break;
      editing.pictureRequest = crypto.randomUUID();
      target.disabled = true;
      modal.querySelector('[type="submit"]').disabled = true;
      const remove = modal.querySelector('[data-act="removeProjectPicture"]');
      if (remove) remove.disabled = true;
      send("chooseProjectPicture", {token: editing.pictureRequest});
      break;
    }
    case "removeProjectPicture":
      editing.picture = "";
      $("#projectPicture").innerHTML = projectPictureControls("");
      modal.querySelector('[data-act="chooseProjectPicture"]').focus();
      break;
    case "create":
      projectForm();
      break;
    case "edit":
      projectForm(db.projects.find((x) => x.id === id));
      break;
    case "unlink":
      modal.querySelector("[name=path]").value = "";
      break;
    case "hideProject": {
      let x = db.projects.find((x) => x.id === editing.id);
      commit("project", {
        id: x.id,
        path: x.path,
        name: x.name,
        color: x.color,
        hidden: !x.hidden,
        rev: editing.rev,
      });
      break;
    }
    case "new":
      newTask(id);
      break;
    case "task":
      taskForm(id);
      break;
    case "cancel":
      modal.close();
      break;
    case "archive": {
      if (editing.uploads.length || editing.detach.length) {
        toast("Save your attachment changes before archiving.");
        break;
      }
      let t = editing.t;
      saveTask(
        { id: t.id, version: t.version, archived: !t.archived },
        editing.project,
      );
      break;
    }
    case "tomorrow":
    case "clear":
      modal.querySelector("[name=date]").value =
        a === "tomorrow" ? dayAfter() : "";
      break;
  }
});
document.addEventListener("change", (e) => {
  if (e.target.id === "workflow") return changeWorkflow(e.target);
  if (e.target.id === "filter") {
    filter = e.target.value;
    paint();
  }
  if (e.target.name === "status") { updateStatus(); if(modal.querySelector("[name=lane]"))modal.querySelector("[name=lane]").value=""; }
});
document.addEventListener("input", (e) => {
  if (e.target.id === "search" && p) {
    q = e.target.value;
    paint();
  }
});
document.addEventListener("keydown", (e) => {
  if (e.metaKey && e.key === "k" && !modal.open && !widget) {
    e.preventDefault();
    paletteOpen();
  }
  if (e.metaKey && e.key === "Enter" && modal.open && editing && editing.kind!=="commands")
    modal.querySelector("form").requestSubmit();
  if (e.key === "Escape" && !modal.open) {
    const menu = $("#appMenu");
    if (menu?.open) {
      menu.open = false;
      $("#appIdentity").focus();
      e.preventDefault();
      return;
    }
    if (widget) {
      if (!projectsMenu) send("hide");
      projectsMenu = false;
      render();
    } else {
      q = filter = "";
      render();
    }
  }
});
document.addEventListener("mousedown", (e) => {
  if (
    e.button === 0 &&
    e.target.closest("[data-drag]") &&
    !e.target.closest("button,input,label")
  )
    send("drag");
});
document.addEventListener("dragstart", (e) => {
  let el = e.target.closest(".card");
  if (!el) return;
  dragId = el.dataset.act.split("/")[1];
  e.dataTransfer.effectAllowed = "move";
  e.dataTransfer.setData("text/plain", dragId);
  el.classList.add("dragging");
});
function unhighlight() {
  document
    .querySelectorAll(".over,.dragging")
    .forEach((el) => el.classList.remove("over", "dragging"));
  dragId = null;
}
document.addEventListener("dragend", unhighlight);
document.addEventListener("dragover", (e) => {
  const lane = e.target.closest("[data-lane]");
  if (!lane || !dragId) return;
  e.preventDefault();
  document.querySelectorAll(".over").forEach((x) => x.classList.remove("over"));
  lane.classList.add("over");
  const box = $(".lanes"),
    r = box.getBoundingClientRect();
  if (e.clientX > r.right - 34) box.scrollLeft += 18;
  else if (e.clientX < r.left + 34) box.scrollLeft -= 18;
});
document.addEventListener("drop", (e) => {
  e.preventDefault();
  let status = e.target.closest("[data-lane]")?.dataset.lane;
  const t = p.tasks.find((x) => x.id === dragId);
  unhighlight();
  if (!t || !status) return;
  if(status.startsWith("custom")) {dropCustom(t,Number(status.slice(6)),e.target);return}
  if(status===t.status){
    const before=e.target.closest(".card")?.dataset.act.split("/")[1];
    if(before!==t.id)commit("order",{project:p.id,id:t.id,before:before||"",rev:db.rev});
    return;
  }
  if (["blocked", "waiting"].includes(status)) taskForm(t.id, status);
  else
    saveTask({
      id: t.id,
      version: t.version,
      status,
      person: t.status === "waiting" ? "" : t.person,
    });
});
