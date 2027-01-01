# E320 Auto-PIN

Ein Hichi-Lesekopf mit Tasmota, der den Stromzähler **Landis+Gyr E320** nach einem Stromausfall selbst wieder einrichtet: PIN eingeben, InF einschalten, PIN-Sperre ausschalten. Ganz ohne Taschenlampe.

> **English summary:** Some Landis+Gyr E320 meters forget their optical settings after a power outage and then stop sending the current power. This Tasmota script detects that and re-enters the PIN by blinking, switches InF on and the PIN lock off. It needs a *white* LED instead of the IR LED in the Hichi reading head. Tested on one meter only.

## Das Problem

Nach einem Stromausfall steht bei manchen E320 **InF auf oFF** und **PIN auf on**. Der Zähler sendet dann nur noch ganze kWh und keine aktuelle Leistung mehr (OBIS 16.7.0). Normalerweise muss man dann mit der Taschenlampe in den Keller.

Ob der Zähler die Einstellungen vergisst, hängt von seiner Konfiguration ab. Das Handbuch zum E320-eHZ nennt dafür den Firmware-Parameter „Endnutzer-Einstellungen Stromausfall“. Frag ruhig zuerst deinen Messstellenbetreiber, ob er das umstellen kann. Dann brauchst du das hier nicht.

## Getestet mit

