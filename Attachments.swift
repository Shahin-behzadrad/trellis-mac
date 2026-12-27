import AppKit
import ImageIO
import Quartz
import WebKit

final class FileWebView: WKWebView {
  var acceptFiles: (([URL]) -> Void)?
  private func hasFiles(_ sender: NSDraggingInfo) -> Bool {
    acceptFiles != nil && sender.draggingPasteboard.availableType(from: [.fileURL]) != nil
  }
  override func draggingEntered(_ sender: NSDraggingInfo) -> NSDragOperation {
    if hasFiles(sender) { return .copy }
    return super.draggingEntered(sender)
  }
  override func draggingUpdated(_ sender: NSDraggingInfo) -> NSDragOperation {
    if hasFiles(sender) { return .copy }
    return super.draggingUpdated(sender)
  }
  override func prepareForDragOperation(_ sender: NSDraggingInfo) -> Bool {
    if hasFiles(sender) { return true }
    return super.prepareForDragOperation(sender)
  }
  override func performDragOperation(_ sender: NSDraggingInfo) -> Bool {
    if hasFiles(sender) {
      let files = Attachments.urls(sender.draggingPasteboard)
      acceptFiles?(files)
      return !files.isEmpty
    }
    return super.performDragOperation(sender)
  }
}

final class Attachments {
  private var available: [String: URL] = [:]
  private var staged = Set<String>()
  private var scratch: URL?
  private var preview: NSWindow?
  private var session = ""
  weak var host: App?
  var active: Bool { !session.isEmpty }

  static func urls(_ board: NSPasteboard) -> [URL] {
    board.readObjects(forClasses: [NSURL.self], options: [.urlReadingFileURLsOnly: true]) as? [URL]
      ?? []
  }

  private static func imageThumbnail(_ url: URL, maxSize: Int) -> CGImage? {
    let options = [
      kCGImageSourceCreateThumbnailFromImageAlways: true,
      kCGImageSourceCreateThumbnailWithTransform: true,
      kCGImageSourceThumbnailMaxPixelSize: maxSize,
    ] as CFDictionary
    guard let source = CGImageSourceCreateWithURL(url as CFURL, nil) else { return nil }
    return CGImageSourceCreateThumbnailAtIndex(source, 0, options)
  }

  static func projectPicture(_ url: URL) -> Data? {
    let size = 96
    guard let image = imageThumbnail(url, maxSize: 512) else { return nil }
    let side = min(image.width, image.height)
    let square = CGRect(x: (image.width - side) / 2, y: (image.height - side) / 2,
                        width: side, height: side)
    guard let cropped = image.cropping(to: square),
      let context = CGContext(
        data: nil, width: size, height: size, bitsPerComponent: 8, bytesPerRow: size * 4,
        space: CGColorSpaceCreateDeviceRGB(), bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)
    else { return nil }
    let bounds = CGRect(x: 0, y: 0, width: size, height: size)
    context.clear(bounds)
    context.interpolationQuality = .high
    context.draw(cropped, in: bounds)
    guard let picture = context.makeImage() else { return nil }
    return NSBitmapImageRep(cgImage: picture).representation(using: .png, properties: [:])
  }

  func clear() {
    (host?.main as? FileWebView)?.acceptFiles = nil
    preview?.close()
    preview = nil
    if let scratch { try? FileManager.default.removeItem(at: scratch) }
    scratch = nil
    available.removeAll()
    staged.removeAll()
    session = ""
  }

  func begin(_ message: [String: Any], app: App) {
    clear()
    host = app
    guard let nonce = message["session"] as? String else { return }
    session = nonce
    (app.main as? FileWebView)?.acceptFiles = { [weak self] files in self?.stage(files) }
    guard let p = message["project"] as? String, let t = message["task"] as? String,
      let list = message["files"] as? [[String: Any]]
    else { return }
    let root = URL(fileURLWithPath: path).appendingPathComponent("attachments")
    for record in list {
      guard let id = record["id"] as? String, let name = record["name"] as? String,
        [p, t, id, name].allSatisfy({ !$0.isEmpty && !$0.contains("/") && $0 != ".." && $0 != "." })
      else { continue }
      let url = [p, t, id, name].reduce(root) { $0.appendingPathComponent($1) }
        .resolvingSymlinksInPath()
      guard url.path.hasPrefix(root.resolvingSymlinksInPath().path + "/") else { continue }
      available[id] = url
      thumbnail(id, url)
    }
  }

