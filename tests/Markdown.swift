import AppKit
import WebKit

// Run from the repository root with xcrun swift tests/Markdown.swift.
final class MarkdownCheck: NSObject, WKNavigationDelegate, WKScriptMessageHandler {
  func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage) {
    // Attachment sessions and read receipts must stay inside this isolated test.
  }

  func webView(_ view: WKWebView, didFinish navigation: WKNavigation!) {
    let script = #"""
      const check = (value, label) => { if (!value) throw new Error(label); };
      const notes = "- [x] **Build**\n- [ ] Review\n  - Verify `checkout`\n\nSee #18.";
      const body = "## Result\n**Passed**\n- `one`\n  - two\n\n> Review\n\n" +
        "~~old~~\n\n| key | value |\n| --- | --- |\n| one | two |\n\n" +
        "```js\nif (a < b) return;\n```\n\n" +
        "[Docs](https://example.com) ![Remote](https://example.com/img.png) " +
        "[bad](javascript:alert(1)) <img src=x onerror=alert(1)> <button data-act='archive'>x</button>";
      const remote = {number:1, url:"https://github.com/example/app/issues/1",
        comments:[{author:{login:"alex"}, body, createdAt:"2026-01-01",updatedAt:"2026-01-01"}]};
      const task = {id:"test", title:"Example", status:"todo", priority:"normal", history:[],
        archived:false, date:"", tag:"", cover:"", reason:"", notes, remote};
      const project = {id:"p", name:"Sample", github:{title:"Example",last:"2026-01-01",
        options:{todo:"a"}}, color:0, tasks:[task]};
      receive({rev:1, projects:[project]},false);
      taskForm("test");
      const thread = document.querySelector(".comment .markdown");
      for (const selector of ["h2","strong","ul ul li","code","pre code","blockquote","s","table td",
        'a[href="https://example.com"]']) check(thread.querySelector(selector),selector);
      check(!thread.querySelector('img,script,button,[onerror],[href^="javascript:"]'),"unsafe markup");
      const preview = document.querySelector("#notesPreview");
      check(!preview.hidden && preview.querySelector(".mdTask.checked"),"default preview");
      check(preview.querySelector('a[href="https://github.com/example/app/issues/18"]'),"issue link");
      check(thread.scrollWidth <= thread.clientWidth,"thread overflow");
      const draft = notes + "\n\n**New draft**";
      document.querySelector('[data-act="notes/write"]').click();
      document.querySelector("#notesEditor").value = draft;
      document.querySelector('[data-act="notes/preview"]').click();
      remote.comments.push({...remote.comments[0], body:"A new **comment**"});
      receive({rev:2, projects:[project]},false);
      check(document.querySelectorAll(".comment").length === 2,"comment refresh");
      check(preview.textContent.includes("New draft"),"preview refresh");
      check(new FormData(document.querySelector(".taskform")).get("notes") === draft,"source round trip");
      return true;
      """#
    view.callAsyncJavaScript(script, arguments: [:], in: nil, in: .page) { result in
      switch result {
      case .failure(let error):
        print(error as NSError)
        exit(1)
      case .success:
        print("Passed WebKit Markdown, link handling, discussion refresh and draft checks")
        exit(0)
      }
    }
  }
}

let app = NSApplication.shared
let test = MarkdownCheck()
let config = WKWebViewConfiguration()
config.userContentController.add(test, name: "native")
let view = WKWebView(frame: NSRect(x: 0, y: 0, width: 850, height: 565), configuration: config)
view.navigationDelegate = test
let page = URL(fileURLWithPath: "ui/index.html").standardizedFileURL
view.loadFileURL(page, allowingReadAccessTo: page.deletingLastPathComponent())
DispatchQueue.main.asyncAfter(deadline: .now() + 20) { print("WebKit test timed out"); exit(1) }
app.run()
