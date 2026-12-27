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
| pi-heif | BSD-3-Clause; die Binärpakete bündeln **libheif und libde265 (LGPL-3.0)**, kein x265 |
| react, react-dom, scheduler | MIT |
| requests | Apache-2.0 |
| urllib3, keyring, pytz, tzlocal, charset-normalizer | MIT |
| srp | MIT (Paketklassifikator nennt BSD) |
| fido2 | BSD-2-Clause, Teile Apache-2.0 und MPL-2.0 |
| jaraco-classes, jaraco-context, jaraco-functools, jeepney, more-itertools, six | MIT |
| secretstorage | BSD-3-Clause |

## Gebündelte und mitgelieferte Software im Docker-Image
- libheif und libde265 (LGPL-3.0) als austauschbare Bibliotheken aus dem pi-heif-Paket; Lizenztexte liegen im Paketverzeichnis (`pi_heif-*.dist-info`). Quellen: https://github.com/strukturag/libheif , https://github.com/strukturag/libde265 , Bauanleitung: https://github.com/bigcat88/pillow_heif
- `pyicloud_ipd` und `foundation` aus icloudpd v1.36.2 (MIT), Quelle: https://github.com/icloud-photos-downloader/icloud_photos_downloader ; Lizenztext im Image unter `/app/icloudpd-LICENSE.md`. Weitere Abhängigkeiten von keyring und fido2 stehen in requirements.lock.
- Basis-Image `python:3.14-slim` (Debian) mit Python (PSF) und üblichen Linux-Programmen, teils unter GPL/LGPL. Lizenztexte im Image unter `/usr/share/doc/*/copyright`, Quellen über https://sources.debian.org .

Der eigene Code steht unter der MIT-Lizenz (LICENSE).
