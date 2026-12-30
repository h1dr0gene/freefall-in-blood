import AppKit
import AVFoundation
import CryptoKit
import SwiftUI

/// Why there is no text, in words for the user. The names are those of the brain (voice/sound.blood).
private func sayWhy(_ why: String) -> String {
    switch why {
    case "short": return t("That was too short. Click the microphone, speak, then click again.", "C'était trop court. Clique sur le micro, parle, puis clique encore.")
    case "long": return t("That was too long: two minutes at most.", "C'était trop long : deux minutes au plus.")
    case "silent": return t("The microphone gives no sound. Choose another one in System Settings > Sound > Input.", "Le micro ne donne aucun son. Choisis-en un autre dans Réglages Système > Son > Entrée.")
    case "no_words": return t("I heard no words. Try again, a little closer to the microphone.", "Je n'ai entendu aucun mot. Réessaie, un peu plus près du micro.")
    case "no_mic": return t("No microphone was found. Plug one in, or type your task.", "Aucun micro trouvé. Branche-en un, ou écris ta tâche.")
    case "not_allowed": return t("macOS does not allow the microphone. Turn it on in System Settings > Privacy & Security > Microphone.", "macOS n'autorise pas le micro. Active-le dans Réglages Système > Confidentialité et sécurité > Micro.")
    case "no_room": return t("There is not enough free space on the disk: 1.3 GB are needed.", "Il n'y a pas assez de place sur le disque : il faut 1,3 Go.")
    case "no_network": return t("The download stopped. Check the internet connection, then click the microphone again: it continues where it was.",
                                "Le téléchargement s'est arrêté. Vérifie la connexion internet, puis reclique sur le micro : il reprend où il en était.")
    case "bad_file": return t("The downloaded file is damaged, so it was thrown away. Try again.", "Le fichier téléchargé est abîmé, il a été jeté. Réessaie.")
    default: return t("The speech recognition did not work. Try again, or type your task.", "La reconnaissance vocale n'a pas marché. Réessaie, ou écris ta tâche.")
    }
}

/// `why`, for `sayWhy`.
struct VoiceTrouble: Error { let why: String }

// MARK: The microphone

/// What gives the sound: 16 000 samples a second, 16 bits, one channel. The voice test has its own.
protocol SoundSource: AnyObject {
    /// From 0 to 1, for the user to see.
    var level: Double { get }
    var isFull: Bool { get }
    func start(seconds: Int) throws
    /// Stop, and give what was heard.
    func finish() -> Data
}

final class Microphone: SoundSource {
    private let engine = AVAudioEngine()
    private let lock = NSLock()
    private var sound = Data()
    private var loudness = 0.0
    private var most = 0

    var level: Double { locked { loudness } }
    var isFull: Bool { locked { most > 0 && sound.count >= most } }

    private func locked<T>(_ work: () -> T) -> T {
        lock.lock()
        defer { lock.unlock() }
        return work()
    }

    func start(seconds: Int) throws {
        guard AVCaptureDevice.default(for: .audio) != nil else { throw VoiceTrouble(why: "no_mic") }
        let input = engine.inputNode
        let from = input.outputFormat(forBus: 0)
        guard from.sampleRate > 0, from.channelCount > 0,
              let to = AVAudioFormat(commonFormat: .pcmFormatInt16, sampleRate: 16_000, channels: 1, interleaved: true),
              let converter = AVAudioConverter(from: from, to: to)
        else { throw VoiceTrouble(why: "no_mic") }
        locked { most = seconds * 32_000 }
        input.installTap(onBus: 0, bufferSize: 4096, format: from) { [weak self] piece, _ in
            guard let out = AVAudioPCMBuffer(pcmFormat: to, frameCapacity: AVAudioFrameCount(Double(piece.frameLength) * 16_000 / from.sampleRate) + 64) else { return }
            var given = false
            converter.convert(to: out, error: nil) { _, status in
                status.pointee = given ? .noDataNow : .haveData
                defer { given = true }
                return given ? nil : piece
            }
            guard let samples = out.int16ChannelData?[0], out.frameLength > 0 else { return }
            let heard = UnsafeBufferPointer(start: samples, count: Int(out.frameLength))
            let loudest = heard.reduce(0) { max($0, abs(Int($1))) }
            self?.locked {
                self?.loudness = min(1, Double(loudest) / 12_000)
                if let self, self.sound.count < self.most { self.sound.append(Data(buffer: heard)) }
            }
        }
        do { try engine.start() } catch { throw VoiceTrouble(why: "no_mic") }
    }

