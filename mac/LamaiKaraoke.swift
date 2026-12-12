// Lamai Karaoke.app — เปิดเหมือนโปรแกรมทั่วไป ไม่ต้องใช้ Terminal
//   - เปิดแอป = เริ่มเซิร์ฟเวอร์ (Python ในโฟลเดอร์โปรเจกต์) แล้วแสดงหน้าจอคาราโอเกะในหน้าต่างของแอปเอง
//   - ปิดหน้าต่าง / Cmd+Q = หยุดเซิร์ฟเวอร์ด้วย
//   - ถ้ามีเซิร์ฟเวอร์เปิดอยู่แล้ว (เช่น รันจาก ./start.sh) ใช้ตัวนั้นเลย และไม่ปิดมันตอนออก
// สร้างด้วย mac/build.sh (ไม่ต้องใช้ Xcode)
import Cocoa
import ServiceManagement
import WebKit

let PORT = 8765
let BASE = "http://127.0.0.1:\(PORT)"

// ภาษาของเมนู/ข้อความในแอป ตามที่เลือกในหน้าเว็บ (ปุ่ม TH/DE ส่งมาทาง messageHandler "lamai")
// ยังไม่เคยเลือก: ตามภาษาของระบบ (เยอรมัน = de, นอกนั้นไทย)
var appLang: String {
    if let l = UserDefaults.standard.string(forKey: "lang"), ["th", "de"].contains(l) { return l }
    return Locale.preferredLanguages.first?.hasPrefix("de") == true ? "de" : "th"
}
func L(_ th: String, _ de: String) -> String { appLang == "de" ? de : th }

final class AppDelegate: NSObject, NSApplicationDelegate, WKNavigationDelegate, WKUIDelegate, WKScriptMessageHandler {
    var window: NSWindow!
    var web: WKWebView!
    var loading: NSTextField!
    var server: Process?
    var ownsServer = false
    var readyTimer: Timer?
    var startedAt = Date()
    let projectDir = Bundle.main.object(forInfoDictionaryKey: "LKProjectDir") as? String ?? ""
    lazy var logURL: URL = {
        let dir = FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Library/Logs/Lamai Karaoke")
        try? FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        return dir.appendingPathComponent("server.log")
    }()

    // MARK: - lifecycle

    func applicationDidFinishLaunching(_ note: Notification) {
        buildMenu()
        buildWindow()
        isServerUp { up in
            if up { self.ownsServer = false } else { self.startServer() }
            self.waitForServer()
        }
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ app: NSApplication) -> Bool { true }

    func applicationWillTerminate(_ note: Notification) { stopServer() }

    // MARK: - window

