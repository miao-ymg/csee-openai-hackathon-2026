import AppKit
import PDFKit

enum CommissionPDF {
    static func read(path: String) throws -> Data {
        guard let document = PDFDocument(url: URL(fileURLWithPath: path)), !document.isLocked else {
            throw CocoaError(.fileReadCorruptFile)
        }
        let pages: [[String: Any]] = try (0..<document.pageCount).map { index in
            guard let page = document.page(at: index) else { throw CocoaError(.fileReadCorruptFile) }
            let bounds = page.bounds(for: .cropBox)
            let image = page.thumbnail(of: CGSize(width: 1050, height: 1050 * bounds.height / bounds.width), for: .cropBox)
            guard let tiff = image.tiffRepresentation, let bitmap = NSBitmapImageRep(data: tiff),
                  let png = bitmap.representation(using: .png, properties: [:]) else {
                throw CocoaError(.fileReadCorruptFile)
            }
            var lines: [[String: Any]] = []
            let text = (page.string ?? "") as NSString
            text.enumerateSubstrings(in: NSRange(location: 0, length: text.length), options: .byLines) { line, range, _, _ in
                guard let line else { return }
                var item: [String: Any] = ["text": line, "page": index + 1]
                if page.rotation == 0, let selection = page.selection(for: range) {
                    let rect = selection.bounds(for: page).intersection(bounds)
                    if !rect.isEmpty {
                        item["bounds"] = [(rect.minX - bounds.minX) / bounds.width, (bounds.maxY - rect.maxY) / bounds.height,
                                          rect.width / bounds.width, rect.height / bounds.height]
                    }
                }
                lines.append(item)
            }
            return ["number": index + 1, "image": png.base64EncodedString(), "lines": lines]
        }
        return try JSONSerialization.data(withJSONObject: ["pages": pages])
    }
}
