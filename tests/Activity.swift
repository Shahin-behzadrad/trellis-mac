import AppKit
import WebKit

final class ActivityCheck: NSObject, WKNavigationDelegate, WKScriptMessageHandler {
  var messages = [[String: Any]]()

  func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage) {
    messages.append(message.body as! [String: Any])
  }

  func webView(_ view: WKWebView, didFinish navigation: WKNavigation!) {
    let script = #"""
      const check = (v, label) => { if (!v) throw new Error(label); };
      const find = (s) => document.querySelector(s);
      const event = {id:"1", title:"Review", message:"Edited description",
        at:"2026-12-22T11:00:00Z", unread:true};
      const activity = [
        {...event, parts:[{actor:"@andrew",message:"Edited description"},
                          {actor:"@sam",message:"Todo → Done"}]},
        {...event, id:"2", parts:[{actor:"@sam",message:"Added to board"}]},
        {...event, id:"3", parts:[{actor:"",message:"Updated <img>"}]},
        {...event, id:"4"},
      ];
      const project = {id:"p", name:"Sample", github:{title:"Example",last:"2026-01-01",
        options:{todo:"a"}}, color:0, tasks:[], activity};
      receive({rev:1, projects:[project]},false);
      check(!find(".appUpdate"), "No update when current");
      updateState("1.10.0", false);
      check(find("aside .appUpdate").title.includes("1.10.0"), "Update in sidebar");
      find('[data-act="sidebar"]').click();
      check(find("header .appUpdate"), "Collapsed update");
      find(".appUpdate").click();
      check(find("#root").inert && find(".appUpdate").textContent.includes("Updating"),"Busy state");
      updateState("1.10.0", false, "Retry");
      check(!find("#root").inert && find("#toast").textContent === "Retry", "Failure recovery");
      find('[data-act="activity"]').click();
      check(document.querySelectorAll(".event").length === 4,"All events");
      check(document.querySelectorAll(".sender.unknown").length === 2,"Unknown and older events");
      check(!find(".event img"), "Escaped change");
      const picker = find("#activityActor");
      picker.value = "@andrew";
      picker.dispatchEvent(new Event("change"));
      receive({rev:2, projects:[project]},false);
      check(document.querySelectorAll(".event").length === 1, "Filter survives refresh");
      check(find(".event").innerText.includes("@andrew") && find(".event").innerText.includes("@sam"),
        "Separate senders for combined changes");
      find('[data-act="readAll"]').click();
      return true;
      """#
    view.callAsyncJavaScript(script, arguments: [:], in: nil, in: .page) { result in
      if case .failure(let error) = result { print(error as NSError); exit(1) }
      precondition(self.messages.compactMap { $0["op"] as? String } == ["installUpdate", "seen"])
      precondition(self.messages.last?["ids"] as? [String] == ["1"])
      print("Passed activity, filtered read receipts and update button checks")
      exit(0)
    }
  }
}

let app = NSApplication.shared
let test = ActivityCheck()
let config = WKWebViewConfiguration()
config.userContentController.add(test, name: "native")
let view = WKWebView(frame: NSRect(x: 0, y: 0, width: 1400, height: 800), configuration: config)
view.navigationDelegate = test
let page = URL(fileURLWithPath: "ui/index.html").standardizedFileURL
view.loadFileURL(page, allowingReadAccessTo: page.deletingLastPathComponent())
DispatchQueue.main.asyncAfter(deadline: .now() + 20) { print("WebKit test timed out"); exit(1) }
app.run()
