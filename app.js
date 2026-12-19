'use strict';

const SOURCES = Object.freeze({facebook_group:'קבוצת פייסבוק', marketplace:'Marketplace', yad2:'יד2', madlan:'מדלן', other:'אחר'});
const priceFormat = new Intl.NumberFormat('he-IL');
const dateFormat = new Intl.DateTimeFormat('he-IL', {dateStyle:'short', timeStyle:'short', timeZone:'Asia/Jerusalem'});
const isRecord = value => value !== null && typeof value === 'object' && !Array.isArray(value);
const isDay = value => typeof value === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(value);

function safeHttps(value) {
  if (typeof value !== 'string' || !value.startsWith('https://') || /[\u0000-\u0020\u007f]/.test(value)) return null;
  try {
    const url = new URL(value);
    return url.protocol === 'https:' && url.hostname && !url.username && !url.password ? url.href : null;
  } catch { return null; }
}

function phoneHref(value) {
  if (typeof value !== 'string' || !/^[+0-9 ().-]+$/.test(value)) return null;
  const phone = value.replace(/[ ().-]/g, '');
  return /^\+?\d{7,15}$/.test(phone) ? `tel:${phone}` : null;
}

function validRow(row) {
  return isRecord(row) && typeof row.id === 'string' && typeof row.rooms === 'number'
    && Number.isFinite(row.rooms) && row.rooms >= 2.5 && row.rooms <= 4
    && (row.price_ils_month === null || (Number.isInteger(row.price_ils_month) && row.price_ils_month > 0 && row.price_ils_month <= 7000));
}

function dateKey(row) {
  return isDay(row.posted_date) ? row.posted_date : isDay(row.first_seen) ? row.first_seen : '';
}

function selectRows(rows, filters) {
  const {rooms, price, source, sort, hideIrrelevant, favoritesOnly} = filters;
  const selected = rows.filter(row => (!rooms || String(row.rooms) === rooms)
    && (!price || (price === 'unknown' ? row.price_ils_month === null : row.price_ils_month !== null && row.price_ils_month <= Number(price)))
    && (!source || row.source === source)
    && (!hideIrrelevant || row.status?.irrelevant !== true)
    && (!favoritesOnly || row.status?.favorite === true));
  if (sort === 'priceAsc') return selected.sort((a,b) => (a.price_ils_month ?? Infinity) - (b.price_ils_month ?? Infinity));
  if (sort === 'priceDesc') return selected.sort((a,b) => (b.price_ils_month ?? -Infinity) - (a.price_ils_month ?? -Infinity));
  return selected.sort((a,b) => dateKey(b).localeCompare(dateKey(a)));
}

