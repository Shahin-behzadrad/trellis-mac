import AppKit
import Carbon.HIToolbox
import UserNotifications
import WebKit

/// Keep the material behind WebKit so the board and sidebar share a single focus chain.
final class WorkspaceView: NSVisualEffectView {
  let sidebar: NSView
  init(web: WKWebView, frame: NSRect) {
    if #available(macOS 26, *) {
      let glass = NSGlassEffectView()
      glass.cornerRadius = 21
      glass.contentView = NSView()
      sidebar = glass
    } else {
      let material = NSVisualEffectView()
      material.material = .sidebar
      material.state = .active
      sidebar = material
    }
    super.init(frame: frame)
    blendingMode = .behindWindow
    material = .underWindowBackground
    state = .active
    sidebar.frame = NSRect(x: 8, y: 8, width: 218, height: bounds.height - 16)
    sidebar.autoresizingMask = [.height]
    addSubview(sidebar)
    web.setValue(false, forKey: "drawsBackground")
    web.frame = bounds
    web.autoresizingMask = [.width, .height]
    addSubview(web)
  }
  required init?(coder: NSCoder) { fatalError() }
}

final class QuickKey {
  var key: EventHotKeyRef?
  var handler: EventHandlerRef?
  var activate: (() -> Void)?
  init() {
    var spec = EventTypeSpec(
      eventClass: OSType(kEventClassKeyboard), eventKind: UInt32(kEventHotKeyPressed))
    InstallEventHandler(
      GetApplicationEventTarget(),
      { _, event, context in
        guard let context, let event else { return OSStatus(eventNotHandledErr) }
        var ident = EventHotKeyID()
        GetEventParameter(
          event, EventParamName(kEventParamDirectObject), EventParamType(typeEventHotKeyID),
          nil, MemoryLayout<EventHotKeyID>.size, nil, &ident)
        guard ident.signature == 0x5472_6C73 else { return OSStatus(eventNotHandledErr) }
        Unmanaged<QuickKey>.fromOpaque(context).takeUnretainedValue().activate?()
        return noErr
      }, 1, &spec, Unmanaged.passUnretained(self).toOpaque(), &handler)
  }
  func register(_ shortcut: String) -> Bool {
    if let key { UnregisterEventHotKey(key) }
    key = nil
    if shortcut == "off" { return true }
    let modifiers = shortcut == "control" ? controlKey | optionKey : optionKey | shiftKey
    return RegisterEventHotKey(
      UInt32(kVK_Space), UInt32(modifiers),
      EventHotKeyID(signature: 0x5472_6C73, id: 1), GetApplicationEventTarget(), 0, &key) == noErr
  }
  deinit {
    if let key { UnregisterEventHotKey(key) }
    if let handler { RemoveEventHandler(handler) }
  }
}

extension App {
  @objc func captureTask() {
    showMain()
    if ready { call(main, "quickCapture()") }
  }

  func launchWorkspace(_ plan: [String: String]) {
    guard let folder = plan["folder"], !folder.isEmpty,
      let project = plan["project"], let task = plan["task"]
    else { return }
    let url = URL(fileURLWithPath: folder, isDirectory: true)
    let workspace = NSWorkspace.shared
    if let editor = plan["editor"], !editor.isEmpty {
      if editor == "Finder" {
        workspace.open(url)
      } else if let bundle = [
        "Xcode": "com.apple.dt.Xcode", "Visual Studio Code": "com.microsoft.VSCode",
        "Zed": "dev.zed.Zed", "Cursor": "com.todesktop.230313mzl4w4u92",
      ][editor], let app = workspace.urlForApplication(withBundleIdentifier: bundle) {
        workspace.open([url], withApplicationAt: app, configuration: .init()) { _, error in
          if error != nil {
            DispatchQueue.main.async { self.call(self.main, "toast('Could not open the editor.')") }
          }
        }
      } else {
        call(main, "toast(name + ' is not installed.')", ["name": editor])
      }
    }
    guard let agent = plan["assistant"], !agent.isEmpty else { return }
    let iterm = plan["terminal"] == "iTerm"
    let command = agent == "terminal" ? ["cd", folder] : ["assist", project, task, agent]
    openClaude(project, in: main, command: command, iterm: iterm)
  }
}

