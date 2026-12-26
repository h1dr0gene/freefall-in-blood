import AppKit
import CoreGraphics

/// One mouse or keyboard event, planned by the brain (see act/events.blood).
struct InputEvent: Decodable {
    let kind: String
    var x, y: Double?
    var button: String?
    var clicks: Int64?
    var dx, dy: Int32?
    var ms: UInt32?
    var key: String?
    var code: UInt16?
    var text: String?
    var flags: UInt64?
}

/// Posts events as if the user's own mouse and keyboard had made them. Adapted from Freefall (MIT,
/// see NOTICE): app/Sources/DeskmarshalClient/EventPoster.swift. Used from one queue at a time.
final class InputPoster {
    /// Marks the events that Deskmarshal posts, so that the app can tell them from the user's.
    static let mark: Int64 = 0x46_52_45_45

    struct Failure: Error { let why: String }

    private let source: CGEventSource?
    private var point: CGPoint?
    /// What is down now. The key keeps its stroke, in case the keyboard layout changes meanwhile.
    private var keys: [(name: String, stroke: KeyStroke)] = []
    private var button: String?

    /// How an event leaves. The self-test writes them down instead.
    private let deliver: (CGEvent) -> Void

    init(deliver: @escaping (CGEvent) -> Void = { $0.post(tap: .cghidEventTap) }) {
        self.deliver = deliver
        source = CGEventSource(stateID: .privateState)
        source?.userData = Self.mark
        // Let our events through right after real user input.
        source?.localEventsSuppressionInterval = 0
    }

    static func isOurs(_ event: CGEvent?) -> Bool { event?.getIntegerValueField(.eventSourceUserData) == mark }

    private func send(_ event: CGEvent, flags: UInt64) {
        event.setIntegerValueField(.eventSourceUserData, value: Self.mark)
        event.flags = CGEventFlags(rawValue: flags)
        deliver(event)
    }

    private func types(_ button: String) -> (down: CGEventType, up: CGEventType, drag: CGEventType, button: CGMouseButton) {
        switch button {
        case "right": return (.rightMouseDown, .rightMouseUp, .rightMouseDragged, .right)
        case "middle": return (.otherMouseDown, .otherMouseUp, .otherMouseDragged, .center)
        default: return (.leftMouseDown, .leftMouseUp, .leftMouseDragged, .left)
        }
    }

    func post(_ e: InputEvent) throws {
        let flags = e.flags ?? 0
        let place = e.x.flatMap { x in e.y.map { CGPoint(x: x, y: $0) } } ?? point ?? CGEvent(source: nil)?.location ?? .zero
        switch e.kind {
        case "sleep":
            usleep((e.ms ?? 0) * 1000)
        case "mouse_move", "mouse_down", "mouse_up", "mouse_drag":
            let name = e.button ?? "left"
            let t = types(name)
            let type = ["mouse_down": t.down, "mouse_up": t.up, "mouse_drag": t.drag][e.kind] ?? .mouseMoved
            guard let event = CGEvent(mouseEventSource: source, mouseType: type, mouseCursorPosition: place, mouseButton: t.button) else {
                throw Failure(why: "macOS refused a mouse event")
            }
            if e.kind == "mouse_down" || e.kind == "mouse_up" {
                event.setIntegerValueField(.mouseEventClickState, value: e.clicks ?? 1)
                button = e.kind == "mouse_down" ? name : nil
            }
            send(event, flags: flags)
            point = place
        case "scroll":
            guard let event = CGEvent(scrollWheelEvent2Source: source, units: .line, wheelCount: 2, wheel1: e.dy ?? 0, wheel2: e.dx ?? 0, wheel3: 0) else {
                throw Failure(why: "macOS refused a scroll event")
            }
            event.location = place
            send(event, flags: flags)
        case "key_down", "key_up":
            try postKey(e, flags: flags)
        case "unicode":
            let units = Array((e.text ?? "").utf16)
            for down in [true, false] {
                guard let event = CGEvent(keyboardEventSource: source, virtualKey: 0, keyDown: down) else {
                    throw Failure(why: "macOS refused typed text")
                }
                event.keyboardSetUnicodeString(stringLength: units.count, unicodeString: units)
                send(event, flags: flags)
            }
        default:
            throw Failure(why: "unknown event \(e.kind)")
        }
    }

    private func postKey(_ e: InputEvent, flags: UInt64) throws {
        let name = e.key ?? ""
        let down = e.kind == "key_down"
        // A letter follows the user's layout: on AZERTY, the code of "a" on a US keyboard is "q".
        let known = keys.last { $0.name == name }?.stroke
        let layout = name.count == 1 ? KeyboardLayout.shared.stroke(for: name) : e.code.map { KeyStroke(code: $0) }
        guard let stroke = known ?? layout else { throw Failure(why: "this keyboard has no key \(name)") }
        guard let event = CGEvent(keyboardEventSource: source, virtualKey: stroke.code, keyDown: down) else {
            throw Failure(why: "macOS refused a key event")
        }
        send(event, flags: flags | stroke.flags)
        if down { keys.append((name, stroke)) } else { keys.removeAll { $0.name == name } }
    }

    /// Let go of everything that is still down, whatever the brain was doing.
    func releaseAll() {
        if let b = button { try? post(InputEvent(kind: "mouse_up", button: b)) }
        for k in keys.reversed() { try? post(InputEvent(kind: "key_up", key: k.name)) }
        keys = []
        button = nil
    }
}
