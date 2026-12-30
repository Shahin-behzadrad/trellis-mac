import Foundation

@main struct CheckWidget {
  static func main() async throws {
    let dir = Store.folder
    let db = try Data(contentsOf: Store.boards)
    let project = Store.projects.first!
    let sample = project.tasks.first(where: { $0.status == "todo" })!
    try Store.change(project.id, sample.id, sample.version)
    let after = Store.projects.first!.tasks.first!
    precondition(after.id == sample.id && after.status == "progress")
    let backup = try Data(contentsOf: dir.appendingPathComponent("previous.json"))
    precondition(backup == db)
    try Store.change(project.id, sample.id, sample.version)
    precondition(Store.projects.first!.tasks.first!.status == "progress")
    try Store.change(project.id, after.id, after.version)
    precondition(Store.projects.first!.tasks.first!.status == "staging")
    try Store.change(project.id, after.id, after.version + 1)
    precondition(Store.projects.first!.tasks.first!.status == "done")
    let waiting = Store.projects.first!.tasks.first(where: { $0.status == "waiting" })!
    try Store.change(project.id, waiting.id, waiting.version)
    let resumed = Store.projects.first!.tasks.first!
    precondition(resumed.status == "progress" && resumed.person.isEmpty && resumed.reason.isEmpty)
    // An explanation survives a move. Only a reason for waiting or blocked is dropped.
    let review = Store.projects.first!.tasks.first(where: { $0.status == "todo" && !$0.reason.isEmpty })!
    try Store.change(project.id, review.id, review.version)
    precondition(Store.projects.first!.tasks.first!.id == review.id)
    precondition(Store.projects.first!.tasks.first!.reason == review.reason)
    let initial = Store.entry().project!
    let alternate = Store.projects.first { $0.id != initial.id }!
    _ = try await TrellisAction("projects", initial.id).perform()
    precondition(Store.entry().menu == "projects")
    precondition(Store.entry().project?.id == initial.id)
    _ = try await TrellisAction("pick", alternate.id).perform()
    precondition(Store.entry().menu.isEmpty && Store.entry().project?.id == alternate.id)
    _ = try await TrellisAction("statuses", alternate.id).perform()
    precondition(Store.entry().menu == "statuses")
    _ = try await TrellisAction("filter", "waiting").perform()
    precondition(Store.entry().filter == "waiting" && Store.entry().menu.isEmpty)
    var sampleOwners = sample
    sampleOwners.owners = "avery, alex"
    precondition(sampleOwners.owner == "avery + alex")
    sampleOwners.owners = ""
    precondition(sampleOwners.owner == "Unassigned")
    var idea = sample
    idea.backlog = true
    let kanban = Project(id: "k", name: "Kanban", hidden: false, demo: false, tasks: [idea, waiting])
    precondition(kanban.visible.count == 1 && kanban.visible.first?.id == waiting.id)
    var scrum = project
    scrum.mode = "scrum"
    precondition(scrum.visible.isEmpty && scrum.open.isEmpty && scrum.done == 0)
    scrum.sprints = [Project.Sprint(name: "Next", state: "active")]
    precondition(scrum.visible.isEmpty)
    var planned = sample
    planned.sprint = "Next"
    let list = Project(id: "s", name: "Scrum", hidden: false, demo: false, mode: "scrum", sprints: scrum.sprints, tasks: [planned, waiting])
    precondition(list.visible.count == 1 && list.open.first?.id == planned.id)
    print("Widget store, project selection, filters and assignee checks passed")
  }
}