function start(document) {
  const $ = id => document.getElementById(id);
  const text = v => typeof v === 'string' || typeof v === 'number' ? String(v) : '';
  function el(tag, className, contents) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (contents !== undefined) node.textContent = text(contents);
    return node;
  }
  function empty(msg) { return el('div', 'empty', msg); }
  function photoFallback(msg) { return el('div', 'photo', msg); }
  let data = null;
  let skipped = 0;
  function featureLabels(row) {
    const f = [];
    if (Number.isInteger(row.floor)) f.push(row.floor === 0 ? 'קומת קרקע' : `קומה ${row.floor}`);
    if (row.elevator === true) f.push('מעלית');
    if (row.parking === true) f.push('חניה');
    if (text(row.balcony)) f.push(`מרפסת: ${text(row.balcony)}`);
    if (row.mamad === true) f.push('ממ״ד');
    if (text(row.furnished)) f.push(text(row.furnished));
    if (isDay(row.entry_date)) f.push(`כניסה: ${row.entry_date}`);
    if (row.broker === true) f.push('מתיווך');
    if (row.broker === false) f.push('ללא תיווך');
    return f;
  }
  function card(row) {
    const article = el('article', 'card');
    const photo = safeHttps(row.photo_url);
    if (photo) {
      const image = el('img', 'photo');
      image.alt = 'תמונה מהמודעה'; image.loading = 'lazy'; image.referrerPolicy = 'no-referrer';
      image.addEventListener('error', () => image.replaceWith(photoFallback('התמונה לא זמינה')), {once:true});
      image.src = photo; article.append(image);
    } else article.append(photoFallback('אין תמונה במודעה'));
    const body = el('div', 'body');
    const line = el('div', 'row');
    const price = row.price_ils_month;
    line.append(el('span', price === null ? 'price none' : 'price', price === null ? 'מחיר לא צוין' : `${priceFormat.format(price)} ₪`));
    const badges = el('span');
    badges.append(el('span', 'badge', typeof row.source === 'string' && Object.hasOwn(SOURCES,row.source) ? SOURCES[row.source] : 'אחר'));
    if (row.status?.favorite === true) badges.append(el('span', 'badge fav', '⭐ מועדף'));
    if (row.status?.contacted === true) badges.append(el('span', 'badge', 'דיברנו איתם'));
    line.append(badges); body.append(line);
    body.append(el('div', 'title', `${text(row.title) || 'דירה להשכרה'} · ${row.rooms} חדרים`));
    const location = [row.area,row.street].map(text).filter(Boolean);
    if (isDay(row.posted_date)) location.push(`פורסם ${row.posted_date}`);
    else if (isDay(row.first_seen)) location.push(`נמצא לראשונה ${row.first_seen}`);
    body.append(el('div', 'meta', location.join(' · ')));
    const features = el('div', 'feats');
    for (const label of featureLabels(row)) features.append(el('span', 'feat', label));
    body.append(features,el('p','summary',text(row.summary)));
    const actions = el('div','actions');
    const original = safeHttps(row.url);
    if (original) {
      const link=el('a','', 'למודעה המקורית ↗');
      link.href=original; link.target='_blank'; link.rel='noopener noreferrer'; actions.append(link);
    }
    const tel = phoneHref(row.phone);
    if (tel) {
      const link=el('a','', `📞 ${row.phone}`); link.dir='ltr'; link.href=tel; actions.append(link);
    }
    body.append(actions); article.append(body); return article;
  }
  function render() {
    if (!data) return;
    const rows = selectRows(data.listings, {rooms:$('rooms').value, price:$('price').value, source:$('source').value, sort:$('sort').value, hideIrrelevant:$('hideIrr').checked, favoritesOnly:$('favOnly').checked});
    const time = typeof data.updated_at === 'string' ? Date.parse(data.updated_at) : NaN;
    const updated = Number.isFinite(time) ? ` · עודכן: ${dateFormat.format(new Date(time))}` : '';
    const warning = skipped ? ` · ${skipped} רשומות לא תקינות לא הוצגו` : '';
    $('sub').textContent = `${rows.length} דירות מוצגות · 2.5–4 חדרים · עד 7,000 ₪${updated}${warning}`;
    $('list').replaceChildren(...rows.map(card));
    if (!rows.length) $('list').append(empty(skipped ? 'אין מודעות תקינות שתואמות לסינון' : 'אין דירות שתואמות את הסינון'));
  }
  for (const id of ['rooms','price','source','sort','hideIrr','favOnly']) $(id).addEventListener('change',render);
  fetch('data/listings.json', {cache:'no-cache'}).then(response => {
    if (!response.ok) throw new Error('feed unavailable');
    return response.json();
  }).then(value => {
    if (!isRecord(value) || !Array.isArray(value.listings)) throw new Error('invalid feed');
    const listings = value.listings.filter(validRow);
    skipped = value.listings.length - listings.length;
    data = {updated_at:value.updated_at, listings}; render();
  }).catch(() => {
    $('sub').textContent = 'הנתונים לא נטענו';
    $('list').replaceChildren(empty('שגיאה בטעינת הנתונים. כדאי לנסות שוב.'));
  });
}

if (typeof module === 'object' && module.exports) module.exports = {safeHttps, phoneHref, validRow, dateKey, selectRows};
else start(document);