    func finish() -> Data {
        engine.inputNode.removeTap(onBus: 0)
        engine.stop()
        return locked { sound }
    }
}

// MARK: The model

/// What `voice`, `voice forget` and `voice hear` answer.
struct VoiceAnswer: Decodable {
    var ready: Bool?
    var folder, url, sha256, text, why: String?
    var bytes, max_seconds: Int?
    var files: [String]?

    static func ask(_ more: String...) -> VoiceAnswer {
        let p = Process()
        p.executableURL = Brain.executable
        p.arguments = ["voice"] + more
        p.environment = Brain.environment([:])
        let out = Pipe()
        p.standardOutput = out
        p.standardError = FileHandle.nullDevice
        guard (try? p.run()) != nil else { return VoiceAnswer(why: "failed") }
        let data = out.fileHandleForReading.readDataToEndOfFile()
        p.waitUntilExit()
        return (try? JSONDecoder().decode(VoiceAnswer.self, from: data)) ?? VoiceAnswer(why: "failed")
    }
}

/// The brain reads a sound (`voice hear`). It holds the sound and stops by itself when `cancel`, or the
/// end of the app, closes its input.
final class VoiceReading {
    private let process = Process()
    private let input = Pipe()
    private let output = Pipe()
    private let lock = NSLock()
    private var isCancelled = false

    /// Give the sound, a WAV file, and wait for the answer. It has ended when this returns.
    func answer(_ sound: Data) -> VoiceAnswer {
        process.executableURL = Brain.executable
        process.arguments = ["voice", "hear"]
        process.environment = Brain.environment([:])
        process.standardInput = input
        process.standardOutput = output
        process.standardError = FileHandle.nullDevice
        // A brain that ends while the app writes to it must not end the app.
        signal(SIGPIPE, SIG_IGN)
        lock.lock()
        let started = !isCancelled && (try? process.run()) != nil
        lock.unlock()
        guard started else { return VoiceAnswer(why: "failed") }
        // The brain stops the speech program itself, so it gets a chance to before it is stopped.
        let late = DispatchWorkItem { [self] in
            DispatchQueue.global().async { self.cancel() }
            DispatchQueue.global().asyncAfter(deadline: .now() + 10) { if self.process.isRunning { self.process.terminate() } }
        }
        DispatchQueue.global().asyncAfter(deadline: .now() + 120, execute: late)
        defer { late.cancel() }
        // A piece at a time, so that `cancel` can come between.
        let all = Data("\(sound.count)\n".utf8) + sound
        var at = 0
        while at < all.count {
            let end = min(at + 32_768, all.count)
            lock.lock()
            let went = !isCancelled && (try? input.fileHandleForWriting.write(contentsOf: all[at..<end])) != nil
            lock.unlock()
            if !went { break }
            at = end
        }
        // The brain ends after its answer.
        let data = output.fileHandleForReading.readDataToEndOfFile()
        process.waitUntilExit()
        cancel()
        return (try? JSONDecoder().decode(VoiceAnswer.self, from: data)) ?? VoiceAnswer(why: "failed")
    }

    func cancel() {
        lock.lock()
        defer { lock.unlock() }
        if isCancelled { return }
        isCancelled = true
        try? input.fileHandleForWriting.close()
    }
}

