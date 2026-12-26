import AppKit
import SwiftUI

/// The small panel that stays above everything during a task. It never takes the keyboard away from
/// the app that Deskmarshal works in.
final class TaskPanel: NSPanel {
    init(runner: Runner) {
        super.init(contentRect: NSRect(x: 0, y: 0, width: 340, height: 120), styleMask: [.nonactivatingPanel, .fullSizeContentView, .borderless], backing: .buffered, defer: false)
        level = .statusBar
        isFloatingPanel = true
        canHide = false
        hidesOnDeactivate = false
        isOpaque = false
        backgroundColor = .clear
        collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary]
        let view = NSHostingView(rootView: PanelView(runner: runner))
        view.sizingOptions = [.preferredContentSize]
        contentView = view
    }

    override var canBecomeKey: Bool { false }

    /// Top right of the main display.
    func place() {
        guard let screen = NSScreen.screens.first else { return }
        contentView?.layoutSubtreeIfNeeded()
        let size = contentView?.fittingSize ?? frame.size
        let area = screen.visibleFrame
        setFrame(NSRect(x: area.maxX - size.width - 16, y: area.maxY - size.height - 16, width: size.width, height: size.height), display: true)
    }
}

/// A ring around the place where a click would land, while the user is asked about it.
final class Ring: NSPanel {
    init() {
        super.init(contentRect: NSRect(x: 0, y: 0, width: 64, height: 64), styleMask: [.nonactivatingPanel, .borderless], backing: .buffered, defer: false)
        level = .statusBar
        canHide = false
        hidesOnDeactivate = false
        isOpaque = false
        backgroundColor = .clear
        ignoresMouseEvents = true
        contentView = NSHostingView(rootView: Circle().strokeBorder(.red, lineWidth: 4).padding(4))
    }

    /// `x` and `y` count from the top left of the main display, as events do.
    func show(x: Double, y: Double) {
        guard let main = NSScreen.screens.first else { return }
        setFrameOrigin(NSPoint(x: x - 32, y: main.frame.maxY - y - 32))
        orderFrontRegardless()
    }
}

struct PanelView: View {
    @ObservedObject var runner: Runner

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            switch runner.phase {
            case .asking(let m): question(m)
            case .working(let what): progress(what)
            default: progress("")
            }
            if let said = runner.log.last(where: { $0.kind == .said }) {
                Text(said.text).font(.callout).fixedSize(horizontal: false, vertical: true)
            }
        }
        .padding(14)
        .frame(width: 340, alignment: .leading)
        .background(.regularMaterial, in: RoundedRectangle(cornerRadius: 14))
        .overlay(RoundedRectangle(cornerRadius: 14).strokeBorder(.separator))
    }

    private func progress(_ what: String) -> some View {
        HStack(spacing: 10) {
            ProgressView().controlSize(.small)
            Text(what).font(.callout.monospaced()).lineLimit(2)
            Spacer()
            stopButton
        }
    }

    private var stopButton: some View {
        Button(t("Stop (Esc)", "Stop (Échap)"), role: .destructive) { runner.stop() }
    }

    private func question(_ m: BrainMessage) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(t("Allow this action?", "Autoriser cette action ?")).font(.headline)
            Text(m.line ?? "").font(.body.monospaced()).lineLimit(6).fixedSize(horizontal: false, vertical: true)
            if m.outcome == "ask" {
                Label(m.reason ?? "", systemImage: "exclamationmark.triangle.fill").font(.callout).foregroundStyle(.orange)
            } else if m.events?.contains(where: { $0.kind == "mouse_down" && $0.x != nil }) == true {
                Text(t("The red ring shows the place.", "Le cercle rouge montre l'endroit.")).font(.callout).foregroundStyle(.secondary)
            }
            HStack {
                Button(t("Allow", "Autoriser")) { runner.answer(yes: true) }.buttonStyle(.borderedProminent)
                Button(t("No", "Non")) { runner.answer(yes: false) }
                Spacer()
                stopButton
            }
            if m.outcome == "score" {
                Button(t("Allow clicks and typing for this task", "Autoriser clics et frappe pour cette tâche")) { runner.answer(yes: true, always: true) }
                    .buttonStyle(.link)
            }
        }
    }
}
