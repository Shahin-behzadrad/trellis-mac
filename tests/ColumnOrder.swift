import AppKit
import WebKit

// Run from the repository root with: swift tests/ColumnOrder.swift
// Exercise the real WebKit bridge with a fictional board, without opening a window.
final class ColumnOrder: NSObject, WKNavigationDelegate {
  var views: [WKWebView] = []
  var completed = 0

  func start(menu: Bool) {
    let c = WKWebViewConfiguration()
    c.userContentController.addUserScript(WKUserScript(
      source: "window.widget = \(menu)", injectionTime: .atDocumentStart, forMainFrameOnly: true))
    let v = WKWebView(frame: NSRect(x: 0, y: 0, width: 1240, height: 720), configuration: c)
    views.append(v)
    v.navigationDelegate = self
    let page = URL(fileURLWithPath: "ui/index.html").standardizedFileURL
    v.loadFileURL(page, allowingReadAccessTo: page.deletingLastPathComponent())
  }

  func webView(_ view: WKWebView, didFinish navigation: WKNavigation!) {
    let order = ["todo", "progress", "waiting", "done"]
    let ids = Dictionary(uniqueKeysWithValues: order.map { ($0, "id-" + $0) })
    let script = """
      const readOrder = () => Array.from(
        document.querySelectorAll(window.widget ? ".strip button" : "[data-lane]"),
        el => el.dataset.lane || el.dataset.act.split("/")[1]
      );
      let rev = 0;
      function check(github, expected) {
        receive({rev: ++rev, projects: [{id:"demo", name:"Sample", color:0, tasks:[], github}]}, false);
        const actual = readOrder();
        if (actual.join() !== expected.join()) {
          throw Error("Expected " + expected.join() + ", got " + actual.join());
        }
      }
      const shifted = order.slice(1).concat(order[0]);
      for (let i=0; i<order.length; ++i) {
        const keys = order.slice(i).concat(order.slice(0,i));
        const options = Object.fromEntries(keys.map(k => [k, ids[k]]));
        const github = {title:"Sample", last:"2026-01-01", options};
        check(github, order);
        check({...github, statusOrder: order}, order);
        if (i === order.length - 1) check({...github, statusOrder: shifted}, shifted);
      }
      check(null, ["todo","progress","waiting","staging","done","blocked"]);
      return rev;
      """
    view.callAsyncJavaScript(script, arguments: ["order": order, "ids": ids], in: nil, in: .page) {
      result in
      switch result {
      case .failure(let error):
        print(error as NSError)
        exit(1)
      case .success(let count):
        print("Passed \(count ?? 0) renders for \(view === self.views[0] ? "board" : "menu")")
        self.completed += 1
        if self.completed == 2 { exit(0) }
      }
    }
  }
}

let app = NSApplication.shared
let test = ColumnOrder()
test.start(menu: false)
test.start(menu: true)
DispatchQueue.main.asyncAfter(deadline: .now() + 20) { print("WebKit test timed out"); exit(1) }
app.run()
