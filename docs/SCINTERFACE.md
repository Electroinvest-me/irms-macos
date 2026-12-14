# SCinterface instalacija za macOS i crnogorsku elektronsku ličnu kartu

SCinterface je službeni middleware koji MUP objavljuje za komunikaciju računara s elektronskom ličnom kartom. **SCinterface omogućava pristup kartici; IRMS Mac povezuje karticu s IRMS potpisnim zahtjevom iz pretraživača.** Potrebna su oba programa.

## Prije instalacije

Potrebni su aktivirana elektronska lična karta s potpisnim sertifikatom, njen PIN i kompatibilan PC/SC čitač. Za kontaktni čitač kartica se ubacuje u otvor. Položaj čipa zavisi od modela čitača.

Ako kartica nije aktivirana, koristi MUP aktivacioni alat i njihovo uputstvo. Aktivacija, promjena PIN-a i otključavanje PUK-om nijesu funkcije IRMS Mac aplikacije. Ne isprobavaj nasumične PIN/PUK vrijednosti.

## 1. Preuzimanje iz službenog izvora

Otvori [MUP: Aktiviraj ličnu kartu — software i uputstva](https://www.gov.me/clanak/preuzmite-software-i-uputstva). U odjeljku **SCInterface Middleware** izaberi **Preuzmite middleware za macOS**. Nemoj izabrati Windows paket ili samo aktivacioni alat.

Za provjerenu verziju **8.3.3**, službeni link je [MUP macOS arhiva](https://wapi.gov.me/download/ca508a20-d509-41c3-95d1-b241875c1411?version=1.0). MUP može kasnije objaviti novu verziju; početna stranica je mjerodavno mjesto za aktuelno preuzimanje.

Provjerena arhiva sadrži `scInterface-8.3.3-MacOSX-14_0.dmg`. SHA-256 arhive verzije 8.3.3 je:

```text
f1627522d01b37d414d4ec7f02c17333931cacdb2de7f42cb00c08042b6b4fc1
```

Ova vrijednost identifikuje tu konkretnu arhivu; nije kontrolna suma svih budućih MUP izdanja. Na provjerenom paketu macOS je potvrdio **Developer ID Installer: cv cryptovision GmbH** i Apple notarizaciju. SCinterface nije uključen u IRMS Mac ZIP.

## 2. Instalacija

1. Raspakuj MUP ZIP arhivu.
2. Otvori `.dmg`, pa instalacioni `.pkg` u njemu.
3. Prođi kroz **Continue**, pregledaj licencu i prihvati je ako se slažeš s uslovima proizvođača.
4. Klikni **Install** i potvrdi instalaciju macOS administratorskom lozinkom ili Touch ID-jem.
5. Kada instalacija uspije, zatvori installer. Ako installer traži restart, uradi ga.

Programi se nalaze u **Applications → SCinterface**. Prije instalacije nove verzije provjeri MUP uputstvo o uklanjanju stare verzije SCinterface-a ili IDProtect-a, ako ih već koristiš. Nemoj paralelno mijenjati postojeći sistem koji ti je potreban za drugi token bez pregleda tih uputstava.

## 3. Provjera čitača i kartice

Priključi čitač i ubaci karticu. Ako je kartica bila ubačena tokom instalacije, izvadi je i ponovo ubaci poslije nekoliko sekundi.

Otvori **Applications → SCinterface → SmartcardUtility**. U izboru čitača treba da se vidi tvoj uređaj, a ispod njega MNE eID token. Na kartici **Izvezite certifikate** mogu se pregledati javni sertifikati. Obično postoje odvojeni sertifikati za **IDENTITET / AUTH** i **POTPIS / SIGN**. Za digitalni potpis koristi se potpisni sertifikat. **Izvoz sertifikata nije potreban za redovno korišćenje IRMS Mac-a.**

Ako registracija macOS drajvera nije završena, otvori **scInterfaceHost** iz istog foldera i prati njegovu poruku. Poslije registracije ponovo ubaci karticu. Nemoj pokretati opcije za promjenu ili otključavanje PIN-a samo zato što sertifikat još nije prikazan.

## CAN i PIN

**CAN (Card Access Number)** je poseban broj odštampan na prednjoj strani lične karte. Ako SCinterface prikaže **CAN je obavezan**, u taj prozor ide CAN sa kartice.

**PIN** odobrava upotrebu privatnog ključa za potpisivanje. Unosi se kada sistem zatraži PIN za karticu, poslije pregleda dokumenta.

MUP uputstvo objašnjava da traženje CAN-a zavisi od čipa i načina čitanja kartice. SCinterface može zapamtiti CAN u svom kešu. IRMS Mac nema polje za CAN i ne čuva ga u svom kodu ili konfiguraciji.

Ako dobiješ **Uneseni CAN je pogrešan**, provjeri da prepisuješ broj označen CAN i da ne unosiš PIN, broj lične karte ili JMBG. Ako program i dalje odbija tačan broj, prekini pokušaje i provjeri verziju middleware-a i MUP uputstvo. Ne objavljuj fotografiju lične karte ili pristupne brojeve u GitHub issue-u.

## 4. Povezivanje s IRMS Mac aplikacijom

Pokreni **IRMS Mac.app** i otvori **IRMS → Status i sertifikati…**. Potpisni sertifikat s lične karte treba da bude na listi. Ako si upravo instalirao middleware ili novu verziju IRMS Mac-a, ugasi staru kopiju kroz **Zaustavi IRMS Mac**, pa ponovo pokreni aplikaciju.

U Chrome-u otvori [IRMS](https://irms.tax.gov.me/public/) i odobri pristup lokalnim aplikacijama ako se pojavi zahtjev. Koristi sertifikat s oznakom **POTPIS**, pregledaj sadržaj i potvrdi traženi potpis. Kartica ostaje u čitaču do kraja operacije.

## Službena dokumentacija

- [MUP: software i uputstva](https://www.gov.me/clanak/preuzmite-software-i-uputstva)
- [MUP: Uputstvo za upotrebu elektronske lične karte](https://wapi.gov.me/download/e1d6da83-f1bf-4c7a-bed2-0e9aa567cc04?version=1.0)
- [IRMS: autentifikacija i elektronski potpis](https://wapi.gov.me/download/b7391954-bf4b-47d5-94ca-f9c122f7dffb?version=1.0)
- [Greške i dijagnostika](TROUBLESHOOTING.md)
