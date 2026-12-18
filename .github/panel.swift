import AppKit
import UniformTypeIdentifiers
let app = NSApplication.shared
let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
try FileManager.default.createDirectory(at: root, withIntermediateDirectories: false)
defer { try? FileManager.default.removeItem(at: root) }
let cloud = FileManager.default.url(forUbiquityContainerIdentifier: nil)
print("iCloud container available:", cloud != nil, "No signed-in placeholder fixture")
let panel = NSOpenPanel()
panel.allowedContentTypes = [.mpeg4Movie]
for name in ["one.mp4","two.MP4","three.cut.Mp4"] {
    let file = root.appendingPathComponent(name)
    try Data([0]).write(to:file)
    let values = try file.resourceValues(forKeys:[.contentTypeKey,.isUbiquitousItemKey])
    print(name, values.contentType?.identifier ?? "unknown", values.isUbiquitousItem ?? false)
    precondition(values.contentType?.conforms(to:.mpeg4Movie) == true)
}
panel.canChooseFiles = true
panel.allowsMultipleSelection = true
for folders in [true,false] {
    panel.canChooseDirectories = folders
    print("panel files, folders, multiple",panel.canChooseFiles,panel.canChooseDirectories,panel.allowsMultipleSelection)
    precondition(panel.canChooseFiles && panel.allowsMultipleSelection && panel.canChooseDirectories == folders)
}
