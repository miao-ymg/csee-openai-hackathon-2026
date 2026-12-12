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
    enum Phase: String, Decodable { case approach, click, typing, clear }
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
    static let size = NSSize(width: 79, height: 64)
    static let tip = NSPoint(x: 25, y: 24)
    private let orb = MarbleOrb(frame: .zero)
    var pulse: CGFloat? { didSet { needsDisplay = true } }
    override var isFlipped: Bool { true }

    override init(frame: NSRect) {
        super.init(frame: frame)
        let size: CGFloat = 38
        let anchor = OrbMode.pointerTip
        orb.frame = NSRect(x: Self.tip.x - 2 - anchor.x * (size - 4),
                           y: Self.tip.y - 2 - anchor.y * (size - 4), width: size, height: size)
        addSubview(orb)

        let badge = NSTextField(labelWithString: "Agent")
        badge.frame = NSRect(x: 42, y: 45, width: 35, height: 14)
        badge.alignment = .center
        badge.font = .systemFont(ofSize: 9, weight: .semibold)
        badge.textColor = .white
        badge.wantsLayer = true
        badge.layer?.cornerRadius = 7
        badge.layer?.backgroundColor = NSColor(srgbRed: 0.13, green: 0.16, blue: 0.30, alpha: 0.96).cgColor
        addSubview(badge)
    }

    required init?(coder: NSCoder) { nil }

    func point(animated: Bool, fromIdle: Bool = false) {
        if fromIdle { orb.setMode(.idle, animated: false) }
        orb.setMode(.pointer, animated: animated)
    }

    func type() {
        orb.setMode(.typing)
    }

    override func draw(_ dirtyRect: NSRect) {
        let tip = Self.tip
        if let pulse {
            let radius = 5 + pulse * 17
            let ring = NSBezierPath(ovalIn: NSRect(x: tip.x - radius, y: tip.y - radius, width: radius * 2, height: radius * 2))
            NSColor(srgbRed: 0.94, green: 0.34, blue: 0.19, alpha: (1 - pulse) * 0.92).setStroke()
            ring.lineWidth = 2.4 - pulse
            ring.stroke()
        }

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
            canvas.point(animated: true, fromIdle: !alreadyVisible)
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
            canvas.point(animated: false)
            window.alphaValue = 1
            place(at: target)
            if Motion.reduced {
                canvas.pulse = 0
            } else {
                ripple.run(seconds: 0.34) { [weak self] progress in
                    self?.canvas.pulse = progress < 1 ? progress : nil
                }
            }
        case .typing:
            guard let target = cue.screenPoint else { hide(); return }
            movement.stop()
            ripple.stop()
            canvas.pulse = nil
            canvas.type()
            window.alphaValue = 1
            // Align the center of the I-beam with the leading edge of the active cell.
            place(at: NSPoint(x: target.x - 10, y: target.y + 13))
            window.orderFrontRegardless()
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