final class Reminders {
  private var completed: Set<String>?
  private var previous: [String: [String: String]]?
  func update(_ boards: [[String: Any]], alerts: BoardNotifications) {
    var items = [String: [String: String]]()
    var done = Set<String>()
    var needsDependencyAlerts = false
    for board in boards where board["hidden"] as? Bool != true {
      guard let id = board["id"] as? String, let tasks = board["tasks"] as? [[String: Any]] else {
        continue
      }
      for task in tasks where task["status"] as? String == "done" {
        if let tid = task["id"] as? String { done.insert(id + "/" + tid) }
      }
      for task in tasks
      where task["archived"] as? Bool != true && task["status"] as? String != "done" {
        if let dep = task["depends"] as? String, !dep.isEmpty { needsDependencyAlerts = true }
        if let prior = completed, let dependency = task["depends"] as? String,
          done.contains(id + "/" + dependency), !prior.contains(id + "/" + dependency),
          let tid = task["id"] as? String
        {
          let content = UNMutableNotificationContent()
          content.title = "Dependency completed"
          content.body = task["title"] as? String ?? ""
          content.userInfo = ["id": id, "task": tid]
          content.sound = .default
          alerts.center.add(
            UNNotificationRequest(
              identifier: "dependency-" + id + "-" + tid, content: content, trigger: nil))
        }
        guard let time = task["remind"] as? String, !time.isEmpty, let tid = task["id"] as? String
        else { continue }
        items["follow-" + id + "-" + tid] = [
          "time": time, "id": id, "task": tid,
          "board": board["name"] as? String ?? "", "title": task["title"] as? String ?? "",
        ]
      }
    }
    completed = done
    if needsDependencyAlerts && items.isEmpty { alerts.checkAccess { _ in } }
    guard items != previous else { return }
    previous = items
    let center = alerts.center
    if items.isEmpty {
      schedule(items, center: center)
    } else {
      center.requestAuthorization(options: [.alert, .sound]) { granted, _ in
        DispatchQueue.main.async {
          guard items == self.previous else { return }
          if granted { self.schedule(items, center: center) } else { self.previous = nil }
        }
      }
    }
  }

  private func schedule(_ items: [String: [String: String]], center: UNUserNotificationCenter) {
    let parser = DateFormatter()
    parser.locale = Locale(identifier: "en_US_POSIX")
    parser.dateFormat = "yyyy-MM-dd'T'HH:mm"
    center.getPendingNotificationRequests { requests in
      DispatchQueue.main.async {
        guard items == self.previous else { return }
        let obsolete = requests.map(\.identifier).filter {
          $0.hasPrefix("follow-") && items[$0] == nil
        }
        center.removePendingNotificationRequests(withIdentifiers: obsolete)
        for (key, item) in items.sorted(by: { $0.value["time"]! < $1.value["time"]! }) {
          guard let date = parser.date(from: item["time"]!), date > Date() else {
            center.removePendingNotificationRequests(withIdentifiers: [key])
            continue
          }
          let content = UNMutableNotificationContent()
          content.title = item["board"]!
          content.body = item["title"]!
          content.userInfo = ["id": item["id"]!, "task": item["task"]!]
          content.sound = .default
          let trigger = UNCalendarNotificationTrigger(
            dateMatching: Calendar.current.dateComponents(
              [.year, .month, .day, .hour, .minute], from: date), repeats: false)
          center.add(UNNotificationRequest(identifier: key, content: content, trigger: trigger)) {
            error in
            if let error { NSLog("Trellis reminder: %@", error.localizedDescription) }
          }
        }
      }
    }
  }
}

extension App {
  @objc func captureSelection(
    _ pasteboard: NSPasteboard, userData: String?,
    error: AutoreleasingUnsafeMutablePointer<NSString?>
  ) {
    guard let text = pasteboard.string(forType: .string), !text.isEmpty else { return }
    showMain()
    if ready {
      call(main, "captureSelection(text)", ["text": String(text.prefix(65536))])
    } else {
      serviceText = String(text.prefix(65536))
    }
  }
}