/// Gets the model, checks it and unpacks it. What was already downloaded is kept for the next time.
/// One installation at a time, whatever the app: each holds a lock, which the system lets go of when an
/// app dies.
final class VoiceDownload: NSObject, URLSessionDataDelegate {
    private let model: VoiceAnswer
    private let onProgress: (Double) -> Void
    private let onEnd: (String?) -> Void
    private let isReady: () -> Bool
    private let folder, part: URL
    private var held: Int32 = -1
    private var tar: Process?
    private var session: URLSession?
    private var file: FileHandle?
    private var have = 0
    private var cancelled = false
    /// Everything but `cancel` runs here.
    private let queue = OperationQueue()
    private let lock = NSLock()

    /// `onEnd` gets nothing when it worked, or a reason. Neither is called on the main thread.
    init(_ model: VoiceAnswer, onProgress: @escaping (Double) -> Void, onEnd: @escaping (String?) -> Void, isReady: @escaping () -> Bool = { VoiceAnswer.ask().ready == true }) {
        self.model = model
        self.onProgress = onProgress
        self.onEnd = onEnd
        self.isReady = isReady
        folder = URL(fileURLWithPath: model.folder ?? "")
        part = folder.appendingPathExtension("part")
        super.init()
        queue.maxConcurrentOperationCount = 1
        queue.addOperation { self.begin() }
    }

    private var isCancelled: Bool {
        lock.lock()
        defer { lock.unlock() }
        return cancelled
    }

    func cancel() {
        lock.lock()
        cancelled = true
        if let tar, tar.isRunning { tar.terminate() }
        lock.unlock()
        queue.addOperation { self.session?.invalidateAndCancel() }
    }

    private func end(_ why: String?) {
        if held >= 0 { close(held) }
        held = -1
        onEnd(why)
    }

    /// Wait for another installation, and show how far it is. No when the user cancelled.
    private func takeLock() -> Bool {
        held = open(folder.appendingPathExtension("lock").path, O_RDWR | O_CREAT | O_CLOEXEC, 0o600)
        if held < 0 { return false }
        while flock(held, LOCK_EX | LOCK_NB) != 0 {
            if let there = try? FileManager.default.attributesOfItem(atPath: part.path)[.size] as? Int { onProgress(min(1, Double(there) / Double(model.bytes ?? 1))) }
            usleep(200_000)
            if isCancelled { return false }
        }
        return true
    }

    private func begin() {
        guard !isCancelled, let size = model.bytes, let address = model.url.flatMap(URL.init(string:)) else { return end("failed") }
        let top = folder.deletingLastPathComponent()
        try? FileManager.default.createDirectory(at: top, withIntermediateDirectories: true, attributes: [.posixPermissions: 0o700])
        guard takeLock() else { return end("failed") }
        // Another app may have done it since the user was asked.
        if isReady() { return end(nil) }
        have = (try? FileManager.default.attributesOfItem(atPath: part.path)[.size] as? Int) ?? 0
        if have > size {
            try? FileManager.default.removeItem(at: part)
            have = 0
        }
        let free = (try? top.resourceValues(forKeys: [.volumeAvailableCapacityForImportantUsageKey]).volumeAvailableCapacityForImportantUsage) ?? 0
        if free > 0 && free < Int64(1_300_000_000 - have) { return end("no_room") }
        if have == size { return install() }
        if have == 0 { FileManager.default.createFile(atPath: part.path, contents: nil, attributes: [.posixPermissions: 0o600]) }
        guard let f = try? FileHandle(forWritingTo: part) else { return end("failed") }
        _ = try? f.seekToEnd()
        file = f
        var request = URLRequest(url: address, cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: 30)
        if have > 0 { request.setValue("bytes=\(have)-", forHTTPHeaderField: "Range") }
        let s = URLSession(configuration: .ephemeral, delegate: self, delegateQueue: queue)
        session = s
        s.dataTask(with: request).resume()
    }

    func urlSession(_ session: URLSession, dataTask: URLSessionDataTask, didReceive response: URLResponse, completionHandler: @escaping (URLSession.ResponseDisposition) -> Void) {
        let status = (response as? HTTPURLResponse)?.statusCode ?? 0
        if status == 200 && have > 0 {
            // The server starts again from the beginning.
            try? file?.truncate(atOffset: 0)
            have = 0
        }
        completionHandler(status == 200 || status == 206 ? .allow : .cancel)
    }