- Zähler: Landis+Gyr E320-AM1D
- Lesekopf: Hichi IR WiFi mit ESP-01S (ESP8266, 1 MB Flash)
- Firmware: Tasmota 15.4.0 von ottelo, [Release V15.4.0_260613](https://github.com/ottelo9/tasmota-sml-images/releases/tag/V15.4.0_260613), Image `tasmota1m_ottelo_tas`

Mehr nicht. Andere Zähler haben andere Menüs und Zeiten, dort kann der Ablauf **falsche Einstellungen umschalten**.

Das Skript braucht eine Firmware mit Scripter und SML. Das Standard-Tasmota 12.3.1 auf meinem zweiten Kopf konnte die Knöpfe auf der Webseite nicht anzeigen.

## Umbau: weiße statt IR-LED

Mein E320 hat auf die IR-LED des Hichi nicht reagiert, auf eine weiße LED sofort. Umgebaut wird nur **D1**, die klare LED (Fotos: vor dem Umbau):

| Unterseite (zum Zähler) | Oberseite |
|---|---|
| ![Unterseite mit D1 und Q1](bilder/platine_unterseite.jpg) | ![Oberseite](bilder/platine_oberseite.jpg) |

1. ESP-01S abziehen und die Einbaurichtung merken.
2. **D1** auslöten. **Q1**, der schwarze Fototransistor daneben, bleibt drin: Er liest den Zähler.
3. Eine weiße LED in passender Größe mit gleicher Polung einlöten.
4. ESP-01S wieder aufstecken, USB anschließen. Beim Booten sollte die LED kurz flackern.

Der vorhandene Vorwiderstand kann bleiben, die LED leuchtet damit hell genug.

**Vorher testen:** Eine weiße LED an einer 3-V-Knopfzelle, kurz vor den optischen Eingang gehalten, muss das Display umschalten.

## Schritt für Schritt einrichten

Voraussetzung: Der Lesekopf ist umgebaut, hängt im WLAN und du kennst seine IP-Adresse und die PIN deines Zählers. Die Menünamen gelten für die englische Oberfläche.

### Welche Datei wohin?

| Datei | Woher | Wohin |
|---|---|---|
| `tasmota-minimal.bin.gz` und `tasmota1m_ottelo_tas.bin.gz` | [ZIP von ottelo](https://github.com/ottelo9/tasmota-sml-images/releases/download/V15.4.0_260613/tasmota8266_bundle_ottelo.zip) | Lesekopf: **Firmware Upgrade** |
| [`tasmota/e320_auto_pin.txt`](tasmota/e320_auto_pin.txt) | dieses Repo | Lesekopf: **Tools → Edit Script** |
| [`homeassistant/automation.yaml`](homeassistant/automation.yaml) (optional) | dieses Repo | Home Assistant: neue Automation |

Am einfachsten lädst du das ganze Repo über **Code → Download ZIP** herunter.

### 1. Firmware aufspielen

Das geht so bei einem ESP8266 mit 1 MB Flash, zum Beispiel dem ESP-01S. Läuft bei dir schon ein ottelo-Image mit Scripter (`_tas`), kannst du den Schritt überspringen.

1. `http://LESEKOPF_IP` im Browser öffnen.
2. **Configuration → Backup** sichert die Einstellungen. Ein vorhandenes Skript unter **Tools → Edit Script** separat in eine Textdatei kopieren, es kann beim Update verloren gehen.
3. Die ZIP-Datei von ottelo entpacken.
4. **Firmware Upgrade** öffnen. Unter „Use file upload“ `tasmota-minimal.bin.gz` wählen und **Start upgrade** drücken.
5. Etwa eine Minute warten und **den Strom nicht ziehen**.
6. Dasselbe noch einmal mit `tasmota1m_ottelo_tas.bin.gz`.

Unten auf der Startseite muss jetzt die ottelo-Version stehen.

### 2. MQTT eintragen

Unter **Configuration → MQTT** Host, Benutzer und Passwort deines MQTT-Servers eintragen. **Ohne MQTT-Verbindung startet die Automatik nicht**, die Knöpfe funktionieren trotzdem. Merk dir das Feld **Topic**, du brauchst es für Home Assistant.

### 3. Skript aufspielen

1. [`tasmota/e320_auto_pin.txt`](tasmota/e320_auto_pin.txt) in einem Texteditor öffnen und **alles** kopieren.
2. Auf dem Lesekopf **Tools → Edit Script** öffnen. Den alten Inhalt löschen und das neue Skript einfügen.
3. **Script enable** anhaken und **Save** drücken.
4. Zurück zur Startseite. Dort erscheinen jetzt die Zählerwerte, die Knöpfe und eine Statuszeile.

Dein altes SML-Skript brauchst du nicht mehr, das Auslesen ist schon enthalten. Im SML-Teil (`>M`) darf kein TX-Pin stehen, denn GPIO1 steuert die LED.

### 4. PIN speichern

1. Auf der Startseite **Ziffer 1** bis **Ziffer 4** eintragen (`-1` heißt leer).
2. **Bedienung freigeben** anhaken und **PIN speichern** drücken. Die Felder springen danach auf `-1` zurück.
3. Den Haken wieder wegnehmen.

Die Seite baut sich ständig neu auf, dabei verliert das Feld den Fokus. Also nach jeder Ziffer kurz kontrollieren. Die PIN gehört **nicht** ins Skript.

Ab jetzt ist die Automatik scharf. **Die Felder leer speichern (mit Haken) löscht die PIN und schaltet sie ab.**

### 5. Ausprobieren

1. Am Zähler InF auf oFF und PIN auf on stellen, dann auf die Normalanzeige warten.
2. USB-Stecker des Kopfs kurz ziehen und wieder einstecken.
3. Zuschauen. Der Status zählt herunter, nach gut 3 Minuten geht es los. Nach etwa 4,5 Minuten ist alles fertig.
4. Am Display prüfen: InF steht auf on, PIN auf oFF.

### 6. Home Assistant (optional)

Dafür muss die MQTT-Integration in Home Assistant eingerichtet sein.

1. **Einstellungen → Geräte & Dienste → Helfer → Helfer erstellen → Text** und zum Beispiel „Stromzaehler letzte Meldung“ nennen. Die Entitäts-ID muss zu der in der YAML-Datei passen: `input_text.stromzaehler_letzte_meldung`.
2. **Einstellungen → Automatisierungen & Szenen → Automatisierung erstellen**, dann im Menü oben rechts **In YAML bearbeiten**.
3. Den Inhalt von [`homeassistant/automation.yaml`](homeassistant/automation.yaml) einfügen.
4. Diese Platzhalter ersetzen und speichern:

| Platzhalter | Ersetzen durch |
|---|---|
| `DEIN_TOPIC` | Topic des Lesekopfs aus Schritt 2 |
| `notify.mobile_app_dein_handy` (kommt zweimal vor) | dein Benachrichtigungsdienst |
| `LESEKOPF_IP` | IP-Adresse des Lesekopfs |

## Die Knöpfe

| Knopf | Wirkung |
|---|---|
| Kurz / Lang | einzelner Impuls mit 0,6 s / 5,5 s |
| Bedienung freigeben | Haken, der die drei Knöpfe darunter entsperrt. Bleibt gesetzt, bis du ihn wegnimmst oder der Kopf neu startet |
| PIN abspielen | gibt nur die PIN ein. Innerhalb von 3 s drücken, nachdem die erste 0 erscheint |
| PIN/INF umschalten | kompletter Ablauf, aus der Normalanzeige starten |
| PIN speichern | übernimmt die vier Ziffern, leere Felder löschen die PIN |

Ohne Haken tun „PIN abspielen“, „PIN/INF umschalten“ und „PIN speichern“ nichts, der Status zeigt dann „gesperrt“. Das schützt nur vor versehentlichem Drücken. **Die Automatik läuft auch gesperrt**, Kurz und Lang sind immer frei.

**Lange Impulse schalten nur um.** Ist InF schon an, geht es mit „PIN/INF umschalten“ aus. Nach einem Knopfdruck ruht die Automatik bis zum nächsten Ausfall.

## So läuft es ab

| Schritt | Impuls | Pause danach |
|---|---|---|
| PIN-Eingabe öffnen | kurz | 4,5 s |
| Ziffer n | n × kurz, dazwischen 1 s | 4,5 s (bei einer 0: nur 3 s warten) |
| Nach der PIN zum InF-Menü | kurz | 3 s |
| InF einschalten | lang | 3 s, dann bis 15 s auf Leistung warten |
| Zum PIN-Menü | kurz | 3 s |
| PIN-Sperre ausschalten | lang | 3 s |
| Zurück zur Normalanzeige | kurz | |

Die ersten 4,5 s sind heikel: Die erste 0 erscheint nach etwa 3 s, und nach 3 s ohne Licht springt der Zähler zur nächsten Stelle. Mit 6 s wurde bei mir aus der PIN `abcd` eine `0abc`.

### Wann die Automatik startet

Nur wenn **alles** zutrifft:

- Der Kopf hat neu gestartet, oder der Zähler hat etwa 10 s lang nichts gesendet.
- Danach kommen 3 Minuten lang Zählerstände, aber keine Leistung.
- WLAN und MQTT stehen seit mindestens 1 Minute.
- Eine PIN ist gespeichert, und es gab noch keine 3 Fehlversuche in Folge.

Ohne MQTT wartet der Kopf, denn Verbindungsversuche können Tasmota kurz blockieren und die Impulse verfälschen. Hängt er im Ablauf länger als 1 s oder verschwindet das Zählersignal, bricht er ab. Pro Ausfall gibt es nur einen Versuch.

## Meldungen per MQTT

Der Kopf meldet seinen Zustand retained auf `tele/<topic>/ZAEHLER`:

| Meldung | Bedeutung |
|---|---|
| `ok` | Leistung kommt an |
| `pruefung` | Leistung fehlt, Countdown läuft |
| `eingerichtet` | Automatik war erfolgreich |
| `eingerichtet_ohne_pin` | InF ist an, die PIN-Sperre eventuell auch noch |
| `fehlgeschlagen` | hat nicht geklappt |
| `ohne_leistung` | Automatik gesperrt: keine PIN oder 3 Fehlversuche |
| `keine_daten` | seit 3 Minuten kein Signal vom Zähler |

Wie du daraus Handy-Meldungen machst, steht in [Schritt 6](#6-home-assistant-optional).

**Auch ohne E320 nützlich:** Tasmota meldet seine Sensoren kurz nach dem Start an HA. Hat der Zähler bis dahin noch nichts gesendet, fehlen sie in der Liste, und HA entfernt sie. Das Skript holt das mit `Discover 1` nach, sobald Werte da sind.

## Grenzen und Risiken

- Der Kopf **sieht das Display nicht**. InF erkennt er an der Leistung, den Zustand der PIN-Sperre gar nicht.
- Der Ablauf setzt voraus, dass nach dem Ausfall **InF auf oFF und PIN auf on** steht. Ist die PIN-Sperre aus, passen die Impulse nicht zum Menü und können Einstellungen verstellen.
- Die PIN liegt **unverschlüsselt** im Flash und in der Tasmota-Sicherung. Wer in deinem Netz auf die Seite kommt, kann sie auslesen. Ein Web-Passwort in Tasmota hilft.
- Nach einem Firmware-Update kann das Skript weg sein. Dann neu aufspielen und die PIN prüfen.
- Alles auf eigene Gefahr.

## Wenn es nicht klappt

| Symptom | Mögliche Ursache |
|---|---|
| LED flackert beim Booten nicht | verkehrt herum eingelötet |
| Display reagiert nicht | Kopf sitzt schief oder es ist noch die IR-LED drin |
| Vor der PIN steht eine 0 | erste Pause zu lang: `zwait=45` in Phase 2 verkleinern (Einheit 100 ms) |
| Erste Ziffer ist zu klein | erste Pause zu kurz: denselben Wert vergrößern |
| Knöpfe tun nichts, Status „gesperrt“ | „Bedienung freigeben“ anhaken |
| Status „wartet auf MQTT“ | MQTT-Server nicht erreichbar |

### Skript anpassen

[`test/simulation.py`](test/simulation.py) spielt das Skript am PC gegen einen nachgebauten E320 durch: Stromausfälle, MQTT-Lücken, falsche PIN und mehr. Es braucht nur Python 3 und dauert etwa eine Minute:

```
python3 test/simulation.py
```

Am Ende muss „alle bestanden“ stehen. Für einen anderen Zähler musst du dessen Menü in der Klasse `Meter` nachbauen. Den Test am echten Zähler ersetzt das nicht.

Beim Ändern aufpassen: Der Scripter rechnet strikt von links nach rechts, ohne Punkt vor Strich.

## Verwandte Projekte

- [ottelo: Stromzähler auslesen mit Tasmota](https://ottelo.jimdofree.com/stromz%C3%A4hler-auslesen-tasmota/) und die [Firmware-Images](https://github.com/ottelo9/tasmota-sml-images), auf denen das hier läuft
- [meter_pin_unlock.tas](https://github.com/gemu2015/Sonoff-Tasmota/blob/universal/tasmota/scripting/meter_pin_unlock.tas) von gemu2015: PIN per Lesekopf ausprobieren, wenn man sie nicht kennt
- [ESPLesekopf](https://github.com/esplesekopf): Lesekopf, der die PIN auf Knopfdruck senden kann

## Lizenz

[MIT](LICENSE). Entstanden mit Hilfe von Claude Code.
