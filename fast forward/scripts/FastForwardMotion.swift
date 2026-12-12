import AppKit

@MainActor
final class Motion {
    private var timer: Timer?

    static var reduced: Bool { NSWorkspace.shared.accessibilityDisplayShouldReduceMotion }

    func stop() {
        timer?.invalidate()
        timer = nil
    }

    func run(seconds: TimeInterval, update: @escaping (CGFloat) -> Void) {
        stop()
        if Self.reduced {
            update(1)
            return
        }
        let started = ProcessInfo.processInfo.systemUptime
        update(0)
        let timer = Timer(timeInterval: 1.0 / 60, repeats: true) { [weak self] _ in
            MainActor.assumeIsolated {
                guard let self else { return }
                let elapsed = ProcessInfo.processInfo.systemUptime - started
                let progress = min(1, elapsed / seconds)
                if progress == 1 { self.stop() }
                update(progress)
            }
        }
        self.timer = timer
        RunLoop.main.add(timer, forMode: .common)
    }
}

final class MarbleOrb: NSView {
    private var timer: Timer?
    private let started = ProcessInfo.processInfo.systemUptime

    override var isFlipped: Bool { true }

    override func viewDidMoveToWindow() {
        super.viewDidMoveToWindow()
        timer?.invalidate()
        timer = nil
        if window != nil {
            let timer = Timer(timeInterval: 1.0 / 30, repeats: true) { [weak self] _ in
                MainActor.assumeIsolated {
                    if !Motion.reduced { self?.needsDisplay = true }
                }
            }
            self.timer = timer
            RunLoop.main.add(timer, forMode: .common)
        }
    }

    override func draw(_ dirtyRect: NSRect) {
        guard let context = NSGraphicsContext.current?.cgContext else { return }
        let phase = Motion.reduced ? 0 : (ProcessInfo.processInfo.systemUptime - started) * 0.9
        let orb = bounds.insetBy(dx: 2, dy: 2)
        let size = orb.width
        let rim = NSBezierPath(ovalIn: orb)
        context.saveGState()
        rim.addClip()
        NSColor(srgbRed: 0.29, green: 0.39, blue: 0.76, alpha: 1).setFill()
        bounds.fill()

        func pool(_ color: NSColor, x: CGFloat, y: CGFloat, radius: CGFloat) {
            let gradient = NSGradient(starting: color, ending: color.withAlphaComponent(0))
            gradient?.draw(fromCenter: NSPoint(x: orb.minX + x * size, y: orb.minY + y * size), radius: 0,
                           toCenter: NSPoint(x: orb.minX + x * size, y: orb.minY + y * size), radius: radius * size, options: [])
        }

        pool(NSColor(srgbRed: 1, green: 0.47, blue: 0.30, alpha: 1),
             x: 0.28 + 0.16 * sin(phase), y: 0.73 + 0.19 * cos(phase), radius: 0.67)
        pool(NSColor(srgbRed: 0.11, green: 0.19, blue: 0.53, alpha: 1),
             x: 0.74 + 0.20 * cos(phase * 0.76), y: 0.70 + 0.11 * sin(phase), radius: 0.61)
        pool(NSColor(srgbRed: 0.71, green: 0.81, blue: 1, alpha: 0.92),
             x: 0.37 + 0.28 * sin(phase * 0.83 + 0.5), y: 0.26 + 0.18 * cos(phase), radius: 0.54)
        pool(.white.withAlphaComponent(0.82), x: 0.35, y: 0.05, radius: 0.35)
        context.restoreGState()

        NSColor.white.withAlphaComponent(0.65).setStroke()
        rim.lineWidth = 0.85
        rim.stroke()
        let chevrons = NSBezierPath()
        for offset in [-0.11, 0.06] {
            let x = orb.midX + offset * size
            chevrons.move(to: NSPoint(x: x, y: orb.midY - 0.105 * size))
            chevrons.line(to: NSPoint(x: x + 0.105 * size, y: orb.midY))
            chevrons.line(to: NSPoint(x: x, y: orb.midY + 0.105 * size))
        }
        chevrons.lineWidth = max(1.6, size * 0.050)
        chevrons.lineCapStyle = .round
        chevrons.lineJoinStyle = .round
        NSColor.white.setStroke()
        chevrons.stroke()
    }
}

struct BrowserViewport: Decodable {
    let screenX: CGFloat
    let screenY: CGFloat
    let outerHeight: CGFloat
    let viewportHeight: CGFloat
    let deviceScale: CGFloat

    func desktopCoordinates() -> (origin: NSPoint, scale: CGFloat)? {
        guard let primary = NSScreen.screens.first else { return nil }
        // Chromium reports top-left screen coordinates. AppKit uses a bottom-left origin.
        let browserOrigin = NSPoint(x: screenX + 1, y: primary.frame.maxY - screenY - 1)
        let screen = NSScreen.screens.first { $0.frame.contains(browserOrigin) } ?? primary
        let scale = deviceScale / screen.backingScaleFactor
        let top = primary.frame.maxY - (screenY + outerHeight - viewportHeight * scale)
        return (NSPoint(x: screenX, y: top), scale)
    }
}

