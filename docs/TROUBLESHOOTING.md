# IRMS macOS: česte greške pri digitalnom potpisu

## „Aplikacija za digitalni potpis nije dostupna“

Provjeri da je **IRMS Mac.app** pokrenuta i da se u gornjoj traci vidi **IRMS**. Browser mora imati dozvolu **Local Network Access / Apps on device** za službeni IRMS sajt. Pokreni samo jednu kopiju aplikacije. SCinterface sam ne zamjenjuje IRMS Mac lokalni servis.

## Sertifikat s lične karte nije na listi

Provjeri čitač i karticu u **SmartcardUtility**. Ako si upravo instalirao SCinterface, izvadi i ponovo ubaci karticu. Dovrši CAN dijalog ako se pojavi, pa ponovo otvori status IRMS Mac-a. [Uputstvo za SCinterface](SCINTERFACE.md).

## „CAN je obavezan“ ili „Uneseni CAN je pogrešan“

U CAN dijalog se unosi broj označen **CAN** na prednjoj strani lične karte. To nije PIN. Ako tačan broj ne prolazi, prekini pokušaje i provjeri zvaničnu verziju middleware-a i MUP uputstvo. PIN i PUK nemoj isprobavati u tom polju.

## `-67635`: povjerenje i status opoziva nijesu potvrđeni

Zaustavi staru kopiju IRMS Mac-a i pokreni posljednje izdanje. Provjeri internet vezu, datum i vrijeme računara. Aplikacija prije potpisa mora dobiti važeće dokaze o opozivu od izdavaoca sertifikata. Greška se ne rješava isključivanjem provjere sertifikata.

MUP OCSP zahtjev koristi svjež nonce, a aplikacija provjerava da ga odgovor vraća. Servis izdavaoca može privremeno biti nedostupan. Sačekaj i pokušaj kasnije ako je mrežna provjera u prekidu.

## „Digitalni potpis“ / PAdES greška nakon slanja PDF-a

Provjeri da šalješ novi potpisani PDF i da ga poslije potpisa nijesi mijenjao. Provjeri i politiku sertifikata: IRMS razlikuje sertifikate dozvoljene za prijavu od onih dozvoljenih za potpis.

Prema [objavljenom IRMS uputstvu](https://wapi.gov.me/download/b7391954-bf4b-47d5-94ca-f9c122f7dffb?version=1.0), MUP potpisna politika je `1.3.6.1.4.1.54748.1.1.2.2`. Za CoreIT potpis navedene su politike koje se završavaju sa `.1.1` i `.2.1` u stablu `1.3.6.1.4.1.53673.1.1.1`. Fiskalizaciona politika `.5.1` je navedena za autentifikaciju, ali nije na toj listi za potpisivanje. Samo pojavljivanje sertifikata u aplikaciji ne dokazuje da ga portal prihvata.

## Portal ostaje na „zahtjev je u procesu obrade“

Provjeri da neki prozor za pregled dokumenta ili PIN nije iza browsera. Sačekaj završetak traženog potpisa. Prije ponovnog klika provjeri status predmeta da ne ponavljaš već uspješno završen postupak. Ako je stranica ostala u neispravnom stanju, prvo sačuvaj rad; zatim osvježi nacrt i ponovo odaberi prilog.

## Prijava problema

U [GitHub Issues](https://github.com/Electroinvest-me/irms-macos/issues) navedi verziju macOS-a, tip procesora, browser, verziju SCinterface-a i tačan tekst greške bez ličnih podataka. Ne dodaj ličnu kartu, PIN, PUK, CAN, PFX/P12, korisnički sertifikat, potpisani dokument, broj predmeta ili HAR s prijavnim podacima. Za bezbjednosne probleme koristi [SECURITY.md](../SECURITY.md).
