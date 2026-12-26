import AppKit
import Combine
import SwiftUI

/// The windows, the panel and the Esc key around one `Runner`.
final class AppDelegate: NSObject, NSApplicationDelegate {
    let runner = Runner()
    private var window: NSWindow!
    private lazy var panel = TaskPanel(runner: runner)
    private lazy var ring = Ring()
    private var watching: [AnyCancellable] = []
    private var monitors: [Any?] = []

    func applicationDidFinishLaunching(_ notification: Notification) {
        _ = KeyboardLayout.shared
        NSApp.mainMenu = Self.menu()
        if let folder = SelfTest.folder {
            SelfTest.run(runner: runner, folder: folder)
            return
        }
        window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 640, height: 600), styleMask: [.titled, .closable, .miniaturizable, .resizable], backing: .buffered, defer: false)
        window.title = "Actwell"
        window.isReleasedWhenClosed = false
        window.contentView = NSHostingView(rootView: MainView(runner: runner))
        window.center()
        show()
        follow()
        if let folder = VoiceTest.folder {
            VoiceTest.run(runner: runner, window: window, folder: folder)
        } else {
            // What a crash may have left of a voice.
            DispatchQueue.global().async { _ = VoiceAnswer.ask("forget") }
        }
    }

    func applicationShouldHandleReopen(_ sender: NSApplication, hasVisibleWindows: Bool) -> Bool {
        if !runner.isBusy { show() }
        return true
    }

    func applicationWillTerminate(_ notification: Notification) {
        Voice.shared.cancel()
        runner.shutDown()
    }

    private func show() {
        NSApp.activate()
        window.makeKeyAndOrderFront(nil)
    }

    private func follow() {
        runner.onStart = { [self] in
            // Give the screen back to the app that the user was in.
            NSApp.hide(nil)
            panel.place()
            panel.orderFrontRegardless()
        }
        runner.onEnd = { [self] in
            ring.orderOut(nil)
            panel.orderOut(nil)
            NSApp.unhide(nil)
            show()
        }
        // Events that Actwell posts go through its panel, to what is under it.
        runner.onPosting = { [self] on in panel.ignoresMouseEvents = on }
        runner.objectWillChange.receive(on: DispatchQueue.main).sink { [self] in
            guard runner.isBusy else { return }
            panel.place()
            if case .asking(let m) = runner.phase, let e = m.events?.last(where: { $0.kind.hasPrefix("mouse_") && $0.x != nil }), let x = e.x, let y = e.y {
                ring.show(x: x, y: y)
            } else {
                ring.orderOut(nil)
            }
        }.store(in: &watching)
        // Esc stops a task from anywhere, unless Actwell pressed it.
        let stopOnEsc: (NSEvent) -> Void = { [self] e in
            if e.keyCode == 53, !InputPoster.isOurs(e.cgEvent) { runner.stop() }
        }
        monitors.append(NSEvent.addGlobalMonitorForEvents(matching: .keyDown, handler: stopOnEsc))
        // A model cannot press Allow or change the settings: Actwell's windows ignore its events.
        monitors.append(NSEvent.addLocalMonitorForEvents(matching: [.keyDown, .keyUp, .leftMouseDown, .leftMouseUp, .leftMouseDragged, .rightMouseDown, .rightMouseUp, .otherMouseDown, .otherMouseUp, .scrollWheel]) { e in
            if InputPoster.isOurs(e.cgEvent) { return nil }
            if e.type == .keyDown { stopOnEsc(e) }
            return e
        })
    }

    /// The menus that copy, paste and quit need.
    private static func menu() -> NSMenu {
        let bar = NSMenu()
        func add(_ title: String, _ items: [(String, Selector, String)]) {
            let menu = NSMenu(title: title)
            for i in items { menu.addItem(withTitle: i.0, action: i.1, keyEquivalent: i.2) }
            let item = NSMenuItem()
            item.submenu = menu
            bar.addItem(item)
        }
        add("Actwell", [(t("Hide Actwell", "Masquer Actwell"), #selector(NSApplication.hide(_:)), "h"), (t("Quit Actwell", "Quitter Actwell"), #selector(NSApplication.terminate(_:)), "q")])
        add(t("Edit", "Édition"), [
            (t("Undo", "Annuler"), Selector(("undo:")), "z"), (t("Cut", "Couper"), #selector(NSText.cut(_:)), "x"),
            (t("Copy", "Copier"), #selector(NSText.copy(_:)), "c"), (t("Paste", "Coller"), #selector(NSText.paste(_:)), "v"),
            (t("Select All", "Tout sélectionner"), #selector(NSText.selectAll(_:)), "a"),
        ])
        add(t("Window", "Fenêtre"), [(t("Close", "Fermer"), #selector(NSWindow.performClose(_:)), "w"), (t("Minimize", "Réduire"), #selector(NSWindow.performMiniaturize(_:)), "m")])
        return bar
    }
}

let app = NSApplication.shared
let delegate = AppDelegate()
app.delegate = delegate
app.setActivationPolicy(.regular)
app.run()
