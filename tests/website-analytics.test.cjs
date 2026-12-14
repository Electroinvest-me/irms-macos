const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname, '../site/assets/analytics.js'), 'utf8');
const ID = 'G-ZQ4JCQLWJQ';
const KEY = 'irms-site-analytics-v1';

function visit({choice, hostname = 'irms.electroinvest.me', blockedStore = false} = {}) {
  const elements = [];
  class Element {
    constructor(tag) { this.tag = tag; this.children = []; this.attrs = {}; this.events = {}; elements.push(this); }
    append(...items) { this.children.push(...items); }
    setAttribute(key, value) { this.attrs[key] = value; }
    addEventListener(type, callback) { this.events[type] = callback; }
    querySelector(tag) {
      for (const child of this.children) {
        if (child.tag === tag) return child;
        const nested = child.querySelector(tag);
        if (nested) return nested;
      }
      return null;
    }
    focus() { this.focused = true; }
    click() { this.events.click?.(); }
  }
  const head = new Element('head'), body = new Element('body'), footer = new Element('footer');
  const cookies = new Map([['irms_ga', '123'], ['irms_ga_ZQ4JCQLWJQ', '456'], ['other_site_cookie', 'keep']]);
  const cookieWrites = [];
  const documentEvents = {};
  const document = {
    head, body, title: 'IRMS Mac', documentElement: {lang: 'en'},
    referrer: 'https://www.google.com/search?q=synthetic-private-test',
    createElement: tag => new Element(tag),
    querySelector: selector => selector === 'footer' ? footer : null,
    addEventListener: (type, fn) => { documentEvents[type] = fn; }
  };
  Object.defineProperty(document, 'cookie', {
    get: () => [...cookies].map(([key, value]) => `${key}=${value}`).join('; '),
    set: value => { cookieWrites.push(value); cookies.delete(value.split('=')[0]); }
  });
  let saved = choice === undefined ? null : JSON.stringify(choice);
  let reloads = 0;
  const location = {
    hostname, origin: `https://${hostname}`, pathname: '/en/',
    href: `https://${hostname}/en/?email=synthetic%40example.invalid#private-fragment`,
    reload: () => { reloads++; }
  };
  const window = {};
  const localStorage = {
    getItem: () => { if (blockedStore) throw Error('Storage blocked'); return saved; },
    setItem: (key, value) => { assert.equal(key, KEY); if (blockedStore) throw Error('Storage blocked'); saved = value; }
  };
  vm.runInNewContext(source, {window, document, location, localStorage, URL, Date});
  const button = label => elements.find(el => el.tag === 'button' && el.textContent === label);
  return {
    window, head, cookies, cookieWrites, button,
    reloads: () => reloads,
    commands: () => (window.dataLayer || []).map(command => Array.from(command)),
    download: () => documentEvents.click({target: {closest: () => ({href: 'https://github.com/Electroinvest-me/irms-macos/releases/latest'})}})
  };
}

test('a new visitor and an explicit rejection load no Google tag or events', () => {
  const page = visit();
  assert.equal(page.head.children.length, 0);
  page.download();
  assert.equal(page.commands().length, 0);
  page.button('Reject statistics').click();
  assert.equal(page.head.children.length, 0);
  assert.equal(page.commands().length, 0);
  assert.equal(page.reloads(), 0);
});

test('consent starts one tag, keeps advertising denied and removes URL secrets', () => {
  const page = visit();
  page.button('Accept statistics').click();
  page.button('Accept statistics').click();
  assert.equal(page.head.children.length, 1);
  assert.equal(page.head.children[0].src, `https://www.googletagmanager.com/gtag/js?id=${ID}`);
  const commands = page.commands();
  assert.equal(commands[0][2].analytics_storage, 'denied');
  assert.equal(commands[1][2].analytics_storage, 'granted');
  for (const command of commands.filter(c => c[0] === 'consent')) {
    assert.equal(command[2].ad_storage, 'denied');
    assert.equal(command[2].ad_user_data, 'denied');
    assert.equal(command[2].ad_personalization, 'denied');
  }
  const config = commands.find(c => c[0] === 'config')[2];
  assert.equal(config.page_location, 'https://irms.electroinvest.me/en/');
  assert.equal(config.page_referrer, 'https://www.google.com/');
  assert.equal(config.allow_google_signals, false);
  assert.equal(config.allow_ad_personalization_signals, false);
  assert.equal(config.cookie_domain, 'irms.electroinvest.me');
  page.download();
  const events = page.commands().filter(c => c[0] === 'event');
  assert.equal(events.length, 1);
  assert.equal(events[0][1], 'download_click');
  assert.equal(events[0][2].platform, 'apple_silicon');
  assert.equal(events[0][2].link_url, undefined);
});

test('expired, invalid, denied and unreadable choices do not imply consent', () => {
  for (const choice of [
    {value: 'granted', time: Date.now() - 181 * 86400000},
    {value: 'denied', time: Date.now()},
    {value: 'granted', time: 'invalid'},
    {value: 'granted', time: Date.now() + 86400000},
    'granted'
  ]) assert.equal(visit({choice}).head.children.length, 0);
  assert.equal(visit({blockedStore: true}).head.children.length, 0);
  assert.equal(visit({choice: {value: 'granted', time: Date.now()}}).head.children.length, 1);
});

test('withdrawing consent stops new events and clears only this site cookies', () => {
  const page = visit({choice: {value: 'granted', time: Date.now()}});
  page.button('Statistics preferences').click();
  page.button('Reject statistics').click();
  assert.equal(page.window[`ga-disable-${ID}`], true);
  assert.equal(page.reloads(), 1);
  assert.equal(page.cookies.has('irms_ga'), false);
  assert.equal(page.cookies.has('irms_ga_ZQ4JCQLWJQ'), false);
  assert.equal(page.cookies.get('other_site_cookie'), 'keep');
  page.download();
  assert.equal(page.commands().filter(c => c[0] === 'event').length, 0);
});

test('local previews never send analytics, even after accepting', () => {
  const page = visit({hostname: '127.0.0.1'});
  page.button('Accept statistics').click();
  page.download();
  assert.equal(page.head.children.length, 0);
  assert.equal(page.commands().length, 0);
});
