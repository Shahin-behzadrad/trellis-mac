import AppKit
import WebKit

final class Panel: NSPanel {
  override var canBecomeKey: Bool { true }
  override var canBecomeMain: Bool { false }
}
let defaults = UserDefaults.standard
let base = Bundle.main.resourceURL!
let path =
  ProcessInfo.processInfo.environment["TRELLIS_DATA"] ?? NSHomeDirectory()
  + "/Library/Application Support/Trellis"
let file = path + "/boards.json"
final class App: NSObject, NSApplicationDelegate, NSWindowDelegate, WKScriptMessageHandler,
  WKNavigationDelegate
{
  var board: NSWindow!, panel: Panel!, main: WKWebView!, mini: WKWebView!, item: NSStatusItem!
  var last: Date?, settingsStamp: Date?, timer: Timer?, down: NSEvent?
  let attachments = Attachments()
  let queue = DispatchQueue(label: "trellis.store")
  var pinned: Bool { defaults.bool(forKey: "pinned") }
  func applicationDidFinishLaunching(_ note: Notification) {
    NSApp.appearance = NSAppearance(named: .darkAqua)
    buildMenus()
    let screen = NSScreen.main!.visibleFrame
    let w = min(1580, screen.width - 36)
    let h = min(938, screen.height - 52)
    board = NSWindow(
      contentRect: NSRect(x: 0, y: 0, width: w, height: h),
      styleMask: [.titled, .miniaturizable, .closable, .resizable, .fullSizeContentView],
      backing: .buffered, defer: false)
    board.titlebarAppearsTransparent = true
    board.titleVisibility = .hidden
    board.title = "Trellis"
    board.minSize = NSSize(width: 850, height: 565)
    board.backgroundColor = NSColor(calibratedWhite: 0.075, alpha: 1)
    board.center()
    board.setFrameAutosaveName("Trellis Main")
    board.isReleasedWhenClosed = false
    main = web(false)
    board.contentView = main
    panel = Panel(
      contentRect: NSRect(x: screen.maxX - 382, y: screen.maxY - 462, width: 356, height: 434),
      styleMask: [.borderless, .nonactivatingPanel], backing: .buffered, defer: false)
    panel.isReleasedWhenClosed = false
    panel.isFloatingPanel = true
    panel.hidesOnDeactivate = false
    panel.backgroundColor = .clear
    panel.isOpaque = false
    panel.hasShadow = true
    panel.collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary]
    panel.setFrameAutosaveName("Trellis Panel")
    panel.level = pinned ? .floating : .normal
    mini = web(true)
    mini.setValue(false, forKey: "drawsBackground")
    panel.contentView = mini
    _ = NSEvent.addLocalMonitorForEvents(matching: .leftMouseDown) { [weak self] e in
      self?.down = e
      return e
    }
    _ = NSEvent.addLocalMonitorForEvents(matching: .keyDown) { [weak self] e in
      if let self, self.attachments.active, e.window === self.board,
        e.modifierFlags.intersection(.deviceIndependentFlagsMask) == .command,
        e.charactersIgnoringModifiers?.lowercased() == "v", self.attachments.paste()
      {
        return nil
      }
      return e
    }
    timer = Timer.scheduledTimer(withTimeInterval: 1.5, repeats: true) { [weak self] _ in
      guard let s = self else { return }
      let stamp = s.modified(file)
      let settings = s.modified(NSHomeDirectory() + "/.claude/settings.json")
      if stamp != s.last || settings != s.settingsStamp {
        s.last = stamp
        s.settingsStamp = settings
        s.read()
      }
    }
    showMain()
    if !defaults.bool(forKey: "hideMini") { panel.orderFrontRegardless() }
    #if TEST
      smoke()
    #endif
  }
  func modified(_ f: String) -> Date? {
    (try? FileManager.default.attributesOfItem(atPath: f)[.modificationDate]) as? Date
  }
  func web(_ widget: Bool) -> WKWebView {
    let config = WKWebViewConfiguration()
    config.userContentController.add(self, name: "native")
    config.userContentController.addUserScript(
      WKUserScript(
        source: "window.widget=\(widget);window.pinned=\(pinned);", injectionTime: .atDocumentStart,
        forMainFrameOnly: true))
    let view = FileWebView(frame: .zero, configuration: config)
    view.registerForDraggedTypes(view.registeredDraggedTypes + [.fileURL])
    view.underPageBackgroundColor = .clear
    view.navigationDelegate = self
    let page = base.appendingPathComponent("ui/index.html")
    view.loadFileURL(page, allowingReadAccessTo: page.deletingLastPathComponent())
    return view
  }
  func webView(
    _ webView: WKWebView, decidePolicyFor action: WKNavigationAction,
    decisionHandler: @escaping (WKNavigationActionPolicy) -> Void
  ) {
    decisionHandler(
      action.request.url?.isFileURL == true && action.request.url?.lastPathComponent == "index.html"
        ? .allow : .cancel)
  }
  func webViewWebContentProcessDidTerminate(_ webView: WKWebView) { webView.reload() }
  func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) { read() }
  func call(_ v: WKWebView, _ js: String, _ args: [String: Any] = [:]) {
    v.callAsyncJavaScript(js, arguments: args, in: nil, in: .page) { r in
      if case .failure(let err) = r { NSLog("Trellis: %@", err.localizedDescription) }
    }
  }
  func read() { run(["op": "read"], nil) }
  func run(_ msg: [String: Any], _ sender: WKWebView?) {
    queue.async {
      var payload: [String: Any]
      do {
        let p = Process()
        let input = Pipe()
        let output = Pipe()
        p.executableURL = base.appendingPathComponent("trellis")
        p.arguments = ["ui"]
        p.standardInput = input
        p.standardOutput = output
        let data = try JSONSerialization.data(withJSONObject: msg)
        try p.run()
        try input.fileHandleForWriting.write(contentsOf: data)
        try input.fileHandleForWriting.close()
        let result = output.fileHandleForReading.readDataToEndOfFile()
        p.waitUntilExit()
        payload = try JSONSerialization.jsonObject(with: result) as! [String: Any]
      } catch { payload = ["error": error.localizedDescription] }
      let answer = payload
      DispatchQueue.main.async {
        for v in [self.main!, self.mini!]
        where sender == nil || v === sender || answer["error"] == nil {
          self.call(
            v, "if(window.receive) receive(data,mine)", ["data": answer, "mine": sender === v])
        }
      }
    }
  }
  func userContentController(
    _ controller: WKUserContentController, didReceive message: WKScriptMessage
  ) {
    guard let a = message.body as? [String: Any], let op = a["op"] as? String,
      let v = message.webView, message.frameInfo.isMainFrame
    else { return }
    switch op {
    case "save":
      if let request = attachments.resolve(a) {
        run(request, v)
      } else {
        call(v, "receive({error:'Please select the files again.'},true)")
      }
    case "beginFiles": if v === main { attachments.begin(a, app: self) }
    case "endFiles": attachments.clear()
    case "chooseFiles": attachments.choose()
    case "pasteFiles":
      if !attachments.paste() { attachments.alert("Copy a screenshot or file first.") }
    case "preview", "reveal":
      if let id = a["id"] as? String { attachments.show(id, reveal: op == "reveal") }
    case "project", "connection": run(a, v)
    case "showWidget": showMini()
    case "hide": hideMini()
    case "pin":
      defaults.set(!pinned, forKey: "pinned")
      panel.level = pinned ? .floating : .normal
      call(mini, "window.pinned=value;render()", ["value": pinned])
    case "open":
      showMain()
      call(main, "openBoard(info)", ["info": a])
    case "drag":
      if let e = down, e.window === v.window, NSEvent.pressedMouseButtons & 1 == 1 {
        v.window?.performDrag(with: e)
      }
    case "folder":
      let picker = NSOpenPanel()
      picker.canChooseFiles = false
      picker.canChooseDirectories = true
      picker.prompt = "Link project"
      picker.beginSheetModal(for: board) { response in
        if response == .OK, let url = picker.url {
          self.call(v, "picked(path,name)", ["path": url.path, "name": url.lastPathComponent])
        }
      }
    case "files": NSWorkspace.shared.selectFile(file, inFileViewerRootedAtPath: path)
    case "copy":
      if let s = a["text"] as? String {
        NSPasteboard.general.clearContents()
        NSPasteboard.general.setString(s, forType: .string)
      }
    default: break
    }
  }
  @objc func showMain() {
    NSApp.activate(ignoringOtherApps: true)
    board.makeKeyAndOrderFront(nil)
  }
  @objc func showMini() {
    defaults.set(false, forKey: "hideMini")
    panel.orderFrontRegardless()
  }
  @objc func hideMini() {
    defaults.set(true, forKey: "hideMini")
    panel.orderOut(nil)
  }
  @objc func toggleMini() { panel.isVisible ? hideMini() : showMini() }
  @objc func newTask() {
    showMain()
    call(main, "newTask()")
  }
  func applicationWillTerminate(_ notification: Notification) { attachments.clear() }
  func applicationShouldHandleReopen(_ sender: NSApplication, hasVisibleWindows flag: Bool) -> Bool
  {
    showMain()
    return true
  }
  func buildMenus() {
    let menu = NSMenu()
    func submenu(_ title: String) -> NSMenu {
      let m = NSMenu(title: title)
      menu.addItem(withTitle: title, action: nil, keyEquivalent: "").submenu = m
      return m
    }
    func commands(_ m: NSMenu) {
      m.addItem(withTitle: "Open Trellis", action: #selector(showMain), keyEquivalent: "0").target =
        self
      m.addItem(withTitle: "New Task", action: #selector(newTask), keyEquivalent: "n").target = self
      m.addItem(withTitle: "Toggle Widget", action: #selector(toggleMini), keyEquivalent: "j")
        .target = self
      m.addItem(.separator())
    }
    let app = submenu("Trellis")
    app.addItem(
      withTitle: "Hide Trellis", action: #selector(NSApplication.hide(_:)), keyEquivalent: "h")
    app.addItem(
      withTitle: "Quit Trellis", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
    let f = submenu("File")
    commands(f)
    f.addItem(
      withTitle: "Close Window", action: #selector(NSWindow.performClose(_:)), keyEquivalent: "w")
    let edit = submenu("Edit")
    for (t, k, s) in [
      ("Undo", "z", "undo:"), ("Redo", "Z", "redo:"), ("Cut", "x", "cut:"), ("Copy", "c", "copy:"),
      ("Paste", "v", "paste:"), ("Select All", "a", "selectAll:"),
    ] { edit.addItem(withTitle: t, action: Selector(s), keyEquivalent: k) }
    let win = submenu("Window")
    win.addItem(
      withTitle: "Minimize", action: #selector(NSWindow.performMiniaturize(_:)), keyEquivalent: "m")
    win.addItem(withTitle: "Zoom", action: #selector(NSWindow.performZoom(_:)), keyEquivalent: "")
    NSApp.windowsMenu = win
    NSApp.mainMenu = menu
    item = NSStatusBar.system.statusItem(withLength: NSStatusItem.squareLength)
    item.button?.image = NSImage(
      systemSymbolName: "rectangle.split.3x1", accessibilityDescription: "Trellis")
    let popup = NSMenu()
    commands(popup)
    popup.addItem(
      withTitle: "Quit Trellis", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
    item.menu = popup
  }
  #if TEST
    func smoke() {
      DispatchQueue.main.asyncAfter(deadline: .now() + 2) {
        for (name, v) in [("board", self.main!), ("widget", self.mini!)] {
          v.evaluateJavaScript("document.body.innerText.slice(0,200)") { r, e in
            print(name, r ?? "-", e ?? "")
          }
          v.takeSnapshot(with: nil) { img, err in
            if let data = img?.tiffRepresentation, let rep = NSBitmapImageRep(data: data) {
              try? rep.representation(using: .png, properties: [:])?.write(
                to: URL(fileURLWithPath: path + "/" + name + ".png"))
            }
          }
        }
        DispatchQueue.main.asyncAfter(deadline: .now() + 2) { NSApp.terminate(nil) }
      }
    }
  #endif
}
let delegate = App()
let app = NSApplication.shared
app.setActivationPolicy(.regular)
app.delegate = delegate
app.run()
