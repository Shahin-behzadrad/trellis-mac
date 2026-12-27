import Foundation

@main
struct UpdateCheck {
  static func main() throws {
    let tag = "https://github.com/Shahin-behzadrad/trellis-mac/releases/tag/"
    precondition(TrellisUpdate.releaseVersion(at: URL(string: tag + "v1.10.0")!) == "1.10.0")
    precondition(TrellisUpdate.releaseVersion(at: URL(string: tag + "v1.10.0-beta")!) == nil)
    precondition(TrellisUpdate.releaseVersion(at: URL(string: "https://example.com/v1.10.0")!) == nil)
    let digest = "sha256:ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    let metadata = """
      {"tag_name":"v1.10.0","draft":false,"prerelease":false,"assets":[
        {"name":"Trellis-1.10.0-arm64.zip","digest":"\(digest)","size":3}]}
      """
    func check(_ input: String, current: String = "1.9.9") throws -> TrellisUpdate? {
      try TrellisUpdate.available(Data(input.utf8), current: current)
    }
    guard let update = try check(metadata),
      try check(metadata, current: "1.10.0") == nil,
      try check(metadata, current: "2.0.0") == nil,
      try check(metadata.replacingOccurrences(of: "false", with: "true")) == nil,
      try check(metadata.replacingOccurrences(of: "arm64", with: "intel")) == nil,
      try check(metadata.replacingOccurrences(of: digest, with: "")) == nil,
      try check(metadata.replacingOccurrences(of: "1.10.0", with: "../app")) == nil
    else { fatalError("Incorrect update selection") }
    try update.verify(Data("abc".utf8))
    do {
      try update.verify(Data("xyz".utf8))
      fatalError("Accepted invalid archive")
    } catch is URLError {}
    let fm = FileManager.default
    let temp = fm.temporaryDirectory.appendingPathComponent(UUID().uuidString)
    defer { try? fm.removeItem(at: temp) }
    let old = temp.appendingPathComponent("Trellis.app")
    let new = temp.appendingPathComponent("Staged.app")
    try fm.createDirectory(at: old, withIntermediateDirectories: true)
    try fm.createDirectory(at: new, withIntermediateDirectories: false)
    try Data().write(to: new.appendingPathComponent("marker"))
    try TrellisUpdate.swap(old, new)
    precondition(fm.fileExists(atPath: old.appendingPathComponent("marker").path))
    try TrellisUpdate.swap(old, new)
    precondition(fm.fileExists(atPath: new.appendingPathComponent("marker").path))
    print("Passed release selection, digest, swap and rollback checks")
  }
}
