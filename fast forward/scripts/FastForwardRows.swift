import AppKit

private final class RowsCanvas: NSView {
    override var isFlipped: Bool { true }
}

private final class PolicyField: NSTextField {
    override var needsPanelToBecomeKey: Bool { isEditable }
}

final class PolicyRowsEditor: NSView, NSTextFieldDelegate {
    private struct Row {
        let fields: [NSTextField]
        let remove: NSButton
    }

    private let columns = ["Policy", "Insured", "Premium", "Rate", "Commission"]
    private let widths: [CGFloat] = [0.21, 0.26, 0.17, 0.14, 0.22]
    private let scroll = NSScrollView(frame: .zero)
    private let table = RowsCanvas(frame: .zero)
    private let add = NSButton(frame: .zero)
    private var rows: [Row] = []
    private var editing = false
    var onChange: (() -> Void)?

    init(frame: NSRect, entries: [[String]]) {
        super.init(frame: frame)
        appearance = NSAppearance(named: .darkAqua)
        scroll.frame = NSRect(x: 8, y: 29, width: bounds.width - 16, height: bounds.height - 34)
        scroll.drawsBackground = false
        scroll.hasVerticalScroller = true
        scroll.scrollerKnobStyle = .light
        scroll.autohidesScrollers = true
        scroll.documentView = table
        addSubview(scroll)

        for (index, title) in columns.enumerated() {
            let header = NSTextField(labelWithString: title)
            header.font = .systemFont(ofSize: 10, weight: .semibold)
            header.textColor = .white.withAlphaComponent(0.82)
            header.frame = cell(index, y: 9, width: bounds.width - 16).offsetBy(dx: 8, dy: 0)
            addSubview(header)
        }
        let plus = NSImage(systemSymbolName: "plus", accessibilityDescription: "Add policy row")
        add.image = plus
        add.imagePosition = .imageOnly
        add.frame = NSRect(x: bounds.width - 32, y: 5, width: 23, height: 22)
        add.isBordered = false
        add.contentTintColor = .white
        add.setAccessibilityLabel("Add policy row")
        add.toolTip = "Add policy row"
        add.target = self
        add.action = #selector(addRow)
        add.isHidden = true
        addSubview(add)
        for entry in entries { append(entry) }
        layoutRows()
    }

    required init?(coder: NSCoder) { nil }
    override var isFlipped: Bool { true }

    var values: [[String]] {
        rows.map { row in row.fields.map { $0.currentEditor()?.string ?? $0.stringValue } }
    }

    func beginEditing() {
        editing = true
        add.isHidden = false
        for row in rows {
            row.remove.isHidden = false
            for field in row.fields { style(field) }
        }
        window?.recalculateKeyViewLoop()
    }

    func controlTextDidChange(_ notification: Notification) {
        onChange?()
    }

    private func cell(_ column: Int, y: CGFloat, width: CGFloat) -> NSRect {
        let available = width - 25
        let x = widths.prefix(column).reduce(0, +) * available
        return NSRect(x: x, y: y, width: widths[column] * available - 4, height: 20)
    }

    private func style(_ field: NSTextField) {
        field.isEditable = editing
        field.isSelectable = editing
        field.drawsBackground = editing
        field.backgroundColor = .white.withAlphaComponent(0.10)
        field.isBezeled = editing
        field.focusRingType = .default
    }

    private func append(_ values: [String]) {
        let fields = columns.indices.map { index in
            let field = PolicyField(frame: .zero)
            field.stringValue = index < values.count ? values[index] : ""
            field.placeholderString = "—"
            field.font = .systemFont(ofSize: 10.5)
            field.textColor = .white
            field.cell?.isScrollable = true
            field.delegate = self
            style(field)
            table.addSubview(field)
            return field
        }
        let remove = NSButton(title: "−", target: self, action: #selector(removeRow(_:)))
        remove.isBordered = false
        remove.font = .systemFont(ofSize: 14, weight: .medium)
        remove.contentTintColor = .white
        remove.isHidden = !editing
        table.addSubview(remove)
        rows.append(Row(fields: fields, remove: remove))
    }

    private func layoutRows() {
        table.frame = NSRect(x: 0, y: 0, width: scroll.bounds.width, height: CGFloat(rows.count) * 25)
        for (index, row) in rows.enumerated() {
            let y = CGFloat(index) * 25
            for (column, field) in row.fields.enumerated() {
                field.frame = cell(column, y: y, width: table.bounds.width)
                field.setAccessibilityLabel(columns[column] + ", row \(index + 1)")
            }
            row.remove.frame = NSRect(x: table.bounds.width - 23, y: y, width: 19, height: 20)
            row.remove.setAccessibilityLabel("Remove policy row \(index + 1)")
        }
        window?.recalculateKeyViewLoop()
    }

    @objc private func addRow() {
        window?.makeFirstResponder(nil)
        append([])
        layoutRows()
        if let field = rows.last?.fields.first {
            table.scrollToVisible(field.frame)
            window?.makeFirstResponder(field)
        }
        onChange?()
    }

    @objc private func removeRow(_ sender: NSButton) {
        guard let index = rows.firstIndex(where: { $0.remove === sender }) else { return }
        window?.makeFirstResponder(nil)
        let row = rows.remove(at: index)
        row.fields.forEach { $0.removeFromSuperview() }
        row.remove.removeFromSuperview()
        layoutRows()
        onChange?()
    }
}
