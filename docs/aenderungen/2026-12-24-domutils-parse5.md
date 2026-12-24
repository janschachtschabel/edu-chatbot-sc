# domutils 4.1.2, parse5 8.1.1 (24.12.2026)

Das npm-Audit-Gate meldete drei neue Funde der Stufe „high“: **GHSA-42h4-gpjh-8xhf** und **GHSA-67qx-9g9r-35qr** (`domutils` <=4.0.2) sowie **GHSA-wp8c-jm64-5g84** (`parse5` 7.0.0–8.1.0).

| Was | Wo |
|---|---|
| `domutils` 4.0.2 → **4.1.2**, `parse5` 8.0.1 → **8.1.1**; dafür nötig `dom-serializer` 3.2.0 und `entities` 9.0.0. Alles innerhalb der erlaubten Bereiche der Pakete, die sie einbinden (`@angular/build`, `@angular/cdk`, `jsdom`) – `package.json` unverändert. | `frontend/package-lock.json` |

**Deploy:** kein eigener Schritt; wirkt mit dem nächsten Image-Bau.
