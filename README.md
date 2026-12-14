# IRMS Mac — digitalni potpis na macOS-u

**Besplatna aplikacija otvorenog koda za elektronsko potpisivanje na IRMS portalu Poreske uprave Crne Gore, uz elektronsku ličnu kartu i SCinterface middleware.** Radi kao mala aplikacija u gornjoj macOS traci i povezuje pretraživač sa sertifikatom na kartici ili u Keychain-u.

[Preuzmi IRMS Mac za Apple Silicon](https://github.com/Electroinvest-me/irms-macos/releases/latest) · [Sajt aplikacije](https://irms.electroinvest.me/) · [Instalacija SCinterface-a](docs/SCINTERFACE.md) · [Rješavanje grešaka](docs/TROUBLESHOOTING.md) · [English](README.en.md)

[![Release](https://img.shields.io/github/v/release/Electroinvest-me/irms-macos)](https://github.com/Electroinvest-me/irms-macos/releases)
[![Tests](https://github.com/Electroinvest-me/irms-macos/actions/workflows/ci.yml/badge.svg)](https://github.com/Electroinvest-me/irms-macos/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**Aplikaciju je razvila i objavila kompanija [Electroinvest](https://electroinvest.me/) iz Crne Gore. Nezavisni projekat otvorenog koda. Nije službena aplikacija Poreske uprave, MUP-a ili proizvođača SCinterface-a.** Početna javna verzija je community preview. Uspješno potpisivanje i završetak IRMS postupka potvrđeni su s aktiviranom MUP elektronskom ličnom kartom na Apple Silicon Mac-u. To ne potvrđuje svaki tip sertifikata, čitača ili IRMS obrasca.

## Preuzimanje i instalacija

1. Sa [Releases stranice](https://github.com/Electroinvest-me/irms-macos/releases/latest) preuzmi `IRMS-Mac-v0.1.0-macos-arm64.zip`.
2. Raspakuj arhivu i prebaci **IRMS Mac.app** u **Applications**.
3. Instaliraj **SCinterface Middleware za macOS** sa [službene MUP stranice](https://www.gov.me/clanak/preuzmite-software-i-uputstva). [Detaljno uputstvo](docs/SCINTERFACE.md) objašnjava instalaciju, CAN i PIN.
4. Priključi PC/SC USB čitač i ubaci aktiviranu elektronsku ličnu kartu.
5. Pokreni **IRMS Mac**. U gornjoj traci pojavljuje se **IRMS**. Otvori **Status i sertifikati…** i provjeri da postoji sertifikat čiji naziv završava sa **POTPIS**.
6. Otvori [IRMS portal](https://irms.tax.gov.me/public/). Ako pretraživač zatraži **Local Network Access** ili **Apps on device**, odobri pristup službenom IRMS sajtu.

Paket sadrži Python runtime; za preuzetu aplikaciju nije potrebna zasebna instalacija Pythona. Ova verzija ima lokalni ad-hoc potpis i **nema Apple Developer ID notarizaciju**. macOS može prikazati upozorenje pri prvom otvaranju. Pregledaj porijeklo i kontrolnu sumu; postupak je opisan u [uputstvu za korišćenje](docs/USAGE.md). Ne isključuj Gatekeeper na cijelom računaru.

## Potpisivanje na IRMS-u

Na portalu izaberi odgovarajući zahtjev i potpisni sertifikat. Aplikacija prikazuje dokument i traži potvrdu prije svakog potpisa. PIN kartice unosi se u sistemski prozor.

Za prilog, kao što je potvrda o uplati, izaberi **IRMS → Potpiši PDF fajl…**, odaberi originalni PDF i sačuvaj novi potpisani fajl. Zatim taj fajl priloži zahtjevu. Aplikacija podržava i XML XAdES potpis koji portal traži u završnom koraku. Provjeri završnu poruku i status predmeta na samom portalu.

**CAN i PIN su različiti brojevi.** CAN se čita sa prednje strane lične karte i unosi u SCinterface CAN dijalog. PIN se koristi za odobrenje potpisa. Ne unosi PIN u CAN polje. [Više o CAN-u i PIN-u](docs/SCINTERFACE.md#can-i-pin).

## Podržano i ograničenja

| Stavka | Status |
|---|---|
| Apple Silicon, M1/M2/M3/M4 i noviji | Dostupan arm64 paket |
| macOS | Paket cilja macOS 14+; praktična proba obavljena na macOS 27.2 |
| MUP elektronska lična karta | Potvrđen rad uz SCinterface 8.3.3 i PC/SC čitač |
| PDF | SHA-256 PAdES potpis, novi izlazni fajl |
| XML | Jedan XAdES potpis u interfejsu koji koristi IRMS |
| Keychain / CoreIT | Interfejs podržan; prihvatanje zavisi od politike sertifikata i portala |
| Intel Mac | Nema pripremljenog javnog paketa ni potvrđene probe |
| Vremenski žig i višestruki XML potpisi | Nijesu implementirani |

Nijesu svi PFX sertifikati za fiskalizaciju dozvoljeni za potpisivanje na IRMS-u. Mogućnost prijave ili potpisivanja u Adobe Reader-u nije potvrda da portal prihvata taj sertifikat. [Službeno IRMS uputstvo](https://wapi.gov.me/download/b7391954-bf4b-47d5-94ca-f9c122f7dffb?version=1.0) odvojeno navodi dozvoljene politike za prijavu i potpisivanje.

## Privatnost i način rada

- Privatni ključ koristi se preko macOS Security.framework referenci; aplikacija ne izvozi ključ s kartice ili iz Keychain-a.
- PIN, CAN i lozinke ne čuvaju se u ovom projektu. SCinterface i macOS upravljaju svojim dijalozima i keširanjem pristupa.
- Lokalni servis sluša samo `127.0.0.1` i `::1`, na portu `8984`. Browser API prihvata tačan IRMS origin i provjerava Host zaglavlje.
- Svaki stvarni potpis traži pregled dokumenta i potvrdu. Aplikacija nema analitiku ni telemetriju i ne zapisuje dokumente ili zahtjeve u dnevnike.
- Prije potpisa provjeravaju se lanac povjerenja i status opoziva. Javne CA potvrde imaju ugrađene SHA-256 otiske; OS trust postavke se ne mijenjaju. OCSP upiti idu izdavaocu sertifikata i ne sadrže dokument ni privatni ključ.

U repozitorijumu su samo izvorni kod, testovi sa privremenim ključevima, dokumentacija i četiri **javna CA sertifikata**. Korisnički sertifikati, privatni ključevi, dokumenti, slike ličnih karata i stvarni zahtjevi nijesu dio projekta. [Tehnički opis](docs/ARCHITECTURE.md) · [Bezbijedno prijavljivanje problema](SECURITY.md).

## Razvoj i izgradnja

Na Mac-u su potrebni Xcode Command Line Tools, Python 3.13 i [uv](https://docs.astral.sh/uv/):

```sh
git clone https://github.com/Electroinvest-me/irms-macos.git
cd irms-macos
uv sync --frozen --group dev
sh scripts/build-native.sh
uv run --frozen pytest -q
sh scripts/build.sh
```

Rezultat je `dist/IRMS Mac.app`. Testovi koriste generisane ključeve i lokalne primjere; ne potpisuju korisničke zahtjeve. Javne CI provjere prikazane su u kartici Actions. [Doprinos projektu](CONTRIBUTING.md).

## Službeni izvori

- [IRMS portal](https://irms.tax.gov.me/public/)
- [IRMS: autentifikacija i elektronski potpis](https://wapi.gov.me/download/b7391954-bf4b-47d5-94ca-f9c122f7dffb?version=1.0)
- [MUP: SCinterface, aktivacioni alat i uputstva](https://www.gov.me/clanak/preuzmite-software-i-uputstva)
- [MUP: upotreba elektronske lične karte](https://wapi.gov.me/download/e1d6da83-f1bf-4c7a-bed2-0e9aa567cc04?version=1.0)

Kod je dostupan pod [MIT licencom](LICENSE). SCinterface se preuzima od MUP-a i nije uključen u naš paket; za njega važe uslovi proizvođača. Ostale komponente zadržavaju svoje licence.

## Razvoj i brend

IRMS Mac je projekat kompanije **[Electroinvest](https://electroinvest.me/)**. Prezentacija i uputstva: **[irms.electroinvest.me](https://irms.electroinvest.me/)**. Ostali javni projekti nalaze se na [GitHub profilu Electroinvest-a](https://github.com/Electroinvest-me). Naziv i logo Electroinvest-a identifikuju autora projekta; MIT licenca za kod ne podrazumijeva pravo predstavljanja drugih izdanja kao zvaničnih Electroinvest izdanja.