struct PointerCue: Decodable {
    enum Phase: String, Decodable { case approach, click, clear }
    let phase: Phase
    var viewport: BrowserViewport? = nil
    var x: CGFloat? = nil
    var y: CGFloat? = nil

    @MainActor
    var screenPoint: NSPoint? {
        guard let x, let y, let location = viewport?.desktopCoordinates() else { return nil }
        return NSPoint(x: location.origin.x + x * location.scale, y: location.origin.y - y * location.scale)
    }
}

private final class PointerCanvas: NSView {
    static let size = NSSize(width: 52, height: 52)
    static let tip = NSPoint(x: 25, y: 24)
    var pulse: CGFloat? { didSet { needsDisplay = true } }
    override var isFlipped: Bool { true }

    override func draw(_ dirtyRect: NSRect) {
        let tip = Self.tip
        if let pulse {
            let radius = 5 + pulse * 17
            let ring = NSBezierPath(ovalIn: NSRect(x: tip.x - radius, y: tip.y - radius, width: radius * 2, height: radius * 2))
            NSColor(srgbRed: 0.94, green: 0.34, blue: 0.19, alpha: (1 - pulse) * 0.92).setStroke()
            ring.lineWidth = 2.4 - pulse
            ring.stroke()
        }

        let path = NSBezierPath()
        path.move(to: tip)
        path.line(to: NSPoint(x: tip.x + 19, y: tip.y + 13))
        path.line(to: NSPoint(x: tip.x + 10, y: tip.y + 14))
        path.line(to: NSPoint(x: tip.x + 7, y: tip.y + 22))
        path.close()
        path.lineJoinStyle = .round
        path.lineWidth = 1.8
        NSColor(srgbRed: 0.23, green: 0.31, blue: 0.71, alpha: 1).setFill()
        NSColor.white.setStroke()
        path.fill()
        path.stroke()
    }
}

@MainActor
final class CompanionPointer {
    private let canvas = PointerCanvas(frame: NSRect(origin: .zero, size: PointerCanvas.size))
    private let window = NSPanel(contentRect: NSRect(origin: .zero, size: PointerCanvas.size),
                                 styleMask: [.borderless, .nonactivatingPanel], backing: .buffered, defer: false)
    private let movement = Motion()
    private let ripple = Motion()
    private var tip = NSPoint.zero

    init() {
        window.title = "Fast Forward pointer"
        window.backgroundColor = .clear
        window.isOpaque = false
        window.hasShadow = false
        window.ignoresMouseEvents = true
        window.level = .init(rawValue: NSWindow.Level.floating.rawValue + 2)
        window.hidesOnDeactivate = false
        window.collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary, .ignoresCycle]
        window.contentView = canvas
    }

    func update(_ cue: PointerCue, from anchor: NSPoint) {
        switch cue.phase {
        case .approach:
            guard let target = cue.screenPoint else { hide(); return }
            ripple.stop()
            canvas.pulse = nil
            let alreadyVisible = window.isVisible
            let start = alreadyVisible ? tip : anchor
            let arc = min(32, hypot(target.x - start.x, target.y - start.y) / 8)
            window.alphaValue = alreadyVisible ? 1 : 0
            place(at: start)
            window.orderFrontRegardless()
            movement.run(seconds: 0.32) { [weak self] progress in
                let eased = progress * progress * (3 - 2 * progress)
                self?.window.alphaValue = alreadyVisible ? 1 : min(1, progress * 5)
                self?.place(at: NSPoint(x: start.x + (target.x - start.x) * eased,
                                        y: start.y + (target.y - start.y) * eased + sin(.pi * eased) * arc))
            }
        case .click:
            guard let target = cue.screenPoint else { hide(); return }
            movement.stop()
            window.alphaValue = 1
            place(at: target)
            if Motion.reduced {
                canvas.pulse = 0
            } else {
                ripple.run(seconds: 0.34) { [weak self] progress in
                    self?.canvas.pulse = progress < 1 ? progress : nil
                }
            }
        case .clear:
            guard window.isVisible else { return }
            movement.run(seconds: 0.30) { [weak self] progress in
                self?.window.alphaValue = min(1, (1 - progress) * 1.8)
                if progress == 1 { self?.hide() }
            }
        }
    }

    func hide() {
        movement.stop()
        ripple.stop()
        canvas.pulse = nil
        window.orderOut(nil)
    }

    private func place(at point: NSPoint) {
        tip = point
        let origin = NSPoint(x: point.x - PointerCanvas.tip.x, y: point.y + PointerCanvas.tip.y - canvas.bounds.height)
        window.setFrame(NSRect(origin: origin, size: canvas.bounds.size), display: true)
    }
}
