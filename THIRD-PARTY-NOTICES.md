# Third-Party-Notices (Laufzeit, Stand 25.12.2026)
Versionen und Hashes: requirements.lock, apps/web/package-lock.json. Lizenzangaben laut Paketmetadaten, noch nicht einzeln auditiert (IBS-002 zurückgestellt).

| Paket | Lizenz |
|---|---|
| annotated-doc, annotated-types, anyio, argon2-cffi, argon2-cffi-bindings, fastapi, pydantic, pydantic-core, typing-inspection | MIT |
| cffi | MIT-0 |
| click, h11, httpcore, httpx, idna, pycparser, starlette, uvicorn | BSD-3-Clause |
| cryptography | Apache-2.0 OR BSD-3-Clause |
| opentelemetry-api, tzdata | Apache-2.0 |
| certifi | MPL-2.0 |
| pillow | MIT-CMU |
| typing-extensions | PSF-2.0 |
| pillow-heif | BSD-3-Clause; **die Binärpakete bündeln libheif/libde265 (LGPL) und x265 (GPL)** |
| react, react-dom, scheduler | MIT |

**Offen vor jeder Weitergabe eines Images:** Wegen x265 gelten GPL-Pflichten. Alternative ist der reine Dekoder `pi-heif` mit Python 3.14 (für 3.15 noch keine Pakete).