  func choose() {
    guard let host, active else { return }
    let panel = NSOpenPanel()
    panel.allowsMultipleSelection = true
    panel.canChooseDirectories = false
    panel.prompt = "Attach files"
    panel.beginSheetModal(for: host.board) { [weak self] result in
      if result == .OK { self?.stage(panel.urls) }
    }
  }

  func alert(_ message: String) {
    if let host { host.call(host.main, "toast(msg)", ["msg": message]) }
  }

  func stage(_ files: [URL]) {
    guard let host, active else { return }
    var added = [[String: Any]]()
    for url in files {
      guard url.isFileURL,
        let info = try? url.resourceValues(forKeys: [.isRegularFileKey, .fileSizeKey]),
        info.isRegularFile == true
      else {
        alert("Choose files, not folders.")
        continue
      }
      let id = UUID().uuidString
      available[id] = url
      staged.insert(id)
      added.append(["id": id, "name": url.lastPathComponent, "bytes": info.fileSize ?? 0])
    }
    host.call(host.main, "stageFiles(token,items)", ["token": session, "items": added])
    for f in added {
      if let id = f["id"] as? String, let url = available[id] { thumbnail(id, url) }
    }
  }

  func resolve(_ data: [String: Any]) -> [String: Any]? {
    var request = data
    guard var task = request["task"] as? [String: Any] else { return nil }
    let tokens = task.removeValue(forKey: "uploads") as? [String] ?? []
    let inputs = tokens.compactMap { staged.contains($0) ? available[$0]?.path : nil }
    guard inputs.count == tokens.count else { return nil }
    task["attach"] = inputs
    request["task"] = task
    return request
  }

  func paste(_ board: NSPasteboard = .general) -> Bool {
    guard active else { return false }
    let files = Self.urls(board)
    if !files.isEmpty {
      stage(files)
      return true
    }
    guard board.availableType(from: [.png, .tiff]) != nil else { return false }
    let png =
      board.data(forType: .png)
      ?? board.data(forType: .tiff).flatMap {
        NSBitmapImageRep(data: $0)?.representation(using: .png, properties: [:])
      }
    guard let png else { return false }
    do {
      if scratch == nil {
        scratch = FileManager.default.temporaryDirectory.appendingPathComponent(
          "Trellis-" + UUID().uuidString)
        try FileManager.default.createDirectory(
          at: scratch!, withIntermediateDirectories: false, attributes: [.posixPermissions: 0o700])
      }
      let file = scratch!.appendingPathComponent(
        "Screenshot-" + UUID().uuidString.prefix(8) + ".png")
      try png.write(to: file, options: .atomic)
      stage([file])
    } catch { alert(error.localizedDescription) }
    return true
  }

  func show(_ id: String, reveal: Bool) {
    guard let url = available[id], FileManager.default.fileExists(atPath: url.path) else {
      alert("The file is missing.")
      return
    }
    if reveal {
      NSWorkspace.shared.activateFileViewerSelecting([url])
      return
    }
    preview?.close()
    let w = NSWindow(
      contentRect: NSRect(x: 0, y: 0, width: 780, height: 560),
      styleMask: [.titled, .closable, .resizable], backing: .buffered, defer: false)
    w.isReleasedWhenClosed = false
    w.title = url.lastPathComponent
    w.center()
    guard let ql = QLPreviewView(frame: w.contentView!.bounds, style: .normal) else { return }
    ql.autostarts = false
    ql.previewItem = url as NSURL
    w.contentView = ql
    preview = w
    w.makeKeyAndOrderFront(nil)
  }

  private func thumbnail(_ id: String, _ url: URL) {
    guard
      ["jpg", "jpeg", "png", "gif", "heic", "webp", "tif", "tiff", "avif"].contains(
        url.pathExtension.lowercased())
    else { return }
    let token = session
    DispatchQueue.global(qos: .utility).async {
      guard let img = Self.imageThumbnail(url, maxSize: 180),
        let data = NSBitmapImageRep(cgImage: img).representation(using: .png, properties: [:])
      else { return }
      DispatchQueue.main.async { [weak self] in
        if let self, self.session == token, let host = self.host {
          host.call(
            host.main, "showThumb(token,key,image)",
            ["token": token, "key": id, "image": data.base64EncodedString()])
        }
      }
    }
  }
}
