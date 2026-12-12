import AppKit

enum MarbleColors {
    static let cobalt = NSColor(srgbRed: 0.22, green: 0.31, blue: 0.67, alpha: 1)
    static let indigo = NSColor(srgbRed: 0.12, green: 0.20, blue: 0.57, alpha: 1)
    static let coral = NSColor(srgbRed: 1, green: 0.50, blue: 0.34, alpha: 1)
    static let periwinkle = NSColor(srgbRed: 0.77, green: 0.84, blue: 1, alpha: 1)
}

@MainActor
enum MarbleField {
    private static let started = ProcessInfo.processInfo.systemUptime
    private static let coral = gradient(MarbleColors.coral)
    private static let indigo = gradient(MarbleColors.indigo)
    private static let periwinkle = gradient(MarbleColors.periwinkle.withAlphaComponent(0.95))
    private static let highlight = gradient(.white.withAlphaComponent(0.83))

    static var time: TimeInterval {
        Motion.reduced ? 0 : ProcessInfo.processInfo.systemUptime - started
    }

    private static func gradient(_ color: NSColor) -> NSGradient? {
        NSGradient(starting: color, ending: color.withAlphaComponent(0))
    }

    static func draw(in bounds: CGRect, time: TimeInterval, mirrored: Bool = false) {
        guard let context = NSGraphicsContext.current?.cgContext, !bounds.isEmpty else { return }
        MarbleColors.cobalt.setFill()
        bounds.fill()

        let phase = time * 0.9
        // Keep the pools from stretching across the full width of a wide panel.
        let poolWidth = min(bounds.width, sqrt(bounds.width * bounds.height * 3))
        func pool(_ gradient: NSGradient?, x: CGFloat, y: CGFloat, radius: CGFloat) {
            context.saveGState()
            context.translateBy(x: bounds.minX + (mirrored ? 1 - x : x) * bounds.width,
                                y: bounds.minY + y * bounds.height)
            context.scaleBy(x: poolWidth, y: bounds.height)
            gradient?.draw(fromCenter: .zero, radius: 0, toCenter: .zero, radius: radius, options: [])
            context.restoreGState()
        }

        pool(coral, x: 0.27 + 0.11 * sin(phase), y: 0.80 + 0.08 * cos(phase), radius: 0.65)
        pool(indigo, x: 0.75 + 0.10 * cos(phase * 0.82), y: 0.65, radius: 0.56)
        pool(periwinkle, x: 0.37 + 0.14 * sin(phase * 0.82 + 0.5), y: 0.29, radius: 0.55)
        pool(highlight, x: 0.28, y: 0.11, radius: 0.43)
    }
}

enum OrbMode: String, CaseIterable, Decodable {
    case idle, pointer, scroll, inspect, typing, handoff

    static let pointerTip = CGPoint(x: 0.21, y: 0.12)

    fileprivate var contour: [CGPoint] {
        switch self {
        case .idle, .handoff: return Self.circle
        case .pointer:
            return Self.rounded([Self.pointerTip, CGPoint(x: 0.27, y: 0.86), CGPoint(x: 0.43, y: 0.65),
                                 CGPoint(x: 0.58, y: 0.88), CGPoint(x: 0.70, y: 0.80), CGPoint(x: 0.55, y: 0.57),
                                 CGPoint(x: 0.82, y: 0.55)], radius: 0.024)
        case .scroll:
            return Self.rounded([(0.32, 0.06), (0.68, 0.06), (0.68, 0.94), (0.32, 0.94)], radius: 0.18)
        case .inspect:
            return Self.rounded([(0.14, 0.14), (0.86, 0.14), (0.86, 0.86), (0.14, 0.86)], radius: 0.15)
        case .typing:
            return Self.rounded([(0.27, 0.10), (0.73, 0.10), (0.73, 0.26), (0.58, 0.26), (0.58, 0.74),
                                 (0.73, 0.74), (0.73, 0.90), (0.27, 0.90), (0.27, 0.74), (0.42, 0.74),
                                 (0.42, 0.26), (0.27, 0.26)], radius: 0.045)
        }
    }

    private static let circle: [CGPoint] = (0..<96).map { index in
        let angle = CGFloat(index) * 2 * .pi / 96
        return CGPoint(x: 0.5 + 0.44 * cos(angle), y: 0.5 + 0.44 * sin(angle))
    }

    private static func rounded(_ vertices: [(CGFloat, CGFloat)], radius: CGFloat) -> [CGPoint] {
        rounded(vertices.map { CGPoint(x: $0.0, y: $0.1) }, radius: radius)
    }

