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

struct WorkflowChoice: Decodable {
    let id: String
    let title: String
}

struct PanelState: Decodable {
    let mode: String
    var id: String? = nil
    var title: String? = nil
    var subtitle: String? = nil
    var detail: String? = nil
    var confidence: Int? = nil
    var evidence: String? = nil
    var preview: String? = nil
    var previewAction: String? = nil
    var approvalTitle: String? = nil
    var choices: [WorkflowChoice]? = nil
    var editableRows: [[String]]? = nil
    var elapsedMs: Int? = nil
    var traceURL: String? = nil
    var orbMode: OrbMode? = nil
    var ghost: GhostPreview? = nil
    var pointer: PointerCue? = nil
    var surface: SurfacePreview? = nil
}

private final class Canvas: NSView {
    override var isFlipped: Bool { true }
}

private final class CompanionWindow: NSPanel {
    override var canBecomeKey: Bool { true }
}

private final class PreviewCard: NSView {
    let content: Canvas

    override init(frame: NSRect) {
        content = Canvas(frame: NSRect(origin: .zero, size: frame.size))
        super.init(frame: frame)
        wantsLayer = true
        layer?.masksToBounds = true
        addSubview(content)
        reveal(height: 0)
    }

    required init?(coder: NSCoder) { nil }
    override var isFlipped: Bool { true }

    func reveal(height: CGFloat) {
        let visibleHeight = max(0, min(height, content.bounds.height))
        let progress = visibleHeight / content.bounds.height
        frame.size.height = visibleHeight
        isHidden = visibleHeight == 0
        alphaValue = progress * progress * (3 - 2 * progress)
        content.frame.origin.y = 6 * (1 - progress)
    }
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

private final class MarbleBackdrop: NSView {
    private let shade: NSGradient?
    private var timer: Timer?

    override init(frame: NSRect) {
        let midnight = NSColor(srgbRed: 0.07, green: 0.09, blue: 0.19, alpha: 1)
        shade = NSGradient(colors: [0.76, 0.70, 0.54].map { midnight.withAlphaComponent($0) },
                           atLocations: [0, 0.80, 1], colorSpace: .sRGB)
        super.init(frame: frame)
        wantsLayer = true
    }

    required init?(coder: NSCoder) { nil }
    override var isFlipped: Bool { true }

    func layout(in bounds: CGRect, reveal: CGFloat) {
        frame = bounds
        alphaValue = reveal
        updateMotion()
    }

    func updateMotion() {
        if alphaValue == 0 || Motion.reduced {
            timer?.invalidate()
            timer = nil
            needsDisplay = alphaValue > 0
        } else if timer == nil {
            needsDisplay = true
            let timer = Timer(timeInterval: 1.0 / 30, repeats: true) { [weak self] _ in
                MainActor.assumeIsolated {
                    self?.needsDisplay = true
                }
            }
            self.timer = timer
            RunLoop.main.add(timer, forMode: .common)
        }
    }

    override func draw(_ dirtyRect: NSRect) {
        MarbleField.draw(in: bounds, time: MarbleField.time, mirrored: true)
        shade?.draw(in: bounds, angle: 0)
    }
}

@MainActor
final class FastForwardPanel: NSObject {
    private let window = CompanionWindow(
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
    private let ink = NSColor(srgbRed: 0.99, green: 0.98, blue: 0.97, alpha: 1)
    private let muted = NSColor(srgbRed: 0.85, green: 0.87, blue: 0.95, alpha: 1)
    private let accent = NSColor(srgbRed: 0.85, green: 0.89, blue: 1, alpha: 1)
    private let buttonInk = NSColor(srgbRed: 0.12, green: 0.14, blue: 0.25, alpha: 1)
    private let root = Canvas(frame: .zero)
    private let backdrop = MarbleBackdrop(frame: .zero)
    private let orb = MarbleOrb(frame: .zero)
    private let transition = Motion()
    private let pointer = CompanionPointer()
    private let body = Canvas(frame: .zero)
    private let previewBottomInset: CGFloat = 64
    private let offerButtonInset: CGFloat = 51
    private var bodyWidth: CGFloat = 0
    private var previewCard: PreviewCard?
    private var rowsEditor: PolicyRowsEditor?
    private var offerSubtitle: NSTextField?
    private var offerDetail: NSTextField?
    private var offerButtons: (preview: PanelButton, approve: PanelButton)?
    private var editButton: PanelButton?
    private var orbProgress: CGFloat = 0
    private var icon: PanelButton?
    private var state = PanelState(mode: "idle")
    private var expanded = false
    private var collapsedByAppSwitch = false
    private var isEditingRows = false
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
        root.addSubview(backdrop)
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
        NSWorkspace.shared.notificationCenter.addObserver(
            self, selector: #selector(displayOptionsChanged), name: NSWorkspace.accessibilityDisplayOptionsDidChangeNotification, object: nil
        )
        render()
    }

