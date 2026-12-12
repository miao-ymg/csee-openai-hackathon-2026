import AppKit

struct GhostPreview: Decodable {
    struct Line: Decodable {
        let text: String
        let x: CGFloat
        let y: CGFloat
    }

    let screenX: CGFloat
    let screenY: CGFloat
    let outerHeight: CGFloat
    let viewportHeight: CGFloat
    let deviceScale: CGFloat
    let x: CGFloat
    let y: CGFloat
    let width: CGFloat
    let height: CGFloat
    let fontSize: CGFloat
    let lineHeight: CGFloat
    let lines: [Line]

    var viewport: BrowserViewport {
        BrowserViewport(screenX: screenX, screenY: screenY, outerHeight: outerHeight,
                        viewportHeight: viewportHeight, deviceScale: deviceScale)
    }
}

struct PanelState: Decodable {
    let mode: String
    var id: String? = nil
    var title: String? = nil
    var subtitle: String? = nil
    var detail: String? = nil
    var preview: String? = nil
    var elapsedMs: Int? = nil
    var traceURL: String? = nil
    var ghost: GhostPreview? = nil
    var pointer: PointerCue? = nil
}

private final class Canvas: NSView {
    override var isFlipped: Bool { true }
}

private final class GhostCanvas: NSView {
    private let preview: GhostPreview
    private let scale: CGFloat

    init(frame: NSRect, preview: GhostPreview, scale: CGFloat) {
        self.preview = preview
        self.scale = scale
        super.init(frame: frame)
    }

    required init?(coder: NSCoder) { nil }
    override var isFlipped: Bool { true }

    override func draw(_ dirtyRect: NSRect) {
        super.draw(dirtyRect)
        NSGraphicsContext.saveGraphicsState()
        defer { NSGraphicsContext.restoreGraphicsState() }
        NSBezierPath(rect: bounds).addClip()
        let font = NSFont.systemFont(ofSize: preview.fontSize * scale)
        let inset = (preview.lineHeight * scale - (font.ascender - font.descender)) / 2
        let attributes: [NSAttributedString.Key: Any] = [
            .font: font,
            .foregroundColor: NSColor(srgbRed: 0.46, green: 0.50, blue: 0.54, alpha: 0.8)
        ]
        for line in preview.lines {
            (line.text as NSString).draw(at: NSPoint(x: line.x * scale, y: line.y * scale + inset), withAttributes: attributes)
        }
    }
}

private final class PanelButton: NSButton {
    var fill: NSColor = .clear
    var hoverFill: NSColor = .clear

    override func acceptsFirstMouse(for event: NSEvent?) -> Bool { true }

    override func updateTrackingAreas() {
        trackingAreas.forEach(removeTrackingArea)
        addTrackingArea(NSTrackingArea(rect: bounds, options: [.mouseEnteredAndExited, .activeAlways, .inVisibleRect], owner: self))
        super.updateTrackingAreas()
    }

    override func mouseEntered(with event: NSEvent) { layer?.backgroundColor = hoverFill.cgColor }
    override func mouseExited(with event: NSEvent) { layer?.backgroundColor = fill.cgColor }
    override func resetCursorRects() { addCursorRect(bounds, cursor: .pointingHand) }
}

@MainActor
final class FastForwardPanel: NSObject {
    private let window = NSPanel(
        contentRect: .zero,
        styleMask: [.borderless, .nonactivatingPanel],
        backing: .buffered,
        defer: false
    )
    private let ghostWindow = NSPanel(
        contentRect: .zero,
        styleMask: [.borderless, .nonactivatingPanel],
        backing: .buffered,
        defer: false
    )
    private let browserPid: pid_t?
    private let ink = NSColor(srgbRed: 0.067, green: 0.071, blue: 0.10, alpha: 1)
    private let muted = NSColor(srgbRed: 0.35, green: 0.37, blue: 0.43, alpha: 1)
    private let cobalt = NSColor(srgbRed: 0.23, green: 0.31, blue: 0.61, alpha: 1)
    private let cloud = NSColor(srgbRed: 0.983, green: 0.982, blue: 0.996, alpha: 1)
    private let root = Canvas(frame: .zero)
    private let shell = CAGradientLayer()
    private let orb = MarbleOrb(frame: .zero)
    private let transition = Motion()
    private let pointer = CompanionPointer()
    private let body = Canvas(frame: .zero)
    private var bodySize = NSSize.zero
    private var orbProgress: CGFloat = 0
    private var icon: PanelButton?
    private var state = PanelState(mode: "idle")
    private var expanded = false
    private var previewOpen = false
    private var receiptTimer: Timer?