    private static func rounded(_ vertices: [CGPoint], radius: CGFloat) -> [CGPoint] {
        vertices.indices.flatMap { index in
            let vertex = vertices[index]
            let previous = vertices[(index + vertices.count - 1) % vertices.count]
            let next = vertices[(index + 1) % vertices.count]
            func trim(toward neighbor: CGPoint) -> CGPoint {
                let edgeLength = hypot(vertex.x - neighbor.x, vertex.y - neighbor.y)
                return mix(vertex, neighbor, at: min(0.5, radius / edgeLength))
            }
            let start = trim(toward: previous)
            let end = trim(toward: next)
            return (0...8).map { sample in
                let t = CGFloat(sample) / 8
                return mix(mix(start, vertex, at: t), mix(vertex, end, at: t), at: t)
            }
        }
    }
}

private func mix(_ a: CGPoint, _ b: CGPoint, at fraction: CGFloat) -> CGPoint {
    CGPoint(x: a.x + (b.x - a.x) * fraction, y: a.y + (b.y - a.y) * fraction)
}

struct OrbFrame {
    private static let sampleCount = 128
    private let outline: [CGPoint]
    private let symbols: [OrbMode: CGFloat]

    init(_ mode: OrbMode) {
        outline = Self.sample(mode.contour)
        symbols = [mode: 1]
    }

    private init(outline: [CGPoint], symbols: [OrbMode: CGFloat]) {
        self.outline = outline
        self.symbols = symbols
    }

    private static func sample(_ vertices: [CGPoint]) -> [CGPoint] {
        let pairs = zip(vertices, Array(vertices.dropFirst()) + [vertices[0]])
        let area = pairs.reduce(CGFloat.zero) { $0 + $1.0.x * $1.1.y - $1.1.x * $1.0.y }
        let ring = area < 0 ? Array(vertices.reversed()) : vertices
        let closed = ring + [ring[0]]
        var distances: [CGFloat] = [0]
        for index in ring.indices {
            let dx = closed[index + 1].x - closed[index].x
            let dy = closed[index + 1].y - closed[index].y
            distances.append(distances[index] + hypot(dx, dy))
        }
        let perimeter = distances[ring.count]
        var edge = 0
        return (0..<sampleCount).map { index in
            let distance = perimeter * CGFloat(index) / CGFloat(sampleCount)
            while distances[edge + 1] <= distance && edge + 1 < ring.count { edge += 1 }
            let fraction = (distance - distances[edge]) / (distances[edge + 1] - distances[edge])
            return mix(closed[edge], closed[edge + 1], at: fraction)
        }
    }

    func aligned(to other: OrbFrame) -> OrbFrame {
        let count = outline.count
        func cost(_ shift: Int) -> CGFloat {
            outline.indices.reduce(0) { sum, index in
                let point = outline[(index + shift) % count]
                let reference = other.outline[index]
                return sum + pow(point.x - reference.x, 2) + pow(point.y - reference.y, 2)
            }
        }
        let offset = outline.indices.min { cost($0) < cost($1) } ?? 0
        return OrbFrame(outline: outline.indices.map { outline[($0 + offset) % count] }, symbols: symbols)
    }

    func morphed(to destination: OrbFrame, progress: CGFloat) -> OrbFrame {
        let eased = progress * progress * (3 - 2 * progress)
        let geometry = zip(outline, destination.outline).map { mix($0, $1, at: eased) }
        let weights = OrbMode.allCases.map { mode in
            let opacity = (symbols[mode] ?? 0) * (1 - eased) + (destination.symbols[mode] ?? 0) * eased
            return (mode, opacity)
        }
        return OrbFrame(outline: geometry, symbols: Dictionary(uniqueKeysWithValues: weights))
    }