    func urlSession(_ session: URLSession, dataTask: URLSessionDataTask, didReceive data: Data) {
        do { try file?.write(contentsOf: data) } catch { return dataTask.cancel() }
        have += data.count
        onProgress(Double(have) / Double(model.bytes ?? 1))
        if have > model.bytes ?? 0 { dataTask.cancel() }
    }

    func urlSession(_ session: URLSession, task: URLSessionTask, didCompleteWithError error: Error?) {
        try? file?.close()
        session.finishTasksAndInvalidate()
        if have < model.bytes ?? 0 { return end("no_network") }
        install()
    }

    private func install() {
        onProgress(1)
        guard let f = try? FileHandle(forReadingFrom: part) else { return end("failed") }
        defer { try? f.close() }
        var digest = SHA256()
        while !isCancelled, let piece = autoreleasepool(invoking: { try? f.read(upToCount: 1 << 20) }), !piece.isEmpty { digest.update(data: piece) }
        if isCancelled { return end("failed") }
        if digest.finalize().map({ String(format: "%02x", $0) }).joined() != model.sha256 {
            try? FileManager.default.removeItem(at: part)
            return end("bad_file")
        }
        let files = FileManager.default
        let fresh = folder.appendingPathExtension("new")
        do {
            try? files.removeItem(at: fresh)
            try files.createDirectory(at: fresh, withIntermediateDirectories: false, attributes: [.posixPermissions: 0o700])
            // From the file that is still open, so what is unpacked is what was checked.
            try f.seek(toOffset: 0)
            let tar = Process()
            tar.executableURL = URL(fileURLWithPath: "/usr/bin/tar")
            tar.arguments = ["-xjf", "-", "-C", fresh.path, "--strip-components", "1"] + (model.files ?? []).map { "*/\($0)" }
            tar.standardInput = f
            tar.standardOutput = FileHandle.nullDevice
            tar.standardError = FileHandle.nullDevice
            lock.lock()
            let started = !cancelled && (try? tar.run()) != nil
            if started { self.tar = tar }
            lock.unlock()
            guard started else { return end("failed") }
            tar.waitUntilExit()
            if isCancelled || tar.terminationStatus != 0 { return end("failed") }
            try? files.removeItem(at: folder)
            try files.moveItem(at: fresh, to: folder)
            try? files.removeItem(at: part)
            end(nil)
        } catch { end("failed") }
    }
}

// MARK: What the button does

/// Click, speak, click again: the words are in the task field, where the user reads them before
/// starting. The sound is read on this Mac (voice/ in the Blood program) and never leaves it. The same
/// as desktop/actwell_app/voice.py. Everything here is for the main thread.
final class Voice: ObservableObject {
    enum Phase { case idle, looking, offer, getting, recording, reading }

    static let shared = Voice()

    @Published private(set) var phase = Phase.idle
    @Published private(set) var note = ""
    @Published private(set) var progress = 0.0
    @Published private(set) var level = 0.0
    /// The words that were just heard, until the task field takes them.
    @Published var heard: String?
    private(set) var model = VoiceAnswer()

    /// For the voice test.
    var makeSource: () -> SoundSource = { Microphone() }
    var mayListen: (@escaping (Bool) -> Void) -> Void = { AVCaptureDevice.requestAccess(for: .audio, completionHandler: $0) }

    private var source: SoundSource?
    private var download: VoiceDownload?
    /// The sound that is being read, for `cancel`.
    private(set) var reading: VoiceReading?
    private var monitors: [Any?] = []
    private var clock: Timer?
    /// Each use has its own number; what an old one still says is not heard.
    private var turn = 0
    private let work = DispatchQueue(label: "voice", qos: .userInitiated, attributes: .concurrent)

