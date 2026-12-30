import AppKit
import CryptoKit

struct TrellisUpdate {
  private static let repository = "Shahin-behzadrad/trellis-mac"
  static let pollInterval: TimeInterval = 86400

  private final class StopAtRedirect: NSObject, URLSessionTaskDelegate {
    func urlSession(
      _ session: URLSession, task: URLSessionTask, willPerformHTTPRedirection response: HTTPURLResponse,
      newRequest request: URLRequest, completionHandler: @escaping (URLRequest?) -> Void
    ) { completionHandler(nil) }
  }

  struct RateLimited: Error {
    let retryAfter: Date
  }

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

  private static func stableVersion(_ tag: String) -> String? {
    guard tag.wholeMatch(of: #/v[0-9]+\.[0-9]+\.[0-9]+/#) != nil else { return nil }
    return String(tag.dropFirst())
  }

  static func releaseVersion(at url: URL) -> String? {
    guard url.scheme == "https", url.host == "github.com",
      url.deletingLastPathComponent().path == "/\(repository)/releases/tag"
    else { return nil }
    return stableVersion(url.lastPathComponent)
  }

  static func available(_ data: Data, current: String) throws -> TrellisUpdate? {
    let release = try JSONDecoder().decode(Release.self, from: data)
    guard !release.draft, !release.prerelease,
      let version = stableVersion(release.tag_name)
    else { return nil }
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

  private static func request(to url: URL) -> URLRequest {
    var request = URLRequest(
      url: url, cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: 45)
    request.setValue("Trellis-Mac", forHTTPHeaderField: "User-Agent")
    return request
  }

  private static func checkRateLimit(_ response: HTTPURLResponse) throws {
    guard response.statusCode == 403 || response.statusCode == 429 else { return }
    let wait = response.value(forHTTPHeaderField: "Retry-After").flatMap(TimeInterval.init) ?? 60
    var retryAfter = Date().addingTimeInterval(max(60, wait))
    if response.value(forHTTPHeaderField: "X-RateLimit-Remaining") == "0",
      let reset = response.value(forHTTPHeaderField: "X-RateLimit-Reset").flatMap(TimeInterval.init)
    {
      retryAfter = max(retryAfter, Date(timeIntervalSince1970: reset + 1))
    }
    throw RateLimited(retryAfter: retryAfter)
  }

  private static func fetch(_ url: URL) async throws -> Data {
    let (data, response) = try await URLSession.shared.data(for: request(to: url))
    guard let response = response as? HTTPURLResponse, response.url?.scheme == "https"
    else { throw URLError(.badServerResponse) }
    try checkRateLimit(response)
    guard response.statusCode == 200 else { throw URLError(.badServerResponse) }
    return data
  }

  static func check(
    current: String, known: TrellisUpdate? = nil, manual: Bool = false
  ) async throws -> TrellisUpdate? {
    // Poll the public permalink without loading the release page or using the REST API quota.
    // Share a cache key within each polling window so an older redirect cannot linger.
    let window = Int(Date().timeIntervalSince1970 / pollInterval)
    let check = manual ? UUID().uuidString : String(window)
    let latest = URL(string: "https://github.com/\(repository)/releases/latest?check=\(check)")!
    var probe = request(to: latest)
    probe.httpMethod = "HEAD"
    let (_, reply) = try await URLSession.shared.data(for: probe, delegate: StopAtRedirect())
    guard let response = reply as? HTTPURLResponse else { throw URLError(.badServerResponse) }
    try checkRateLimit(response)
    guard (300...399).contains(response.statusCode),
      let location = response.value(forHTTPHeaderField: "Location"),
      let destination = URL(string: location, relativeTo: latest)?.absoluteURL,
      let version = releaseVersion(at: destination)
    else { throw URLError(.badServerResponse) }
    guard version.compare(current, options: .numeric) == .orderedDescending else { return nil }
    if !manual, known?.version == version { return known }
    let metadata = URL(string: "https://api.github.com/repos/\(repository)/releases/tags/v\(version)")!
    guard let update = try available(await fetch(metadata), current: current), update.version == version
    else { throw URLError(.badServerResponse) }
    return update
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
