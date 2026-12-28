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
      updateState("", false, "", "1.5.5");
      const manage = find('.foot [data-act="manage"]');
      check(manage.nextElementSibling.id === "appMenu" && find(".appIdentity .logo") &&
        find(".appIdentity .appVersion").textContent === "1.5.5", "Sidebar identity below Manage projects");
      check(!find("#appMenu").open, "App menu starts closed");
      find("#appIdentity").click();
      check(find("#appMenu").open, "Open the app popover");
      find('[data-act="checkForUpdates"]').focus();
      receive({rev:1, projects:[project]},false);
      check(find("#appMenu").open && document.activeElement.dataset.act === "checkForUpdates",
        "Keep the popover and focus during a board refresh");
      document.dispatchEvent(new KeyboardEvent("keydown", {key:"Escape", bubbles:true}));
      check(!find("#appMenu").open && document.activeElement.id === "appIdentity", "Dismiss and restore focus");
      find("#appIdentity").click();
      find(".sidehead").click();
      check(!find("#appMenu").open, "Dismiss when clicking outside");
      find("#appIdentity").click();
      find('[data-act="checkForUpdates"]').click();
      check(!find("#appMenu").open, "Close the popover when requesting a check");
      check(!find(".appUpdate"), "No update when current");
      updateState("1.10.0", false);
      check(find("aside .appUpdate").title.includes("1.10.0"), "Update in sidebar");
      startUpdate("1.9.9");
      check(!find("#root").inert && find("aside .appUpdate"), "Ignore a superseded update prompt");
      find('[data-act="settings"]').click();
      startUpdate("1.10.0");
      check(!find("#root").inert && find("#modal").open, "Keep the editor open when an update is requested");
      find('#modal [data-act="cancel"]').click();
      startUpdate("1.10.0");
      check(find("#root").inert && find("aside .appUpdate").textContent.includes("Updating"),"Update from the prompt");
      startUpdate("1.10.0");
      updateState("1.10.0", false);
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
      find('#modal [data-act="cancel"]').click();
      find('[data-act="settings"]').click();
      find('[data-act="chooseProjectPicture"]').click();
      check(find('button[type="submit"]').disabled, "Wait for the picture picker");
      const picture = "iVBORw0KGgoAAAANSUhEUgAAAGAAAABgCAYAAADimHc4AAAAO0lEQVR4nO3BMQEAAADCoPVPbQhfoAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAgNcAkGAAAR9NKNUAAAAASUVORK5CYII=";
      projectPicturePicked("old", picture, "");
      check(!find('.picturePreview img'), "Ignore a stale picker result");
      projectPicturePicked(editing.pictureRequest, picture, "");
      check(find('.picturePreview img') && !find('button[type="submit"]').disabled, "Show selected preview");
      find('button[type="submit"]').click();
      receive({rev:3, projects:[{...project,picture}]}, true);
      check(find('nav .mark img') && find('.crumb .mark img'), "Use the saved picture on the board");
      find('[data-act="settings"]').click();
      find('[data-act="removeProjectPicture"]').click();
      check(!find('.picturePreview img'), "Clear the preview on removal");
      find('button[type="submit"]').click();
      receive({rev:4, projects:[project]}, true);
      check(find('.crumb .mark').textContent === "S", "Use the initial after removal");
      return true;
      """#
    view.callAsyncJavaScript(script, arguments: [:], in: nil, in: .page) { result in
      if case .failure(let error) = result { print(error as NSError); exit(1) }
      let messages = self.messages.filter { $0["op"] as? String != "endFiles" }
      precondition(messages.compactMap { $0["op"] as? String } == [
        "checkForUpdates", "installUpdate", "installUpdate", "seen", "chooseProjectPicture", "project", "project",
      ])
      precondition(messages[1...2].allSatisfy { $0["version"] as? String == "1.10.0" })
      precondition(messages[3]["ids"] as? [String] == ["1"])
      precondition((messages[5]["picture"] as? String)?.hasPrefix("iVBORw0") == true)
      precondition(messages[6]["picture"] as? String == "")
      print("Passed sidebar update popover, live update button, project picture, activity and read receipt checks")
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
