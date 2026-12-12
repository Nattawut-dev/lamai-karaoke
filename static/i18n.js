// สองภาษา: ไทย (ภาษาต้นฉบับในโค้ด) และเยอรมัน
// แปลข้อความบนหน้าให้อัตโนมัติ: ทุกข้อความ/ป้ายปุ่มที่เป็นภาษาไทย (รวมที่โค้ดใส่ทีหลัง และข้อความจากเซิร์ฟเวอร์)
// จะถูกเทียบกับพจนานุกรมด้านล่าง เขียนโค้ดเป็นภาษาไทยตามเดิมได้เลย แค่เพิ่มคำแปลที่นี่
//   - คีย์ตรงตัว หรือมีช่องว่าง {1} {2} แทนค่าที่เปลี่ยนได้ (ค่าในช่องจะถูกแปลต่อถ้ามีในพจนานุกรม)
//   - ข้อความที่ต่อกันด้วย " · " แปลทีละท่อน
//   - ไม่แตะเนื้อเพลง ชื่อเพลง ช่องพิมพ์ และอะไรก็ตามที่อยู่ใน [translate=no]
// เปิดหน้าด้วย ?i18n-debug แล้วดู window.i18nMissing เพื่อหาข้อความที่ยังไม่มีคำแปล
(() => {
const DE = {
  // ---------------------------------------------------------------- ส่วนหัว / ค้นหา
  "ค้นหาเพลงจาก YouTube หรือวางลิงก์…": "Auf YouTube suchen oder Link einfügen…",
  "ค้นหาเพลง": "Lied suchen",
  "ค้นหา": "Suchen",
  "ล้างคำค้น": "Suche löschen",
  "กำลังเชื่อมต่อ…": "Verbinde…",
  "ใช้เครื่องนี้เป็นจอหลัก": "Dieses Gerät als Hauptbildschirm verwenden",
  "ใช้เป็นจอหลัก": "Hier abspielen",
  "ใช้เครื่องนี้เป็นรีโมต": "Dieses Gerät als Fernbedienung verwenden",
  "QR สำหรับเปิดรีโมตบนมือถือ": "QR-Code für die Handy-Fernbedienung",
  "สแกนเปิดรีโมตบนมือถือ": "Scannen, um die Fernbedienung auf dem Handy zu öffnen",
  "สลับธีมสว่าง/มืด": "Hell/Dunkel umschalten",
  "สลับธีม": "Design umschalten",
  "เปลี่ยนเป็นธีมมืด": "Zum dunklen Design wechseln",
  "เปลี่ยนเป็นธีมสว่าง": "Zum hellen Design wechseln",
  "ไม่ได้เชื่อมต่อ": "Nicht verbunden",
  "เชื่อมกับจอหลักแล้ว": "Mit Hauptbildschirm verbunden",
  "ไม่พบจอหลัก": "Kein Hauptbildschirm",
  "จอหลัก": "Hauptbildschirm",
  "จอหลัก · รีโมต {1} เครื่อง": "Hauptbildschirm · {1} Fernbedienung(en)",
  "มีเครื่องอื่นเป็นจอหลัก": "Anderes Gerät ist Hauptbildschirm",
  "คำค้นแนะนำ": "Vorschläge",
  "ในคลัง · {1}": "In der Bibliothek · {1}",
  "เลือกเพื่อต่อคิว": "Auswählen zum Einreihen",
  "เล่นได้ทันที": "Sofort abspielbar",
  "แตะที่ใดก็ได้เพื่อเปิดเสียง": "Tippe irgendwo, um den Ton einzuschalten",
  "รีโมตสั่งเล่นเพลงแล้ว แต่เบราว์เซอร์ต้องให้แตะหน้าจอนี้หนึ่งครั้งก่อนจะเล่นเสียงได้":
    "Die Fernbedienung hat ein Lied gestartet, aber der Browser braucht erst einmal eine Berührung dieses Bildschirms, bevor er Ton abspielt",

  // ---------------------------------------------------------------- แท็บ / รายการ
  "ผลการค้นหา": "Ergebnisse",
  "คลังเพลง": "Bibliothek",
  "คิว": "Queue",
  "ผู้ร้อง": "Sänger",
  "ชื่อผู้ร้อง": "Name des Sängers",
  "ใส่ชื่อ เพลงที่เลือกจะขึ้นชื่อนี้ในคิว": "Dein Name für die Queue",
  "พิมพ์ชื่อเพลงหรือศิลปินด้านบน แล้วกดเลือกเพลงเพื่อเริ่มร้อง": "Gib oben einen Titel oder Interpreten ein und wähle ein Lied, um loszusingen",
  "กำลังค้นหา…": "Suche…",
  "ไม่พบเพลง ลองคำค้นอื่น": "Keine Lieder gefunden – versuch einen anderen Suchbegriff",
  "แสดงเพลงในคลัง": "Bibliothek anzeigen",
  "ทั้งหมด": "Alle",
  "เพลงโปรด": "Favoriten",
  "ร้องบ่อย": "Oft gesungen",
  "ร้องล่าสุด": "Zuletzt",
  "เมื่อคิวหมด": "Wenn leer",
  "หยุด": "Stopp",
  "คลัง": "Bibliothek",
  "คลัง + YouTube": "Mit YouTube",
  "คลังเท่านั้น": "Nur Bibliothek",
  "จำกัดที่": "Limit",
  "ขนาดคลังสูงสุด": "Maximale Bibliotheksgröße",
  "ไม่จำกัด": "Unbegrenzt",
  "{1} เพลง · {2}": "{1} Lieder · {2}",
  "{1} เพลง": "{1} Lieder",
  "เกินเพดานแล้วจะลบเพลงที่ไม่ได้เปิดนานที่สุดเอง เปิดใหม่ได้เสมอ (รอแยกเสียงใหม่ ~6 วิ)":
    "Über dem Limit werden die am längsten nicht geöffneten Lieder automatisch gelöscht. Erneutes Öffnen geht immer (neue Trennung dauert ~6 s)",
  "ไม่จำกัดขนาด คลังจะโตขึ้นเรื่อย ๆ ลบเองได้ที่ปุ่ม \"ลบ\"": "Unbegrenzt – die Bibliothek wächst weiter. Lieder lassen sich mit „Löschen“ entfernen",
  "ลบเพลงที่ไม่ได้เปิดนานที่สุดออก {1} เพลง ให้อยู่ในเพดาน": "{1} lange nicht geöffnete Lieder gelöscht, um im Limit zu bleiben",
  "ยังไม่มีเพลงในคลัง เพลงที่เคยเปิดจะเก็บไว้ตรงนี้ เปิดซ้ำได้ทันทีไม่ต้องแยกใหม่":
    "Noch keine Lieder in der Bibliothek. Geöffnete Lieder landen hier und lassen sich ohne erneute Trennung sofort wieder abspielen",
  "ยังไม่มีเพลงโปรด กดรูปหัวใจที่เพลงในคลัง หรือข้างชื่อเพลงที่กำลังเล่น":
    "Noch keine Favoriten. Tippe auf das Herz bei einem Lied in der Bibliothek oder neben dem laufenden Titel",
  "ยังไม่มีประวัติการร้อง เพลงที่เล่นไปเกินครึ่งเพลงจะนับเป็นร้องหนึ่งครั้ง":
    "Noch nichts gesungen. Ein Lied zählt als gesungen, wenn mehr als die Hälfte gespielt wurde",
  "ร้อง {1} ครั้ง": "{1}× gesungen",
  "ร้องเมื่อสักครู่": "gerade gesungen",
  "ร้องเมื่อ {1} นาทีที่แล้ว": "vor {1} Min. gesungen",
  "ร้องเมื่อ {1} ชั่วโมงที่แล้ว": "vor {1} Std. gesungen",
  "ร้องเมื่อวาน": "gestern gesungen",
  "ร้องเมื่อ {1} วันที่แล้ว": "vor {1} Tagen gesungen",
  "บางส่วน": "Teilweise",
  "ในคลัง": "In Bibliothek",
  "โมเดลอื่น": "Anderes Modell",
  "วิธีเก่า": "Altes Verfahren",
  "เปิดแล้วจะแยกใหม่ด้วยโมเดลที่เลือกอยู่": "Wird beim Öffnen mit dem gewählten Modell neu getrennt",
  "ลบ": "Löschen",
  "ลบออกจากคลัง": "Aus der Bibliothek löschen",
  "กดอีกครั้งเพื่อลบ": "Nochmal tippen zum Löschen",
  "เพิ่มในเพลงโปรด": "Zu Favoriten hinzufügen",
  "เอาออกจากเพลงโปรด": "Aus Favoriten entfernen",
  "เพิ่มในเพลงโปรดแล้ว (เพลงโปรดจะไม่ถูกลบออกจากคลังอัตโนมัติ)": "Zu Favoriten hinzugefügt (Favoriten werden nie automatisch gelöscht)",
  "เอาออกจากเพลงโปรดแล้ว": "Aus Favoriten entfernt",

  // ---------------------------------------------------------------- คิว
  "กำลังเล่น": "Läuft",
  "เล่นทันที": "Jetzt spielen",
  "✓ ในคิว": "✓ Eingereiht",
  "+ คิว": "+ Einreihen",
  "คิวที่ {1}": "Platz {1}",
  "หยุดเพลงที่เล่นอยู่แล้วเล่นเพลงนี้เลย": "Aktuelles Lied stoppen und dieses sofort spielen",
  "เพิ่มเข้าคิว": "Zur Queue hinzufügen",
  "คลิกเพื่อเพิ่มเข้าคิว": "Klicken zum Einreihen",
  "ดูคิว": "Zur Queue",
  "เพิ่ม \"{1}\" ลงคิวแล้ว": "„{1}“ eingereiht",
  "เพิ่ม \"{1}\" ลงคิวแล้ว · ลำดับที่ {2}": "„{1}“ eingereiht · Platz {2}",
  "ลำดับที่ {1}": "Platz {1}",
  "กำลังเล่น \"{1}\" อยู่แล้ว": "„{1}“ läuft bereits",
  "\"{1}\" อยู่ในคิวแล้ว (ลำดับที่ {2})": "„{1}“ ist schon eingereiht (Platz {2})",
  "ยังไม่มีเพลงในคิว": "Die Queue ist leer",
  "ระหว่างมีเพลงเล่นอยู่ คลิกเพลงในผลการค้นหาหรือคลังเพลงเพื่อต่อคิว": "Während ein Lied läuft, reihst du per Klick auf ein Suchergebnis oder Bibliothekslied ein",
  "{1} เพลงรอเล่น": "{1} Lieder warten",
  "ล้างคิว": "Leeren",
  "เลื่อนขึ้น": "Nach oben",
  "เลื่อนลง": "Nach unten",
  "เล่นเลย": "Jetzt spielen",
  "เอาออกจากคิว": "Entfernen",
  "ถัดไป:": "Als Nächstes:",
  "ถัดไป (สุ่ม{1}):": "Als Nächstes (Zufall {1}):",
  "จาก YouTube": "von YouTube",
  "จากคลัง": "aus der Bibliothek",
  "ร้องโดย {1}": "Sänger: {1}",
  "และอีก {1} เพลง": "und {1} weitere",
  "ต่อไป": "Als Nächstes",
  "ถึงคิว": "Jetzt dran",
  "สุ่มเพลงเมื่อคิวหมด": "Zufallswiedergabe, wenn die Queue leer ist",
  "สุ่มเพลงเมื่อคิวหมด ({1}): เปิดอยู่ กดเพื่อปิด": "Zufall bei leerer Queue ({1}): an – zum Ausschalten tippen",
  "สุ่มเพลงเมื่อคิวหมด: ปิดอยู่ กดเพื่อเปิด": "Zufall bei leerer Queue: aus – zum Einschalten tippen",
  "ปิดสุ่มเพลง": "Zufallswiedergabe aus",
  "คิวหมดแล้วจะสุ่มเพลงแนวเดียวกันจาก YouTube และเพลงในคลัง": "Bei leerer Queue: ähnliche Lieder von YouTube und aus der Bibliothek",
  "คิวหมดแล้วจะสุ่มจากเพลงโปรด": "Bei leerer Queue: Zufall aus den Favoriten",
  "คิวหมดแล้วจะสุ่มเพลงจากคลัง": "Bei leerer Queue: Zufall aus der Bibliothek",

  // ---------------------------------------------------------------- โมเดล
  "โมเดลแยกเสียง": "Trennungsmodell",
  "กำลังโหลด…": "Lädt…",
  "โหลดไม่สำเร็จ": "Laden fehlgeschlagen",
  "~{1}× เวลาจริง": "~{1}× Echtzeit",
  "ใช้กับเพลงที่เปิดต่อจากนี้ เพลงที่แยกด้วยโมเดลอื่นจะแยกใหม่ตอนเปิด (ดึงเสียงจาก YouTube ใหม่ด้วย)":
    "Gilt für ab jetzt geöffnete Lieder. Mit anderem Modell getrennte Lieder werden beim Öffnen neu getrennt (Ton wird neu von YouTube geladen)",
  "แยกเพลงที่เล่นอยู่ใหม่ด้วยโมเดลที่เลือก": "Laufendes Lied mit gewähltem Modell neu trennen",
  "RoFormer + แยกคอรัส": "RoFormer + Chor getrennt",
  "เสียงร้องสะอาดที่สุด และแยกคอรัสเป็นอีกช่อง (คาราโอเกะยังมีเสียงประสาน)":
    "Sauberster Gesang, Chor auf eigener Spur (Karaoke behält die Begleitstimmen)",
  "เสียงร้องสะอาดเท่ากัน ไม่แยกคอรัส (เสียงประสานอยู่ในช่องเสียงร้อง) เร็วที่สุด":
    "Genauso sauberer Gesang, ohne Chortrennung (Begleitstimmen in der Gesangsspur), am schnellsten",
  "Demucs (โมเดลเดิม)": "Demucs (altes Modell)",
  "ชุดเดิมก่อนอัปเกรด เสียงร้องมีเสียงดนตรีติดมาบ้าง ไม่แยกคอรัส เก็บไว้ฟังเทียบ":
    "Altes Modell vor dem Upgrade, etwas Musik im Gesang, ohne Chortrennung – zum Vergleich",

  // ---------------------------------------------------------------- QR
  "ใช้มือถือเป็นรีโมต": "Handy als Fernbedienung",
  "วิธีเชื่อมต่อมือถือ": "Verbindungsart fürs Handy",
  "เชื่อมต่อผ่าน": "Verbinden über",
  "Wi-Fi บ้าน": "WLAN zu Hause",
  "ปิด": "Schließen",
  "กำลังสร้าง QR…": "QR-Code wird erstellt…",
  "QR ลิงก์รีโมตผ่าน {1}": "QR-Code für die Fernbedienung über {1}",
  "สแกนด้วยกล้องมือถือ มือถือต้องเปิด Tailscale และล็อกอินบัญชีเดียวกับ Mac ใช้ได้แม้อยู่คนละเครือข่าย":
    "Mit der Handykamera scannen. Auf dem Handy muss Tailscale laufen, angemeldet mit demselben Konto wie der Mac. Funktioniert auch aus anderen Netzwerken",
  "ไม่เจอ Tailscale บน Mac นี้ เปิดแอป Tailscale แล้วล็อกอินก่อน หรือเลือก Wi-Fi บ้านแทน":
    "Tailscale wurde auf diesem Mac nicht gefunden. Öffne die Tailscale-App und melde dich an, oder wähle stattdessen WLAN zu Hause",
  "สแกนด้วยกล้องมือถือ มือถือต้องต่อ Wi-Fi เดียวกับ Mac ไม่ต้องติดตั้งอะไรเพิ่ม แต่ทุกเครื่องใน Wi-Fi นี้จะสั่งโปรแกรมได้ จึงควรใช้แค่ Wi-Fi ที่บ้าน":
    "Mit der Handykamera scannen. Das Handy muss im selben WLAN wie der Mac sein, keine Installation nötig. Aber jedes Gerät in diesem WLAN kann das Programm steuern – nur im Heimnetz verwenden",
  "Mac นี้ยังไม่ได้ต่อ Wi-Fi หรือเครือข่ายในบ้าน": "Dieser Mac ist mit keinem WLAN oder Heimnetz verbunden",

  // ---------------------------------------------------------------- จอ / เนื้อเพลง
  "ออกจากจอใหญ่": "Großbild beenden",
  "จอใหญ่": "Großbild",
  "จอใหญ่ (F)": "Großbild (F)",
  "เลือกเพลงจากรายการเพลง": "Wähle ein Lied aus der Liste",
  "โปรแกรมจะแยกเสียงร้อง กลอง เบส กีตาร์ เปียโน ให้ปรับได้อิสระ": "Gesang, Schlagzeug, Bass, Gitarre und Klavier werden getrennt und sind einzeln regelbar",
  "กำลังเตรียม…": "Wird vorbereitet…",
  "วิดีโอนี้ไม่อนุญาตให้เล่นนอก YouTube แต่เสียงยังเล่นได้ตามปกติ": "Dieses Video darf nur auf YouTube laufen – der Ton spielt trotzdem normal",
  "วิดีโอนี้ไม่อนุญาตให้เล่นนอก YouTube กำลังดึงภาพมาเล่นในเครื่อง…": "Dieses Video darf nur auf YouTube laufen – das Bild wird lokal geladen…",
  "จอหลักยังไม่ได้เลือกเพลง เลือกเพลงจากรายการได้เลย": "Auf dem Hauptbildschirm läuft noch nichts – wähle einfach ein Lied aus der Liste",
  "โหมดรีโมต: เลือกเพลงจากรายการ แล้วเพลงจะเล่นที่จอหลัก": "Fernbedienung: Wähle ein Lied aus der Liste, es läuft auf dem Hauptbildschirm",
  "เนื้อเพลง": "Liedtext",
  "เนื้อเพลงจะขึ้นตรงนี้เมื่อเลือกเพลง": "Hier erscheint der Liedtext, sobald ein Lied gewählt ist",
  "เนื้อเพลงจะขึ้นตรงนี้เมื่อจอหลักเล่นเพลง": "Hier erscheint der Liedtext, sobald der Hauptbildschirm ein Lied spielt",
  "ไฮไลต์เนื้อที่กำลังร้อง: อัตโนมัติ = ทีละคำเมื่อจับจังหวะได้มั่นใจ ไม่งั้นทั้งบรรทัด":
    "Hervorhebung beim Singen: Auto = wortweise, wenn das Timing sicher ist, sonst zeilenweise",
  "ไฮไลต์: {1}": "Hervorhebung: {1}",
  "อัตโนมัติ": "Auto",
  "ทีละคำ": "Wortweise",
  "ทีละบรรทัด": "Zeilenweise",
  "เนื้อเพลงเร็วขึ้น 0.5 วินาที": "Text 0,5 s früher",
  "เนื้อเพลงช้าลง 0.5 วินาที": "Text 0,5 s später",
  "ค้นหาเนื้อเพลงใหม่": "Liedtext neu suchen",
  "ค้นหาเนื้อเพลง": "Liedtext suchen",
  "กำลังหาเนื้อเพลง…": "Suche Liedtext…",
  "กำลังหาเนื้อเพลงที่น่าจะใช่…": "Suche passende Liedtexte…",
  "ยังโหลดเนื้อเพลงไม่ได้ จะลองใหม่อีกครั้ง": "Liedtext konnte nicht geladen werden – neuer Versuch folgt",
  "หาเนื้อเพลงที่ตรงกับเพลงนี้เองไม่เจอ": "Kein passender Liedtext gefunden",
  "เปลี่ยนเนื้อเพลง": "Liedtext ändern",
  "เลือกจากรายการ หรือพิมพ์ \"ศิลปิน ชื่อเพลง\"": "Aus der Liste wählen oder „Interpret Titel“ eingeben",
  "เช่น Bodyslam ความเชื่อ": "z. B. Helene Fischer Atemlos",
  "ไม่เจอเนื้อเพลงที่มีเวลากำกับ ลองพิมพ์ชื่อเพลงอย่างเดียว หรือสะกดแบบอื่น":
    "Kein Liedtext mit Zeitangaben gefunden. Versuch nur den Titel oder eine andere Schreibweise",
  "ยาวเท่าเพลงนี้": "Gleiche Länge",
  "ยาวกว่า {1}": "{1} länger",
  "สั้นกว่า {1}": "{1} kürzer",
  "จับจังหวะด้วย AI แล้ว{1}": "Per KI synchronisiert{1}",
  "AI กำลังฟังเนื้อเพลง {1}%{2}": "KI hört den Text ab {1} %{2}",
  "AI รอคิวฟังเนื้อเพลง{1}": "KI-Synchronisierung wartet{1}",
  "จับจังหวะแล้ว{1}": "Synchronisiert{1}",
  "จับจังหวะเองไม่ได้{1}": "Nicht automatisch synchronisierbar{1}",
  "เลื่อน{1}": "Versatz{1}",
  "AI ฟังเสียงร้องแล้วจับเวลาทีละบรรทัด ยังไม่ตรงคลิกบรรทัดที่กำลังร้องอยู่":
    "Die KI hat den Gesang abgehört und jede Zeile getimt. Passt es nicht, klicke auf die gerade gesungene Zeile",
  "ฟังเสียงร้องที่แยกแล้วเพื่อจับเวลาเนื้อเพลงทีละบรรทัด ทำตอนว่างจากการแยกเสียง":
    "Hört den getrennten Gesang ab, um jede Zeile zu timen – läuft, wenn gerade nichts getrennt wird",
  "จับเวลาเนื้อเพลงกับเสียงร้องจริงทีละบรรทัด ยังไม่ตรงคลิกบรรทัดที่กำลังร้องอยู่":
    "Jede Zeile am echten Gesang ausgerichtet. Passt es nicht, klicke auf die gerade gesungene Zeile",
  "เนื้อเพลงอาจเป็นคนละเวอร์ชันกับวิดีโอ คลิกบรรทัดที่กำลังร้องอยู่เพื่อตั้งจังหวะ":
    "Der Text ist vielleicht eine andere Version als das Video. Klicke auf die gerade gesungene Zeile, um das Timing zu setzen",

  // ---------------------------------------------------------------- เล่น / มิกเซอร์
  "เล่น": "Abspielen",
  "หยุดชั่วคราว": "Pause",
  "ตำแหน่งเพลง": "Position im Lied",
  "เพลงถัดไปในคิว": "Nächstes Lied in der Queue",
  "พรีเซ็ต": "Presets",
  "เสียงร้อง": "Gesang",
  "คอรัส": "Chor",
  "กลอง": "Schlagzeug",
  "เบส": "Bass",
  "กีตาร์": "Gitarre",
  "เปียโน": "Klavier",
  "อื่น ๆ": "Sonstige",
  "มาสเตอร์": "Master",
  "ระดับ{1}": "Pegel {1}",
  "ปิดเสียง": "Stumm",
  "ฟังอย่างเดียว": "Solo",
  "คาราโอเกะ": "Karaoke",
  "ไม่มีเสียงร้อง": "Ohne Gesang",
  "ไกด์ร้อง": "Gesangshilfe",
  "ซ้อมกลอง": "Drums üben",
  "ซ้อมกีตาร์": "Gitarre üben",
  "ซ้อมเบส": "Bass üben",
  "ต้นฉบับ": "Original",
  "คีย์และจังหวะ": "Tonart & Tempo",
  "คีย์": "Tonart",
  "ความเร็ว": "Tempo",
  "ลดคีย์ครึ่งเสียง": "Halbton tiefer",
  "เพิ่มคีย์ครึ่งเสียง": "Halbton höher",
  "คลิกเพื่อกลับคีย์เดิม": "Klicken für Originaltonart",
  "ช้าลง": "Langsamer",
  "เร็วขึ้น": "Schneller",
  "คลิกเพื่อกลับความเร็วปกติ": "Klicken für normales Tempo",
  "ใช้คีย์ {1} ที่ตั้งไว้ครั้งก่อนกับเพลงนี้": "Tonart {1} vom letzten Mal für dieses Lied verwendet",
  "ใช้คีย์ปกติ": "Originaltonart",
  "ไกด์อัตโนมัติ": "Auto-Gesangshilfe",
  "ไกด์อัตโนมัติ: ปิด": "Auto-Gesangshilfe: aus",
  "ไกด์อัตโนมัติ: ฟังอยู่": "Auto-Gesangshilfe: hört zu",
  "กำลังเปิดเสียงร้องช่วย": "Gesangshilfe läuft",
  "ใช้ไมค์ของเครื่องนี้ฟังว่ากำลังร้องอยู่ไหม ถ้าเงียบไปตอนที่เพลงมีเนื้อร้อง จะเปิดเสียงร้องต้นฉบับเบา ๆ ช่วย พอร้องต่อก็ปิดเอง":
    "Hört mit dem Mikrofon dieses Geräts, ob gesungen wird. Bleibt es still, wo das Lied Text hat, wird der Originalgesang leise eingeblendet – und beim Weitersingen wieder aus",
  "เปิดไกด์อัตโนมัติ: ถ้าเงียบไปตอนที่เพลงมีเนื้อร้อง จะเปิดเสียงร้องต้นฉบับช่วย":
    "Auto-Gesangshilfe an: Bleibt es still, wo das Lied Text hat, wird der Originalgesang eingeblendet",
  "ไม่ได้รับอนุญาตให้ใช้ไมค์ เปิดได้ที่ System Settings › Privacy & Security › Microphone":
    "Kein Mikrofonzugriff. Freigeben unter Systemeinstellungen › Datenschutz & Sicherheit › Mikrofon",
  "ไม่พบไมค์ในเครื่องนี้": "Kein Mikrofon gefunden",
  "เปิดไมค์ไม่ได้ในเบราว์เซอร์นี้": "Mikrofon in diesem Browser nicht verfügbar",

  // ---------------------------------------------------------------- สถานะการเตรียมเพลง
  "เข้าคิว…": "In der Queue…",
  "กำลังดึงเสียงจาก YouTube…": "Lade Ton von YouTube…",
  "กำลังแยกเสียงด้วย AI {1}/{2} ช่วง": "KI trennt Spuren {1}/{2}",
  "เร็วกว่าเวลาจริง {1}×": "{1}× schneller als Echtzeit",
  "ผิดพลาด": "Fehler",
  "เตรียมเพลงไม่สำเร็จ": "Vorbereitung fehlgeschlagen",
  "โหลดเสียงไม่สำเร็จ กำลังลองใหม่… (เช็กอินเทอร์เน็ต/Tailscale)": "Ton konnte nicht geladen werden, neuer Versuch… (Internet/Tailscale prüfen)",
  "รอช่วงถัดไป…": "Warte auf nächsten Abschnitt…",
  "จอหลักต้องแตะหน้าจอหนึ่งครั้งเพื่อเปิดเสียง": "Der Hauptbildschirm muss einmal berührt werden, um den Ton einzuschalten",
  "ยังไม่ได้เชื่อมต่อเซิร์ฟเวอร์ กำลังลองใหม่…": "Keine Verbindung zum Server, neuer Versuch…",
  "ไม่พบจอหลัก เปิดโปรแกรมบน Mac (โหมดจอหลัก) ก่อน": "Kein Hauptbildschirm. Öffne zuerst das Programm auf dem Mac (als Hauptbildschirm)",

  // ---------------------------------------------------------------- ข้อความจากเซิร์ฟเวอร์
  "ใช้ได้เฉพาะเครื่องนี้และอุปกรณ์ใน Tailscale": "Nur für dieses Gerät und Geräte im Tailscale-Netz",
  "ยังไม่มีจอหลักเปิดอยู่": "Es ist noch kein Hauptbildschirm geöffnet",
  "รหัสวิดีโอไม่ถูกต้อง": "Ungültige Video-ID",
  "ค้นหาไม่สำเร็จ: {1}": "Suche fehlgeschlagen: {1}",
  "หาเพลงแนวเดียวกันไม่สำเร็จ: {1}": "Ähnliche Lieder nicht gefunden: {1}",
  "ยังไม่ได้เริ่มเตรียมเพลงนี้": "Dieses Lied wird noch nicht vorbereitet",
  "ช่วงนี้ยังแยกไม่เสร็จ": "Dieser Abschnitt ist noch nicht getrennt",
  "ไม่รู้จักโมเดลนี้": "Unbekanntes Modell",
  "เพลงนี้กำลังเตรียมอยู่ ลบไม่ได้ตอนนี้": "Dieses Lied wird gerade vorbereitet und kann jetzt nicht gelöscht werden",
  "โหลดเนื้อเพลงไม่สำเร็จ: {1}": "Liedtext laden fehlgeschlagen: {1}",
  "ยังไม่มีข้อมูลเสียงร้อง": "Noch keine Gesangsdaten",
  "ยังไม่มีภาพวิดีโอของเพลงนี้": "Für dieses Lied ist noch kein Video vorhanden",
  "โหลดโมเดลไม่สำเร็จ: {1}": "Modell laden fehlgeschlagen: {1}",
  "โหลดโมเดล {1} ไม่สำเร็จ: {2}": "Modell {1} laden fehlgeschlagen: {2}",
  "แยกเสียงช่วงที่ {1} ไม่สำเร็จ: {2}": "Trennung von Abschnitt {1} fehlgeschlagen: {2}",
};

const DICTS = {de: DE};
const LANGS = ["th", "de"];
const TH = /[฀-๿]/;
// ไม่แปล: เนื้อเพลง ชื่อเพลง/ช่อง ชื่อคนร้อง คำค้น (ข้อความของผู้ใช้ ถึงจะบังเอิญตรงคำในพจนานุกรมก็ต้องคงเดิม)
const SKIP = "script,style,[translate=no],.lyric,.item .t,.item .s>span:first-child:not(.chip),.opt .q,.opt .sub,.nextcard b,.nextcard span,.who,.upnext b,.lyr-cand b,.lyr-cand .a,.nowtitle,#bigTitle";
const ATTRS = ["title", "aria-label", "placeholder", "alt"];

let lang = (() => {
  try { const s = localStorage.getItem("ks:lang"); if (LANGS.includes(s)) return s; } catch {}
  return /^de\b/i.test(navigator.language || "") ? "de" : "th";
})();

// คีย์ที่มี {n} -> regex (เรียงจากข้อความตายตัวยาวสุดก่อน จะได้จับแบบเจาะจงที่สุด)
const patterns = {};
function patternsOf(l){
  if (patterns[l]) return patterns[l];
  const list = [];
  for (const [k, v] of Object.entries(DICTS[l] || {})) {
    if (!/\{\d\}/.test(k)) continue;
    const order = [];
    const re = k.replace(/[.*+?^$()|[\]\\]/g, "\\$&").replace(/\{(\d)\}/g, (_, n) => { order.push(+n); return "(.*?)"; });
    list.push({re: new RegExp("^" + re + "$", "s"), order, v, fixed: k.replace(/\{\d\}/g, "").length});
  }
  list.sort((a, b) => b.fixed - a.fixed);
  return (patterns[l] = list);
}

const missing = new Set();
function tr(s, l = lang){
  if (l === "th" || !s || !TH.test(s)) return s;
  const d = DICTS[l];
  // ตัวคั่น " · " ที่หัว/ท้ายท่อน (ข้อความถูกแบ่งเป็นหลาย node รอบ <b>) ไม่ใช่ส่วนของข้อความ
  const lead = s.match(/^(?:\s|·(?=\s))*/)[0], trail = s.slice(lead.length).match(/(?:\s|(?<=\s)·)*$/)[0];
  const core = s.slice(lead.length, s.length - trail.length);
  if (!core) return s;
  if (d[core] != null) return lead + d[core] + trail;
  for (const p of patternsOf(l)) {
    const m = core.match(p.re);
    if (!m) continue;
    const vals = {};
    p.order.forEach((n, i) => { vals[n] = tr(m[i + 1], l); });
    return lead + p.v.replace(/\{(\d)\}/g, (_, n) => vals[n] ?? "") + trail;
  }
  if (core.includes(" · ")) return lead + core.split(" · ").map(x => tr(x, l)).join(" · ") + trail;
  missing.add(core);
  return s;
}

// ข้อความไทยต้นฉบับของแต่ละ node/attribute ไว้สลับภาษากลับไปมา
const origText = new WeakMap(), origAttr = new WeakMap();
let applying = false;
const skipped = (el) => el && el.closest && el.closest(SKIP);

function doText(node){
  const cur = node.nodeValue;
  const o = origText.get(node);
  // โค้ดเขียนข้อความใหม่ลงไป (ไม่ใช่คำแปลที่เราใส่เอง): จำเป็นต้นฉบับใหม่
  const src = o && o.out === cur ? o.src : cur;
  if (!TH.test(src)) { origText.delete(node); return; }
  const out = tr(src);
  origText.set(node, {src, out});
  if (out !== cur) node.nodeValue = out;
}
function doAttr(el, a){
  const cur = el.getAttribute(a);
  if (cur == null) return;
  let m = origAttr.get(el);
  const o = m && m[a];
  const src = o && o.out === cur ? o.src : cur;
  if (!TH.test(src)) { if (o) delete m[a]; return; }
  const out = tr(src);
  if (!m) origAttr.set(el, m = {});
  m[a] = {src, out};
  if (out !== cur) el.setAttribute(a, out);
}
function walk(root){
  if (root.nodeType === 3) { if (!skipped(root.parentElement)) doText(root); return; }
  if (root.nodeType !== 1 || skipped(root)) return;
  for (const a of ATTRS) if (root.hasAttribute(a)) doAttr(root, a);
  const it = document.createTreeWalker(root, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT, {
    acceptNode: (n) => n.nodeType === 1 && n.matches(SKIP) ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT,
  });
  for (let n = it.nextNode(); n; n = it.nextNode()) {
    if (n.nodeType === 3) doText(n);
    else for (const a of ATTRS) if (n.hasAttribute(a)) doAttr(n, a);
  }
}
function applyAll(){
  applying = true;
  try { walk(document.body); } finally { applying = false; }
  obs.takeRecords();
}

const obs = new MutationObserver((recs) => {
  if (applying) return;
  applying = true;
  try {
    for (const r of recs) {
      if (r.type === "childList") r.addedNodes.forEach(walk);
      else if (r.type === "characterData") { if (!skipped(r.target.parentElement)) doText(r.target); }
      else if (r.type === "attributes" && !skipped(r.target)) doAttr(r.target, r.attributeName);
    }
  } finally { applying = false; }
  obs.takeRecords();  // การเปลี่ยนที่เราทำเองไม่ต้องวนกลับมา
});

function setLang(l){
  if (!LANGS.includes(l) || l === lang) return;
  lang = l;
  try { localStorage.setItem("ks:lang", l); } catch {}
  document.documentElement.lang = l;
  applyAll();
  try { window.webkit?.messageHandlers?.lamai?.postMessage({lang: l}); } catch {}
  window.dispatchEvent(new CustomEvent("langchange", {detail: l}));
}

window.i18n = {get lang(){ return lang; }, LANGS, t: (s) => tr(s), setLang};
if (/[?&]i18n-debug/.test(location.search)) window.i18nMissing = missing;

function start(){
  document.documentElement.lang = lang;
  applyAll();
  obs.observe(document.body, {subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ATTRS});
  try { window.webkit?.messageHandlers?.lamai?.postMessage({lang}); } catch {}
}
if (document.body) start(); else document.addEventListener("DOMContentLoaded", start);
})();
