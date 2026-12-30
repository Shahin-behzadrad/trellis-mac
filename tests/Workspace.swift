import AppKit
import WebKit

final class WorkspaceCheck: NSObject, WKNavigationDelegate, WKScriptMessageHandler {
  var messages = [[String: Any]]()

  func userContentController(
    _ controller: WKUserContentController, didReceive message: WKScriptMessage
  ) {
    messages.append(message.body as! [String: Any])
  }

  func webView(_ view: WKWebView, didFinish navigation: WKNavigation!) {
    let script = #"""
      const check = (v, label) => { if (!v) throw new Error(label); };
      const find = (s) => document.querySelector(s);
      const base = {title:"Fix alert",id:"a",history:[],version:1,archived:false,status:"progress",notes:"Code",date:"",tag:"",priority:"high",person:"",reason:"",cover:""};
      const one = {id:"x",name:"One",color:0,path:"/tmp",tasks:[base]};
      const two = {id:"y",name:"Two",color:1,path:"",tasks:[{...base,id:"b",title:"Other task",pinned:true}]};
      const hidden = {...one,id:"z",hidden:true};
      const data={rev:1,projects:[one,two,hidden]};
      const click=act=>find('[data-act="'+act+'"]').click();
      receive(data,false);
      click("hub/today");
      check(document.querySelectorAll(".agenda").length===2,"Pinned work only appears once on Today");
      for(const theme of ["dark","light"]){
        preferences.theme=theme;
        click("banner");
        const hero=find(".dayhero"), style=getComputedStyle(hero);
        check(style.overflow==="visible" && style.borderRadius==="0px","Compact header must not clip the count or toggle");
        check(style.backgroundColor==="rgba(0, 0, 0, 0)" && style.backgroundImage==="none","Compact header should be transparent");
        const count=find(".dayline:last-child"), toggle=find(".heroactions [data-act=banner]");
        check(count.textContent.startsWith("2 on your list") && count.getBoundingClientRect().left>=hero.getBoundingClientRect().left,"Count inside the header");
        check(toggle.getBoundingClientRect().right<=hero.getBoundingClientRect().right+1,"Landscape control fits in the header");
        click("banner");
        const expanded=getComputedStyle(find(".dayhero"));
        check(parseFloat(expanded.borderRadius)>0 && expanded.overflow==="hidden","Restored rounded landscape");
      }
      preferences.theme="dark";
      render();
      click("jump/y/b");
      check(editing.project==="y","Edit correct project");
      click("plan");
      const steps=find("[name=checklist]");
      steps.value="Test\nBuild";
      steps.dispatchEvent(new Event("input",{bubbles:true}));
      click("step/0");
      check(steps.value.startsWith("- [x] Test"),"Check off step");
      click("snooze/day");
      check(find("[name=remind]").value.endsWith("09:00"),"Snooze");
      click("cancel");
      click("jump/y/b");
      click("restoreDraft");
      check(find("[name=checklist]").value.includes("[x]"),"Restore draft");
      persist(draftKey(), null);
      click("cancel");
      click("work/x/a");
      check(editing.project==="x","Work in correct folder");
      find("[name=mode]").value="tree";
      find("[name=mode]").dispatchEvent(new Event("change",{bubbles:true}));
      check(!find("#branchInput").hidden,"Branch options");
      find("form").requestSubmit();
      receive(data,true);
      click("commands");
      const query=find("#query");
      query.value="is:pinned project:two";
      query.dispatchEvent(new Event("input",{bubbles:true}));
      check(commandItems[0].title==="Other task","Scoped query");
      click("command/0");
      check(editing.project==="y","Open result");
      click("cancel");
      quickCapture("Investigate !high tomorrow");
      find("form").requestSubmit();
      receive(data,true);
      check(hub==="inbox","Inbox destination");
      click("project/x");click("view/list");click("selectRow/a");
      check(find(".bulk"),"Bulk editing");
      click("batch/high");
      receive(data,true);
      click("view/board");click("task/a");
      find("form").requestSubmit();
      receive(data,true);
      click("hub/focus");click("standup");
      check(find("#brief").value.includes("Other task"),"Standup");
      click("cancel");
      const choose = (selector, value) => {
        const field = find(selector);
        field.value = value;
        field.dispatchEvent(new Event("change",{bubbles:true}));
      };
      const dated = (id, created, updated) => ({...base,id,created,updated});
      const issue = {
        ...dated("a","2026-07-01","2026-07-01"),
        remote:{number:42,createdAt:"2026-01-01",updatedAt:"2026-03-01",itemUpdatedAt:"2026-05-01"},
        history:[{by:"GitHub",action:"Imported",at:"2026-07-01"}]
      };
      const local = {...one,tasks:[
        dated("c","2026-02-01","2026-02-01"),
        {...dated("d","2026-04-01","2026-04-01"),status:"done"},
        {...dated("old","2026-09-01","2026-09-01"),archived:true},
        ...["e","f","g"].map(id=>dated(id,"2025-01-01","2025-01-01"))
      ]};
      const shared = {...two,github:{viewer:"sam",options:{progress:"p"}},tasks:[issue]};
      const feed = {rev:2,projects:[local,shared,{...local,hidden:true,id:"h"},{...local,demo:true,id:"demo"}]};
      const ids = () => [...document.querySelectorAll(".updateRow")].map(b=>b.dataset.act).join();
      receive(feed,false);
      click("hub/today");
      choose("#updateSort","updated");
      check(ids()==="jump/y/a,jump/x/d,jump/x/c,jump/x/e,jump/x/f","Five latest including completed tasks");
      check(find(".updateRow").textContent.includes("#42"),"Issue number");
      check(find(".updateRow time").dateTime.startsWith("2026-05-01"),"Board edit beats import time");
      check(document.querySelectorAll(".updateGroup").length===2,"Grouped by project");
      find(".updateRow").click();
      check(editing.project==="y" && editing.t.id==="a","Open from latest updates");
      click("cancel");
      click("moreUpdates");
      check(ids().endsWith("jump/x/g"),"Show older tasks");
      click("lessUpdates");
      choose("#updateSort","created");
      check(ids()==="jump/x/d,jump/x/c,jump/x/e,jump/x/f,jump/y/a","Project and task order by creation");
      check(stored("updateSort",null)==="created","Remember sort");
      choose("#updateProject","y");
      check(ids()==="jump/y/a","Project filter");
      check(find(".updateRow time").dateTime.startsWith("2026-01-01"),"Original GitHub creation");
      choose("#updateSort","updated");
      issue.history.unshift({by:"You",action:"Edited",at:"2026-08-01"});
      receive(feed,false);
      check(find(".updateRow time").dateTime.startsWith("2026-08-01"),"Include local changes after sync");
      click("scope");
      check(!ids().includes("jump/y/") && ids().includes("jump/x/"),"Respect scope and clear stale filter");
      click("scope");
      shared.path="";
      const explained={...base,id:"r",reason:"Built and tested"};
      receive({rev:3,projects:[{...local,tasks:[explained]},shared]},false);
      click("project/x");click("task/r");
      const why=find("[name=reason]");
      choose("[name=status]","done");
      check(why.value==="Built and tested","A move keeps the explanation");
      choose("[name=status]","waiting");
      check(why.value==="","Waiting asks for its own reason");
      choose("[name=status]","done");
      check(why.value==="Built and tested","The explanation returns");
      click("cancel");
      click("project/y");click("settings");
      check(find("[name=shareReasons]").value==="off","Reasons are private by default");
      click("cancel");
      click("hub/today");
      receive({rev:4,projects:[]},false);
      check(find(".updates .blank"),"Empty updates");
      return true;
      """#
    view.callAsyncJavaScript(script, arguments: [:], in: nil, in: .page) { result in
      if case .failure(let error) = result {
        print(error as NSError)
        exit(1)
      }
      let messages = self.messages.filter {
        ["work", "save", "batch", "capture"].contains($0["op"] as? String ?? "")
      }
      precondition(messages.count == 4)
      precondition(messages[0]["mode"] as? String == "tree")
      let capture = messages[1]["task"] as! [String: Any]
      precondition(
        capture["title"] as? String == "Investigate" && capture["priority"] as? String == "high")
      print(
        "Passed Today, latest updates, command search, cross-project editing, checklist, drafts, work, capture, batch and standup"
      )
      exit(0)
    }
  }
}

let app = NSApplication.shared
let test = WorkspaceCheck()
let config = WKWebViewConfiguration()
config.websiteDataStore = .nonPersistent()
config.userContentController.add(test, name: "native")
let view = WKWebView(frame: NSRect(x: 0, y: 0, width: 1400, height: 800), configuration: config)
view.navigationDelegate = test
let page = URL(fileURLWithPath: ProcessInfo.processInfo.environment["QA_PAGE"] ?? "ui/index.html").standardizedFileURL
view.loadFileURL(page, allowingReadAccessTo: page.deletingLastPathComponent())
DispatchQueue.main.asyncAfter(deadline: .now() + 20) {
  print("WebKit test timed out")
  exit(1)
}
app.run()
