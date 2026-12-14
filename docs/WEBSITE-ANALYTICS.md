# Sajt, Google Search Console i statistika

Javni sajt je **https://irms.electroinvest.me/**. Google Search Console koristi
domensko svojstvo `irms.electroinvest.me`; sitemap je
`https://irms.electroinvest.me/sitemap.xml`.

Instalaciono uputstvo za pretrage poput „IRMS macOS“, „digitalni potpis Mac“ i
„SCinterface macOS instalacija“ nalazi se na
https://irms.electroinvest.me/scinterface-macos/.
Canonical, jezičke alternative i strukturirani podaci koriste glavni domen.
Indeksiranje i rangiranje određuje pretraživač; prijava URL-a nije garancija pozicije.

## GA4 na javnom sajtu

Mjerni ID `G-ZQ4JCQLWJQ` je javni identifikator web oznake, nije lozinka ili API
tajna. Nalazi se u `site/assets/analytics.js`. Statistika je ograničena na sajt;
IRMS Mac aplikacija nema telemetriju.

- Google oznaka se ne učitava dok posjetilac ne prihvati statistiku.
- Prihvatanje i odbijanje imaju jednako dostupna dugmad. Izbor se lokalno pamti
  do 180 dana i može se promijeniti u podnožju stranice.
- Povlačenje pristanka isključuje dalja mjerenja, briše kolačiće sa prefiksom
  `irms_ga` i ponovo učitava stranicu. Ranije obrađeni podaci se time ne brišu.
- Mjere se standardne posjete i događaj `download_click` za linkove ka GitHub
  izdanjima. Taj događaj znači klik, ne završen download ili instalaciju.
- U konfiguraciji se uklanjaju parametri i fragment adrese stranice, a izvor
  posjete svodi se na domen. Ne šalju se proizvoljni tekstovi i URL-ovi iz klikova.
- Oglasni pristanak ostaje odbijen. Google signals i personalizacija su
  isključeni, kao i Enhanced measurement za automatsko čitanje formi i pretraga.
- Kolačići su ograničeni na IRMS poddomen, sa prefiksom `irms` i rokom 60 dana.
- Lokalne kopije sajta na drugim hostovima ne pokreću Analytics.

Objašnjenja za posjetioce: [crnogorski/srpski](https://irms.electroinvest.me/privacy/)
i [English](https://irms.electroinvest.me/en/privacy/).

## Provjera i održavanje

Pokreni `node --test tests/website-analytics.test.cjs` za provjeru početnog
odbijanja, prihvatanja, isteka i povlačenja pristanka, ograničavanja kolačića,
uklanjanja URL parametara i isključivanja statistike u lokalnim pregledima.
CI pokreće istu provjeru.

Poslije deploymenta provjeri stranicu sa odbijenom i prihvaćenom statistikom,
zatim podatke u GA4 Realtime izvještaju. Blokatori sadržaja i odluka posjetioca
mogu spriječiti mjerenje. Search Console podaci o pretragama stižu zasebno,
nakon Google obrade.

Ne stavljaj Google OAuth tokene, API tajne, korisničke identifikatore, privatne
izvještaje ili verifikacione podatke naloga u ovaj javni repozitorijum.

## Dokumentacija

- [Google: osnovni Consent Mode](https://developers.google.com/tag-platform/security/guides/consent?consentmode=basic)
- [Google: GA4 konfiguracija](https://developers.google.com/analytics/devguides/collection/ga4/reference/config)
- [Google: Search Console verifikacija](https://support.google.com/webmasters/answer/9008080)