    func buildWindow() {
        let cfg = WKWebViewConfiguration()
        cfg.mediaTypesRequiringUserActionForPlayback = []         // เล่นเสียงได้เลยเมื่อรีโมตสั่ง (ไม่ต้องแตะจอก่อน)
        cfg.preferences.isElementFullscreenEnabled = true         // โหมดจอใหญ่
        cfg.preferences.setValue(true, forKey: "developerExtrasEnabled")  // คลิกขวา > Inspect ไว้ดูปัญหา
        cfg.userContentController.add(self, name: "lamai")        // หน้าเว็บบอกภาษาที่เลือก
        web = WKWebView(frame: .zero, configuration: cfg)
        web.navigationDelegate = self
        web.uiDelegate = self
        web.allowsBackForwardNavigationGestures = false
        web.isHidden = true

        window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 1440, height: 900),
                          styleMask: [.titled, .closable, .miniaturizable, .resizable],
                          backing: .buffered, defer: false)
        window.title = "Lamai Karaoke"
        window.minSize = NSSize(width: 820, height: 560)
        window.backgroundColor = NSColor(red: 0.043, green: 0.039, blue: 0.063, alpha: 1)
        window.collectionBehavior = [.fullScreenPrimary]
        window.center()
        window.setFrameAutosaveName("LamaiKaraokeMain")  // จำขนาด/ตำแหน่งหน้าต่าง

        let root = NSView()
        web.translatesAutoresizingMaskIntoConstraints = false
        root.addSubview(web)
        loading = NSTextField(labelWithString: L("กำลังเปิด Lamai Karaoke…", "Lamai Karaoke wird geöffnet…"))
        loading.font = .systemFont(ofSize: 18, weight: .medium)
        loading.textColor = NSColor(white: 1, alpha: 0.7)
        loading.alignment = .center
        loading.maximumNumberOfLines = 0
        loading.translatesAutoresizingMaskIntoConstraints = false
        root.addSubview(loading)
        NSLayoutConstraint.activate([
            web.leadingAnchor.constraint(equalTo: root.leadingAnchor),
            web.trailingAnchor.constraint(equalTo: root.trailingAnchor),
            web.topAnchor.constraint(equalTo: root.topAnchor),
            web.bottomAnchor.constraint(equalTo: root.bottomAnchor),
            loading.centerXAnchor.constraint(equalTo: root.centerXAnchor),
            loading.centerYAnchor.constraint(equalTo: root.centerYAnchor),
            loading.widthAnchor.constraint(lessThanOrEqualToConstant: 560),
        ])
        window.contentView = root
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
    }

    func showMessage(_ text: String) {
        loading.stringValue = text
        loading.isHidden = false
        web.isHidden = true
    }

    // MARK: - server

    func isServerUp(_ done: @escaping (Bool) -> Void) {
        var req = URLRequest(url: URL(string: "\(BASE)/api/model")!)
        req.timeoutInterval = 1.5
        URLSession.shared.dataTask(with: req) { _, resp, _ in
            let ok = (resp as? HTTPURLResponse)?.statusCode == 200
            DispatchQueue.main.async { done(ok) }
        }.resume()
    }

    func startServer() {
        let fm = FileManager.default
        let py = projectDir + "/.venv/bin/python"
        guard fm.isExecutableFile(atPath: py) else {
            showMessage(L("ไม่พบโปรแกรมในโฟลเดอร์\n\(projectDir)\n\nย้ายโฟลเดอร์โปรเจกต์แล้วใช่ไหม? สร้างแอปใหม่ด้วย mac/build.sh", "Programm nicht gefunden im Ordner\n\(projectDir)\n\nWurde der Projektordner verschoben? App mit mac/build.sh neu erstellen"))
            return
        }
        fm.createFile(atPath: logURL.path, contents: nil)
        let log = try? FileHandle(forWritingTo: logURL)

        // แอปที่เปิดจาก Dock/Finder ไม่ได้ PATH แบบ Terminal: เพิ่มที่อยู่ของ Homebrew (ffmpeg, uv, tailscale)
        var env = ProcessInfo.processInfo.environment
        env["PATH"] = "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
        env["PYTHONUNBUFFERED"] = "1"

        ownsServer = true
        let dir = projectDir
        DispatchQueue.global(qos: .userInitiated).async {
            // อัปเดตไลบรารีให้ตรง pyproject ก่อน (เร็วมากถ้าไม่มีอะไรเปลี่ยน) ทำนอกเธรดหน้าจอ หน้าต่างจะได้ไม่ค้าง
            if let uv = ["/opt/homebrew/bin/uv", "/usr/local/bin/uv"].first(where: { fm.isExecutableFile(atPath: $0) }) {
                let sync = Process()
                sync.executableURL = URL(fileURLWithPath: uv)
                sync.arguments = ["sync", "-q"]
                sync.currentDirectoryURL = URL(fileURLWithPath: dir)
                sync.environment = env
                sync.standardOutput = log
                sync.standardError = log
                try? sync.run()
                sync.waitUntilExit()
            }
            DispatchQueue.main.async { self.launchPython(py, env: env, log: log) }
        }
    }

    func launchPython(_ py: String, env: [String: String], log: FileHandle?) {
        let p = Process()
        p.executableURL = URL(fileURLWithPath: py)
        p.arguments = ["-m", "uvicorn", "server.app:app", "--host", "0.0.0.0", "--port", String(PORT)]
        p.currentDirectoryURL = URL(fileURLWithPath: projectDir)
        p.environment = env
        p.standardOutput = log
        p.standardError = log
        p.terminationHandler = { [weak self] proc in
            DispatchQueue.main.async {
                guard let self, self.ownsServer, self.server === proc else { return }
                self.server = nil
                self.showMessage(L("เซิร์ฟเวอร์หยุดทำงาน (รหัส \(proc.terminationStatus))\nดูรายละเอียดได้ที่เมนู ช่วยเหลือ > เปิดไฟล์บันทึก\nแล้วกด Cmd+R เพื่อเปิดใหม่", "Server wurde beendet (Code \(proc.terminationStatus))\nDetails unter Hilfe > Protokoll öffnen\nMit Cmd+R neu starten"))
            }
        }
        do {
            try p.run()
            server = p
        } catch {
            showMessage(L("เปิดเซิร์ฟเวอร์ไม่สำเร็จ: ", "Server konnte nicht starten: ") + error.localizedDescription)
        }
    }

    func stopServer() {
        guard ownsServer, let p = server, p.isRunning else { return }
        p.terminate()  // SIGTERM: uvicorn ปิดตัวเองเรียบร้อย
        let deadline = Date().addingTimeInterval(4)
        while p.isRunning && Date() < deadline { usleep(50_000) }
        if p.isRunning { kill(p.processIdentifier, SIGKILL) }
    }

    func waitForServer() {
        startedAt = Date()
        readyTimer?.invalidate()
        readyTimer = Timer.scheduledTimer(withTimeInterval: 0.5, repeats: true) { [weak self] t in
            guard let self else { return }
            self.isServerUp { up in
                if up {
                    t.invalidate()
                    self.web.load(URLRequest(url: URL(string: "\(BASE)/#player")!))
                } else if Date().timeIntervalSince(self.startedAt) > 90 {
                    t.invalidate()
                    self.showMessage(L("เปิดเซิร์ฟเวอร์ไม่ขึ้นภายใน 90 วินาที\nดูไฟล์บันทึกที่เมนู ช่วยเหลือ > เปิดไฟล์บันทึก", "Server ist nach 90 Sekunden nicht erreichbar\nProtokoll unter Hilfe > Protokoll öffnen"))
                } else if Date().timeIntervalSince(self.startedAt) > 6 {
                    // โปรเจกต์อยู่ในโฟลเดอร์ที่ macOS ป้องกัน (เดสก์ท็อป/เอกสาร): ครั้งแรกระบบจะถามสิทธิ์ และรอจนกว่าจะกดอนุญาต
                    self.loading.stringValue = L("กำลังเปิด Lamai Karaoke…\n\nถ้ามีหน้าต่างถามว่า “Lamai Karaoke ต้องการเข้าถึงไฟล์ในโฟลเดอร์เดสก์ท็อป”\nให้กด อนุญาต (ถามแค่ครั้งแรก)", "Lamai Karaoke wird geöffnet…\n\nFragt ein Fenster nach Zugriff auf den Schreibtisch-Ordner,\nbitte „Erlauben“ wählen (nur beim ersten Mal)")
                }
            }
        }
    }

    @objc func reload(_ sender: Any?) {
        if ownsServer && server == nil {  // เซิร์ฟเวอร์ล่มไป: เปิดใหม่
            showMessage(L("กำลังเปิด Lamai Karaoke…", "Lamai Karaoke wird geöffnet…"))
            startServer()
            waitForServer()
        } else {
            web.reload()
        }
    }

    // MARK: - web view

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        loading.isHidden = true
        web.isHidden = false
    }

    func webView(_ webView: WKWebView, didFail navigation: WKNavigation!, withError error: Error) {
        showMessage(L("โหลดหน้าไม่สำเร็จ: ", "Seite konnte nicht geladen werden: ") + error.localizedDescription + L("\nกด Cmd+R เพื่อลองใหม่", "\nMit Cmd+R erneut versuchen"))
    }

    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) {
        showMessage(L("เชื่อมต่อเซิร์ฟเวอร์ไม่ได้: ", "Keine Verbindung zum Server: ") + error.localizedDescription + L("\nกด Cmd+R เพื่อลองใหม่", "\nMit Cmd+R erneut versuchen"))
    }

    // ลิงก์ออกนอกแอป (เช่น "ดูบน YouTube") เปิดในเบราว์เซอร์ปกติ
    func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction,
                 decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        if let url = action.request.url, action.targetFrame?.isMainFrame ?? true,
           let host = url.host, !["127.0.0.1", "localhost"].contains(host) {
            NSWorkspace.shared.open(url)
            decisionHandler(.cancel)
            return
        }
        decisionHandler(.allow)
    }

    // ไกด์อัตโนมัติขอใช้ไมค์จากหน้าเว็บของเราเอง: ให้เลย (macOS ยังถามผู้ใช้ครั้งแรกตามปกติ)
    func webView(_ webView: WKWebView, requestMediaCapturePermissionFor origin: WKSecurityOrigin,
                 initiatedByFrame frame: WKFrameInfo, type: WKMediaCaptureType,
                 decisionHandler: @escaping (WKPermissionDecision) -> Void) {
        let local = ["127.0.0.1", "localhost"].contains(origin.host)
        decisionHandler(local && type == .microphone ? .grant : .deny)
    }

    func webView(_ webView: WKWebView, createWebViewWith configuration: WKWebViewConfiguration,
                 for action: WKNavigationAction, windowFeatures: WKWindowFeatures) -> WKWebView? {
        if let url = action.request.url { NSWorkspace.shared.open(url) }
        return nil
    }

    // MARK: - menu

    func buildMenu() {
        let main = NSMenu()

        let appItem = NSMenuItem()
        let app = NSMenu()
        app.addItem(withTitle: L("เกี่ยวกับ Lamai Karaoke", "Über Lamai Karaoke"), action: #selector(NSApplication.orderFrontStandardAboutPanel(_:)), keyEquivalent: "")
        app.addItem(.separator())
        let login = NSMenuItem(title: L("เปิดอัตโนมัติเมื่อเข้าสู่ระบบ", "Beim Anmelden öffnen"), action: #selector(toggleLogin(_:)), keyEquivalent: "")
        login.target = self
        app.addItem(login)
        app.addItem(.separator())
        app.addItem(withTitle: L("ซ่อน Lamai Karaoke", "Lamai Karaoke ausblenden"), action: #selector(NSApplication.hide(_:)), keyEquivalent: "h")
        app.addItem(.separator())
        app.addItem(withTitle: L("ออกจาก Lamai Karaoke", "Lamai Karaoke beenden"), action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        appItem.submenu = app
        main.addItem(appItem)

        // แก้ไข: ให้ Cmd+C/V/A ใช้ได้ในช่องค้นหา
        let editItem = NSMenuItem()
        let edit = NSMenu(title: L("แก้ไข", "Bearbeiten"))
        edit.addItem(withTitle: L("เลิกทำ", "Widerrufen"), action: Selector(("undo:")), keyEquivalent: "z")
        edit.addItem(withTitle: L("ทำซ้ำ", "Wiederholen"), action: Selector(("redo:")), keyEquivalent: "Z")
        edit.addItem(.separator())
        edit.addItem(withTitle: L("ตัด", "Ausschneiden"), action: #selector(NSText.cut(_:)), keyEquivalent: "x")
        edit.addItem(withTitle: L("คัดลอก", "Kopieren"), action: #selector(NSText.copy(_:)), keyEquivalent: "c")
        edit.addItem(withTitle: L("วาง", "Einsetzen"), action: #selector(NSText.paste(_:)), keyEquivalent: "v")
        edit.addItem(withTitle: L("เลือกทั้งหมด", "Alles auswählen"), action: #selector(NSText.selectAll(_:)), keyEquivalent: "a")
        editItem.submenu = edit
        main.addItem(editItem)

        let viewItem = NSMenuItem()
        let view = NSMenu(title: L("มุมมอง", "Darstellung"))
        let r = view.addItem(withTitle: L("โหลดใหม่", "Neu laden"), action: #selector(reload(_:)), keyEquivalent: "r")
        r.target = self
        let qr = view.addItem(withTitle: L("QR สำหรับรีโมตบนมือถือ", "QR-Code für Handy-Fernbedienung"), action: #selector(showQR(_:)), keyEquivalent: "k")
        qr.target = self
        let ext = view.addItem(withTitle: L("เปิดในเบราว์เซอร์", "Im Browser öffnen"), action: #selector(openInBrowser(_:)), keyEquivalent: "b")
        ext.target = self
        view.addItem(.separator())
        let fs = view.addItem(withTitle: L("เต็มจอ", "Vollbild"), action: #selector(NSWindow.toggleFullScreen(_:)), keyEquivalent: "f")
        fs.keyEquivalentModifierMask = [.command, .control]
        viewItem.submenu = view
        main.addItem(viewItem)

        let winItem = NSMenuItem()
        let win = NSMenu(title: L("หน้าต่าง", "Fenster"))
        win.addItem(withTitle: L("ย่อ", "Im Dock ablegen"), action: #selector(NSWindow.performMiniaturize(_:)), keyEquivalent: "m")
        win.addItem(withTitle: L("ปิด", "Schließen"), action: #selector(NSWindow.performClose(_:)), keyEquivalent: "w")
        winItem.submenu = win
        main.addItem(winItem)
        NSApp.windowsMenu = win

        let helpItem = NSMenuItem()
        let help = NSMenu(title: L("ช่วยเหลือ", "Hilfe"))
        let lg = help.addItem(withTitle: L("เปิดไฟล์บันทึก", "Protokoll öffnen"), action: #selector(openLog(_:)), keyEquivalent: "")
        lg.target = self
        let pf = help.addItem(withTitle: L("เปิดโฟลเดอร์โปรเจกต์", "Projektordner öffnen"), action: #selector(openProject(_:)), keyEquivalent: "")
        pf.target = self
        helpItem.submenu = help
        main.addItem(helpItem)

        NSApp.mainMenu = main
    }

    func validateMenuItem(_ item: NSMenuItem) -> Bool {
        if item.action == #selector(toggleLogin(_:)) {
            item.state = SMAppService.mainApp.status == .enabled ? .on : .off
        }
        return true
    }

    @objc func toggleLogin(_ sender: Any?) {
        do {
            if SMAppService.mainApp.status == .enabled { try SMAppService.mainApp.unregister() }
            else { try SMAppService.mainApp.register() }
        } catch {
            let a = NSAlert()
            a.messageText = L("ตั้งค่าเปิดอัตโนมัติไม่สำเร็จ", "Autostart konnte nicht eingerichtet werden")
            a.informativeText = error.localizedDescription + L("\nตั้งเองได้ที่ การตั้งค่าระบบ > ทั่วไป > รายการเข้าสู่ระบบ", "\nManuell unter Systemeinstellungen > Allgemein > Anmeldeobjekte")
            a.runModal()
        }
    }

    // หน้าเว็บกดปุ่ม TH/DE: จำไว้ แล้วสร้างเมนูใหม่เป็นภาษานั้น
    func userContentController(_ c: WKUserContentController, didReceive msg: WKScriptMessage) {
        guard msg.name == "lamai", let body = msg.body as? [String: Any],
              let l = body["lang"] as? String, ["th", "de"].contains(l), l != appLang ||
                UserDefaults.standard.string(forKey: "lang") == nil else { return }
        UserDefaults.standard.set(l, forKey: "lang")
        buildMenu()
    }

    @objc func showQR(_ sender: Any?) {
        web.evaluateJavaScript("document.getElementById('qrBtn')?.click()")
    }

    @objc func openInBrowser(_ sender: Any?) {
        NSWorkspace.shared.open(URL(string: "http://localhost:\(PORT)/")!)
    }

    @objc func openLog(_ sender: Any?) { NSWorkspace.shared.open(logURL) }

    @objc func openProject(_ sender: Any?) { NSWorkspace.shared.open(URL(fileURLWithPath: projectDir)) }
}

let app = NSApplication.shared
let delegate = AppDelegate()
app.delegate = delegate
app.setActivationPolicy(.regular)
app.run()