    /// The microphone is on, or its sound is being read.
    var isOpen: Bool { phase == .recording || phase == .reading }

    private func show(_ phase: Phase, _ note: String = "") {
        if phase != .recording && phase != .reading { stopWatching() }
        self.note = note
        self.phase = phase
    }

    /// Do `job` away from the window, then `then` with its result, unless the user cancelled.
    private func later<T>(_ job: @escaping () -> T, _ then: @escaping (T) -> Void) {
        let mine = turn
        work.async {
            let result = job()
            DispatchQueue.main.async { if self.turn == mine { then(result) } }
        }
    }

    // From the user

    func press() {
        switch phase {
        case .recording: read()
        case .idle, .offer:
            turn += 1
            show(.looking)
            later({ VoiceAnswer.ask() }) { self.looked($0) }
        default: break
        }
    }

    /// Esc, the Cancel button, the end of the app. The sound is thrown away.
    func cancel() {
        turn += 1
        reading?.cancel()
        reading = nil
        _ = source?.finish()
        source = nil
        download?.cancel()
        download = nil
        show(.idle)
    }

    /// A task starts. A download goes on.
    func close() {
        if phase != .getting { cancel() }
    }

    func getModel() {
        guard phase == .offer else { return }
        turn += 1
        let mine = turn
        progress = 0
        show(.getting)
        var shown = -1
        download = VoiceDownload(model, onProgress: { part in
            let hundredth = Int(part * 100)
            if hundredth == shown { return }
            shown = hundredth
            DispatchQueue.main.async { if self.turn == mine { self.progress = part } }
        }, onEnd: { why in
            DispatchQueue.main.async {
                guard self.turn == mine else { return }
                self.download = nil
                self.show(.idle, why.map(sayWhy) ?? t("Ready. Click the microphone and speak.", "C'est prêt. Clique sur le micro et parle."))
            }
        })
    }

    // What follows

    private func looked(_ answer: VoiceAnswer) {
        if let why = answer.why { return show(.idle, sayWhy(why)) }
        model = answer
        if answer.ready != true { return show(.offer) }
        let mine = turn
        mayListen { yes in
            DispatchQueue.main.async {
                guard self.turn == mine else { return }
                if yes { self.record() } else { self.show(.idle, sayWhy("not_allowed")) }
            }
        }
    }

    private func record() {
        let source = makeSource()
        do { try source.start(seconds: model.max_seconds ?? 120) } catch {
            return show(.idle, sayWhy((error as? VoiceTrouble)?.why ?? "failed"))
        }
        self.source = source
        show(.recording)
        clock = Timer.scheduledTimer(withTimeInterval: 0.08, repeats: true) { [weak self] _ in
            guard let self, let source = self.source else { return }
            self.level = source.level
            if source.isFull { self.read() }
        }
        // Esc, from any app.
        let isEsc: (NSEvent) -> Bool = { $0.keyCode == 53 && !InputPoster.isOurs($0.cgEvent) }
        monitors = [
            NSEvent.addGlobalMonitorForEvents(matching: .keyDown) { [weak self] e in if isEsc(e) { self?.cancel() } },
            NSEvent.addLocalMonitorForEvents(matching: .keyDown) { [weak self] e in
                guard isEsc(e) else { return e }
                self?.cancel()
                return nil
            },
        ]
    }

    private func stopWatching() {
        clock?.invalidate()
        clock = nil
        level = 0
        for case let m? in monitors { NSEvent.removeMonitor(m) }
        monitors = []
    }

    private func read() {
        guard phase == .recording, let source else { return }
        self.source = nil
        show(.reading)
        // `cancel` stops it, also when it has not started.
        let reading = VoiceReading()
        self.reading = reading
        later({ () -> VoiceAnswer in
            // The end of the last word is still on its way.
            usleep(200_000)
            return reading.answer(Self.wav(source.finish()))
        }) { answer in
            self.reading = nil
            if let text = answer.text {
                self.show(.idle, t("Read it again, then start.", "Relis, puis lance."))
                self.heard = text
            } else { self.show(.idle, sayWhy(answer.why ?? "failed")) }
        }
    }

