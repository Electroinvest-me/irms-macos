/* Website statistics only. No Google tag is loaded before opt-in. */
(() => {
  'use strict';
  const ID = 'G-ZQ4JCQLWJQ';
  const KEY = 'irms-site-analytics-v1';
  const MAX_AGE = 180 * 24 * 60 * 60 * 1000;
  const production = location.hostname === 'irms.electroinvest.me';
  const english = document.documentElement.lang.startsWith('en');
  const copy = english ? {
    title: 'Website statistics',
    text: 'May Electroinvest use Google Analytics to measure visits and download-button clicks? It is off until you accept. The signing app has no analytics.',
    accept: 'Accept statistics', reject: 'Reject statistics', privacy: 'Privacy details',
    settings: 'Statistics preferences', path: '/en/privacy/'
  } : {
    title: 'Statistika posjeta',
    text: 'Da li dozvoljavaš da Electroinvest koristi Google Analytics za mjerenje posjeta i klikova na preuzimanje? Isključen je dok ne prihvatiš. Aplikacija za potpisivanje nema analitiku.',
    accept: 'Prihvati statistiku', reject: 'Odbij statistiku', privacy: 'Detalji o privatnosti',
    settings: 'Podešavanja statistike', path: '/privacy/'
  };
  let active = false;
  let banner;
  let settings;

  function readChoice() {
    try {
      const item = JSON.parse(localStorage.getItem(KEY));
      if (item && ['granted', 'denied'].includes(item.value) &&
          Number.isFinite(item.time) && Date.now() - item.time >= 0 &&
          Date.now() - item.time < MAX_AGE) return item.value;
    } catch (_) { /* A blocked or invalid store never implies consent. */ }
    return null;
  }

  function showBanner(focus = false) {
    banner.hidden = false;
    settings.setAttribute('aria-expanded', 'true');
    if (focus) banner.querySelector('button').focus();
  }

  function start() {
    if (active || !production) return;
    active = true;
    window['ga-disable-' + ID] = false;
    window.dataLayer = window.dataLayer || [];
    window.gtag = function () { window.dataLayer.push(arguments); };
    const adsDenied = {ad_storage: 'denied', ad_user_data: 'denied', ad_personalization: 'denied'};
    window.gtag('consent', 'default', {...adsDenied, analytics_storage: 'denied'});
    window.gtag('consent', 'update', {...adsDenied, analytics_storage: 'granted'});
    window.gtag('js', new Date());
    let referrer = '';
    try { referrer = new URL(document.referrer).origin + '/'; } catch (_) {}
    window.gtag('config', ID, {
      page_location: location.origin + location.pathname,
      page_referrer: referrer,
      page_title: document.title,
      allow_google_signals: false,
      allow_ad_personalization_signals: false,
      cookie_domain: 'irms.electroinvest.me',
      cookie_prefix: 'irms',
      cookie_expires: 60 * 24 * 60 * 60,
      cookie_flags: 'SameSite=Lax;Secure',
      campaign_id: '', campaign_name: '', campaign_source: '',
      campaign_medium: '', campaign_term: '', campaign_content: ''
    });
    const tag = document.createElement('script');
    tag.async = true;
    tag.src = 'https://www.googletagmanager.com/gtag/js?id=' + ID;
    document.head.append(tag);
  }

  function choose(value) {
    try { localStorage.setItem(KEY, JSON.stringify({value, time: Date.now()})); } catch (_) {}
    banner.hidden = true;
    settings.setAttribute('aria-expanded', 'false');
    if (value === 'granted') {
      start();
    } else {
      window['ga-disable-' + ID] = true;
      for (const item of document.cookie.split(';')) {
        const name = item.trim().split('=')[0];
        if (!/^irms_ga(?:_|$)/.test(name)) continue;
        for (const domain of ['', '; Domain=irms.electroinvest.me']) {
          document.cookie = name + '=; Max-Age=0; Path=/; SameSite=Lax; Secure' + domain;
        }
      }
      // A reload unloads an already running tag without sending denied-consent pings.
      if (active) location.reload();
    }
    settings.focus({preventScroll: true});
  }

  function mount() {
    banner = document.createElement('section');
    banner.id = 'statistics-choice';
    banner.className = 'consent-banner';
    banner.setAttribute('aria-label', copy.title);
    const title = document.createElement('strong');
    title.textContent = copy.title;
    const text = document.createElement('p');
    text.textContent = copy.text;
    const actions = document.createElement('div');
    actions.className = 'consent-actions';
    for (const [value, label] of [['denied', copy.reject], ['granted', copy.accept]]) {
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'button';
      button.textContent = label;
      button.addEventListener('click', () => choose(value));
      actions.append(button);
    }
    const privacy = document.createElement('a');
    privacy.href = copy.path;
    privacy.textContent = copy.privacy;
    actions.append(privacy);
    banner.append(title, text, actions);
    document.body.append(banner);
    settings = document.createElement('button');
    settings.type = 'button';
    settings.className = 'consent-settings';
    settings.textContent = copy.settings;
    settings.setAttribute('aria-controls', banner.id);
    settings.addEventListener('click', () => showBanner(true));
    const footer = document.querySelector('footer');
    if (footer) footer.append(settings);
    const choice = readChoice();
    banner.hidden = choice !== null;
    settings.setAttribute('aria-expanded', String(choice === null));
    if (choice === 'granted') start();
  }

  document.addEventListener('click', event => {
    if (!active || window['ga-disable-' + ID]) return;
    const link = event.target.closest && event.target.closest('a[href]');
    if (!link) return;
    let url;
    try { url = new URL(link.href); } catch (_) { return; }
    if (url.hostname === 'github.com' &&
        /^\/Electroinvest-me\/irms-macos\/releases(?:\/|$)/.test(url.pathname)) {
      window.gtag('event', 'download_click', {
        send_to: ID, platform: 'apple_silicon', language: english ? 'en' : 'sr-ME'
      });
    }
  });

  mount();
})();
