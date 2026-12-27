import AppKit
import UserNotifications

final class BoardNotifications: NSObject, UNUserNotificationCenterDelegate {
  let center = UNUserNotificationCenter.current()
  var open: (([String: Any]) -> Void)?
  private var requested = false
  private var checking = false

  func checkAccess(_ update: @escaping (String) -> Void) {
    guard !checking else { return }
    checking = true
    center.getNotificationSettings { settings in
      DispatchQueue.main.async {
        self.checking = false
        if settings.authorizationStatus == .notDetermined && !self.requested {
          self.requested = true
          self.center.requestAuthorization(options: [.alert, .sound]) { _, error in
            if let error { NSLog("Trellis alerts: %@", error.localizedDescription) }
            DispatchQueue.main.async { self.checkAccess(update) }
          }
        } else {
          let allowed = settings.authorizationStatus == .authorized
          update(allowed && settings.alertSetting == .enabled ? "on" : "off")
        }
      }
    }
  }

  func deliver(_ events: [[String: Any]], completion: @escaping () -> Void = {}) {
    let group = DispatchGroup()
    for (project, batch) in Dictionary(grouping: events, by: { $0["project"] as? String ?? "" }) {
      // A bulk update should produce one banner. All entries remain in Activity.
      let digest = batch.count > 3
      for event in batch.prefix(digest ? 1 : batch.count) {
        guard let id = event["id"] as? String, let board = event["board"] as? String else { continue }
        let content = UNMutableNotificationContent()
        content.title = board + " · GitHub"
        content.threadIdentifier = project
        content.sound = .default
        content.userInfo = ["id": project, "activity": true]
        if digest {
          let names = Set(batch.flatMap { event in
            (event["parts"] as? [[String: String]] ?? []).compactMap { $0["actor"] }
          }).subtracting([""]).sorted()
          content.subtitle = names.joined(separator: ", ")
          content.body = "\(batch.count) updates on the board"
        } else {
          content.subtitle = event["title"] as? String ?? ""
          if let parts = event["parts"] as? [[String: String]] {
            content.body = parts.map { part in
              let actor = part["actor"] ?? ""
              return (actor.isEmpty ? "User unavailable" : actor) + " · " + (part["message"] ?? "")
            }.joined(separator: "\n")
          } else {
            content.body = event["message"] as? String ?? ""
          }
          if let task = event["task"] as? String, !task.isEmpty {
            content.userInfo = ["id": project, "task": task]
          }
        }
        let request = UNNotificationRequest(identifier: "trellis-" + id, content: content, trigger: nil)
        group.enter()
        center.add(request) { error in
          if let error { NSLog("Trellis alerts: %@", error.localizedDescription) }
          group.leave()
        }
      }
    }
    group.notify(queue: .main, execute: completion)
  }

  func userNotificationCenter(
    _ center: UNUserNotificationCenter, willPresent notification: UNNotification,
    withCompletionHandler completion: @escaping (UNNotificationPresentationOptions) -> Void
  ) {
    completion([.banner, .list, .sound])
  }

  func userNotificationCenter(
    _ center: UNUserNotificationCenter, didReceive response: UNNotificationResponse,
    withCompletionHandler completion: @escaping () -> Void
  ) {
    let info = response.notification.request.content.userInfo
    DispatchQueue.main.async {
      defer { completion() }
      guard response.actionIdentifier == UNNotificationDefaultActionIdentifier,
            let action = info as? [String: Any] else { return }
      self.open?(action)
    }
  }

  static func background() -> Never {
    _ = NSApplication.shared.setActivationPolicy(.accessory)
    guard let events = try? JSONSerialization.jsonObject(
      with: FileHandle.standardInput.readDataToEndOfFile()) as? [[String: Any]] else { exit(1) }
    BoardNotifications().deliver(events) { exit(0) }
    RunLoop.main.run()
    exit(1)
  }
}
