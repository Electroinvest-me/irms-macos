# Korišćenje IRMS Mac aplikacije

## Prvo otvaranje

Preuzmi aplikaciju isključivo iz [Electroinvest-me/irms-macos Releases](https://github.com/Electroinvest-me/irms-macos/releases/latest), raspakuj ZIP i prebaci aplikaciju u **Applications**. U izdanju su objavljene SHA-256 kontrolne sume.

Ova community preview verzija je ad-hoc potpisana i nije Apple Developer ID notarizovana. Ako macOS blokira prvo otvaranje, pregledaj upozorenje i porijeklo aplikacije. Ako odlučiš da vjeruješ toj kopiji, Apple omogućava odobravanje konkretnog programa kroz **System Settings → Privacy & Security → Open Anyway**. Potvrdu radi korisnik. Ne mijenjaj globalne Gatekeeper postavke i ne koristi komande za uklanjanje svih zaštita.

Za SCinterface koristi zaseban [MUP instalacioni paket](SCINTERFACE.md), čiji je provjereni installer potpisan i notarizovan od proizvođača.

## Lokalni servis i pretraživač

Pokrenuta aplikacija dodaje **IRMS** u gornju traku pored sata. Servis ostaje aktivan dok ne izabereš **Zaustavi IRMS Mac** ili ugasiš računar. Verzija 0.1.0 se ne dodaje automatski u Login Items.

Na službenom IRMS sajtu dozvoli **Local Network Access / Apps on device**, ako to browser zatraži. Te dozvole su potrebne da stranica pozove lokalni potpisni servis. Sama dozvola ne instalira SCinterface niti pokreće IRMS Mac.

Pokreni samo jednu kopiju aplikacije. Prilikom zamjene nove verzije prvo zaustavi staru kopiju, pa pokreni novu.

## Potpis PDF priloga

1. Izaberi **IRMS → Potpiši PDF fajl…**.
2. Otvori originalni PDF, do 10 MB.
3. Ako postoji više sertifikata, odaberi potpisni sertifikat s kartice.
4. Izaberi ime za novi potpisani fajl.
5. Pregledaj prikazani dokument i odaberi **Potpiši dokument**.
6. Unesi PIN u sistemski prozor ako se pojavi.
7. Priloži novi PDF u odgovarajuće polje IRMS zahtjeva.

Originalni PDF se čuva. Ne mijenjaj sadržaj potpisanog dokumenta poslije potpisivanja. Vidljiv pečat u PDF-u nije uslov da digitalni potpis postoji; status se provjerava u programu koji validira potpise.

## Potpis zahtjeva na portalu

Popuni zahtjev i dodaj priloge. Pri podnošenju portal može zatražiti poseban XML potpis. IRMS Mac tada prikazuje sadržaj i ponovo traži potvrdu. Potpisivanje priloga i potpisivanje samog zahtjeva su dva odvojena koraka.

Završetak potvrđuje portal: provjeri poruku, status i broj predmeta. Lokalna poruka da je potpis napravljen sama po sebi ne potvrđuje podnošenje.

## Kontrolna suma preuzimanja

U Terminalu se SHA-256 ZIP-a može provjeriti komandom:

```sh
shasum -a 256 IRMS-Mac-v0.1.0-macos-arm64.zip
```

Uporedi rezultat sa `SHA256SUMS.txt` iz istog GitHub izdanja. Kontrolna suma otkriva promjenu fajla u odnosu na objavljeno izdanje; ne zamjenjuje pregled izvornog koda ili Apple notarizaciju.
