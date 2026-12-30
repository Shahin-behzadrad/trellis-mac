import AppKit
import WebKit

// Exercise WebKit against the actual store in a disposable directory.
final class DeliveryTest: NSObject, WKNavigationDelegate, WKScriptMessageHandler {
  let tmp = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
  let config = WKWebViewConfiguration()
  var view: WKWebView!
  var requests = [[String: Any]]()
  let env = ProcessInfo.processInfo.environment
  func start() throws {
    config.websiteDataStore = .nonPersistent()
    config.userContentController.add(self, name: "native")
    view = WKWebView(
      frame: NSRect(x: 0, y: 0, width: Int(env["QA_WIDTH"] ?? "") ?? 1340, height: 840),
      configuration: config)
    view.navigationDelegate = self
    let page = URL(fileURLWithPath: env["QA_PAGE"] ?? "ui/index.html").standardizedFileURL
    view.loadFileURL(page, allowingReadAccessTo: page.deletingLastPathComponent())
  }
  func userContentController(_ c: WKUserContentController, didReceive message: WKScriptMessage) {
    let v = message.body as! [String: Any]
    if [
      "save", "cycle", "rank", "restoreCard", "savePlan", "project", "workflow", "sprint",
      "iterations",
    ]
    .contains(v["op"] as! String) {
      requests.append(v)
    }
  }
  func invoke(_ cmd: [String: Any]) throws -> [String: Any] {
    let process = Process()
    let input = Pipe()
    let out = Pipe()
    process.executableURL = URL(fileURLWithPath: env["QA_TOOL"] ?? "./trellis").standardizedFileURL
    process.arguments = ["ui"]
    process.environment = env.merging([
      "TRELLIS_DATA": tmp.path, "TRELLIS_PREVIEW": env["QA_PREVIEW"] ?? "1",
    ]) {
      _, new in new
    }
    process.standardInput = input
    process.standardOutput = out
    try process.run()
    input.fileHandleForWriting.write(try JSONSerialization.data(withJSONObject: cmd))
    input.fileHandleForWriting.closeFile()
    let data = out.fileHandleForReading.readDataToEndOfFile()
    process.waitUntilExit()
    let v = try JSONSerialization.jsonObject(with: data) as! [String: Any]
    if let error = v["error"] {
      print(error)
      exit(1)
    }
    return v
  }
  func js(_ script: String, _ args: [String: Any] = [:]) async throws {
    try await withCheckedThrowingContinuation { (continuation: CheckedContinuation<Void, Error>) in
      view.callAsyncJavaScript(
        #"""
          const find=s=>document.querySelector(s),click=k=>{const el=find('[data-act="'+k+'"]');if(!el)throw Error('Missing '+k);el.click()},check=(ok,m)=>{if(!ok)throw Error(m)};
          const item=()=>p.tasks.find(t=>t.sample);
          const switchWorkflow=mode=>{
            const picker=find('#workflow');
            check(picker && !picker.disabled && !modal.open,'Header workflow picker available');
            picker.value=mode;
            check(picker.value===mode,'Available workflow');
            picker.dispatchEvent(new Event('change',{bubbles:true}));
            check(!modal.open && picker.disabled,'Switch directly while saving');
          };
        """# + script, arguments: args, in: nil, in: .page
      ) { result in continuation.resume(with: result.map { _ in () }) }
    }
  }
  func snapshot(_ name: String) async throws {
    if let prefix = env["QA_SHOT"] {
      let image = try await view.takeSnapshot(configuration: nil)
      let png = NSBitmapImageRep(data: image.tiffRepresentation!)!.representation(
        using: .png, properties: [:])!
      try png.write(to: URL(fileURLWithPath: prefix + name + ".png"))
    }
  }
  func sync() async throws {
    if requests.isEmpty {
      print("Expected a save")
      exit(1)
    }
    let v = try invoke(requests.removeFirst())
    try await js("receive(v,true)", ["v": v])
  }
  func webView(_ view: WKWebView, didFinish navigation: WKNavigation!) {
    Task { @MainActor in
      defer { try? FileManager.default.removeItem(at: tmp) }
      do {
        try await js(
          "receive(v,false);if(!v.preview){click('project/'+v.projects[0].id);click('view/delivery')}check(find('.inspector h2').textContent==='Share trips by link','Default selection')",
          ["v": try invoke(["op": "read"])])
        try await snapshot("delivery")
        try await js(
          "click('testBuild/'+item().id);click('revoke/'+item().id);click('cancel');click('feedback/'+item().id);find('form').requestSubmit()"
        )
        try await sync()
        try await js(
          "click('role/dev');check(find('.inspector').innerText.includes('revoked link'),'Missing feedback')"
        )
        try await snapshot("dev")
        try await js("click('verify/'+item().id);find('form').requestSubmit()")
        try await sync()
        try await js(
          "click('role/po');check(item().build==='219','Wrong build');click('checkItem/'+item().id+'/0')"
        )
        try await sync()
        try await js("click('checkItem/'+item().id+'/1')")
        try await sync()
        try await js("click('decision/'+item().id+'/accepted')")
        try await sync()
        try await js(
          "check(item().review==='accepted'&&item().status!=='done','Approval error'); click('decision/'+item().id+'/released')"
        )
        try await sync()
        try await js(
          "check(item().status==='done','Release error');click('view/backlog');check(!find('.workRow'),'Legacy board cards should stay on board');click('new');check(find('[name=placement]').value==='backlog','Placement default');find('[name=title]').value='Kanban idea';find('form').requestSubmit()"
        )
        try await sync()
        try await js(
          "check(find('.teamSide').textContent.includes('Kanban idea'),'Missing idea');click('new');find('[name=title]').value='Other idea';find('form').requestSubmit()"
        )
        try await sync()
        try await js(
          "const first=find('.pickTask');click('lower/'+first.dataset.act.split('/')[1])")
        try await sync()
        try await snapshot("kanban-backlog")
        try await js(
          "click('view/board');check(!find('#content').textContent.includes('Kanban idea') && document.querySelectorAll('.card').length===15,'Unexpected Kanban backlog card');click('view/backlog');const id=p.tasks.find(t=>t.title==='Kanban idea').id;click('inspectTask/'+id);click('promote/'+id)"
        )
        try await sync()
        try await js(
          "check(!find('.teamSide').textContent.includes('Kanban idea'),'Promoted task left in backlog');click('view/board');check(find('#content').textContent.includes('Kanban idea'),'Idea not promoted');const id=p.tasks.find(t=>t.title==='Kanban idea').id;click('task/'+id);find('[name=placement]').value='backlog';find('form').requestSubmit()"
        )
        try await sync()
        try await js(
          "check(!find('#content').textContent.includes('Kanban idea'),'Return to backlog failed');click('view/delivery')"
        )
        try await js(
          "click('cycle');find('[name=columns]').value='Backlog = todo\\nTo do = todo\\nIn review = waiting';find('form').requestSubmit()"
        )
        try await sync()
        try await js(
          "click('view/board');check(document.querySelectorAll('[data-lane]').length===6 && !find('#content').textContent.includes('Kanban idea'),'Custom lanes');click('view/delivery');click('inspectTask/'+item().id);click('task/'+item().id);find('[name=points]').value='7';find('form').requestSubmit()"
        )
        try await sync()
        try await js(
          "check(item().points==='7','Points not saved');click('inspectTab/activity');click('versions/'+item().id);find('form').requestSubmit()"
        )
        try await sync()
        try await js(
          "check(item().points==='5','Restore error');click('inspectTab/overview');click('preferences');find('[name=theme]').value='light';find('form').requestSubmit()"
        )
        try await snapshot("light")
        try await js("click('report'); click('exportPlan');click('savePlan')")
        guard var message = requests.first, message["op"] as? String == "savePlan" else { exit(1) }
        message["op"] = "importPlan"
        let imported = try invoke(message)
        try await js(
          "receive(v,true);check(p.tasks.length===17 && p.tasks.filter(t=>t.backlog).length===2,'Plan import');click('project/'+db.projects[0].id);check(p.previewDemo,'Project selection')",
          ["v": imported])
        requests.removeFirst()
        try await js(
          "check(find('#workflow').value==='kanban' && find('#workflow').options.length===3,'Local workflow choices');click('settings');check(find('[name=mode]').value==='kanban','Project settings available');click('cancel');switchWorkflow('scrum')"
        )
        try await sync()
        try await js(
          """
          check(scrum() && find('#workflow').value==='scrum' && p.sprints.length,'Scrum migration');
          click('view/board');
          check(!find('.card'),'Idle board');
          const plan=find('#content [data-act="view/sprints"]').getBoundingClientRect();
          const backlog=find('#content [data-act="view/backlog"]').getBoundingClientRect();
          check(plan.top===backlog.top && plan.height===backlog.height && backlog.left>=plan.right+8
            && backlog.right<=innerWidth,'Idle board actions must align in one row with a gap');
          """
        )
        try await snapshot("idle-board")
        try await js(
          """
          find('#content [data-act="view/sprints"]').click();
          check(view==='sprints','Plan a sprint opens Sprints');
          click('view/board');
          find('#content [data-act="view/backlog"]').click();
          check(view==='backlog','Backlog opens the backlog');
          click('new');find('[name=title]').value='Unplanned QA';check(find('[name=sprint]').value==='','New backlog assignment');find('form').requestSubmit()
          """
        )
        try await sync()
        try await js(
          "check(find('.teamSide').textContent.includes('Unplanned QA'),'Missing backlog task');click('view/sprints');click('newSprint');find('[name=name]').value='Next';find('[name=capacity]').value='8';find('form').requestSubmit()"
        )
        try await sync()
        try await js("click('startSprint/'+p.sprints[0].id);find('form').requestSubmit()")
        try await sync()
        try await snapshot("sprints")
        try await js("switchWorkflow('kanban')")
        try await sync()
        try await js(
          "check(view==='board' && find('#workflow').value==='kanban','Return to board from Sprints');switchWorkflow('scrum')"
        )
        try await sync()
        try await js("check(activeSprint()?.name===item().sprint,'Active sprint preserved')")
        try await js(
          "click('view/board');check(!find('.laneheader').textContent.includes('Backlog') && find('.card')&&!find('#content').textContent.includes('Unplanned QA'),'Backlog leaked onto board');click('new');check(find('[name=sprint]').value===activeSprint().name,'Board assignment');click('cancel');click('view/backlog');click('inspectTask/'+p.tasks.find(t=>t.title==='Unplanned QA').id);click('scheduleTask/'+p.tasks.find(t=>t.title==='Unplanned QA').id);find('form').requestSubmit()"
        )
        try await sync()
        try await js(
          "click('view/board');check(find('#content').textContent.includes('Unplanned QA'),'Missing on board')"
        )
        try await snapshot("scrumboard")
        try await js(
          "click('view/sprints');click('finishSprint/'+activeSprint().id);find('[name=destination]').value='Next';find('form').requestSubmit()"
        )
        try await sync()
        try await js(
          "check(!activeSprint()&&p.tasks.find(t=>t.title==='Unplanned QA').sprint==='Next'&&item().sprint===p.sprints[0].name,'Incorrect rollover');click('startSprint/'+p.sprints.at(-1).id);find('form').requestSubmit()"
        )
        try await sync()
        try await js("click('finishSprint/'+activeSprint().id);find('form').requestSubmit()")
        try await sync()
        try await js(
          "click('view/backlog');check(find('.teamSide').textContent.includes('Unplanned QA'),'Backlog rollover');switchWorkflow('personal')"
        )
        try await sync()
        try await js(
          "check(view==='board' && find('#workflow').value==='personal' && find('#content').textContent.includes('Unplanned QA')&&!find('[data-act=\"view/sprints\"]'),'Personal board')"
        )
        try await js(
          """
          check(!workflowChoices({github:{}}).personal,'No Personal on linked projects');
          p.mode="scrum"; const t=p.tasks[0]; p.sprints[0].iteration="a";p.sprints[0].githubTitle="First";
          t.sprint=p.sprints[0].name;
          p.iterationSource={label:"Sprint",url:"https://github.com/users/example/projects/1",items:{[t.id]:{base:"a",remote:"",writable:true}}};
          view="sprints";render();check(find(".sprintBlock").innerText.includes("Conflict"),"Missing conflict");
          click("iterationPush/"+t.id);check(modal.open,"No confirmation");click("cancel")
          """)
        precondition(requests.isEmpty)
        try await js("click('iterationPush/'+p.tasks[0].id);find('form').requestSubmit()")
        precondition(
          requests.count == 1 && requests[0]["confirm"] as? String == "publish"
            && requests[0]["direction"] as? String == "push")
        print(
          "Passed build review, revisions, release, ordering, custom columns, theme, Scrum migration, backlog, scheduling, sprint completion, rollover and Personal"
        )
        try? FileManager.default.removeItem(at: tmp)
        exit(0)
      } catch {
        print(error as NSError)
        exit(1)
      }
    }
  }
}
let app = NSApplication.shared
let test = DeliveryTest()
try test.start()
DispatchQueue.main.asyncAfter(deadline: .now() + 45) { exit(1) }
app.run()
