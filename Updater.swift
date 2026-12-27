import AppKit
import CryptoKit

struct TrellisUpdate {
  private static let repository = "Shahin-behzadrad/trellis-mac"
  private struct Release: Decodable {
    struct Asset: Decodable {
      let name: String
      let digest: String?
      let size: Int
    }
    let tag_name: String
    let prerelease, draft: Bool
    let assets: [Asset]
  }
  let version: String
  let url: URL
  let digest: String
  let size: Int

  static func available(_ data: Data, current: String) throws -> TrellisUpdate? {
    let release = try JSONDecoder().decode(Release.self, from: data)
    guard !release.draft, !release.prerelease,
      release.tag_name.wholeMatch(of: #/v[0-9]+\.[0-9]+\.[0-9]+/#) != nil
    else { return nil }
    let version = String(release.tag_name.dropFirst())
    let name = "Trellis-\(version)-arm64.zip"
    guard version.compare(current, options: .numeric) == .orderedDescending,
      let asset = release.assets.first(where: { $0.name == name }),
      (1...100_000_000).contains(asset.size),
      let digest = asset.digest, digest.wholeMatch(of: #/sha256:[0-9a-f]{64}/#) != nil,
      let url = URL(
        string: "https://github.com/\(repository)/releases/download/v\(version)/\(name)")
    else { return nil }
    return TrellisUpdate(version: version, url: url, digest: digest, size: asset.size)
  }

  private static func fetch(_ url: URL) async throws -> Data {
    var request = URLRequest(
      url: url, cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: 45)
    request.setValue("Trellis-Mac", forHTTPHeaderField: "User-Agent")
    let (data, response) = try await URLSession.shared.data(for: request)
    guard (response as? HTTPURLResponse)?.statusCode == 200,
      response.url?.scheme == "https"
    else { throw URLError(.badServerResponse) }
    return data
  }

  static func check(current: String) async throws -> TrellisUpdate? {
    let latest = URL(string: "https://api.github.com/repos/\(repository)/releases/latest")!
    return try available(await fetch(latest), current: current)
  }

  func verify(_ data: Data) throws {
    let hash = SHA256.hash(data: data).map { String(format: "%02x", $0) }.joined()
    guard data.count == size, "sha256:" + hash == digest else {
      throw URLError(.cannotDecodeContentData)
    }
  }

  private func run(_ tool: String, _ arguments: [String]) throws {
    let process = Process()
    process.executableURL = URL(fileURLWithPath: tool)
    process.arguments = arguments
    try process.run()
    process.waitUntilExit()
    guard process.terminationStatus == 0 else { throw CocoaError(.fileReadCorruptFile) }
  }

  func stage(in folder: URL) async throws -> URL {
    let data = try await Self.fetch(url)
    try verify(data)
    let zip = folder.appendingPathComponent("update.zip")
    try data.write(to: zip)
    try run("/usr/bin/ditto", ["-x", "-k", zip.path, folder.path])
    let app = folder.appendingPathComponent("Trellis.app")
    let info = try Data(contentsOf: app.appendingPathComponent("Contents/Info.plist"))
    guard
      app.resolvingSymlinksInPath().path
        == folder.resolvingSymlinksInPath().appendingPathComponent("Trellis.app").path,
      let plist = try PropertyListSerialization.propertyList(from: info, format: nil)
        as? [String: Any],
      plist["CFBundleIdentifier"] as? String == "local.trellis.mac",
      plist["CFBundleShortVersionString"] as? String == version,
      plist["CFBundleExecutable"] as? String == "Trellis",
      FileManager.default.isExecutableFile(
        atPath: app.appendingPathComponent("Contents/MacOS/Trellis").path)
    else { throw CocoaError(.fileReadCorruptFile) }
    try run("/usr/bin/codesign", ["--verify", "--deep", "--strict", app.path])
    return app
  }

  // Both bundles are on the same volume. Keep the old one until Launch
  // Services confirms that a new instance has actually started.
  static func swap(_ a: URL, _ b: URL) throws {
    guard renamex_np(a.path, b.path, UInt32(RENAME_SWAP)) == 0 else {
      throw POSIXError(POSIXErrorCode(rawValue: errno) ?? .EIO)
    }
  }

  @MainActor
  func install(at app: URL) async throws {
    let fm = FileManager.default
    let folder = app.deletingLastPathComponent().appendingPathComponent(".trellis-\(UUID())")
    try fm.createDirectory(
      at: folder, withIntermediateDirectories: false, attributes: [.posixPermissions: 0o700])
    var cleanup = true
    defer { if cleanup { try? fm.removeItem(at: folder) } }
    let staged = try await stage(in: folder)
    try Self.swap(app, staged)
    do {
      let options = NSWorkspace.OpenConfiguration()
      options.createsNewApplicationInstance = true
      if let store = ProcessInfo.processInfo.environment["TRELLIS_DATA"] {
        options.environment = ["TRELLIS_DATA": store]
      }
      _ = try await NSWorkspace.shared.openApplication(at: app, configuration: options)
    } catch {
      cleanup = false
      try Self.swap(app, staged)
      cleanup = true
      throw error
    }
  }
}