    static func wav(_ sound: Data) -> Data {
        var out = Data()
        func number(_ n: Int, _ bytes: Int) { for i in 0..<bytes { out.append(UInt8(n >> (8 * i) & 255)) } }
        out.append(Data("RIFF".utf8))
        number(36 + sound.count, 4)
        out.append(Data("WAVEfmt ".utf8))
        for (n, bytes) in [(16, 4), (1, 2), (1, 2), (16_000, 4), (32_000, 4), (2, 2), (16, 2)] { number(n, bytes) }
        out.append(Data("data".utf8))
        number(sound.count, 4)
        return out + sound
    }
}

// MARK: What the user sees

/// The microphone, right of the task field.
struct VoiceButton: View {
    @ObservedObject private var voice = Voice.shared

    var body: some View {
        let on = voice.phase == .recording
        Button { voice.press() } label: {
            Image(systemName: "mic.fill").font(.system(size: 17))
                .foregroundStyle(on ? Color.white : Color.accentColor)
                .frame(width: 38, height: 38)
                .background(on ? AnyShapeStyle(Color.red) : AnyShapeStyle(.quaternary), in: Circle())
                .overlay(Circle().stroke(Color.red.opacity(on ? 0.35 : 0), lineWidth: 2 + 6 * voice.level))
                .contentShape(Circle())
        }
        .buttonStyle(.plain)
        .disabled([.looking, .getting, .reading].contains(voice.phase))
        .help(t("Speak instead of typing", "Parler au lieu d'écrire"))
        .accessibilityLabel(on ? t("Stop listening", "Arrêter l'écoute") : t("Dictate the task", "Dicter la tâche"))
    }
}

/// Under the task field: what happens with the voice. It also puts the words in the field.
struct VoiceLine: View {
    @Binding var text: String
    @ObservedObject private var voice = Voice.shared

    var body: some View {
        // The stack is there also when it is empty, to hear of new words.
        VStack(alignment: .leading, spacing: 0) { content }
            .fixedSize(horizontal: false, vertical: true)
            .onAppear(perform: take)
            .onChange(of: voice.heard) { take() }
    }

    private func take() {
        guard let words = voice.heard else { return }
        voice.heard = nil
        text += (text.isEmpty || text.last?.isWhitespace == true ? "" : " ") + words
    }

    @ViewBuilder private var content: some View {
        switch voice.phase {
        case .recording: Text(t("Listening… Click the microphone when you are done. Esc cancels.", "Je t'écoute… Clique sur le micro quand tu as fini. Échap annule."))
        case .reading: Text(t("Writing what you said…", "J'écris ce que tu as dit…"))
        case .offer:
            let size = Int((Double(voice.model.bytes ?? 0) / 1e7).rounded()) * 10
            VStack(alignment: .leading, spacing: 8) {
                Text(t("To understand your voice, the app needs a download of \(size) MB, once. After that, your voice stays on this Mac: only the text goes to the AI you chose.",
                       "Pour comprendre ta voix, l'app doit télécharger \(size) Mo, une seule fois. Ensuite, ta voix reste sur ce Mac : seul le texte va à l'IA que tu as choisie."))
                HStack {
                    Button(t("Download", "Télécharger")) { voice.getModel() }.buttonStyle(.borderedProminent)
                    Button(t("Not now", "Pas maintenant")) { voice.cancel() }
                }
            }
        case .getting:
            VStack(alignment: .leading, spacing: 6) {
                Text(voice.progress >= 1 ? t("Installing… about a minute.", "Installation… environ une minute.")
                    : t("Downloading… \(Int(voice.progress * 100))%", "Téléchargement… \(Int(voice.progress * 100)) %"))
                ProgressView(value: min(1, voice.progress))
                Button(t("Cancel", "Annuler")) { voice.cancel() }
            }
        case .idle, .looking: if !voice.note.isEmpty { Text(voice.note) }
        }
    }
}