    @MainActor
    func draw(in bounds: CGRect, time: TimeInterval, rimScale: CGFloat = 1) {
        guard let context = NSGraphicsContext.current?.cgContext, bounds.width > 0 else { return }
        let size = min(bounds.width, bounds.height)
        let origin = CGPoint(x: bounds.midX - size / 2, y: bounds.midY - size / 2)
        func point(_ x: CGFloat, _ y: CGFloat) -> CGPoint { CGPoint(x: origin.x + x * size, y: origin.y + y * size) }

        let shape = NSBezierPath()
        shape.move(to: point(outline[0].x, outline[0].y))
        for vertex in outline.dropFirst() { shape.line(to: point(vertex.x, vertex.y)) }
        shape.close()
        context.saveGState()
        shape.addClip()
        MarbleField.draw(in: CGRect(origin: origin, size: CGSize(width: size, height: size)), time: time)

        if rimScale > 0 {
            shape.lineWidth = size * 0.080 * rimScale
            shape.lineJoinStyle = .round
            NSColor.white.withAlphaComponent(0.58).setStroke()
            shape.stroke()
            shape.lineWidth = max(0.8, size * 0.019) * rimScale
            NSColor.white.withAlphaComponent(0.86).setStroke()
            shape.stroke()
        }

        for mode in OrbMode.allCases {
            guard let opacity = symbols[mode], opacity > 0.01 else { continue }
            drawSymbol(mode, opacity: opacity, point: point, size: size, time: time)
        }
        context.restoreGState()
    }

    @MainActor
    private func drawSymbol(_ mode: OrbMode, opacity: CGFloat, point: (CGFloat, CGFloat) -> CGPoint, size: CGFloat, time: TimeInterval) {
        let mark = NSBezierPath()
        func line(_ points: [(CGFloat, CGFloat)]) {
            mark.move(to: point(points[0].0, points[0].1))
            for vertex in points.dropFirst() { mark.line(to: point(vertex.0, vertex.1)) }
        }

        switch mode {
        case .idle:
            for x in [0.41, 0.52] { line([(x, 0.40), (x + 0.10, 0.50), (x, 0.60)]) }
        case .scroll:
            let y = 0.50 + 0.11 * sin(time * 4.2)
            line([(0.50, 0.27), (0.50, 0.73)])
            NSColor.white.withAlphaComponent(opacity * 0.35).setStroke()
            mark.lineWidth = max(0.8, size * 0.016)
            mark.stroke()
            let notch = point(0.45, y - 0.049)
            NSColor.white.withAlphaComponent(opacity * 0.95).setFill()
            NSBezierPath(roundedRect: CGRect(origin: notch, size: CGSize(width: size * 0.10, height: size * 0.098)),
                         xRadius: size * 0.036, yRadius: size * 0.036).fill()
            return
        case .inspect:
            line([(0.32, 0.44), (0.32, 0.32), (0.44, 0.32)])
            line([(0.56, 0.32), (0.68, 0.32), (0.68, 0.44)])
            line([(0.32, 0.56), (0.32, 0.68), (0.44, 0.68)])
            line([(0.56, 0.68), (0.68, 0.68), (0.68, 0.56)])
        case .handoff:
            line([(0.44, 0.40), (0.44, 0.60)])
            line([(0.56, 0.40), (0.56, 0.60)])
        case .pointer, .typing: return
        }
        mark.lineCapStyle = .round
        mark.lineJoinStyle = .round
        mark.lineWidth = max(1.3, size * 0.037)
        NSColor.white.withAlphaComponent(opacity * 0.96).setStroke()
        mark.stroke()
    }
}

final class MarbleOrb: NSView {
    private let motion = Motion()
    private var mode: OrbMode = .idle
    private var presentation = OrbFrame(.idle)
    private var timer: Timer?
    var rimScale: CGFloat = 1 {
        didSet { if rimScale != oldValue { needsDisplay = true } }
    }

    override var isFlipped: Bool { true }

    override func viewDidMoveToWindow() {
        super.viewDidMoveToWindow()
        timer?.invalidate()
        timer = nil
        if window != nil {
            let timer = Timer(timeInterval: 1.0 / 30, repeats: true) { [weak self] _ in
                MainActor.assumeIsolated {
                    if self?.window?.isVisible == true && !Motion.reduced { self?.needsDisplay = true }
                }
            }
            self.timer = timer
            RunLoop.main.add(timer, forMode: .common)
        }
    }

    func setMode(_ next: OrbMode, animated: Bool = true) {
        guard mode != next || !animated else { return }
        mode = next
        let previous = presentation
        let target = OrbFrame(next).aligned(to: previous)
        if !animated {
            motion.stop()
            presentation = target
            needsDisplay = true
            return
        }
        motion.run(seconds: 0.40) { [weak self] progress in
            self?.presentation = previous.morphed(to: target, progress: progress)
            self?.needsDisplay = true
        }
    }

    override func draw(_ dirtyRect: NSRect) {
        presentation.draw(in: bounds.insetBy(dx: 2, dy: 2), time: MarbleField.time, rimScale: rimScale)
    }
}
