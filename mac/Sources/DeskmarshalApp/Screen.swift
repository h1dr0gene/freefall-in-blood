import AppKit
import ImageIO
@preconcurrency import ScreenCaptureKit
import UniformTypeIdentifiers

/// Screenshots of the main display, as the model sees them.
enum Screen {
    struct Failure: Error { let why: String }

    struct Shot {
        let jpeg: Data
        /// The display, in points of the whole desktop.
        let bounds: CGRect
    }

    /// The longest side of a screenshot, in pixels: enough to read, and fewer tokens.
    static let longestSide = 1280.0

    /// Their windows never appear in a screenshot. From Freefall (MIT, see NOTICE):
    /// app/Sources/FreefallCore/PasswordManagers.swift.
    static let hiddenApps: Set<String> = [
        "com.1password.1password", "com.agilebits.onepassword7", "com.agilebits.onepassword-osx", "com.bitwarden.desktop",
        "org.keepassxc.keepassxc", "com.dashlane.dashlanephonefinal", "com.dashlane.Dashlane", "com.lastpass.LastPass",
        "me.proton.pass.electron", "ch.protonmail.pass", "com.apple.keychainaccess", "com.apple.Passwords", "com.apple.SecurityAgent",
    ]

    static var isAllowed: Bool { CGPreflightScreenCaptureAccess() }

    /// `withDeskmarshal` is for the self-test only: otherwise the model never sees this app.
    static func shoot(withDeskmarshal: Bool = false) async throws -> Shot {
        let content: SCShareableContent
        do {
            content = try await SCShareableContent.excludingDesktopWindows(false, onScreenWindowsOnly: true)
        } catch {
            throw Failure(why: t("Deskmarshal may not record the screen: allow it in System Settings, Privacy & Security, Screen Recording",
                                 "Deskmarshal n'a pas le droit de voir l'écran : autorise-le dans Réglages Système, Confidentialité et sécurité, Enregistrement de l'écran"))
        }
        let id = CGMainDisplayID()
        guard let display = content.displays.first(where: { $0.displayID == id }) ?? content.displays.first else {
            throw Failure(why: t("no display", "aucun écran"))
        }
        let me = ProcessInfo.processInfo.processIdentifier
        let hidden = content.applications.filter { hiddenApps.contains($0.bundleIdentifier) || ($0.processID == me && !withDeskmarshal) }
        let filter = SCContentFilter(display: display, excludingApplications: hidden, exceptingWindows: [])
        let bounds = CGDisplayBounds(display.displayID)
        let scale = min(1, longestSide / max(bounds.width, bounds.height))
        let config = SCStreamConfiguration()
        config.width = Int((bounds.width * scale).rounded())
        config.height = Int((bounds.height * scale).rounded())
        config.showsCursor = true
        let image = try await SCScreenshotManager.captureImage(contentFilter: filter, configuration: config)
        let data = NSMutableData()
        guard let out = CGImageDestinationCreateWithData(data, UTType.jpeg.identifier as CFString, 1, nil) else {
            throw Failure(why: t("no screenshot", "pas de capture d'écran"))
        }
        CGImageDestinationAddImage(out, image, [kCGImageDestinationLossyCompressionQuality: 0.75] as CFDictionary)
        guard CGImageDestinationFinalize(out) else { throw Failure(why: t("no screenshot", "pas de capture d'écran")) }
        return Shot(jpeg: data as Data, bounds: bounds)
    }
}
