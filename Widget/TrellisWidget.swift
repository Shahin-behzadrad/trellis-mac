import AppIntents
import AppKit
import Darwin
import SwiftUI
import WidgetKit

struct TaskRow: Decodable, Identifiable {
  let id, title, status, reason, person: String
  var owners: String? = nil
  var backlog: Bool? = nil
  var sprint: String? = nil
  var review: String? = nil
  var pinned: Bool? = nil
  var remind: String? = nil
  var owner: String {
    let names = (owners ?? person).split(separator: ",").map {
      $0.trimmingCharacters(in: .whitespaces)
    }
    return names.isEmpty ? "Unassigned" : names.joined(separator: " + ")
  }
  let archived: Bool
  let version: Int
  var next: (String, String) {
    switch status {
    case "todo": return ("progress", "Start")
    case "progress": return ("staging", "Stage")
    case "staging": return ("done", "Done")
    case "done": return ("todo", "Reopen")
    default: return ("progress", "Resume")
    }
  }
  var tint: Color {
    switch status {
    case "todo": return Color(red: 0.79, green: 0.81, blue: 0.87)
    case "progress": return Color(red: 0.53, green: 0.76, blue: 1)
    case "staging": return .purple
    case "waiting": return .orange
    case "blocked": return .red
    default: return .mint
    }
  }
  var symbol: String {
    switch status {
    case "progress": return "circle.lefthalf.filled"
    case "waiting": return "clock"
    case "staging": return "square.stack"
    case "blocked": return "nosign"
    case "done": return "checkmark.circle.fill"
    default: return "circle"
    }
  }
}
struct Project: Decodable {
  let id, name: String
  let hidden: Bool
  let demo: Bool?
  var picture: String? = nil
  struct GitHub: Decodable { let options: [String: String] }
  var github: GitHub? = nil
  var statuses: [String] {
    Store.filters.filter { $0.isEmpty || github == nil || github?.options[$0] != nil }
  }
  func next(_ t: TaskRow) -> (String, String) {
    statuses.contains(t.next.0) ? t.next : ("done", "Done")
  }
  struct Sprint: Decodable { let name, state: String }
  var mode: String? = nil
  var sprints: [Sprint]? = nil
  let tasks: [TaskRow]
  var visible: [TaskRow] {
    guard mode == "scrum" else { return mode == "personal" ? tasks : tasks.filter { $0.backlog != true } }
    guard let active = sprints?.first(where: { $0.state == "active" }) else { return [] }
    return tasks.filter { $0.sprint == active.name }
  }
  var open: [TaskRow] { visible.filter { !$0.archived && $0.status != "done" } }
  var done: Int { visible.filter { !$0.archived && $0.status == "done" }.count }
}
struct Snapshot: Decodable { let projects: [Project] }
struct Entry: TimelineEntry {
  let date = Date()
  let project: Project?
  let filter: String
  var menu = ""
  var page = 0
  var choices: [Project] = []
  static let sample = Entry(
    project: Project(
      id: "", name: "Trellis", hidden: false, demo: true,
      tasks: [
        TaskRow(
          id: "1", title: "Design the trip journal", status: "progress", reason: "", person: "",
          archived: false, version: 0),
        TaskRow(
          id: "2", title: "Review launch copy", status: "waiting", reason: "", person: "Alex",
          archived: false, version: 0),
        TaskRow(
          id: "3", title: "Share trips by link", status: "staging", reason: "", person: "",
          archived: false, version: 0),
      ]), filter: "")
}
enum Store {
  #if TEST_WIDGET_STORE
    static let folder = URL(fileURLWithPath: CommandLine.arguments[1])
  #else
    static let folder = URL(fileURLWithPath: String(cString: getpwuid(getuid()).pointee.pw_dir))
      .appendingPathComponent("Library/Application Support/Trellis")
  #endif
  #if TEST_WIDGET_STORE
    static let defaults = UserDefaults(suiteName: "TrellisTest-" + UUID().uuidString)!
  #else
    static let defaults = UserDefaults.standard
  #endif
  static let boards = folder.appendingPathComponent("boards.json")
  static let filters = ["", "progress", "waiting", "blocked", "staging", "todo", "done"]
  static let titles = ["Open", "In progress", "Waiting", "Blocked", "On staging", "To do", "Done"]
  static var projects: [Project] {
    guard let data = try? Data(contentsOf: boards),
      let db = try? JSONDecoder().decode(Snapshot.self, from: data)
    else { return [] }
    return db.projects.filter { !$0.hidden }
  }
  static func entry() -> Entry {
    let all = projects
    let current = defaults.string(forKey: "project")
    let p = all.first { $0.id == current } ?? all.first { $0.demo != true } ?? all.first
    let d = Store.defaults
    let filter = d.string(forKey: "filter") ?? ""
    return Entry(
      project: p, filter: p?.statuses.contains(filter) == true ? filter : "",
      menu: d.string(forKey: "menu") ?? "", page: d.integer(forKey: "page"), choices: all)
  }
  static func change(_ project: String, _ task: String, _ version: Int) throws {
    typealias Object = [String: Any]
    let lock = open(folder.appendingPathComponent("lock").path, O_RDWR)
    guard lock >= 0 else { throw CocoaError(.fileWriteUnknown) }
    defer { close(lock) }
    guard flock(lock, LOCK_EX | LOCK_NB) == 0 else { throw CocoaError(.fileLocking) }
    let original = try Data(contentsOf: boards)
    guard var db = try JSONSerialization.jsonObject(with: original) as? Object,
      var all = db["projects"] as? [Object],
      let pi = all.firstIndex(where: {
        $0["id"] as? String == project && $0["hidden"] as? Bool == false
      }),
      var tasks = all[pi]["tasks"] as? [Object],
      let ti = tasks.firstIndex(where: { $0["id"] as? String == task }),
      let rev = db["rev"] as? Int
    else { return }
    var row = tasks[ti]
    let decoded = try JSONDecoder().decode(
      TaskRow.self, from: JSONSerialization.data(withJSONObject: row))
    guard !decoded.archived, decoded.version == version, decoded.review == nil else { return }
    if decoded.backlog == true && all[pi]["mode"] as? String != "personal" { return }
    if all[pi]["mode"] as? String == "scrum" {
      guard let sprints = all[pi]["sprints"] as? [Object],
        let active = sprints.first(where: { $0["state"] as? String == "active" }),
        let name = active["name"] as? String, decoded.sprint == name else { return }
    }
    let stamp = ISO8601DateFormatter().string(from: Date())
    let github = all[pi]["github"] as? Object
    let options = github?["options"] as? [String: String]
    let status = options != nil && options?[decoded.next.0] == nil ? "done" : decoded.next.0
    guard options == nil || options?[status] != nil else { return }
    let reason = "Moved from the desktop widget"
    var history = row["history"] as? [Object] ?? []
    let person = decoded.owners ?? (decoded.status == "waiting" ? "" : decoded.person)
    history.insert(
      [
        "at": stamp, "by": "Widget", "action": "Moved", "reason": reason, "status": status,
        "person": person,
      ], at: 0)
    if status == "done" {
      for key in ["pinned","snooze","remind","started"] { row.removeValue(forKey:key) }
      if let cadence=row["repeat"] as? String, ["daily","weekly","monthly"].contains(cadence),
         github == nil, row["repeated"] == nil {
        let calendar=Calendar(identifier:.gregorian)
        let formatter=DateFormatter()
        formatter.locale=Locale(identifier:"en_US_POSIX")
        formatter.dateFormat="yyyy-MM-dd"
        let base=max(Date(),formatter.date(from:row["date"] as? String ?? "") ?? Date())
        if let next=calendar.date(byAdding:cadence=="monthly" ? .month : .day,value:cadence=="weekly" ? 7 : 1,to:base) {
          let key=String(UUID().uuidString.lowercased().replacingOccurrences(of:"-",with:"").prefix(10))
          var copy=row.filter { ["title","notes","tag","priority","cover","repeat","person"].contains($0.key) }
          copy["checklist"]=(row["checklist"] as? String ?? "").replacingOccurrences(of:"(?im)^- \\[x\\]",with:"- [ ]",options:.regularExpression)
          copy["id"]=key
          copy["created"]=stamp
          copy["updated"]=stamp
          copy["version"]=1
          copy["status"]="todo"
          copy["reason"]=""
          copy["archived"]=false
          copy["date"]=formatter.string(from:next)
          copy["history"]=[["at":stamp,"by":"Repeat","action":"Created","reason":"","status":"todo","person":person]]
          tasks.append(copy)
          row["repeated"]=key
        }
      }
    }
    row.removeValue(forKey: "lane")
    row["status"] = status
    row["version"] = version + 1
    row["updated"] = stamp
    row["history"] = history
    if ["waiting", "blocked"].contains(decoded.status) { row["reason"] = "" }
    row["person"] = person
    tasks.remove(at: ti)
    tasks.insert(row, at: 0)
    all[pi]["tasks"] = tasks
    db["projects"] = all
    db["rev"] = rev + 1
    let data = try JSONSerialization.data(
      withJSONObject: db, options: [.prettyPrinted, .withoutEscapingSlashes])
    try original.write(to: folder.appendingPathComponent("previous.json"), options: .atomic)
    try data.write(to: boards, options: .atomic)
  }
}
struct TrellisAction: AppIntent {
  static var title: LocalizedStringResource = "Update Trellis widget"
  static var isDiscoverable: Bool { false }
  @Parameter(title: "Action") var action: String
  @Parameter(title: "Project") var project: String
  @Parameter(title: "Task") var task: String
  @Parameter(title: "Version") var version: Int
  init() {}
  init(_ action: String, _ project: String, row: TaskRow? = nil) {
    self.action = action
    self.project = project
    task = row?.id ?? "none"
    version = row?.version ?? 0
  }
  func perform() async throws -> some IntentResult {
    let d = Store.defaults
    switch action {
    case "projects", "statuses":
      d.set(d.string(forKey: "menu") == action ? "" : action, forKey: "menu")
      d.set(0, forKey: "page")
    case "pick":
      if Store.projects.contains(where: { $0.id == project }) {
        d.set(project, forKey: "project")
        d.removeObject(forKey: "filter")
      }
      d.removeObject(forKey: "menu")
      d.set(0, forKey: "page")
    case "filter":
      d.set(project == "open" ? "" : project, forKey: "filter")
      d.removeObject(forKey: "menu")
      d.set(0, forKey: "page")
    case "page":
      d.set(Int(project) ?? 0, forKey: "page")
    case "close":
      d.removeObject(forKey: "menu")
      d.set(0, forKey: "page")
    case "move": try Store.change(project, task, version)
    default: break
    }
    #if !TEST_WIDGET_STORE
      WidgetCenter.shared.reloadTimelines(ofKind: "TrellisBoard")
    #endif
    return .result()
  }
}
struct Provider: TimelineProvider {
  func placeholder(in context: Context) -> Entry { .sample }
  func getSnapshot(in context: Context, completion: @escaping (Entry) -> Void) {
    completion(context.isPreview ? .sample : Store.entry())
  }
  func getTimeline(in context: Context, completion: @escaping (Timeline<Entry>) -> Void) {
    completion(Timeline(entries: [Store.entry()], policy: .after(Date().addingTimeInterval(900))))
  }
}
struct BoardWidget: View {
  @Environment(\.widgetFamily) var family
  let entry: Entry
  func link(_ p: Project, _ id: String = "") -> URL {
    URL(string: "trellis-board://open/" + p.id + "/" + id)!
  }
  var large: Bool { family == .systemLarge }
  var accent: Color { Color(red: 0.76, green: 0.71, blue: 1) }
  @ViewBuilder func projectPicture(_ p: Project, size: CGFloat) -> some View {
    if let picture = p.picture, let data = Data(base64Encoded: picture),
      let image = NSImage(data: data)
    {
      Image(nsImage: image).resizable().scaledToFill()
        .frame(width: size, height: size).clipShape(RoundedRectangle(cornerRadius: 4))
        .accessibilityHidden(true)
    }
  }
  func statusName(_ key: String) -> String { Store.titles[Store.filters.firstIndex(of: key) ?? 0] }
  @ViewBuilder func pageControls(_ page: Int, _ pages: Int) -> some View {
    if pages > 1 {
      HStack(spacing: 6) {
        Button(intent: TrellisAction("page", String((page + pages - 1) % pages))) {
          Image(systemName: "chevron.left").frame(width: 19, height: 17)
        }.buttonStyle(.plain)
        Text("\(page+1)/\(pages)").monospacedDigit().foregroundStyle(.secondary)
        Button(intent: TrellisAction("page", String((page + 1) % pages))) {
          Image(systemName: "chevron.right").frame(width: 19, height: 17)
        }.buttonStyle(.plain)
      }.font(.system(size: 11, weight: .medium))
    }
  }
  @ViewBuilder func choices(_ p: Project) -> some View {
    let projects = entry.menu == "projects"
    let keys = projects ? entry.choices.map { $0.id } : p.statuses
    let count = large ? 7 : 3
    let pages = max(1, (keys.count + count - 1) / count)
    let page = min(entry.page, pages - 1)
    HStack {
      Text(projects ? "Choose project" : "Filter by status").font(.system(size: 14, weight: .bold))
      Spacer()
      pageControls(page, pages)
      Button(intent: TrellisAction("close", p.id)) {
        Image(systemName: "xmark.circle.fill").font(.system(size: 17)).foregroundStyle(.secondary)
      }.buttonStyle(.plain)
    }
    ForEach(Array(keys.dropFirst(page * count).prefix(count)), id: \.self) { key in
      let x = entry.choices.first { $0.id == key }
      let selected = projects ? p.id == key : key == entry.filter
      let total =
        projects
        ? (x?.open.count ?? 0)
        : (key.isEmpty ? p.open.count : p.visible.filter { !$0.archived && $0.status == key }.count)
      Button(intent: TrellisAction(projects ? "pick" : "filter", key.isEmpty ? "open" : key)) {
        HStack(spacing: 8) {
          Image(systemName: selected ? "checkmark.circle.fill" : "circle").foregroundStyle(
            selected ? accent : Color.secondary)
          if let x { projectPicture(x, size: 19) }
          Text(x?.name ?? statusName(key)).lineLimit(1)
          Spacer()
          Text(String(total)).foregroundStyle(.secondary).monospacedDigit()
        }.font(.system(size: 13, weight: .medium)).padding(.horizontal, 9).frame(
          height: large ? 33 : 28
        ).background(
          selected ? accent.opacity(0.16) : Color.primary.opacity(0.045),
          in: RoundedRectangle(cornerRadius: 8))
      }.buttonStyle(.plain)
    }
  }
  @ViewBuilder func rows(_ p: Project) -> some View {
    let key = entry.filter
    let filtered =
      key.isEmpty
      ? p.open.sorted {
        (Store.filters.firstIndex(of: $0.status) ?? 6)
          < (Store.filters.firstIndex(of: $1.status) ?? 6)
      } : p.visible.filter { !$0.archived && $0.status == key }
    let count = large ? 5 : 2
    let pages = max(1, (filtered.count + count - 1) / count)
    let page = min(entry.page, pages - 1)
    HStack(spacing: 6) {
      Button(intent: TrellisAction("projects", p.id)) {
        HStack(spacing: 5) {
          if p.picture != nil { projectPicture(p, size: 22) }
          else { Image(systemName: "rectangle.split.3x1.fill").foregroundStyle(accent) }
          Text(p.name).font(.system(size: 16, weight: .bold, design: .rounded)).lineLimit(1)
          Image(systemName: "chevron.down").font(.system(size: 11, weight: .semibold))
            .foregroundStyle(accent)
        }
      }.buttonStyle(.plain)
      Spacer(minLength: 0)
      Text("\(p.done)/\(p.done+p.open.count) done").font(.system(size: 11, weight: .medium))
        .foregroundStyle(.secondary)
      Link(destination: link(p, "new")) {
        Image(systemName: "plus.circle.fill").font(.system(size: 19)).foregroundStyle(accent)
      }
    }
    HStack {
      Button(intent: TrellisAction("statuses", p.id)) {
        HStack(spacing: 5) {
          Image(systemName: "line.3.horizontal.decrease")
          Text(statusName(key) + " · " + String(filtered.count))
          Image(systemName: "chevron.down").font(.system(size: 9))
        }
        .font(.system(size: 11, weight: .semibold)).foregroundStyle(accent)
      }.buttonStyle(.plain)
      Spacer()
      pageControls(page, pages)
    }
    if filtered.isEmpty {
      Spacer()
      Text("No tasks here").font(.callout).foregroundStyle(.secondary)
    }
    ForEach(Array(filtered.dropFirst(count * page).prefix(count))) { row in
      Divider()
      HStack(spacing: 6) {
        Link(destination: link(p, row.id)) {
          VStack(alignment: .leading, spacing: 3) {
            HStack(spacing:4) {
              if row.pinned == true { Image(systemName:"pin.fill").foregroundStyle(accent) }
              if !(row.remind ?? "").isEmpty { Image(systemName:"bell").foregroundStyle(accent) }
              Text(row.title).lineLimit(1)
            }.font(.system(size: 13, weight: .semibold))
            HStack(spacing: 4) {
              Image(systemName: row.symbol).foregroundStyle(row.tint)
              Text(statusName(row.status)).fixedSize().foregroundStyle(row.tint)
              Text("·").foregroundStyle(.secondary)
              Image(systemName: "person.crop.circle.fill").foregroundStyle(.white.opacity(0.72))
              Text(row.owner).foregroundStyle(.white.opacity(0.92)).lineLimit(1)
                .minimumScaleFactor(0.80)
            }.font(.system(size: 11, weight: .medium))
          }.frame(maxWidth: .infinity, alignment: .leading)
        }
        if row.review != nil {
          Link("Review", destination: link(p, row.id)).foregroundStyle(accent)
        } else {
          Button(intent: TrellisAction("move", p.id, row: row)) {
            Text(p.next(row).1).font(.system(size: 11, weight: .semibold)).padding(.horizontal, 9)
              .padding(.vertical, 6).background(accent.opacity(0.13), in: Capsule()).foregroundStyle(
                accent)
          }.buttonStyle(.plain)
        }
      }.frame(height: large ? 38 : 32)
    }
  }
  var body: some View {
    VStack(alignment: .leading, spacing: large ? 7 : 4) {
      if let p = entry.project {
        if entry.menu.isEmpty { rows(p) } else { choices(p) }
        Spacer(minLength: 0)
      } else {
        Label("Trellis", systemImage: "rectangle.split.3x1")
        Text("Open Trellis to set up a project.").font(.callout)
      }
    }.containerBackground(for: .widget) { Color(red: 0.095, green: 0.095, blue: 0.12) }
      .environment(\.colorScheme, .dark)
  }
}

#if !TEST_WIDGET_STORE
  @main struct TrellisWidget: Widget {
    var body: some WidgetConfiguration {
      StaticConfiguration(kind: "TrellisBoard", provider: Provider()) { entry in
        BoardWidget(entry: entry)
      }
      .configurationDisplayName("Trellis").description(
        "Switch projects, filter work and move tasks from your desktop."
      ).supportedFamilies([.systemMedium, .systemLarge])
    }
  }

#endif
