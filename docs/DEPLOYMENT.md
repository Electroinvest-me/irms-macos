# Hosting sajta na Coolify-ju

Javni sajt: **https://irms.electroinvest.me/**. Aplikacija za macOS preuzima se iz [GitHub Releases](https://github.com/Electroinvest-me/irms-macos/releases/latest).

Ovaj deployment služi samo javni statički sadržaj iz `site/`. Ne pokreće potpisni servis na serveru. Potpisivanje se odvija lokalno na korisnikovom Mac-u.

## Podešavanja

1. U Electroinvest projektu kreiraj aplikaciju iz javnog repozitorijuma `https://github.com/Electroinvest-me/irms-macos`, grana `main`.
2. Izaberi **Static** build pack i osnovni direktorijum **`/site`**. Nije potreban Python build, baza podataka, privatni ključ niti varijable okruženja.
3. Koristi Nginx statički server, interni port **80**. Ne objavljuj dodatne host portove.
4. Podesi domen **`https://irms.electroinvest.me`** i HTTPS preusmjeravanje. Coolify proxy upravlja TLS sertifikatom.
5. U Namecheap Advanced DNS kreiraj A zapis hosta **`irms`** na javnu IPv4 adresu odabranog Coolify servera. Ostali DNS zapisi ostaju prema svojoj postojećoj namjeni.
6. Pokreni deployment, zatim provjeri `/`, `/en/`, `/robots.txt`, `/sitemap.xml` i link za preuzimanje. Nakon izmjene koda ponovo pokreni deployment iz provjerenog commita.

## SEO i privatnost

Canonical, hreflang, Open Graph i sitemap koriste `irms.electroinvest.me`. Izbjegavaj paralelno indeksiranje kopija sajta; stari GitHub Pages URL preusmjerava na glavni domen.

Javni repozitorijum ne sadrži Coolify/Namecheap tokene, korisničke sertifikate ili lična dokumenta. Ne dodaj deployment tajne u HTML, Git istoriju, javne workflow datoteke ili prijave problema.

Google i drugi pretraživači sami određuju kada će indeksirati sajt. Metapodaci i sitemap pomažu otkrivanju; ne garantuju poziciju u rezultatima.

Statistika sajta, izbor posjetioca i održavanje Google integracija opisani su u
[WEBSITE-ANALYTICS.md](WEBSITE-ANALYTICS.md).
