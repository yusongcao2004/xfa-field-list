# xfa-field-list

[English](README.md) · [简体中文](README.zh-CN.md) · Deutsch

Mit diesem Skript finde ich in einem XFA-Formular den Feldnamen hinter einer Beschriftung. Es öffnet ein lokales PDF zum Lesen, extrahiert das XFA-Paket namens `template` und gibt ein UTF-8-JSON-Array in der Reihenfolge des Templates aus. Jede Zeile enthält den Feldpfad, die Beschriftung als reinen Text, den Steuerelementtyp und die explizite Binding-Referenz. Das Paket mit den ausgefüllten Werten überspringt das Skript.

## Das Beispiel ausführen

Getestet habe ich mit Python 3.12.16 und pypdf 6.21.4. Das Beispiel nutzt eine Shell mit `diff` und setzt voraus, dass `python3` diese Python-Umgebung startet. Falls nötig, pypdf in Version 6.21.4 mit pip in dieser Umgebung installieren. Im Wurzelverzeichnis des Repositorys erzeuge ich ein synthetisches Formular mit einer einzigen Brennofen-Einstellung, liste seine Felder auf und vergleiche die Ausgabe mit dem erwarteten JSON.

```sh
python3 make_sample.py sample.pdf
python3 list_fields.py sample.pdf > actual.json
diff -u expected.json actual.json
```

Das Feld mit der Beschriftung `Target cone` hat den Pfad `/firingPlan/targetCone`. Ein erfolgreicher Vergleich gibt nichts aus. Der Generator braucht einen neuen Ausgabedateinamen. Um die Felder eines anderen PDFs aufzulisten, dessen Pfad an `list_fields.py` übergeben. Pfade mit Leerzeichen in Anführungszeichen setzen.

Die Tests führe ich im selben Verzeichnis aus.

```sh
python3 -m unittest discover -s tests -v
```

## Grenzen

Der Pfad verbindet die Namen der umschließenden Template-Container und des Feldes mit einem Schrägstrich. Container ohne Namen werden übersprungen, und für ein Feld ohne Namen steht `[field]`. Wiederholte Namen können denselben Pfad ergeben.

Fehlende Metadaten erscheinen als `null`. Beschriftungen lese ich aus reinem Text, und Binding-Referenzen übernehme ich so, wie sie geschrieben sind. Die Liste beschreibt das gespeicherte Template. Felder, die Skripte erst beim geöffneten Formular erzeugen, liegen außerhalb des Umfangs.

Ein unterstütztes Template ohne Felder ergibt `[]`. Bei einem gewöhnlichen PDF, einem verschlüsselten PDF, einem XFA-Formular mit einem einzigen Stream oder einem Paket-Array ohne Template meldet das Skript einen Fehler auf Standard Error und endet mit Status 1. Getestet habe ich mit synthetischen Dateien.