    init(browserPid: pid_t?) {
        self.browserPid = browserPid
        super.init()
        window.title = "Fast Forward"
        window.backgroundColor = .clear
        window.isOpaque = false
        window.hasShadow = true
        window.level = .floating
        window.isFloatingPanel = true
        window.hidesOnDeactivate = false
        window.becomesKeyOnlyIfNeeded = true
        window.collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary, .ignoresCycle]
        root.wantsLayer = true
        root.layer?.masksToBounds = true
        shell.colors = [NSColor(srgbRed: 0.94, green: 0.94, blue: 1, alpha: 1).cgColor, cloud.cgColor, NSColor.white.cgColor]
        shell.locations = [0, 0.34, 1]
        shell.startPoint = CGPoint(x: 0, y: 0.8)
        shell.endPoint = CGPoint(x: 1, y: 0.2)
        root.layer?.addSublayer(shell)
        body.wantsLayer = true
        body.alphaValue = 0
        root.addSubview(body)
        root.addSubview(orb)
        let icon = button("", action: #selector(toggleIcon), frame: .zero)
        icon.setAccessibilityLabel("Fast Forward")
        icon.toolTip = "Fast Forward"
        let menu = NSMenu()
        let quit = NSMenuItem(title: "Quit Fast Forward", action: #selector(quit), keyEquivalent: "")
        quit.target = self
        menu.addItem(quit)
        icon.menu = menu
        self.icon = icon
        root.addSubview(icon)
        window.contentView = root

        ghostWindow.title = "Fast Forward field preview"
        ghostWindow.backgroundColor = .clear
        ghostWindow.isOpaque = false
        ghostWindow.hasShadow = false
        ghostWindow.ignoresMouseEvents = true
        ghostWindow.level = .init(rawValue: NSWindow.Level.floating.rawValue - 1)
        ghostWindow.hidesOnDeactivate = false
        ghostWindow.collectionBehavior = window.collectionBehavior
        NSWorkspace.shared.notificationCenter.addObserver(
            self, selector: #selector(applicationActivated), name: NSWorkspace.didActivateApplicationNotification, object: nil
        )
        render()
    }

    func update(_ next: PanelState) {
        if next.mode == "pointer" {
            if browserIsFrontmost, let cue = next.pointer {
                pointer.update(cue, from: NSPoint(x: window.frame.midX, y: window.frame.maxY))
            } else {
                pointer.hide()
            }
            return
        }
        let sameOffer = state.mode == "offer" && next.mode == "offer" && state.id == next.id
        let sameReceipt = state.mode == "receipt" && next.mode == "receipt" && state.title == next.title
        state = next
        if sameOffer {
            renderGhost()
            return
        }
        if !sameReceipt {
            previewOpen = false
            expanded = next.mode != "idle"
        }
        receiptTimer?.invalidate()
        render()
        if next.mode == "receipt" && expanded {
            receiptTimer = Timer.scheduledTimer(withTimeInterval: 7, repeats: false) { [weak self] _ in
                MainActor.assumeIsolated {
                    self?.expanded = false
                    self?.render()
                }
            }
        }
    }

    private var browserIsFrontmost: Bool {
        guard let browserPid else { return false }
        return NSWorkspace.shared.frontmostApplication?.processIdentifier == browserPid
    }

    @objc private func applicationActivated() {
        renderGhost()
        if !browserIsFrontmost { pointer.hide() }
    }

    private func renderGhost() {
        guard state.mode == "offer", browserIsFrontmost, let preview = state.ghost,
              let location = preview.viewport.desktopCoordinates() else {
            ghostWindow.orderOut(nil)
            return
        }
        let scale = location.scale
        let frame = NSRect(
            x: location.origin.x + preview.x * scale,
            y: location.origin.y - (preview.y + preview.height) * scale,
            width: preview.width * scale,
            height: preview.height * scale
        )
        ghostWindow.contentView = GhostCanvas(frame: NSRect(origin: .zero, size: frame.size), preview: preview, scale: scale)
        ghostWindow.setFrame(frame, display: true)
        ghostWindow.orderFrontRegardless()
    }

    private func render() {
        renderGhost()
        let screen = NSScreen.screens.first { $0.frame.contains(NSEvent.mouseLocation) } ?? NSScreen.main
        guard let frame = screen?.visibleFrame else { return }
        let width = expanded ? min(446, frame.width - 32) : 50
        let height: CGFloat
        switch (expanded, state.mode) {
        case (false, _): height = 50
        case (true, "offer"): height = previewOpen ? 246 : 145
        case (true, "receipt"): height = 105
        default: height = 78
        }
        let destination = NSRect(x: (frame.midX - width / 2).rounded(), y: frame.minY + 28, width: width, height: height)
        let previous = window.isVisible ? window.frame : destination
        let initialAlpha = body.alphaValue
        let initialOrb = orbProgress
        if expanded {
            body.subviews.forEach { $0.removeFromSuperview() }
            bodySize = destination.size
            drawPanel(in: body, width: width, height: height)
        }
        icon?.isHidden = expanded
        body.isHidden = initialAlpha == 0 && !expanded

        let layout: (CGFloat) -> Void = { [weak self] progress in
            guard let self else { return }
            let eased = progress * progress * (3 - 2 * progress)
            let start = previous
            let position = NSRect(x: start.minX + (destination.minX - start.minX) * eased,
                                  y: start.minY + (destination.minY - start.minY) * eased,
                                  width: start.width + (width - start.width) * eased,
                                  height: start.height + (height - start.height) * eased)
            window.setFrame(position, display: false)
            let orbEase = min(1, eased + sin(.pi * eased) * 0.16)
            orbProgress = initialOrb + ((expanded ? 1 : 0) - initialOrb) * orbEase
            let radius = 25 - orbProgress * 5
            let orbSize = 46 - orbProgress * 8
            let contentFade = expanded ? max(0, min(1, (progress - 0.36) / 0.5)) : min(1, progress * 2.8)
            body.alphaValue = initialAlpha + ((expanded ? 1 : 0) - initialAlpha) * contentFade
            body.frame = NSRect(x: (position.width - bodySize.width) / 2, y: 0, width: bodySize.width, height: bodySize.height)
            orb.frame = NSRect(x: (position.width - orbSize) / 2 * (1 - orbProgress) + 15 * orbProgress,
                               y: (position.height - orbSize) / 2 * (1 - orbProgress) + 16 * orbProgress,
                               width: orbSize, height: orbSize)
            icon?.frame = root.bounds

            CATransaction.begin()
            CATransaction.setDisableActions(true)
            root.layer?.cornerRadius = radius
            root.layer?.borderWidth = 0.8
            root.layer?.borderColor = ink.withAlphaComponent(0.13).cgColor
            shell.frame = root.bounds
            shell.opacity = Float(0.85 + orbProgress * 0.15)
            CATransaction.commit()
            if progress == 1 {
                body.isHidden = !expanded
                window.invalidateShadow()
            }
        }

        if previous == destination {
            transition.stop()
            layout(1)
        } else {
            transition.run(seconds: expanded ? 0.44 : 0.39, update: layout)
        }
        window.orderFrontRegardless()
    }

    private func drawPanel(in view: NSView, width: CGFloat, height: CGFloat) {
        view.addSubview(label(state.title ?? "Fast Forward", size: 16, weight: .semibold, color: ink,
                              frame: NSRect(x: 64, y: 15, width: width - 111, height: 22)))
        let subtitle = state.subtitle ?? (state.mode == "idle" ? "Watching Catalog Desk" : "")
        view.addSubview(label(subtitle, size: 12, weight: .regular, color: muted,
                              frame: NSRect(x: 64, y: 40, width: width - 94, height: 20)))
        let close = button("×", action: #selector(dismiss), frame: NSRect(x: width - 42, y: 12, width: 27, height: 27))
        close.setAccessibilityLabel("Dismiss Fast Forward")
        view.addSubview(close)

        if state.mode == "offer" {
            if let steps = state.detail {
                view.addSubview(label(steps, size: 12, weight: .medium, color: cobalt,
                                      frame: NSRect(x: 64, y: 66, width: width - 94, height: 18)))
            }
            if previewOpen, let preview = state.preview {
                let reviewCard = Canvas(frame: NSRect(x: 15, y: 93, width: width - 30, height: 90))
                reviewCard.wantsLayer = true
                reviewCard.layer?.cornerRadius = 11
                reviewCard.layer?.backgroundColor = ink.withAlphaComponent(0.035).cgColor
                let quotes = NSTextField(wrappingLabelWithString: preview)
                let lines = NSMutableAttributedString(string: preview, attributes: [
                    .font: NSFont.systemFont(ofSize: 12), .foregroundColor: ink
                ])
                if let heading = preview.split(separator: "\n").first {
                    lines.addAttribute(.font, value: NSFont.systemFont(ofSize: 12, weight: .semibold),
                                       range: NSRange(location: 0, length: heading.utf16.count))
                }
                quotes.attributedStringValue = lines
                quotes.frame = NSRect(x: 13, y: 12, width: reviewCard.frame.width - 26, height: 66)
                reviewCard.addSubview(quotes)
                view.addSubview(reviewCard)
            }
            view.addSubview(button(previewOpen ? "Hide preview" : "Preview edit", action: #selector(togglePreview),
                                   frame: NSRect(x: width - 263, y: height - 51, width: 115, height: 34)))
            view.addSubview(button("Fast forward  →", action: #selector(approve),
                                   frame: NSRect(x: width - 139, y: height - 51, width: 124, height: 34), primary: true))
        } else if state.mode == "receipt" {
            let detailWidth = width - (state.traceURL != nil ? 168 : 89)
            if let elapsedMs = state.elapsedMs {
                let checkmark = NSImageView(frame: NSRect(x: 64, y: 72, width: 15, height: 15))
                checkmark.image = NSImage(systemSymbolName: "checkmark.circle.fill", accessibilityDescription: nil)
                checkmark.contentTintColor = cobalt
                view.addSubview(checkmark)
                let duration = elapsedMs < 100 ? "under 0.1 s" : String(format: "%.1f s", Double(elapsedMs) / 1000)
                view.addSubview(label("Saved and verified in \(duration)", size: 12, weight: .medium, color: cobalt,
                                      frame: NSRect(x: 86, y: 71, width: detailWidth - 22, height: 19)))
            } else if let detail = state.detail {
                view.addSubview(label(detail, size: 12, weight: .regular, color: muted,
                                      frame: NSRect(x: 64, y: 71, width: detailWidth, height: 19)))
            }
            if state.traceURL != nil {
                view.addSubview(button("Trace ↗", action: #selector(openTrace), frame: NSRect(x: width - 83, y: 67, width: 68, height: 26)))
            }
        }
    }

    private func button(_ title: String, action: Selector, frame: NSRect, primary: Bool = false) -> PanelButton {
        let view = PanelButton(title: title, target: self, action: action)
        view.frame = frame
        view.isBordered = false
        view.wantsLayer = true
        view.fill = primary ? ink : title.isEmpty ? .clear : ink.withAlphaComponent(0.045)
        view.hoverFill = primary ? NSColor(srgbRed: 0.20, green: 0.26, blue: 0.52, alpha: 1) : ink.withAlphaComponent(0.10)
        view.layer?.cornerRadius = min(17, frame.height / 2)
        view.layer?.backgroundColor = view.fill.cgColor
        view.attributedTitle = NSAttributedString(string: title, attributes: [
            .foregroundColor: primary ? .white : ink,
            .font: NSFont.systemFont(ofSize: title == "×" ? 17 : 12, weight: primary ? .semibold : .medium)
        ])
        return view
    }

    private func label(_ text: String, size: CGFloat, weight: NSFont.Weight, color: NSColor, frame: NSRect) -> NSTextField {
        let view = NSTextField(labelWithString: text)
        view.font = .systemFont(ofSize: size, weight: weight)
        view.textColor = color
        view.lineBreakMode = .byTruncatingTail
        view.frame = frame
        return view
    }

    @objc private func toggleIcon() {
        expanded.toggle()
        render()
    }

    @objc private func togglePreview() {
        previewOpen.toggle()
        render()
    }

    @objc private func dismiss() {
        if state.mode == "offer", let id = state.id {
            emit(["action": "dismiss", "id": id])
            state = PanelState(mode: "idle")
        }
        expanded = false
        render()
    }

    @objc private func approve() {
        guard state.mode == "offer", let id = state.id else { return }
        emit(["action": "approve", "id": id])
    }

    @objc private func openTrace() {
        guard let value = state.traceURL, let url = URL(string: value),
              url.scheme == "https" || url.scheme == "http" else { return }
        NSWorkspace.shared.open(url)
    }

    @objc private func quit() {
        emit(["action": "quit"])
    }

    private func emit(_ event: [String: String]) {
        guard let line = try? JSONSerialization.data(withJSONObject: event) else { return }
        FileHandle.standardOutput.write(line + Data([10]))
    }
}

@main
struct FastForwardApp {
    @MainActor static func main() {
        let app = NSApplication.shared
        app.setActivationPolicy(.accessory)
        let browserPid = CommandLine.arguments.dropFirst().first.flatMap { Int32($0) }
        let panel = FastForwardPanel(browserPid: browserPid)
        DispatchQueue.global(qos: .userInitiated).async {
            let decoder = JSONDecoder()
            while let line = readLine() {
                guard let next = try? decoder.decode(PanelState.self, from: Data(line.utf8)) else { continue }
                DispatchQueue.main.async { panel.update(next) }
            }
            DispatchQueue.main.async { app.terminate(nil) }
        }
        FileHandle.standardOutput.write(Data("ready\n".utf8))
        app.run()
    }
}