    func update(_ next: PanelState) {
        if next.mode == "surface" {
            state.surface = next.surface
            renderGhost()
            return
        }
        if next.mode == "pointer" {
            if browserIsFrontmost, let cue = next.pointer {
                let orbInWindow = orb.convert(orb.bounds, to: nil)
                let anchor = window.convertPoint(toScreen: NSPoint(x: orbInWindow.midX, y: orbInWindow.midY))
                pointer.update(cue, from: anchor)
            } else {
                pointer.hide()
            }
            return
        }
        let sameOffer = state.mode == "offer" && next.mode == "offer" && state.id == next.id
        let sameReceipt = state.mode == "receipt" && next.mode == "receipt" && state.title == next.title
        let previousDetail = state.detail
        state = next
        if sameOffer {
            if previousDetail != next.detail, let offerDetail, let detail = next.detail {
                replaceText(of: offerDetail, with: detail)
                offerDetail.toolTip = detail
            }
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
        if !browserIsFrontmost {
            pointer.hide()
            if expanded {
                collapsedByAppSwitch = true
                expanded = false
                render()
            }
        } else if collapsedByAppSwitch {
            collapsedByAppSwitch = false
            expanded = true
            render()
        }
    }

    @objc private func displayOptionsChanged() {
        backdrop.updateMotion()
    }

    private func renderGhost() {
        if expanded, browserIsFrontmost, let surface = state.surface, let viewport = surface.viewport,
           let origin = viewport.desktopCoordinates(), let frame = surface.frame(in: origin) {
            ghostWindow.contentView = SurfaceCanvas(frame: frame, preview: surface, location: origin)
            ghostWindow.setFrame(frame, display: true)
            ghostWindow.orderFrontRegardless()
            return
        }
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

    private var parsedSteps: [String] {
        guard let detail = state.detail, !detail.isEmpty else { return [] }
        let separator = detail.contains("→") ? "→" : "->"
        return detail.components(separatedBy: separator)
            .map { $0.trimmingCharacters(in: .whitespacesAndNewlines) }
            .filter { !$0.isEmpty }
    }

    private var evidenceHeight: CGFloat { 0 }
    private var stepsListHeight: CGFloat {
        let count = parsedSteps.count
        return count > 0 ? CGFloat(count) * 24 + 6 : 0
    }
    private var summaryLineHeight: CGFloat {
        (state.subtitle?.isEmpty == false) ? 24 : 0
    }
    private var offerHeaderHeight: CGFloat {
        68 + evidenceHeight + stepsListHeight + summaryLineHeight
    }
    private var previewTop: CGFloat { offerHeaderHeight + 6 }
    private var previewPanelHeight: CGFloat {
        previewTop + (state.editableRows != nil || state.previewAction != nil ? 210 : 150) + previewBottomInset
    }
    private var previewButtonTitle: String { previewOpen ? "Hide preview" : state.previewAction ?? "Preview edit" }

    private func render(keepingOfferViews: Bool = false) {
        renderGhost()
        orb.setMode(expanded ? (state.orbMode ?? (state.mode == "receipt" ? .handoff : .idle)) : .idle)
        let screen = NSScreen.screens.first { $0.frame.contains(NSEvent.mouseLocation) } ?? NSScreen.main
        guard let frame = screen?.visibleFrame else { return }
        let width = expanded ? min(446, frame.width - 32) : 50
        let height: CGFloat
        switch (expanded, state.mode) {
        case (false, _): height = 50
        case (true, "offer"): height = previewOpen ? previewPanelHeight : offerHeaderHeight + 56
        case (true, "question"): height = 68 + CGFloat(max(state.choices?.count ?? 2, 1)) * 42 + 10
        case (true, "receipt"), (true, "handoff"): height = 105
        default: height = 78
        }
        let destination = NSRect(x: (frame.midX - width / 2).rounded(), y: frame.minY + 28, width: width, height: height)
        let previous = window.isVisible ? window.frame : destination
        let initialAlpha = body.alphaValue
        let initialOrb = orbProgress
        if expanded && (!keepingOfferViews || bodyWidth != width) {
            body.subviews.forEach { $0.removeFromSuperview() }
            previewCard = nil
            rowsEditor = nil
            offerSubtitle = nil
            offerDetail = nil
            offerButtons = nil
            editButton = nil
            bodyWidth = width
            drawPanel(in: body, width: width)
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
            CATransaction.begin()
            CATransaction.setDisableActions(true)
            window.setFrame(position, display: false)
            let orbEase = min(1, eased + sin(.pi * eased) * 0.16)
            orbProgress = initialOrb + ((expanded ? 1 : 0) - initialOrb) * orbEase
            let radius = 25 - orbProgress * 5
            let orbSize = 50 - orbProgress * 12
            orb.rimScale = orbProgress
            let contentFade = expanded ? max(0, min(1, (progress - 0.36) / 0.5)) : min(1, progress * 2.8)
            body.alphaValue = initialAlpha + ((expanded ? 1 : 0) - initialAlpha) * contentFade
            body.frame = NSRect(x: (position.width - bodyWidth) / 2, y: 0, width: bodyWidth, height: position.height)
            previewCard?.reveal(height: position.height - previewTop - previewBottomInset)
            if let offerButtons {
                let buttonY = position.height - offerButtonInset
                offerButtons.preview.frame.origin.y = buttonY
                offerButtons.approve.frame.origin.y = buttonY
                editButton?.frame.origin.y = buttonY
            }
            orb.frame = NSRect(x: (position.width - orbSize) / 2 * (1 - orbProgress) + 15 * orbProgress,
                               y: (position.height - orbSize) / 2 * (1 - orbProgress) + 16 * orbProgress,
                               width: orbSize, height: orbSize)
            icon?.frame = root.bounds

            root.layer?.cornerRadius = radius
            root.layer?.borderWidth = 0.8 * orbProgress
            root.layer?.borderColor = ink.withAlphaComponent(0.22).cgColor
            backdrop.layout(in: root.bounds, reveal: orbProgress)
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
            transition.run(seconds: keepingOfferViews ? 0.34 : expanded ? 0.44 : 0.39, update: layout)
        }
        window.orderFrontRegardless()
    }

    private func confidencePill(_ confidence: Int, x: CGFloat, y: CGFloat) -> NSView {
        let pill = NSView(frame: NSRect(x: x, y: y, width: 78, height: 20))
        pill.wantsLayer = true
        pill.layer?.cornerRadius = 10
        pill.layer?.backgroundColor = accent.withAlphaComponent(0.13).cgColor
        pill.toolTip = "Confidence from the local workflow matcher"
        let badgeText = label("\(confidence)% confident", size: 10, weight: .semibold, color: accent, frame: .zero)
        badgeText.sizeToFit()
        badgeText.frame = NSRect(
            x: (78 - badgeText.frame.width) / 2,
            y: (20 - badgeText.frame.height) / 2 - 0.5,
            width: badgeText.frame.width,
            height: badgeText.frame.height
        )
        pill.addSubview(badgeText)
        return pill
    }

    private func formattedOfferSummary(_ raw: String) -> String {
        let parts = raw.components(separatedBy: "·")
            .map { $0.trimmingCharacters(in: .whitespacesAndNewlines) }
            .filter { !$0.isEmpty }
        var cleaned: [String] = []
        for (index, part) in parts.enumerated() {
            if index == 0 && part.contains("-") && part.rangeOfCharacter(from: .decimalDigits) != nil {
                continue
            }
            var item = part
                .replacingOccurrences(of: "policy lines", with: "entries changed")
                .replacingOccurrences(of: "policy line", with: "entry changed")
            if item.hasSuffix(" USD") {
                item = String(item.dropLast(4)) + " in total"
            }
            cleaned.append(item)
        }
        return cleaned.isEmpty ? raw : cleaned.joined(separator: " • ")
    }

    private func drawPanel(in view: NSView, width: CGFloat) {
        let confidence = state.confidence
        if state.mode == "offer" {
            let tagLabel = label("Repetitive task detected", size: 11, weight: .medium, color: muted, frame: .zero)
            tagLabel.sizeToFit()
            tagLabel.frame = NSRect(x: 64, y: 15, width: tagLabel.frame.width, height: tagLabel.frame.height)
            view.addSubview(tagLabel)
            let displayConfidence = confidence ?? 90
            let pillX = tagLabel.frame.maxX + 8
            let pill = NSView(frame: NSRect(x: pillX, y: 13, width: 78, height: 20))
            pill.wantsLayer = true
            pill.layer?.cornerRadius = 10
            pill.layer?.backgroundColor = accent.withAlphaComponent(0.13).cgColor
            pill.toolTip = "Confidence from the local workflow matcher"
            let badgeText = label("\(displayConfidence)% confident", size: 10, weight: .semibold, color: accent,
                                  frame: .zero)
            badgeText.sizeToFit()
            badgeText.frame = NSRect(
                x: (78 - badgeText.frame.width) / 2,
                y: (20 - badgeText.frame.height) / 2 - 0.5,
                width: badgeText.frame.width,
                height: badgeText.frame.height
            )
            pill.addSubview(badgeText)
            view.addSubview(pill)
            view.addSubview(label(state.title ?? "Fast Forward", size: 17,
                                  weight: .semibold, color: ink,
                                  frame: NSRect(x: 64, y: 34, width: width - 94, height: 24), tracking: -0.32))
        } else if state.mode == "receipt" || state.mode == "handoff" {
            let heading = label("Finished task", size: 17, weight: .semibold, color: ink, frame: .zero, tracking: -0.32)
            heading.sizeToFit()
            heading.frame = NSRect(x: 64, y: 14, width: heading.frame.width, height: heading.frame.height)
            view.addSubview(heading)

            let checkmark = NSImageView(frame: NSRect(x: heading.frame.maxX + 2, y: 13, width: 24, height: 24))
            checkmark.image = NSImage(systemSymbolName: "checkmark.circle.fill", accessibilityDescription: nil)
            checkmark.contentTintColor = NSColor(srgbRed: 0.13, green: 0.72, blue: 0.34, alpha: 1)
            view.addSubview(checkmark)

            let rawSub = state.subtitle ?? ""
            let displaySub = (!rawSub.isEmpty && rawSub.contains("-") && !rawSub.lowercased().contains("reconciliation"))
                ? "Reconciliation \(rawSub)"
                : rawSub
            view.addSubview(label(displaySub, size: 13, weight: .regular, color: muted,
                                  frame: NSRect(x: 64, y: 40, width: width - 94, height: 20)))
        } else {
            let titleWidth = width - (confidence == nil ? 111 : 198)
            let titleY: CGFloat = state.mode == "question" ? 23 : 13
            view.addSubview(label(state.title ?? "Fast Forward", size: confidence == nil ? 18 : 17,
                                  weight: .semibold, color: ink,
                                  frame: NSRect(x: 64, y: titleY, width: titleWidth, height: 26), tracking: -0.32))
            if let confidence {
                view.addSubview(confidencePill(confidence, x: width - 125, y: 16))
            }
            if state.mode != "question" {
                let subtitle = state.subtitle ?? (state.mode == "idle" ? "Watching Catalog Desk" : "")
                let subtitleView = label(subtitle, size: 13, weight: .regular, color: muted,
                                         frame: NSRect(x: 64, y: 40, width: width - 94, height: 20))
                view.addSubview(subtitleView)
            }
        }
        let close = button("×", action: #selector(dismiss), frame: NSRect(x: width - 42, y: 12, width: 27, height: 27))
        if let cross = NSImage(systemSymbolName: "xmark", accessibilityDescription: nil)?
            .withSymbolConfiguration(.init(pointSize: 11, weight: .medium)) {
            close.title = ""
            close.image = cross
            close.imagePosition = .imageOnly
            close.contentTintColor = ink
        }
        close.setAccessibilityLabel(state.editableRows == nil ? "Dismiss Fast Forward" : "Collapse Fast Forward")
        view.addSubview(close)

        if state.mode == "offer" {
            var cursorY: CGFloat = 66
            let steps = parsedSteps
            if !steps.isEmpty {
                for (index, step) in steps.enumerated() {
                    let circleSize: CGFloat = 18
                    let circleX: CGFloat = 64
                    let circleY = cursorY + 1
                    let circle = NSView(frame: NSRect(x: circleX, y: circleY, width: circleSize, height: circleSize))
                    circle.wantsLayer = true
                    circle.layer?.cornerRadius = circleSize / 2
                    circle.layer?.borderWidth = 1
                    circle.layer?.borderColor = accent.withAlphaComponent(0.65).cgColor
                    let num = label("\(index + 1)", size: 10, weight: .semibold, color: accent, frame: .zero)
                    num.sizeToFit()
                    num.frame = NSRect(
                        x: (circleSize - num.frame.width) / 2,
                        y: (circleSize - num.frame.height) / 2,
                        width: num.frame.width,
                        height: num.frame.height
                    )
                    circle.addSubview(num)
                    view.addSubview(circle)

                    if index < steps.count - 1 {
                        let lineHeight: CGFloat = 24 - circleSize - 2
                        let lineView = NSView(frame: NSRect(x: circleX + circleSize / 2 - 0.5, y: circleY + circleSize + 1,
                                                            width: 1, height: lineHeight))
                        lineView.wantsLayer = true
                        let shape = CAShapeLayer()
                        let path = CGMutablePath()
                        path.move(to: CGPoint(x: 0.5, y: 0))
                        path.addLine(to: CGPoint(x: 0.5, y: lineHeight))
                        shape.path = path
                        shape.strokeColor = accent.withAlphaComponent(0.45).cgColor
                        shape.lineWidth = 1
                        shape.lineDashPattern = [2, 2]
                        lineView.layer?.addSublayer(shape)
                        view.addSubview(lineView)
                    }

                    let stepLabel = label(step, size: 12, weight: .medium, color: ink,
                                          frame: NSRect(x: 90, y: cursorY + 2, width: width - 110, height: 18))
                    view.addSubview(stepLabel)
                    cursorY += 24
                }
                cursorY += 6
            }
            if let subtitle = state.subtitle, !subtitle.isEmpty {
                let summaryView = label(formattedOfferSummary(subtitle), size: 12, weight: .regular, color: muted,
                                        frame: NSRect(x: 64, y: cursorY, width: width - 94, height: 18))
                view.addSubview(summaryView)
                offerSubtitle = summaryView
            }
            if state.preview != nil || state.editableRows != nil {
                let reviewCard = PreviewCard(frame: NSRect(x: 15, y: previewTop, width: width - 30,
                                                           height: previewPanelHeight - previewTop - previewBottomInset))
                reviewCard.layer?.cornerRadius = 11
                reviewCard.layer?.backgroundColor = buttonInk.withAlphaComponent(0.58).cgColor
                reviewCard.layer?.borderWidth = 0.75
                reviewCard.layer?.borderColor = ink.withAlphaComponent(0.18).cgColor
                if let rows = state.editableRows {
                    let editor = PolicyRowsEditor(frame: reviewCard.content.bounds, entries: rows)
                    editor.onChange = { [weak self] in self?.updateRowsSummary() }
                    reviewCard.content.addSubview(editor)
                    rowsEditor = editor
                } else if let preview = state.preview {
                    addTextPreview(preview, to: reviewCard.content)
                }
                view.addSubview(reviewCard)
                previewCard = reviewCard
            }
            let preview = button(previewButtonTitle, action: #selector(togglePreview),
                                 frame: NSRect(x: width - 285, y: 0, width: 115, height: 34))
            let approve = button("→ Take over task", action: #selector(approve),
                                 frame: NSRect(x: width - 161, y: 0, width: 146, height: 34), primary: true)
            view.addSubview(preview)
            view.addSubview(approve)
            offerButtons = (preview, approve)
            if rowsEditor != nil {
                let edit = button(isEditingRows ? "Cancel" : "Edit rows", action: #selector(editRows),
                                  frame: NSRect(x: width - 379, y: 0, width: 85, height: 34))
                view.addSubview(edit)
                editButton = edit
            }
        } else if state.mode == "question", let choices = state.choices, !choices.isEmpty {
            let pillWidth: CGFloat = 78
            let buttonWidth = width - 30 - pillWidth - 10
            for (index, choice) in choices.enumerated() {
                let rowY = 68 + CGFloat(index) * 42
                let frame = NSRect(x: 15, y: rowY, width: buttonWidth, height: 34)
                let control = button(choice.title, action: #selector(chooseWorkflow(_:)), frame: frame)
                control.identifier = NSUserInterfaceItemIdentifier(choice.id)
                view.addSubview(control)
                view.addSubview(confidencePill(85, x: width - 15 - pillWidth, y: rowY + 7))
            }
        } else if state.mode == "receipt" || state.mode == "handoff" {
            let detailWidth = width - (state.traceURL != nil ? 168 : 89)
            if let detail = state.detail, !detail.isEmpty {
                let text = detail.contains("policy line") || detail.contains("USD")
                    ? formattedOfferSummary(detail)
                    : detail
                view.addSubview(label(text, size: 12, weight: .regular, color: muted,
                                      frame: NSRect(x: 64, y: 69, width: detailWidth, height: 19)))
            }
            if state.traceURL != nil {
                view.addSubview(button("Trace ↗", action: #selector(openTrace), frame: NSRect(x: width - 83, y: 67, width: 68, height: 26)))
            }
        }
    }

    private func addTextPreview(_ preview: String, to view: Canvas) {
        let label = NSTextField(wrappingLabelWithString: preview)
        let lines = NSMutableAttributedString(string: preview, attributes: [
            .font: panelFont(size: 12, weight: .regular), .foregroundColor: ink
        ])
        if let heading = preview.split(separator: "\n").first {
            lines.addAttribute(.font, value: panelFont(size: 12, weight: .semibold),
                               range: NSRange(location: 0, length: heading.utf16.count))
        }
        label.attributedStringValue = lines
        let textWidth = view.bounds.width - 26
        if state.previewAction != nil {
            let scroll = NSScrollView(frame: view.bounds)
            scroll.drawsBackground = false
            scroll.scrollerKnobStyle = .light
            scroll.hasVerticalScroller = true
            scroll.autohidesScrollers = true
            let textHeight = label.cell?.cellSize(forBounds: NSRect(x: 0, y: 0, width: textWidth, height: 1000)).height ?? 150
            let content = Canvas(frame: NSRect(x: 0, y: 0, width: view.bounds.width, height: textHeight + 24))
            label.frame = NSRect(x: 13, y: 12, width: textWidth, height: textHeight)
            content.addSubview(label)
            scroll.documentView = content
            view.addSubview(scroll)
        } else {
            label.frame = NSRect(x: 13, y: 12, width: textWidth, height: 66)
            view.addSubview(label)
        }
    }

    private func replaceText(of label: NSTextField, with text: String) {
        let style = label.attributedStringValue.length == 0 ? [:] :
            label.attributedStringValue.attributes(at: 0, effectiveRange: nil)
        label.attributedStringValue = NSAttributedString(string: text, attributes: style)
    }

    private func updateRowsSummary() {
        guard let rowsEditor, let offerSubtitle, let record = state.subtitle?.components(separatedBy: " · ").first else { return }
        let rows = rowsEditor.values
        let amounts = rows.compactMap { Decimal(string: $0[4], locale: Locale(identifier: "en_US")) }
        let currency = NumberFormatter()
        currency.locale = Locale(identifier: "en_US")
        currency.numberStyle = .currency
        let total = NSDecimalNumber(decimal: amounts.reduce(.zero, +))
        let formatted = amounts.count == rows.count ? currency.string(from: total) : nil
        let amount = formatted.map { "\($0) USD" } ?? "Check amounts"
        replaceText(of: offerSubtitle, with: "\(record) · \(rows.count) policy lines · \(amount)")
    }

    private func button(_ title: String, action: Selector, frame: NSRect, primary: Bool = false) -> PanelButton {
        let view = PanelButton(title: title, target: self, action: action)
        view.frame = frame
        view.isBordered = false
        view.wantsLayer = true
        view.fill = primary ? ink : title.isEmpty ? .clear : ink.withAlphaComponent(0.12)
        view.hoverFill = primary ? accent : title.isEmpty ? .clear : ink.withAlphaComponent(0.21)
        view.layer?.cornerRadius = min(17, frame.height / 2)
        view.layer?.backgroundColor = view.fill.cgColor
        if !primary && !title.isEmpty {
            view.layer?.borderWidth = 0.75
            view.layer?.borderColor = ink.withAlphaComponent(0.24).cgColor
        }
        view.attributedTitle = buttonLabel(title, primary: primary)
        return view
    }

    private func buttonLabel(_ title: String, primary: Bool = false) -> NSAttributedString {
        NSAttributedString(string: title, attributes: [
            .foregroundColor: primary ? buttonInk : ink,
            .font: panelFont(size: title == "×" ? 16 : 12.5, weight: .semibold)
        ])
    }

    private func panelFont(size: CGFloat, weight: NSFont.Weight) -> NSFont {
        let name = weight == .semibold ? "AvenirNext-DemiBold" : weight == .medium ? "AvenirNext-Medium" : "AvenirNext-Regular"
        return NSFont(name: name, size: size) ?? .systemFont(ofSize: size, weight: weight)
    }

    private func label(_ text: String, size: CGFloat, weight: NSFont.Weight, color: NSColor, frame: NSRect,
                       tracking: CGFloat = 0) -> NSTextField {
        let view = NSTextField(labelWithString: text)
        view.attributedStringValue = NSAttributedString(string: text, attributes: [
            .font: panelFont(size: size, weight: weight), .foregroundColor: color, .kern: tracking
        ])
        view.lineBreakMode = .byTruncatingTail
        view.frame = frame
        return view
    }

    @objc private func toggleIcon() {
        collapsedByAppSwitch = false
        expanded.toggle()
        render()
    }

    @objc private func togglePreview() {
        window.makeFirstResponder(nil)
        previewOpen.toggle()
        offerButtons?.preview.attributedTitle = buttonLabel(previewButtonTitle)
        render(keepingOfferViews: true)
    }

    @objc private func editRows() {
        guard let id = state.id, let rowsEditor else { return }
        if !isEditingRows {
            isEditingRows = true
            emit(["action": "edit", "id": id])
            rowsEditor.beginEditing()
            editButton?.attributedTitle = buttonLabel("Cancel")
            previewOpen = true
            offerButtons?.preview.attributedTitle = buttonLabel(previewButtonTitle)
            offerButtons?.approve.attributedTitle = buttonLabel("Save edits", primary: true)
            render(keepingOfferViews: true)
        } else {
            isEditingRows = false
            window.makeFirstResponder(nil)
            editButton?.attributedTitle = buttonLabel("Edit rows")
            offerButtons?.approve.attributedTitle = buttonLabel("→ Take over task", primary: true)
            render(keepingOfferViews: true)
        }
    }

    @objc private func dismiss() {
        collapsedByAppSwitch = false
        expanded = false
        render()
    }

    @objc private func chooseWorkflow(_ sender: NSButton) {
        guard state.mode == "question", let id = state.id, let choice = sender.identifier?.rawValue else { return }
        emit(["action": "choose", "id": id, "choice": choice])
    }

    @objc private func approve() {
        guard state.mode == "offer", let id = state.id else { return }
        if isEditingRows {
            state.editableRows = rowsEditor?.values
            isEditingRows = false
            window.makeFirstResponder(nil)
            editButton?.attributedTitle = buttonLabel("Edit rows")
            offerButtons?.approve.attributedTitle = buttonLabel("→ Take over task", primary: true)
            render(keepingOfferViews: true)
            return
        }
        let rows = rowsEditor?.values
        window.makeFirstResponder(nil)
        if let rows {
            emit(["action": "approve", "id": id, "rows": rows])
        } else {
            emit(["action": "approve", "id": id])
        }
    }

    @objc private func openTrace() {
        guard let value = state.traceURL, let url = URL(string: value),
              url.scheme == "https" || url.scheme == "http" else { return }
        NSWorkspace.shared.open(url)
    }

    @objc private func quit() {
        emit(["action": "quit"])
    }

    private func emit(_ event: [String: Any]) {
        guard let line = try? JSONSerialization.data(withJSONObject: event) else { return }
        FileHandle.standardOutput.write(line + Data([10]))
    }
}

@main
struct FastForwardApp {
    @MainActor static func main() {
        let args = CommandLine.arguments
        if args.count == 3 && args[1] == "--read-pdf" {
            do {
                try FileHandle.standardOutput.write(contentsOf: CommissionPDF.read(path: args[2]))
            } catch {
                FileHandle.standardError.write(Data("Could not read the PDF.\n".utf8))
                exit(1)
            }
            return
        }
        let app = NSApplication.shared
        app.setActivationPolicy(.accessory)
        let browserPid = CommandLine.arguments.dropFirst().first.flatMap { Int32($0) }
        if CommandLine.arguments.contains("--activate-browser"), let browserPid {
            NSRunningApplication(processIdentifier: browserPid)?.activate(options: [])
        }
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
