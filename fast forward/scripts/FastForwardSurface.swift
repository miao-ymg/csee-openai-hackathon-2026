import AppKit

struct SurfacePreview: Decodable {
    struct Region: Decodable {
        let x: CGFloat
        let y: CGFloat
        let width: CGFloat
        let height: CGFloat
        var text: String?

        var bounds: NSRect { NSRect(x: x, y: y, width: width, height: height) }
    }

    enum Phase: String, Decodable { case preview, writing, verified, clear }

    let phase: Phase
    var viewport: BrowserViewport?
    var source: [Region]?
    var target: Region?
    var ghosts: [Region]?
    var active: Region?

    func frame(in location: (origin: NSPoint, scale: CGFloat)) -> NSRect? {
        guard phase != .clear, let box = (source ?? []).map(\.bounds)
            .reduce(target?.bounds ?? .null, { $0.union($1) }).nonEmpty else { return nil }
        let padded = box.insetBy(dx: -3, dy: -3)
        return NSRect(x: location.origin.x + padded.minX * location.scale,
                      y: location.origin.y - padded.maxY * location.scale,
                      width: padded.width * location.scale,
                      height: padded.height * location.scale)
    }
}

private extension NSRect {
    var nonEmpty: NSRect? { isNull || isEmpty ? nil : self }
}

final class SurfaceCanvas: NSView {
    private let preview: SurfacePreview
    private let origin: NSPoint
    private let scale: CGFloat
    private let indigo = NSColor(srgbRed: 0.30, green: 0.35, blue: 0.66, alpha: 1)
    private let green = NSColor(srgbRed: 0.23, green: 0.48, blue: 0.40, alpha: 1)

    init(frame: NSRect, preview: SurfacePreview, location: (origin: NSPoint, scale: CGFloat)) {
        self.preview = preview
        self.scale = location.scale
        origin = NSPoint(x: location.origin.x - frame.minX, y: frame.maxY - location.origin.y)
        super.init(frame: NSRect(origin: .zero, size: frame.size))
    }

    required init?(coder: NSCoder) { nil }
    override var isFlipped: Bool { true }

    private func local(_ region: SurfacePreview.Region) -> NSRect {
        NSRect(x: origin.x + region.x * scale, y: origin.y + region.y * scale,
               width: region.width * scale, height: region.height * scale)
    }

    private func border(_ rect: NSRect, color: NSColor, fill: CGFloat, dashed: Bool = false) {
        let outline = NSBezierPath(roundedRect: rect.insetBy(dx: 1, dy: 1), xRadius: 4, yRadius: 4)
        color.withAlphaComponent(fill).setFill()
        outline.fill()
        color.setStroke()
        outline.lineWidth = 1.5
        if dashed { outline.setLineDash([5, 4], count: 2, phase: 0) }
        outline.stroke()
    }

    override func draw(_ dirtyRect: NSRect) {
        super.draw(dirtyRect)
        for evidence in preview.source ?? [] {
            border(local(evidence), color: indigo.withAlphaComponent(0.82), fill: 0.07)
        }
        if let target = preview.target {
            let color = preview.phase == .verified ? green : indigo
            border(local(target), color: color.withAlphaComponent(0.80), fill: 0.055, dashed: preview.phase == .preview)
        }
        if let active = preview.active {
            border(local(active), color: indigo, fill: 0.12)
        }
        for cell in preview.ghosts ?? [] {
            guard let text = cell.text else { continue }
            let frame = local(cell)
            let font = NSFont.systemFont(ofSize: 12 * scale)
            let height = font.ascender - font.descender
            NSGraphicsContext.saveGraphicsState()
            NSBezierPath(rect: frame.insetBy(dx: 4 * scale, dy: 0)).addClip()
            (text as NSString).draw(at: NSPoint(x: frame.minX + 6 * scale, y: frame.midY - height / 2),
                                    withAttributes: [.font: font, .foregroundColor: NSColor(srgbRed: 0.42, green: 0.44, blue: 0.51, alpha: 1)])
            NSGraphicsContext.restoreGraphicsState()
        }
    }
}
