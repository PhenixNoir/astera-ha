'use strict';
// ================================================================== YENİ DÜZEN (1.17)
// Bugün (günün akışı + yapılacaklar), Üretim panosu (yazıcı şeritleri, sürükle-bırak), Gelen kutusu,
// ürün çekmecesi, sade mod ve komut çubuğu eklentileri. app.js'teki yardımcıları kullanır; app.js'ten sonra yüklenir.

const DZ = { drag: null, timer: null };

// ---------------------------------------------------------------- yazıcı şeritleri
// Bir yazıcının günü: çalışan iş, kuyruktaki tablalar, plan önerileri, boş saatler.
function dzPrinterNames() {
  const a = (S.settings?.printers || []).map((p) => p.name), b = (S.plan?.printers || []).map((p) => p.name);
  return [...new Set([...a, ...b])].filter(Boolean);
}
const dzIsBambu = (name) => (S.settings?.printers || []).some((p) => p.name === name && p.bambu_ip);
function dzLanes() {
  const t = nowS(), pq = Object.fromEntries((S.pq?.printers || []).map((p) => [p.name, p]));
  return dzPrinterNames().map((name) => {
    const blocks = [];
    const jobs = (S.jobs || []).filter((j) => j.status === 'printing' && j.printer === name);
    let free = t;
    jobs.forEach((j) => {
      const due = j.ends_at <= t;
      blocks.push({ k: due ? 'due' : 'live', a: Math.min(j.started_at || t, t), b: due ? t + 20 * 60 : j.ends_at, label: `${j.product_name || 'Baskı'} ×${j.quantity}`,
        sub: due ? 'sonuç bekliyor' : `${fmtClock(j.ends_at)}'de biter`, job: j.id, p: j.started_at && j.ends_at > j.started_at ? Math.max(0, Math.min(1, (t - j.started_at) / (j.ends_at - j.started_at))) : 0 });
      free = Math.max(free, due ? t : j.ends_at);
    });
    const q = pq[name], bl = (S.bambu?.printers || []).find((x) => x.name === name) || {};
    // Panel'de kaydı olmayan baskı (Panel dışından gönderildi ya da "hangi baskı" henüz seçilmedi): yazıcının canlı durumundan çizilir
    const lst = String(q?.state || bl.state || '').toUpperCase(), lrun = q?.online !== false && ['RUNNING', 'PREPARE', 'PAUSE', 'SLICING'].includes(lst);
    if (!jobs.length && lrun) {
      const pc = q?.percent ?? bl.percent, rm = q?.remaining_min ?? bl.remaining_min, end = t + Math.max(5, rm ?? 30) * 60;
      const a = pc > 0 && pc < 100 && rm != null ? t - Math.round(rm * 60 * pc / (100 - pc)) : t - 10 * 60;
      const fn = String(q?.file || bl.file || '').replace(/\.gcode(\.3mf)?$|\.3mf$/i, '');
      blocks.push({ k: 'live', ext: 1, a, b: end, label: fn || 'Panel dışı baskı', sub: `${lst === 'PAUSE' ? 'duraklatıldı · ' : ''}${rm != null ? `${fmtClock(end)}'de biter` : 'süre bilinmiyor'} · Panel'de kaydı yok`, href: '#/kuyruk', p: pc > 0 ? Math.min(1, pc / 100) : 0 });
      free = Math.max(free, end);
    }
    (q?.waiting || []).forEach((x, i) => {
      const m = Math.max(10, x.minutes || 60);
      blocks.push({ k: 'q', a: free, b: free + m * 60, label: `${x.product_name || 'Tabla'} ×${x.qty}`, sub: i === 0 && q.free ? 'tabla boşsa başlat' : 'kuyrukta', qid: x.id, first: i === 0 && q.free });
      free += m * 60;
    });
    const its = (S.plan?.items || []).filter((it) => it.printer === name && it.start);
    const shift = its.length ? Math.max(0, free - its[0].start) : 0;
    if (!jobs.length && !lrun && !(q?.waiting || []).length) {
      const until = its.length ? its[0].start + shift : t + 3 * 3600;
      if (until - t > 10 * 60) blocks.push({ k: 'gap', a: t, b: until, label: 'boş', sub: its.length ? `öneri: ${its[0].name}` : 'iş yok', key: its[0]?.key });
    }
    its.slice(0, 10).forEach((it) => blocks.push({ k: 'plan', kind: it.kind, a: it.start + shift, b: it.end + shift, label: `${it.name} ×${it.qty}`, sub: PLAN_KIND[it.kind]?.[0] || '', key: it.key }));
    const live = q || {};
    return { name, blocks, online: live.online, state: live.state || lst, free: live.free, bed: live.bed_full, idle: !jobs.length && !lrun, paused: lst === 'PAUSE' };
  });
}
// t0..t1 arası şeritler. marks: [{t, label, cls}] bütün şeritleri kesen dikey çizgiler
function dzLanesHTML(lanes, t0, t1, opts = {}) {
  const T = t1 - t0, X = (x) => Math.max(0, Math.min(100, (x - t0) / T * 100)), t = nowS();
  const step = T > 18 * 3600 ? 3 * 3600 : 2 * 3600, ticks = [];
  for (let x = Math.ceil(t0 / step) * step; x <= t1; x += step) ticks.push(x);
  const nights = [-1, 0, 1].map((k) => { const f = dayAt(t0 + k * 86400, S.settings?.sleep_from || '00:30'); let e = dayAt(f, S.settings?.sleep_to || '08:30'); if (e <= f) e += 86400; return [f, e]; })
    .filter(([f, e]) => e > t0 && f < t1);
  const blk = (b, i) => {
    const L = X(b.a), R = X(Math.max(b.b, b.a + 60)); if (R - L <= 0.15) return '';
    const act = b.job ? `data-act="tl-job" data-id="${b.job}"` : b.href ? `data-act="dz-go" data-href="${b.href}"` : b.k === 'q' ? (b.first ? `data-act="dz-qsend" data-id="${b.qid}"` : 'data-act="dz-go" data-href="#/kuyruk"') : b.key ? `data-act="dz-plan" data-key="${esc(b.key)}" data-pr="${esc(b.pr || '')}"` : '';
    return `<button type="button" class="dz-b k-${b.k}${b.kind ? ' pk-' + b.kind : ''}${b.ext ? ' ext' : ''}" style="left:${L}%;width:${R - L}%;--i:${i}${b.p ? `;--p:${(b.p * 100).toFixed(1)}%` : ''}" ${act} title="${esc(`${b.label} · ${fmtClock(b.a)} → ${fmtClock(b.b)}${b.sub ? ' · ' + b.sub : ''}`)}"><b>${esc(b.label)}</b>${b.sub ? `<small>${esc(b.sub)}</small>` : ''}</button>`;
  };
  const st = (l) => !dzIsBambu(l.name) ? '' : l.online === false ? '<small class="bad-text">çevrimdışı</small>' : l.bed ? '<small class="warn-text">tabla dolu</small>' : l.idle ? '<small class="ok-text">boşta</small>' : l.paused ? '<small class="warn-text">duraklatıldı</small>' : '<small class="muted">basıyor</small>';
  return `<div class="dz-lanes${opts.drop ? ' can-drop' : ''}" style="--lw:${opts.lw || 150}px">
    <div class="dz-ax"><span></span><div>${ticks.map((x) => `<small style="left:${X(x)}%">${fmtClock(x)}</small>`).join('')}</div></div>
    ${lanes.map((l, li) => `<div class="dz-lane" style="--r:${li}"><span class="dz-ln">${printerThumb(l.name, 'xs')}<span><b>${esc(l.name)}</b>${st(l)}</span></span>
      <div class="dz-trk" data-drop-pr="${esc(l.name)}">${nights.map(([f, e]) => `<i class="dz-night" style="left:${X(f)}%;width:${X(e) - X(f)}%"></i>`).join('')}
        ${l.blocks.map((b, i) => blk({ ...b, pr: l.name }, i)).join('')}<i class="dz-now" style="left:${X(t)}%"></i></div></div>`).join('')}
    <div class="dz-marks">${(opts.marks || []).filter((m) => m.t > t0 && m.t < t1).map((m) => `<i class="dz-mk ${m.cls || ''}${X(m.t) > 60 ? ' rt' : ''}" style="left:${X(m.t)}%"><span>${esc(m.label)}</span></i>`).join('')}</div>
  </div>`;
}
// plan / öneri bloğundan baskı başlat: Bambu + dosyası varsa Bas penceresi (renk eşlemesiyle), yoksa Yeni baskı
function dzStart(it, printer) {
  if (!it) return;
  const pr = printer || it.printer, p = it.product_id ? productById(it.product_id) : null;
  if (p && hasPlates(p) && dzIsBambu(pr)) return openSend(p.id, { printer: pr, qty: it.qty });
  return planStart({ pid: it.product_id, oid: it.order_id, printer: pr, qty: it.qty });
}
const dzPlanItem = (key) => (S.plan?.items || []).find((x) => x.key === key);
async function dzQSend(qid) {
  const w = (S.pq?.printers || []).flatMap((p) => (p.waiting || []).map((x) => ({ ...x, pr: p.name }))).find((x) => x.id === qid);
  if (!confirm(`${w?.pr || 'Yazıcı'}: tabla boş mu? ${w ? `${w.product_name} ×${w.qty} gönderilecek.` : ''}`)) return;
  try { await api('POST', `/api/pq/${qid}/send`, { empty: true }); toast(`${w?.pr || 'Yazıcı'}: tabla gönderildi`); ldStale('jobs'); await Promise.all([pqLoad(), loadJobs()]); loadNotifs(); render({ quiet: true }); } catch (e) { fail(e); }
}
Object.assign(ACTIONS, {
  'dz-plan': (el) => dzStart(dzPlanItem(el.dataset.key), el.dataset.pr || undefined),
  'dz-qsend': (el) => dzQSend(+el.dataset.id),
  'dz-go': (el) => { location.hash = el.dataset.href; },
});

// ---------------------------------------------------------------- canlı tazeleme (Bugün / Üretim / sade)
function dzLive(r, ms = 15000) {
  clearInterval(DZ.timer);
  DZ.timer = setInterval(async () => {
    if (route() !== r) return clearInterval(DZ.timer);
    if (document.hidden || $('#modal-root .modal') || DZ.drag || $('#drw:not(.out)')) return;
    try { ldStale('jobs', 'plan'); await PAGES[r].load(); if (route() === r) render({ quiet: true, noload: true }); } catch { /* sessiz */ }
  }, ms);
}

// ---------------------------------------------------------------- BUGÜN
// Bildirimlerin "yap" düğmesi: anahtara göre kısa fiil
function dzActLabel(n) {
  const k = String(n.key || ''), a = n.action || {};
  if (a.t === 'pqsend') return 'Tabla boş · başlat';
  const map = [['tynew', 'Siparişler'], ['tysoon', 'Paketle'], ['tylate', 'Paketle'], ['tyship', 'Kargola'], ['tyum', 'Eşleştir'], ['bb:', 'Fiyata bak'], ['qna:', 'Cevapla'], ['claim:', 'İadeye bak'],
    ['rev:', 'Yoruma bak'], ['low:', 'Planla'], ['spool:', 'Makara'], ['job:', 'Sonuç gir'], ['pe:', 'Aç'], ['perr:', 'Aç'], ['pa:', 'Aç'], ['poff:', 'Ayarlar'], ['pqf:', 'Kuyruk'],
    ['idle:', 'Bas'], ['maint:', 'Bakım'], ['tmext:', 'Terminler'], ['cord:', 'Siparişe git'], ['todo:', 'Aç'], ['pack:', 'Ambalaj'], ['day:', 'Aç'], ['update:', 'Güncelle'], ['week:', 'Özete bak'], ['sf:', 'Aç']];
  const hit = map.find(([p]) => k.startsWith(p));
  return hit ? hit[1] : 'Aç';
}
const DZ_LV = { bad: 0, warn: 1, info: 2, ok: 3 };
function dzTodo() {
  const hk = U('nf.hide') || [];
  return (S.notif?.items || []).filter((n) => !n.resolved_at && !hk.includes(n.kind))
    .sort((a, b) => (b.action?.t === 'pqsend') - (a.action?.t === 'pqsend') || (DZ_LV[a.level] ?? 2) - (DZ_LV[b.level] ?? 2) || (b.updated_at || b.created_at || 0) - (a.updated_at || a.created_at || 0));
}
function dzTodoHTML(list, max = 14) {
  if (!list.length) return `<div class="panel dz-calm"><b>Bekleyen iş yok</b><span class="muted">Yeni bir şey çıkınca burada belirir.</span></div>`;
  const ic = (n) => (NOTIF_KIND[n.kind] || ['bell'])[0];
  return list.slice(0, max).map((n, i) => `<div class="dz-act lv-${esc(n.level || 'info')}" data-dzn="${n.id}" style="--i:${Math.min(i, 12)}">
      <span class="dz-ai">${icon(ic(n))}</span>
      <div class="dz-at"><b>${esc(n.title || '')}</b>${n.body ? `<small>${esc(n.body)}</small>` : ''}</div>
      <span class="dz-tm">${fmtWhen(n.updated_at || n.created_at)}</span>
      <div class="dz-ab"><button type="button" class="icon-btn" data-act="dz-nx" data-id="${n.id}" title="Kapat" aria-label="Kapat">${icon('x')}</button>
        <button type="button" class="btn btn-sm${n.level === 'bad' || n.action?.t === 'pqsend' ? ' btn-primary' : ''}" data-act="dz-nrun" data-id="${n.id}">${esc(dzActLabel(n))}</button></div></div>`).join('')
    + (list.length > max ? `<button type="button" class="btn btn-ghost btn-sm dz-more" data-act="dz-nall">${list.length - max} bildirim daha</button>` : '');
}
Object.assign(ACTIONS, {
  'dz-nrun': (el) => { const n = S.notif?.items.find((x) => x.id === +el.dataset.id); if (n) nfRun(n).then(() => { if (route() === 'bugun' && n.action?.t !== 'pqsend') dzTodoFill(); }); },
  'dz-nx': (el) => {
    const n = S.notif?.items.find((x) => x.id === +el.dataset.id); if (!n) return;
    const row = el.closest('.dz-act'); row?.classList.add('gone');
    n.resolved_at = nowS(); n.resolved_by = 'user'; renderNotifs(); renderNav();
    api('POST', `/api/notifications/${n.id}/resolve`).catch(() => {});
    setTimeout(dzTodoFill, REDUCED() ? 0 : 320);
  },
  'dz-nall': () => notifOpen(true),
});
function dzTodoFill() { const box = $('#dz-todo'); if (box) { const l = dzTodo(); box.innerHTML = dzTodoHTML(l); const c = $('#dz-todo-n'); if (c) c.textContent = l.length; } }
function dzMiniPrinters(lanes) {
  const t = nowS();
  return lanes.map((l) => {
    const live = l.blocks.find((b) => b.k === 'live' || b.k === 'due'), sug = l.blocks.find((b) => b.k === 'gap' && b.key), wq = l.blocks.find((b) => b.k === 'q' && b.first);
    const p = live ? (live.k === 'due' ? 100 : Math.round((live.p || 0) * 100)) : 0, R = 18, C = 2 * Math.PI * R;
    const ring = `<span class="dz-ring"><svg viewBox="0 0 44 44"><circle cx="22" cy="22" r="${R}"/><circle class="v${live ? '' : ' idle'}" cx="22" cy="22" r="${R}" stroke-dasharray="${C}" stroke-dashoffset="${C * (1 - p / 100)}"/></svg><b>${live ? (live.k === 'due' ? '✓' : `%${p}`) : 'boş'}</b></span>`;
    const line = live ? `<small>${esc(live.label)}</small><small class="muted">${live.k === 'due' ? 'bitti · sonucu gir' : `${fmtDur((live.b - t) / 60)} · biter ${fmtClock(live.b)}`}</small>`
      : wq ? `<small class="warn-text">sıradaki: ${esc(wq.label)}</small>` : sug ? `<small class="ok-text">öneri: ${esc(sug.sub.replace(/^öneri: /, ''))}</small>` : '<small class="muted">iş yok</small>';
    const btn = live?.k === 'due' ? `<button type="button" class="btn btn-sm" data-act="tl-job" data-id="${live.job}">Sonuç</button>`
      : wq ? `<button type="button" class="btn btn-sm btn-primary" data-act="dz-qsend" data-id="${wq.qid}">Başlat</button>`
      : !live && sug ? `<button type="button" class="btn btn-sm btn-primary" data-act="dz-plan" data-key="${esc(sug.key)}" data-pr="${esc(l.name)}">Bas</button>` : '';
    return `<div class="dz-mp">${ring}<div class="dz-mpt"><b>${esc(l.name)}</b>${line}</div>${btn}</div>`;
  }).join('');
}
PAGES.bugun = {
  title: () => 'Bugün',
  async load() {
    await Promise.all([loadJobs(), loadPlan().catch(() => null), pqLoad().catch(() => {}), S.notif ? null : loadNotifs(),
      loadOnce('morning', 20000, async () => { S.mor = await api('GET', '/api/morning'); }).catch(() => {})]);
  },
  after() { dzLive('bugun'); },
  html() {
    const t = nowS(), m = S.mor || {}, lanes = dzLanes(), todo = dzTodo();
    const cut = S.settings?.ship_cutoff, cutT = cut ? dayAt(t, cut) : null;
    const busy = lanes.filter((l) => !l.idle).length, plan = S.plan?.items || [];
    const left = cutT && cutT > t ? fmtDur((cutT - t) / 60) : null;
    const tile = (cls, href, k, v, s, extra = '') => `<a class="panel dz-tile ${cls}" href="${href}"><small>${k}</small><b class="num">${v}</b><span>${s}</span>${extra}</a>`;
    const dayPct = cutT ? Math.max(0, Math.min(100, (1 - (cutT - t) / (10 * 3600)) * 100)) : 0;
    const strip = `<div class="dz-strip">
      ${tile('cut', '#/siparisler?src=ty', 'Kargo çıkışı', cut || '—', !cut ? 'Trendyol saati' : left ? `${left} kaldı` : 'bugünkü çıkış geçti', cut ? `<i class="dz-bar" style="width:${dayPct}%"></i>` : '')}
      ${tile(m.orders_today ? 'hot' : '', '#/siparisler?src=ty', 'Bugün çıkacak', m.orders_today ?? '–', m.orders_today ? `${m.orders_urgent || 0} acil · ${m.orders_open || 0} açık` : 'bugün çıkacak paket yok')}
      ${tile('', '#/uretim', 'Yazıcılar', `${busy}<small>/${lanes.length}</small>`, lanes.length ? `${lanes.length - busy} boşta` : 'makine yok')}
      ${tile(plan.length ? 'warn' : '', '#/uretim', 'Basılmalı', plan.length, plan.length ? `${plan.filter((x) => x.kind === 'ty' || x.kind === 'order').length} sipariş · ${plan.filter((x) => x.kind === 'min').length} stok açığı` : 'hepsi yetiyor')}
    </div>`;
    const t0 = Math.floor((t - 2 * 3600) / 3600) * 3600, t1 = t0 + 16 * 3600;
    const marks = [];
    if (cutT && m.orders_today) marks.push({ t: cutT, label: `Kargo ${cut} · ${m.orders_today} paket`, cls: 'bad' });
    plan.filter((x) => x.deadline && (x.kind === 'order' || x.kind === 'ty')).slice(0, 4).forEach((x) => marks.push({ t: x.deadline, label: `${x.name.split(' — ')[0]} termini`, cls: 'blue' }));
    const tl = lanes.length ? `<section class="panel dz-day"><div class="panel-h"><h2>Günün akışı</h2><small class="muted">${fmtClock(t0)} – ${fmtClock(t1)} · kırmızı çizgi şu an, taralı alan uyku</small></div>
      <div class="panel-b">${dzLanesHTML(lanes, t0, t1, { marks, lw: 140 })}</div></section>` : '';
    return `${strip}${tl}<div class="dz-grid">
      <section class="dz-todo-w"><div class="dz-h"><h2>Yapılacaklar <span class="dz-n" id="dz-todo-n">${todo.length}</span></h2><small class="muted">önem sırasına göre · bildirimlerin hepsi burada</small></div>
        <div id="dz-todo">${dzTodoHTML(todo, matchMedia('(max-width: 760px)').matches ? 6 : 14)}</div></section>
      <aside class="panel dz-side"><div class="panel-h"><h2>Yazıcılar</h2><a class="muted" href="#/yazicilar" style="font-size:13px">ayrıntı</a></div><div class="panel-b">${dzMiniPrinters(lanes) || '<p class="muted">Makine eklenmemiş.</p>'}</div>
        <div class="dz-side-f"><a class="btn btn-ghost btn-sm" href="#/">${icon('home')} Pano</a><button type="button" class="btn btn-ghost btn-sm" data-act="dz-sade">${icon('sun')} Sade mod</button></div></aside>
    </div>`;
  },
};

// ---------------------------------------------------------------- ÜRETİM PANOSU (yazıcı şeritleri)
function dzNeedHTML(items) {
  if (!items.length) return '<p class="muted" style="padding:4px 6px">Basılması gereken bir şey yok.</p>';
  return items.map((it, i) => {
    const p = it.product_id ? productById(it.product_id) : null, [kl, kc] = PLAN_KIND[it.kind] || ['', 'mute'];
    return `<div class="dz-need" data-dzk="${esc(it.key)}" style="--i:${Math.min(i, 14)}">${miniThumb(it.thumbnail || p?.thumbnail || '')}
      <div class="grow"><b>${esc(it.name)} <span class="muted">×${it.qty}</span></b><small><span class="tag tag-${kc}">${kl}</span> ${it.minutes ? fmtDur(it.minutes) : ''}${it.deadline && (it.kind === 'ty' || it.kind === 'order') ? ' · ' + dlChip(it.deadline) : ''}</small>
      ${it.printer ? `<small class="muted">öneri: ${esc(it.printer)}${it.start ? ` · ${it.start <= nowS() + 60 ? 'şimdi' : fmtClock(it.start)}` : ''}</small>` : ''}</div>
      <button type="button" class="btn btn-sm" data-act="dz-plan" data-key="${esc(it.key)}" title="Önerilen yazıcıda bas">${icon('send')} Bas</button></div>`;
  }).join('');
}
PAGES.uretim = {
  title: () => 'Üretim',
  async load() { await Promise.all([loadJobs(), loadPlan(), pqLoad().catch(() => {}), S.products.length ? null : loadProducts(), S.notif ? null : loadNotifs()]); },
  after() { dzDragBind(); dzLive('uretim', 20000); const sc = $('.dz-scroll'); if (sc && !sc.dataset.done) { sc.dataset.done = 1; } },
  html() {
    const t = nowS(), lanes = dzLanes(), items = S.plan?.items || [];
    // kuyruk yükü: çalışan işlerin kalanı + kuyruktaki tablalar + plandaki işler (makine başına ortalama)
    const mins = lanes.reduce((a, l) => a + l.blocks.filter((b) => b.k !== 'gap').reduce((s, b) => s + Math.max(0, b.b - Math.max(b.a, t)) / 60, 0), 0);
    const per = lanes.length ? mins / lanes.length : 0, idle = lanes.filter((l) => l.idle).length;
    const t0 = Math.floor((t - 3600) / 3600) * 3600, t1 = t0 + 26 * 3600;
    const marks = [];
    const cut = S.settings?.ship_cutoff; if (cut && S.mor?.orders_today) marks.push({ t: dayAt(t, cut), label: `Kargo ${cut}`, cls: 'bad' });
    return `<div class="dz-load panel"><div><small>Toplam iş</small><b class="num">${fmtDur(mins)}</b></div><div><small>Makine başına</small><b class="num">${fmtDur(per)}</b></div>
        <div><small>Boşta</small><b class="num ${idle ? 'ok-text' : ''}">${idle}<small>/${lanes.length}</small></b></div><div><small>Basılmalı</small><b class="num">${items.length}</b></div>
        <span class="spacer"></span><a class="btn btn-ghost btn-sm" href="#/plan">${icon('plan')} Ayrıntılı plan</a><a class="btn btn-ghost btn-sm" href="#/kuyruk">${icon('send')} Kuyruk</a></div>
      <div class="dz-prod">
        <section class="panel dz-needs" data-col="need"><div class="panel-h"><h2>Basılmalı <span class="dz-n">${items.length}</span></h2></div>
          <div class="panel-b">${dzNeedHTML(items)}<p class="muted dz-tip">Bir kartı sağdaki yazıcı şeridine sürükle: Bas penceresi o yazıcıyla açılır. Stok en az sınırın altına inen ürün buraya kendiliğinden düşer.</p></div></section>
        <section class="panel dz-lanes-w"><div class="panel-h"><h2>Yazıcıların günü</h2><small class="muted">dolu: basıyor · kesikli: kuyrukta · açık renk: plan önerisi · yeşil taralı: boş</small></div>
          <div class="panel-b dz-scroll">${lanes.length ? dzLanesHTML(lanes, t0, t1, { drop: true, marks, lw: 150 }) : '<p class="muted">Makine eklenmemiş: Atölye → Makineler.</p>'}</div></section>
      </div>`;
  },
};
// Basılmalı kartını yazıcı şeridine sürükle (fare ve dokunma). Kısa dokunuş sürükleme sayılmaz.
function dzDragBind() {
  $$('.dz-need[data-dzk]').forEach((el) => {
    el.addEventListener('pointerdown', (e) => {
      if (e.button || e.target.closest('button, a')) return;
      const r = el.getBoundingClientRect();
      DZ.drag = { key: el.dataset.dzk, el, x0: e.clientX, y0: e.clientY, dx: e.clientX - r.left, dy: e.clientY - r.top, ghost: null, moved: false };
    });
  });
}
const dzDropAt = (x, y) => document.elementFromPoint(x, y)?.closest('[data-drop-pr]');
addEventListener('pointermove', (e) => {
  const d = DZ.drag; if (!d) return;
  if (!d.moved && Math.hypot(e.clientX - d.x0, e.clientY - d.y0) < 7) return;
  e.preventDefault();
  if (!d.moved) {
    d.moved = true;
    const g = d.el.cloneNode(true); g.classList.add('dz-ghost'); d.el.classList.add('dz-dragging'); g.style.width = d.el.offsetWidth + 'px'; document.body.appendChild(g); d.ghost = g;
    document.body.classList.add('dz-drag-on');
  }
  d.ghost.style.left = e.clientX - d.dx + 'px'; d.ghost.style.top = e.clientY - d.dy + 'px';
  $$('.dz-trk.over').forEach((x) => x.classList.remove('over'));
  dzDropAt(e.clientX, e.clientY)?.classList.add('over');
}, { passive: false });
function dzDragEnd(e) {
  const d = DZ.drag; if (!d) return; DZ.drag = null;
  d.ghost?.remove(); d.el.classList.remove('dz-dragging'); document.body.classList.remove('dz-drag-on'); $$('.dz-trk.over').forEach((x) => x.classList.remove('over'));
  if (!d.moved || e.type === 'pointercancel') return;
  const tg = dzDropAt(e.clientX, e.clientY); if (!tg) return;
  dzStart(dzPlanItem(d.key), tg.dataset.dropPr);
}
addEventListener('pointerup', dzDragEnd);
addEventListener('pointercancel', dzDragEnd);

// ---------------------------------------------------------------- GELEN KUTUSU (soru + iade + yorum)
PAGES.gelen = {
  title: () => 'Gelen kutusu',
  async load() {
    if (!S.settings?.ty_seller_id) return;
    const [q, c, r] = await Promise.all([api('GET', '/api/questions?tab=wait').catch(() => null), api('GET', '/api/claims?tab=action').catch(() => null), api('GET', '/api/reviews').catch(() => null)]);
    if (q) { S.qs = q; S.qTab = 'wait'; } if (c) { S.claims = c; S.clTab = 'action'; } if (r) S.rev = r;
    if (!S.qTpl) api('GET', '/api/qna/templates').then((x) => { S.qTpl = x.items; }).catch(() => { S.qTpl = []; });
  },
  after() { drawerSync?.(); },
  html() {
    if (!S.settings?.ty_seller_id) return `<div class="empty panel"><h3>Trendyol bağlı değil</h3><p>Sorular, iadeler ve yorumlar Trendyol'dan gelir. Önce Satış sayfasından bağlantıyı kur.</p><a class="btn btn-primary" href="#/satis">Trendyol ayarları</a></div>`;
    const f = S.gelF || 'all';
    const qs = (S.qs?.items || []).filter((x) => x.status === 'WAITING_FOR_ANSWER'), cls = S.claims?.items || [];
    const rv = (S.rev?.items || []).filter((x) => x.ours && (!x.seen || x.rate <= 3)).slice(0, 20);
    const all = [...qs.map((x) => ({ k: 'q', t: x.created || 0, x })), ...cls.map((x) => ({ k: 'c', t: x.claim_date || 0, x })), ...rv.map((x) => ({ k: 'r', t: x.created || 0, x }))].sort((a, b) => b.t - a.t);
    const pass = (it) => f === 'all' || it.k === f;
    const chip = (k, l, n, cls = '') => `<button type="button" class="${f === k ? 'on' : ''}" data-act="gel-f" data-v="${k}">${l}${n ? ` <span class="${cls}">${n}</span>` : ''}</button>`;
    const revRow = (r) => { const p = r.product_id ? productById(r.product_id) : null;
      return `<div class="dr-row gel-rv${r.rate <= 3 ? ' low' : ''}">${miniThumb(p?.thumbnail || '')}<span class="grow"><b>${starsHTML(r.rate)} ${esc(p?.name || r.product_title || 'Ürün')}</b><small class="muted">${esc(r.comment || '(yalnız puan)')}</small></span>
        <span class="dr-row-end">${r.seen ? '' : '<span class="tag tag-ok">yeni</span>'}<small class="faint">${esc(r.user || '')} · ${r.created ? fmtWhen(r.created) : ''}</small></span></div>`; };
    const list = all.filter(pass);
    return `<div class="toolbar gel-tools"><div class="seg">${chip('all', 'Tümü', all.length)}${chip('q', 'Soru', qs.length)}${chip('c', 'İade', cls.length, cls.length ? 'bad-text' : '')}${chip('r', 'Yorum', rv.length)}</div>
        <span class="spacer"></span><a class="btn btn-ghost btn-sm" href="#/sorular">Tüm sorular</a><a class="btn btn-ghost btn-sm" href="#/iadeler">Tüm iadeler</a><a class="btn btn-ghost btn-sm" href="#/yorumlar">Tüm yorumlar</a></div>
      ${list.length ? `<div class="panel gel-list"><div class="panel-b dr-list">${list.map((it) => it.k === 'q' ? qRow(it.x) : it.k === 'c' ? claimRow(it.x) : revRow(it.x)).join('')}</div></div>`
        : `<div class="empty panel"><h3>Gelen kutusu boş</h3><p>Cevap bekleyen soru, işlem bekleyen iade ya da yeni yorum yok.</p></div>`}
      <p class="muted" style="font-size:13px">Soru ya da iadeye tıklayınca ayrıntısı ve cevap alanı sağdan açılır; ↑ ↓ ile gezersin.</p>`;
  },
};
ACTIONS['gel-f'] = (el) => { S.gelF = el.dataset.v; render({ quiet: true, noload: true }); };

// ---------------------------------------------------------------- ÜRÜN ÇEKMECESİ
const DZP = { cache: {} };
DRAWER_KINDS.prod = {
  rows: () => $$('.pcard[data-pid]'), keyOf: (r) => r.dataset.pid, item: (k) => productById(+k), label: 'Ürün',
  head(p) {
    return `<div class="drw-t"><span class="drw-no">${esc(p.name)}</span></div>
      <div class="drw-who dzp-who">${p.category ? `<span class="tag tag-mute">${esc(p.category)}</span>` : ''}<span class="tag tag-${p.print_type}">${p.print_type}</span>${stockClass(p) ? '<span class="tag tag-warn">stok açığı</span>' : ''}</div>`;
  },
  body(p) { return `<div class="dzp" data-dzp="${p.id}">${dzpHTML(p, DZP.cache[p.id])}</div>`; },
  foot(p) {
    return `<a class="btn btn-ghost btn-sm" href="#/urun?id=${p.id}">${icon('expand')} Tam sayfa</a><button type="button" class="btn btn-ghost btn-sm" data-act="edit-product" data-id="${p.id}">${icon('edit')} Düzenle</button>
      <span class="spacer"></span>${hasPlates(p) ? `<button type="button" class="btn btn-primary btn-sm" data-act="dzp-send" data-id="${p.id}">${icon('send')} Hemen baskı ver</button>` : `<button type="button" class="btn btn-primary btn-sm" data-act="print-product" data-id="${p.id}">${icon('layers')} Bas</button>`}`;
  },
  bind(root) {
    const id = +root.querySelector('[data-dzp]')?.dataset.dzp; if (!id) return;
    Promise.all([api('GET', `/api/products/${id}/detail`), api('GET', `/api/products/${id}/plates`).catch(() => ({ plates: [] })), S.profit ? null : loadProfit().catch(() => null)])
      .then(([d, pl]) => { DZP.cache[id] = { d, plates: pl.plates || [] }; const box = $(`#drw [data-dzp="${id}"]`); if (box) box.innerHTML = dzpHTML(productById(id) || d.product, DZP.cache[id]); })
      .catch(() => { const box = $(`#drw [data-dzp="${id}"]`); if (box) box.innerHTML = '<p class="muted">Ayrıntılar okunamadı.</p>'; });
  },
};
function dzpSpark(weeks) {
  const v = (weeks || []).map((w) => w.sold || 0); if (!v.length) return '';
  const w = 300, h = 64, mx = Math.max(1, ...v), pts = v.map((y, i) => [i / Math.max(1, v.length - 1) * w, h - 6 - y / mx * (h - 16)]);
  const dd = pts.map((p, i) => `${i ? 'L' : 'M'}${p[0].toFixed(1)} ${p[1].toFixed(1)}`).join(' ');
  return `<svg class="dzp-spark" viewBox="0 0 ${w} ${h}" preserveAspectRatio="none" aria-hidden="true"><path class="a" d="${dd} L${w} ${h} L0 ${h}Z"/><path class="l" d="${dd}"/></svg>
    <div class="dzp-wk"><span>${esc(weeks[0].label)}</span><span>bu hafta</span></div>`;
}
function dzpHTML(p, c) {
  const fc = stockForecast(p);
  const stock = `<section class="dzp-sec dzp-stock"><div><b class="num ${stockClass(p) ? 'warn-text' : ''}" data-dzp-st>${p.stock}</b><span>stokta${p.min_stock ? ` · en az ${p.min_stock}` : ''}${p.in_production ? ` · <span class="inprod">+${p.in_production} baskıda</span>` : ''}</span></div>
    <div class="qbtns"><button class="minus" data-act="dzp-stock" data-id="${p.id}" data-d="-1" aria-label="Stoktan 1 düş">${icon('minus')}</button><button data-act="dzp-stock" data-id="${p.id}" data-d="1" aria-label="Stoğa 1 ekle">${icon('plus')}</button></div></section>`;
  if (!c) return `${stock}<div class="dzp-skel"><i></i><i></i><i></i></div>`;
  const { d, plates } = c, st = d.stats || {}, ty = d.ty, bb = d.buybox;
  const daily = st.sold_30 / 30, daysLeft = daily > 0 ? Math.floor(p.stock / daily) : null;
  const sales = `<section class="dzp-sec"><h4>Satış</h4><div class="dzp-kv3"><div><b>${st.sold_7 ?? 0}</b><small>7 gün</small></div><div><b>${st.sold_30 ?? 0}</b><small>30 gün</small></div><div><b class="${daysLeft != null && daysLeft < 7 ? 'bad-text' : ''}">${daysLeft == null ? '–' : daysLeft > 365 ? '365+' : daysLeft}</b><small>gün yeter</small></div></div>${dzpSpark(d.weeks)}
    ${fc.suggested != null && fc.suggested !== (p.min_stock || 0) ? `<p class="dzp-note">${icon('chart')} Önerilen en az stok <b>${fc.suggested}</b> <button type="button" class="linkish" data-act="pd-min" data-id="${p.id}" data-v="${fc.suggested}">uygula</button></p>` : ''}</section>`;
  const byM = {}; plates.forEach((x) => { (byM[x.model] ||= []).push(x); });
  const files = `<section class="dzp-sec"><h4>Baskı dosyaları</h4>${plates.length ? Object.entries(byM).map(([m, xs]) => `<div class="dzp-plt"><b>${esc(m)}</b>${xs.sort((a, b) => a.qty - b.qty).map((x) => `<span class="dzp-q" title="${esc(`${x.orig_name || ''} · ${fmtDur(x.minutes)} · ${fmtGram(x.grams)}`)}">×${x.qty}<i>${(x.filaments || []).map((f) => `<em style="${swatchStyle(f.color)}"></em>`).join('')}</i></span>`).join('')}</div>`).join('')
    : `<p class="muted" style="margin:0">Yazıcı dosyası yok. <a href="#/urun?id=${p.id}">Ürün sayfasından</a> .gcode.3mf ekleyince “Hemen baskı ver” açılır.</p>`}</section>`;
  const tyS = ty ? `<section class="dzp-sec"><h4>Trendyol</h4>
    ${bb ? `<div class="dzp-bb ${bb.buybox_order === 1 ? 'win' : 'lose'}">${icon('crown')}<span class="grow"><b>${bb.buybox_order === 1 ? 'Buybox sende' : `Buybox ${bb.buybox_order || '?'}. sırada`}</b>${bb.buybox_price ? `<small>buybox fiyatı ${fmtTL(bb.buybox_price)}</small>` : ''}</span><b class="num">${fmtTL(ty.sale_price)}</b></div>` : `<div class="dzp-bb"><span class="grow"><b>Satış fiyatı</b></span><b class="num">${fmtTL(ty.sale_price)}</b></div>`}
    <div class="dzp-kv"><span>Termin</span><b>${ty.delivery != null ? `${ty.delivery} gün` : '–'}</b><span>Durum</span><b class="${ty.on_sale ? 'ok-text' : 'bad-text'}">${ty.on_sale ? 'satışta' : 'satışta değil'}</b>${ty.list_price && ty.list_price > ty.sale_price ? `<span>Liste fiyatı</span><b>${fmtTL(ty.list_price)}</b>` : ''}</div>
    ${ty.url ? `<a class="linkish" href="${esc(ty.url)}" target="_blank" rel="noopener">Trendyol'da aç ↗</a>` : ''}</section>` : '';
  let profit = '';
  const pr = S.profit ? productProfit(p) : null, r = pr?.r;
  if (r) {
    const parts = [[r.material, 'Malzeme', 'var(--pei)'], [r.pack + r.acc, 'Ambalaj', 'var(--focus)'], [r.elec, 'Elektrik', 'var(--resin)'], [r.cargo + r.fee, 'Kargo + hizmet', 'var(--ink-3)'], [r.commission, 'Komisyon', 'var(--bad)'], [r.vat, 'KDV', 'var(--line)'], [Math.max(0, r.orderProfit), 'Kâr', 'var(--ok)']].filter((x) => x[0] > 0.004);
    const tot = parts.reduce((a, x) => a + x[0], 0) || 1;
    profit = `<section class="dzp-sec"><h4>Birim kâr</h4><div class="dzp-pf"><b class="num ${r.profit < 0 ? 'bad-text' : 'ok-text'}">${fmtTL(r.profit)}</b><small class="muted">satış ${fmtTL(r.price)}${r.qty > 1 ? ` · ${r.qty} adetlik sipariş` : ''} · %${Math.round((r.margin || 0) * 100)} marj</small></div>
      <div class="dzp-cost">${parts.map((x, i) => `<i style="width:${x[0] / tot * 100}%;background:${x[2]};--i:${i}" title="${x[1]} ${fmtTL(x[0])}"></i>`).join('')}</div>
      <div class="dzp-lg">${parts.map((x) => `<span><i style="background:${x[2]}"></i>${x[1]} ${fmtTL(x[0] / (r.qty || 1))}</span>`).join('')}</div></section>`;
  }
  const ST = { success: ['başarılı', 'ok'], partial: ['kısmen', 'warn'], failed: ['başarısız', 'bad'], cancelled: ['iptal', 'mute'], printing: ['baskıda', 'warn'] };
  const jobs = (d.jobs || []).slice(0, 4);
  const hist = jobs.length ? `<section class="dzp-sec"><h4>Son baskılar</h4>${jobs.map((j) => `<div class="dzp-job"><span>${fmtWhen(j.started_at)}</span><span class="grow">${j.quantity} adet${j.printer ? ' · ' + esc(j.printer) : ''}</span><span class="tag tag-${(ST[j.status] || ['', 'mute'])[1]}">${(ST[j.status] || [j.status])[0]}</span></div>`).join('')}</section>` : '';
  return `${stock}${sales}${tyS}${profit}${files}${hist}`;
}
Object.assign(ACTIONS, {
  'dzp-send': (el) => { drawerClose(); openSend(+el.dataset.id); },
  'dzp-stock': async (el) => {
    const id = +el.dataset.id, dd = +el.dataset.d;
    try { const r = await api('POST', `/api/products/${id}/stock`, { delta: dd, reason: dd < 0 ? 'sale' : 'manual' }); const p = productById(id); if (p) { p.stock = r.stock; rerenderProductCard?.(p); }
      const b = $(`#drw [data-dzp="${id}"] [data-dzp-st]`); if (b) { b.textContent = r.stock; b.classList.remove('bump'); void b.offsetWidth; b.classList.add('bump'); }
      toast(`${p?.name}: stok ${r.stock}`, { action: 'Geri al', onAction: () => quickStock(id, -dd) });
    } catch (e) { fail(e); }
  },
});
// Ürün kartında ada (ya da kartın boş yerine) tıklayınca çekmece; görsel yine düzenleyiciyi açar. Ctrl/orta tık: tam sayfa.
document.addEventListener('click', (e) => {
  if (e.defaultPrevented || e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey || S.psel) return;
  const card = e.target.closest('.pcard[data-pid]'); if (!card || !card.closest('#view')) return;
  const nm = e.target.closest('a.name');
  if (!nm && (e.target.closest('button, a, input, select, label, .thumb') || !e.target.closest('.body'))) return;
  e.preventDefault(); e.stopPropagation();
  const k = card.dataset.pid; DRW.kind === 'prod' && DRW.key === k ? drawerClose() : drawerOpen('prod', k);
}, true);

// ---------------------------------------------------------------- SADE MOD (cihaz başına)
const dzSadeOn = () => { try { return localStorage.getItem('sade') === '1'; } catch { return false; } };
function dzSadeSet(on) {
  try { localStorage.setItem('sade', on ? '1' : '0'); } catch { /* */ }
  document.documentElement.dataset.sade = on ? '1' : '';
  if (typeof glassApply === 'function') glassApply();
  location.hash = on ? '#/sade' : '#/bugun';
}
ACTIONS['dz-sade'] = () => dzSadeSet(true);
ACTIONS['dz-tam'] = () => dzSadeSet(false);
PAGES.sade = {
  title: () => { const h = new Date().getHours(); return h < 12 ? 'Günaydın' : h < 18 ? 'İyi günler' : 'İyi akşamlar'; },
  async load() { await PAGES.bugun.load(); },
  after() { dzLive('sade'); },
  html() {
    const t = nowS(), m = S.mor || {}, lanes = dzLanes(), todo = dzTodo();
    const cut = S.settings?.ship_cutoff, cutT = cut ? dayAt(t, cut) : null;
    const idleSug = lanes.map((l) => ({ l, b: l.blocks.find((b) => b.k === 'gap' && b.key) })).find((x) => x.b);
    const wq = lanes.map((l) => ({ l, b: l.blocks.find((b) => b.k === 'q' && b.first) })).find((x) => x.b);
    const due = lanes.map((l) => l.blocks.find((b) => b.k === 'due')).find(Boolean);
    const sub = `${new Date().toLocaleDateString('tr-TR', { weekday: 'long', day: 'numeric', month: 'long' })}${cutT && cutT > t && m.orders_today ? ` · kargo ${cut}'de, ${fmtDur((cutT - t) / 60)} var` : ''}`;
    const big = (cls, act, ic, title, s, n = '', i = 0) => `<button type="button" class="dz-big ${cls}" ${act} style="--i:${i}">${icon(ic)}${n !== '' ? `<span class="n num">${n}</span>` : ''}<b>${title}</b><small>${s}</small></button>`;
    return `<div class="dz-sade"><div class="dz-sh"><p class="muted">${esc(sub)}</p><button type="button" class="btn btn-sm" data-act="dz-tam">${icon('grid')} Tam panel</button></div>
      <div class="dz-bigs">
        ${big('a', 'data-act="dz-go" data-href="#/hazirla"', 'pack', 'Paketle', m.orders_today ? `${m.orders_today} paket bugün çıkacak` : 'bugün çıkacak paket yok', m.orders_today || '', 0)}
        ${wq ? big('b', `data-act="dz-qsend" data-id="${wq.b.qid}"`, 'check', 'Tabla boşaltıldı', `${esc(wq.l.name)}: sıradaki ${esc(wq.b.label)} başlar`, '', 1)
          : due ? big('b', `data-act="tl-job" data-id="${due.job}"`, 'check', 'Baskı bitti', `${esc(due.label)} · sonucu gir`, '', 1)
          : big('b', idleSug ? `data-act="dz-plan" data-key="${esc(idleSug.b.key)}" data-pr="${esc(idleSug.l.name)}"` : 'data-act="dz-np"', 'send', 'Bas', idleSug ? `${esc(idleSug.l.name)} boşta · ${esc(idleSug.b.sub.replace(/^öneri: /, ''))}` : 'yeni baskı başlat', '', 1)}
        ${big('c', 'data-act="dz-go" data-href="#/yazicilar"', 'print', 'Yazıcılar', `${lanes.filter((l) => !l.idle).length} basıyor · ${lanes.filter((l) => l.idle).length} boşta`, '', 2)}
      </div>
      <div class="panel dz-sade-pr"><div class="panel-b">${dzMiniPrinters(lanes)}</div></div>
      ${todo.length ? `<h3 class="dz-sade-h">Sırada</h3><div id="dz-todo">${dzTodoHTML(todo, 4)}</div>` : ''}</div>`;
  },
};
ACTIONS['dz-np'] = () => openNewPrint();
// sade moddayken açılış sayfası sade ekran
(function () {
  if (!dzSadeOn()) return;
  document.documentElement.dataset.sade = '1';
  if (location.hash === '#/bugun') { try { history.replaceState(null, '', '#/sade'); } catch { /* */ } }
})();

// ---------------------------------------------------------------- komut çubuğu (Ctrl K): "anka 4 p2s", "kalemlik stok +2", "termin yoğun"
const ckBuildBase = ckBuild;
// eslint-disable-next-line no-global-assign
ckBuild = function () {
  const out = ckBuildBase();
  const q = trLower(CK.q).trim(); if (!q) return out;
  const words = q.split(/\s+/).filter(Boolean), cmds = [];
  const prs = dzPrinterNames();
  const prHit = prs.find((n) => words.some((w) => w.length >= 2 && trLower(n).split(/\s+/).some((x) => x === w || (w.length >= 3 && x.startsWith(w)))));
  const num = words.map((w) => w.match(/^([+-]?)(\d{1,3})$/)).find(Boolean);
  const rest = words.filter((w) => !/^[+-]?\d{1,3}$/.test(w) && !(prHit && trLower(prHit).split(/\s+/).some((x) => x === w || (w.length >= 3 && x.startsWith(w)))) && !['stok', 'bas', 'termin', 'x'].includes(w));
  const prodQ = rest.join(' ');
  const prod = prodQ.length >= 2 ? S.products.filter((p) => !p.archived).map((p) => ({ p, sc: Math.max(ckScore(p.name, prodQ) * 2, ...rest.map((w) => ckScore(p.name, w))) })).filter((x) => x.sc > 0).sort((a, b) => b.sc - a.sc)[0]?.p : null;
  if (words.includes('termin')) {
    const profs = S.tm?.profiles || [];
    const want = words.filter((w) => w !== 'termin').join(' ');
    profs.filter((p) => !want || trLower(p.name).includes(want)).slice(0, 4).forEach((p) => cmds.push({ t: `Termin profilini uygula: ${p.name}`, sub: `${Object.keys(p.items).length} ürün${p.changes ? ` · ${p.changes} ürünün termini değişir` : ' · Trendyol\'daki ile aynı'}`, icon: 'clock',
      run: async () => { location.hash = '#/termin'; await new Promise((r) => setTimeout(r, 700)); ACTIONS['tm-apply']?.({ dataset: { id: p.id } }); } }));
    if (!profs.length) cmds.push({ t: 'Termin profilleri', sub: 'Terminler sayfasını aç', icon: 'clock', run: () => { location.hash = '#/termin'; } });
  }
  if (prod && words.includes('stok') && num) {
    const dd = (num[1] === '-' ? -1 : 1) * +num[2];
    cmds.push({ t: `${prod.name}: stok ${dd > 0 ? '+' : ''}${dd}`, sub: `şu an ${prod.stock} → ${prod.stock + dd}`, thumb: prod.thumbnail, run: () => quickStock(prod.id, dd) });
  } else if (prod && (num || prHit || words.includes('bas'))) {
    const qty = num ? +num[2] : undefined, pr = prHit || undefined;
    const viaSend = hasPlates(prod) && (!pr || dzIsBambu(pr));
    cmds.push({ t: `${prod.name}${qty ? ` ×${qty}` : ''}${pr ? ` → ${pr}` : ''} bas`, sub: viaSend ? 'Bas penceresi renk eşlemesiyle açılır' : 'Yeni baskı penceresi', thumb: prod.thumbnail,
      run: () => (viaSend ? openSend(prod.id, { printer: pr, qty }) : planStart({ pid: prod.id, printer: pr, qty })) });
  }
  return cmds.length ? [...cmds.map((c) => ({ ...c, group: 'Komut' })), ...out] : out;
};
// termin profilleri komut için arka planda bir kez
const ckOpenBase = openCmdk;
// eslint-disable-next-line no-global-assign
openCmdk = function () { ckOpenBase(); if (!S.tm) api('GET', '/api/termin').then((d) => { S.tm = d; if (CK.open) ckRender(); }).catch(() => {}); };
CK_ACTIONS.push({ t: 'Sade moda geç', icon: 'sun', run: () => dzSadeSet(true), when: () => !dzSadeOn() }, { t: 'Tam panele dön', icon: 'grid', run: () => dzSadeSet(false), when: () => dzSadeOn() },
  { t: 'Menü: üstte / solda', icon: 'list', run: () => { const v = document.documentElement.dataset.navl === 'top' ? 'rail' : 'top'; try { localStorage.setItem('navl', v); } catch { /* */ } document.documentElement.dataset.navl = v; fitBoxes(); toast(v === 'top' ? 'Menü üstte' : 'Menü solda (ince şerit)'); } });

// ---------------------------------------------------------------- HAZIR DOSYALAR: yalnız yazıcı dosyası (gcode.3mf) yüklenmiş ürünler, tek tıkla baskı
const dzShort = (p) => Math.max(0, (p.min_stock || 0) - Math.max(0, p.stock) - (p.in_production || 0) - (p.queued || 0));
function dzBestPrinter(model) {
  const c = (S.settings?.printers || []).filter((y) => bambuModel(y) === model);
  const live = Object.fromEntries((S.pq?.printers || []).map((x) => [x.name, x]));
  return c.find((y) => live[y.name]?.free) || c.find((y) => !npBusy(y.name)) || c[0];
}
PAGES.hazir = {
  title: () => 'Hazır dosyalar',
  async load() { await Promise.all([S.products.length ? null : loadProducts(), pqLoad().catch(() => {}), loadJobs()]); },
  after() {
    const i = $('#hz-q'); if (i) { i.oninput = () => { S.hzQ = i.value; const box = $('#hz-grid'); if (box) box.innerHTML = dzHazirCards(); }; }
  },
  html() {
    const all = S.products.filter((p) => !p.archived && (p.plates || []).length);
    if (!(S.settings?.printers || []).some((x) => x.bambu_ip)) return `<div class="empty panel"><h3>Bambu yazıcı bağlı değil</h3><p>Hazır dosyadan baskı için önce Makineler'de yazıcı bağlantısını girin.</p><a class="btn btn-primary" href="#/makineler">Makineler</a></div>`;
    if (!all.length) return `<div class="empty panel"><h3>Henüz yazıcı dosyası yok</h3><p>Ürün sayfasındaki “Baskı dosyaları” bölümüne .gcode.3mf yükleyince ürün burada çıkar ve tek tıkla basılır.</p><a class="btn btn-primary" href="#/urunler">Ürünler</a></div>`;
    const prs = (S.settings?.printers || []).filter((y) => bambuModel(y)), live = Object.fromEntries((S.pq?.printers || []).map((x) => [x.name, x]));
    const need = all.filter((p) => dzShort(p) > 0).length;
    return `<div class="toolbar hz-tools"><div class="search hz-search">${icon('search')}<input class="input" id="hz-q" placeholder="Ürün ara" value="${esc(S.hzQ || '')}" autocomplete="off"></div>
        <div class="seg"><button type="button" class="${!S.hzNeed ? 'on' : ''}" data-act="hz-f" data-v="0">Hepsi <span>${all.length}</span></button><button type="button" class="${S.hzNeed ? 'on' : ''}" data-act="hz-f" data-v="1">Eksik olanlar <span>${need}</span></button></div>
        <span class="spacer"></span><div class="hz-prs">${prs.map((y) => { const l = live[y.name]; const st = l?.online === false ? 'off' : l?.free ? 'free' : 'busy';
          return `<span class="hz-pr ${st}" title="${esc(y.name)}">${printerThumb(y.name, 'xs')}<b>${esc(y.name)}</b><small>${st === 'free' ? 'boşta' : st === 'off' ? 'çevrimdışı' : l?.bed_full ? 'tabla dolu' : 'basıyor'}</small></span>`; }).join('')}</div></div>
      <div class="hz-grid" id="hz-grid">${dzHazirCards()}</div>
      <p class="muted" style="font-size:13px">Adet düğmesi: o modelin boştaki yazıcısıyla Bas penceresi açılır (renk eşlemesi hazır). Büyük düğme: adet ve yazıcıları sen seçersin.</p>`;
  },
};
function dzHazirCards() {
  const q = trLower((S.hzQ || '').trim());
  const list = S.products.filter((p) => !p.archived && (p.plates || []).length && (!q || trLower(p.name).includes(q)) && (!S.hzNeed || dzShort(p) > 0))
    .sort((a, b) => dzShort(b) - dzShort(a) || (b.printed_90 || 0) - (a.printed_90 || 0) || a.name.localeCompare(b.name, 'tr'));
  if (!list.length) return '<p class="muted">Eşleşen ürün yok.</p>';
  return list.map((p, i) => {
    const sh = dzShort(p), byM = {};
    (p.plates || []).forEach(([m, qy]) => { (byM[m] ||= []).push(qy); });
    return `<article class="hz-card" style="--i:${Math.min(i, 16)}">
      <div class="hz-top"><span class="thumb${p.thumbnail ? ' has' : ''}" style="${thumbStyle(p.thumbnail)}">${p.thumbnail ? '' : icon('box')}</span>
        <div class="hz-t"><b>${esc(p.name)}</b><small>stok <b class="${sh ? 'warn-text' : ''}">${p.stock}</b>${p.min_stock ? ` / en az ${p.min_stock}` : ''}${p.in_production ? ` · <span class="inprod">+${p.in_production} baskıda</span>` : ''}${p.queued ? ` · ${p.queued} kuyrukta` : ''}</small>
          ${sh ? `<span class="tag tag-warn">${sh} eksik</span>` : ''}</div>${spoolDots(p.materials)}</div>
      <div class="hz-ms">${Object.entries(byM).map(([m, qs]) => { const b = dzBestPrinter(m);
        return `<div class="hz-m"><span>${esc(m)}<small>${b ? esc(b.name) : 'yazıcı yok'}</small></span>${qs.sort((a, c) => a - c).map((qy) => `<button type="button" class="hz-q${sh && qy >= sh && qy === Math.min(...qs.filter((z) => z >= sh)) ? ' best' : ''}" data-act="hz-go" data-id="${p.id}" data-m="${esc(m)}" data-q="${qy}"${b ? '' : ' disabled'}>${qy}</button>`).join('')}</div>`; }).join('')}</div>
      <button type="button" class="btn btn-primary hz-bas" data-act="hz-bas" data-id="${p.id}">${icon('send')} Bas${sh ? ` · ${sh} eksik` : ''}</button></article>`;
  }).join('');
}
const spoolDots = (mats) => `<span class="hz-dots">${(mats || []).slice(0, 5).map((m) => `<i style="${swatchStyle(m.color_hex)}"></i>`).join('')}</span>`;
Object.assign(ACTIONS, {
  'hz-f': (el) => { S.hzNeed = el.dataset.v === '1'; render({ quiet: true, noload: true }); },
  'hz-go': (el) => { const b = dzBestPrinter(el.dataset.m); openSend(+el.dataset.id, { printer: b?.name, qty: +el.dataset.q }); },
  'hz-bas': (el) => openSend(+el.dataset.id),
});

// ---------------------------------------------------------------- YAZICIDAKİ DOSYALAR (hafıza kartı)
const fmtBytes = (n) => n == null ? '' : n >= 1048576 ? `${(n / 1048576).toLocaleString('tr-TR', { maximumFractionDigits: 1 })} MB` : `${Math.max(1, Math.round(n / 1024))} KB`;
async function pfOpen(printer) {
  const PF = { printer, items: null, sel: new Set(), busy: false };
  openModal(`<div class="modal-h"><h2>📁 ${esc(printer)} · dosyalar</h2><button class="icon-btn" data-act="close" aria-label="Kapat" style="margin-left:auto">${icon('x')}</button></div>
    <div class="modal-b" id="pf-b"><div class="pick-item skel" style="height:60px"></div><div class="pick-item skel" style="height:60px"></div></div>
    <div class="modal-f"><span class="muted" id="pf-sum"></span><div class="right"><button class="btn" id="pf-del" disabled>${icon('trash')} Seçilenleri sil</button><button class="btn" data-act="close">Kapat</button></div></div>`, 'wide');
  const draw = () => {
    const b = $('#pf-b'); if (!b) return;
    if (!PF.items.length) { b.innerHTML = '<div class="empty"><h3>Hafıza kartında baskı dosyası yok</h3></div>'; $('#pf-sum').textContent = ''; return; }
    const ours = PF.items.filter((x) => x.ours).length;
    const gc = PF.items.filter((x) => /_plate_\d+\.gcode$/i.test(x.name)).length;
    b.innerHTML = `<div class="pf-tools"><span class="muted">Seç:</span><button type="button" class="btn btn-sm btn-ghost" data-pfall="ext">Dışarıdan olanlar</button>${gc ? `<button type="button" class="btn btn-sm btn-ghost" data-pfall="gcode" title="Yazıcının .3mf'ten çıkardığı tabla dosyaları">Çıkarılmış .gcode (${gc})</button>` : ''}<button type="button" class="btn btn-sm btn-ghost" data-pfall="all">Hepsi</button><button type="button" class="btn btn-sm btn-ghost" data-pfall="none">Hiçbiri</button></div>
      <p class="pf-note">${icon('check')} Panel aynı dosyayı yeniden yüklemez: yazıcıda varsa doğrudan onu basar. Panel'in dosyalarından en son kullanılan ${PF.keep} tanesi kalır, eskileri kendiliğinden silinir.</p>
      <div class="pf-list">${PF.items.map((x, i) => `<label class="pf-row${PF.sel.has(i) ? ' on' : ''}" style="--i:${Math.min(i, 14)}"><input type="checkbox" data-pfi="${i}"${PF.sel.has(i) ? ' checked' : ''}>
        ${x.product ? miniThumb(x.thumbnail || '') : `<span class="pf-ic">${icon('layers')}</span>`}
        <span class="pf-t"><b>${esc(x.product ? `${x.product} · ${x.qty} adet` : x.name)}</b><small>${x.product ? esc(x.name) + ' · ' : ''}${fmtBytes(x.size)}${x.date ? ' · ' + esc(x.date) : ''}${x.used_at ? ` · son kullanım ${fmtWhen(x.used_at)}` : ''}${x.dir !== '/' ? ' · ' + esc(x.dir) : ''}</small></span>
        ${x.ours ? '<span class="tag tag-ok">Panel</span>' : '<span class="tag tag-mute">dışarıdan</span>'}
        ${x.product_id ? `<button type="button" class="btn btn-sm" data-pfb="${i}">${icon('send')} Bas</button>` : ''}</label>`).join('')}</div>`;
    foot();
  };
  // seçim değişince liste yeniden çizilmez (kaydırma yerinde kalır): yalnız satır ve alt çubuk güncellenir
  const foot = () => {
    const ours = PF.items.filter((x) => x.ours).length, selB = [...PF.sel].reduce((a, i) => a + (PF.items[i]?.size || 0), 0);
    $('#pf-sum').textContent = `${PF.items.length} dosya · ${fmtBytes(PF.total)}${ours ? ` · ${ours} tanesi Panel'in` : ''}${PF.sel.size ? ` · seçili ${fmtBytes(selB)}` : ''}`;
    $('#pf-del').disabled = !PF.sel.size || PF.busy;
    $('#pf-del').innerHTML = `${icon('trash')} ${PF.sel.size ? `${PF.sel.size} dosyayı sil` : 'Seçilenleri sil'}`;
    $$('#pf-b [data-pfi]').forEach((c) => { const on = PF.sel.has(+c.dataset.pfi); c.checked = on; c.closest('.pf-row').classList.toggle('on', on); });
  };
  const load = async () => {
    try { const r = await api('GET', `/api/bambu/files?printer=${encodeURIComponent(printer)}`); Object.assign(PF, { items: r.items, total: r.total, keep: r.keep }); PF.sel.clear(); draw(); }
    catch (e) { const b = $('#pf-b'); if (b) b.innerHTML = `<p class="bad-text">${esc(e.message)}</p>`; }
  };
  $('#pf-b').addEventListener('change', (e) => { const i = e.target.dataset.pfi; if (i == null) return; e.target.checked ? PF.sel.add(+i) : PF.sel.delete(+i); foot(); });
  $('#pf-b').addEventListener('click', (e) => {
    const a = e.target.closest('[data-pfall]'); if (!a) return; e.preventDefault();
    const v = a.dataset.pfall; PF.sel.clear();
    if (v !== 'none') PF.items.forEach((x, i) => { if (v === 'all' || (v === 'ext' && !x.ours) || (v === 'gcode' && /_plate_\d+\.gcode$/i.test(x.name))) PF.sel.add(i); });
    foot();
  });
  $('#pf-b').addEventListener('click', (e) => { const b = e.target.closest('[data-pfb]'); if (!b) return; e.preventDefault(); const x = PF.items[+b.dataset.pfb]; closeModal(); openSend(x.product_id, { printer, qty: x.qty }); });
  $('#pf-del').onclick = async () => {
    const xs = [...PF.sel].map((i) => PF.items[i]); if (!xs.length) return;
    if (!confirm(`${xs.length} dosya ${printer} yazıcısından silinsin mi? Geri alınamaz.`)) return;
    PF.busy = true; draw();
    try {
      const by = {}; xs.forEach((x) => { (by[x.dir] ||= []).push(x.name); });
      let n = 0; for (const [dir, names] of Object.entries(by)) { const r = await api('POST', '/api/bambu/files/delete', { printer, dir, names }); n += r.deleted.length; }
      toast(`${n} dosya silindi`); PF.busy = false; await load();
    } catch (e) { PF.busy = false; draw(); fail(e); }
  };
  await load();
}
ACTIONS['yz-files'] = (el) => pfOpen(el.dataset.n);

// ---------------------------------------------------------------- YAZICI AYRINTI PENCERESİ (Yazıcılar'da karta tıklayınca)
const PD = { name: null, d: null, timer: null, cam: null, edit: {} };
const PD_SPEED = [[1, 'Sessiz'], [2, 'Standart'], [3, 'Sport'], [4, 'Çılgın']];
async function pdCmd(cmd, value, extra = {}) {
  try { await api('POST', '/api/bambu/cmd', { printer: PD.name, cmd, value, ...extra }); toast('Yazıcıya iletildi'); setTimeout(pdLoad, 900); }
  catch (e) { fail(e); }
}
function pdHTML(d) {
  const run = ['RUNNING', 'PREPARE', 'SLICING'].includes(d.state), pause = d.state === 'PAUSE', busy = run || pause;
  const stTxt = d.online === false ? 'çevrimdışı' : run ? 'basıyor' : pause ? 'duraklatıldı' : d.state === 'FINISH' ? 'bitti' : d.state === 'FAILED' ? 'durdu' : 'boşta';
  const temp = (k, l, cur, tgt, max, presets) => `<div class="pd-t"><small>${l}</small><b class="num">${cur ?? '–'}<span>°C</span></b>
      <span class="muted">hedef ${tgt ? `${tgt}°` : 'kapalı'}</span>${max ? `<div class="pd-tset"><input type="number" min="0" max="${max}" step="5" value="${PD.edit[k] ?? (tgt || '')}" data-pdt="${k}" placeholder="°C" aria-label="${l} hedefi">
      <button type="button" class="btn btn-sm" data-pdgo="${k}">Ayarla</button></div><div class="pd-pre">${presets.map((v) => `<button type="button" data-pdp="${k}" data-v="${v}">${v ? v + '°' : 'Kapat'}</button>`).join('')}</div>` : ''}</div>`;
  const fan = (k, l, v) => `<label class="pd-f"><span>${l}<b>${v == null ? '–' : `%${v}`}</b></span><input type="range" min="0" max="100" step="10" value="${v ?? 0}" data-pdf="${k}"></label>`;
  const R = 34, C = 2 * Math.PI * R, pct = busy ? (d.percent || 0) : 0;
  return `<div class="pd">
    <div class="pd-hero">
      <div class="pd-ring"><svg viewBox="0 0 80 80"><circle cx="40" cy="40" r="${R}"/><circle class="v" cx="40" cy="40" r="${R}" stroke-dasharray="${C}" stroke-dashoffset="${C * (1 - pct / 100)}"/></svg><b class="num">${busy ? `%${pct}` : '—'}</b></div>
      <div class="pd-job"><span class="tag ${run ? 'tag-warn' : pause ? 'tag-bad' : 'tag-ok'}">${stTxt}</span>
        <b>${esc(busy ? (d.file || 'Baskı') : 'Tabla boş')}</b>
        <small class="muted">${busy ? `${d.layer != null ? `katman ${d.layer}/${d.total_layers || '?'} · ` : ''}${d.remaining_min ? `${fmtDur(d.remaining_min)} kaldı · biter ${fmtClock(nowS() + d.remaining_min * 60)}` : ''}` : `${esc(d.model || '')}${d.nozzle_diameter ? ` · ${d.nozzle_diameter} mm nozul` : ''}${d.nozzle_type ? ` (${esc(d.nozzle_type)})` : ''}`}</small>
        <div class="pd-acts">${run ? `<button type="button" class="btn btn-sm" data-pdc="pause">❚❚ Duraklat</button>` : pause ? `<button type="button" class="btn btn-sm btn-primary" data-pdc="resume">${icon('play')} Devam</button>` : `<button type="button" class="btn btn-sm btn-primary" data-act="yz-print" data-n="${esc(d.name)}">${icon('plus')} Bas</button>`}
          ${busy ? `<button type="button" class="btn btn-sm pd-stop" data-pdc="stop">■ İptal</button>` : ''}
          <button type="button" class="btn btn-sm${d.light === 'on' ? ' on' : ''}" data-pdc="light" data-v="${d.light === 'on' ? '' : '1'}">💡 Işık ${d.light === 'on' ? 'açık' : 'kapalı'}</button>
          <button type="button" class="btn btn-sm" data-pdcam>📷 Kamera</button></div></div>
      <div class="pd-cam${PD.cam ? '' : ' hidden'}" id="pd-cam"><img alt="Kamera"><small></small></div>
    </div>
    ${busy ? `<div class="pd-sec"><h4>Hız</h4><div class="seg pd-speed">${PD_SPEED.map(([v, l]) => `<button type="button" class="${d.speed === v ? 'on' : ''}" data-pdc="speed" data-v="${v}">${l}</button>`).join('')}</div></div>` : ''}
    <div class="pd-sec"><h4>Sıcaklıklar</h4><div class="pd-ts">${temp('nozzle', 'Nozul', d.nozzle, d.nozzle_t, 300, [0, 220, 250])}${temp('bed', 'Tabla', d.bed, d.bed_t, 120, [0, 55, 65, 100])}${d.chamber != null ? temp('chamber', 'Hazne', d.chamber, null, 0, []) : ''}</div></div>
    <div class="pd-sec"><h4>Fanlar</h4><div class="pd-fs">${fan('fan_part', 'Parça soğutma', d.fans?.part)}${fan('fan_aux', 'Yardımcı', d.fans?.aux)}${fan('fan_chamber', 'Hazne', d.fans?.chamber)}</div></div>
    ${(d.ams || []).length ? `<div class="pd-sec"><h4>AMS</h4>${d.ams.map((u) => `<div class="pd-ams"><span class="pd-au">AMS ${u.id + 1}${u.humidity != null ? `<small>nem ${u.humidity}/5</small>` : ''}${u.temp ? `<small>${u.temp}°C</small>` : ''}</span>
      ${[0, 1, 2, 3].map((k) => { const t = (u.trays || []).find((x) => x.id === k) || {}, now = d.tray_now === u.id * 4 + k;
        return `<button type="button" class="pd-tray${now ? ' now' : ''}" data-act="yz-tray" data-n="${esc(d.name)}" data-t="${u.id * 4 + k}" title="Bu yuvadaki makarayı seç"><i style="--c:${esc(t.color || 'transparent')}"></i><span><b>${k + 1}. ${esc(t.type || 'boş')}</b><small>${esc(t.brand || '')}${t.remain != null ? ` · %${t.remain}` : ''}</small></span>${t.remain != null ? `<em style="width:${t.remain}%"></em>` : ''}</button>`; }).join('')}</div>`).join('')}</div>` : ''}
    <div class="pd-sec"><h4>Diğer</h4><div class="pd-more">
      <label class="switch"><input type="checkbox" data-pdmark${d.marker !== false ? ' checked' : ''}> Tabla işareti algılama</label>
      <button type="button" class="btn btn-sm" data-pdc="home"${busy ? ' disabled title="Baskı sürerken yapılamaz"' : ''}>⌂ Eksenleri sıfırla</button>
      <button type="button" class="btn btn-sm" data-act="yz-files" data-n="${esc(d.name)}">📁 Dosyalar</button>
      ${d.wifi ? `<span class="muted">Wi-Fi ${esc(d.wifi)}</span>` : ''}${d.auto_skip ? `<span class="muted">son tabla işareti uyarısı geçildi · ${fmtWhen(d.auto_skip.at)}</span>` : ''}</div>
      ${(d.hms || []).length ? `<p class="pd-hms">${icon('alert')} ${d.hms.length} sağlık uyarısı: ${d.hms.map((h) => esc(String(h.code ?? ''))).join(', ')}</p>` : ''}</div>
  </div>`;
}
async function pdLoad() {
  if (!PD.name || !$('#pd-body')) return clearInterval(PD.timer);
  if (document.activeElement?.matches?.('[data-pdt], [data-pdf]')) return;   // yazarken / sürüklerken yenileme
  try { PD.d = await api('GET', `/api/bambu/detail?printer=${encodeURIComponent(PD.name)}`); const b = $('#pd-body'); if (b) { const camSrc = $('#pd-cam img')?.src; b.innerHTML = pdHTML(PD.d); if (camSrc && PD.cam) $('#pd-cam img').src = camSrc; } }
  catch (e) { const b = $('#pd-body'); if (b && !PD.d) b.innerHTML = `<p class="bad-text">${esc(e.message)}</p>`; }
}
async function pdOpen(name) {
  Object.assign(PD, { name, d: null, edit: {}, cam: null });
  openModal(`<div class="modal-h">${printerThumb(name)}<h2 style="margin-left:10px">${esc(name)}</h2><span class="al-slot" data-alarm-slot="${esc(name)}" style="margin-left:auto">${typeof alarmBtnHTML === 'function' ? alarmBtnHTML(name) : ''}</span><button class="icon-btn" data-act="close" aria-label="Kapat" style="margin-left:6px">${icon('x')}</button></div>
    <div class="modal-b" id="pd-body"><div class="pick-item skel" style="height:120px"></div><div class="pick-item skel" style="height:90px"></div></div>`, 'wide pd-modal', () => { clearInterval(PD.timer); clearTimeout(PD.cam); PD.cam = null; PD.name = null; });
  const box = $('#pd-body');
  box.addEventListener('click', (e) => {
    const c = e.target.closest('[data-pdc]');
    if (c) {
      const cmd = c.dataset.pdc;
      if (cmd === 'stop') { const r = c.getBoundingClientRect(); return ctxMenu(r.left, r.bottom, [{ icon: '■', label: 'Evet, baskıyı iptal et', run: () => pdCmd('stop', undefined, { confirm: true }) }, { label: 'Vazgeç', run: () => {} }], `<b>${esc(PD.name)}</b> · baskı iptal edilsin mi?`); }
      return pdCmd(cmd, c.dataset.v === undefined ? undefined : c.dataset.v === '' ? 0 : +c.dataset.v || c.dataset.v);
    }
    const p = e.target.closest('[data-pdp]'); if (p) { PD.edit[p.dataset.pdp] = +p.dataset.v; return pdCmd(p.dataset.pdp, +p.dataset.v); }
    const g = e.target.closest('[data-pdgo]'); if (g) { const i = box.querySelector(`[data-pdt="${g.dataset.pdgo}"]`); const v = parseInt(i?.value); if (Number.isNaN(v)) return toast('Sıcaklık yazın', { bad: true }); PD.edit[g.dataset.pdgo] = v; i.blur(); return pdCmd(g.dataset.pdgo, v); }
    if (e.target.closest('[data-pdcam]')) return pdCam();
  });
  box.addEventListener('change', (e) => {
    if (e.target.matches('[data-pdf]')) { const v = +e.target.value; e.target.blur(); pdCmd(e.target.dataset.pdf, v); }
    if (e.target.matches('[data-pdmark]')) pdCmd('marker', e.target.checked ? 1 : 0);
  });
  box.addEventListener('input', (e) => { if (e.target.matches('[data-pdf]')) { const b = e.target.closest('.pd-f')?.querySelector('b'); if (b) b.textContent = `%${e.target.value}`; } if (e.target.matches('[data-pdt]')) PD.edit[e.target.dataset.pdt] = e.target.value; });
  await pdLoad();
  clearInterval(PD.timer); PD.timer = setInterval(pdLoad, 2500);
}
// kamera: 20 sn açık kalır (Yazıcılar kartındaki gibi)
async function pdCam() {
  const end = Date.now() + 20000, name = PD.name;
  $('#pd-cam')?.classList.remove('hidden'); clearTimeout(PD.cam);
  const tick = async (first) => {
    if (PD.name !== name || !$('#pd-cam')) return;
    try { const r = await api('GET', `/api/bambu/camera?printer=${encodeURIComponent(name)}${first ? '&start=1' : ''}`);
      if (r.jpg) { const i = $('#pd-cam img'); if (i) i.src = `data:image/jpeg;base64,${r.jpg}`; }
      const s = $('#pd-cam small'); if (s) s.textContent = r.error ? r.error : `${Math.max(0, Math.ceil((end - Date.now()) / 1000))} sn`;
    } catch { /* */ }
    if (Date.now() < end) PD.cam = setTimeout(() => tick(false), 700); else { PD.cam = null; $('#pd-cam')?.classList.add('hidden'); }
  };
  PD.cam = 1; tick(true);
}
document.addEventListener('click', (e) => {
  const c = e.target.closest('.yz-c[data-yzd]'); if (!c || e.defaultPrevented) return;
  if (e.target.closest('button, a, input, select, label, .yz-cbtn')) return;
  pdOpen(c.dataset.yzn);
});

// ================================================================== Paketleme masası (Siparişler → Trendyol → Yeni)
// Her seferinde tek sipariş, büyük görsellerle: ürünleri işaretle → Hazırlanıyor'a çek → barkodu bas → sıradaki açılır.
// Sipariş içeriği çekmecedeki ile aynıdır (tyoBody): notlar, kurallar, kargo, kâr ve düğmeler oradan gelir.
// Ayarlar → Eski sipariş ekranı (bu cihaz): masa ve onunla gelen eklemeler kapanır, liste eskisi gibi
const ordOld = () => { try { return localStorage.getItem('ordOld') === '1'; } catch { return false; } };
const masaOn = () => !ordOld() && lsGet('tyoView', 'masa') === 'masa' && S.oSrc === 'ty' && S.tyo.tab === 'new';
const msDl = (p) => effDeadline(p.deadline) || 9e12;
function masaQueue() {
  const d = S.tyOrders; if (!d) return [];
  // barkod bekleyen: yalnız bugün hazırlananlar (Trendyol panelinden hazırlanıp barkodu orada basılanlar günlerce kuyrukta kalmasın)
  const q = d.packages.filter((p) => tyoBase(p) && (p.tab === 'new' || (p.tab === 'picking' && p.can_label && !p.label_at && !p.back_at && msToday(p.packed_at) && !S.msSkip?.has(p.package_id))));
  // üstteki Sırala seçimi geçerli; varsayılanda son teslime göre
  const by = tyoCmp() || ((a, b) => msDl(a) - msDl(b) || a.order_date - b.order_date);
  // hazırlanan sipariş yerinde kalır (en üste taşınıp ekran atlamasın)
  return q.sort((a, b) => by(a, b) || b.order_date - a.order_date);
}
const msToday = (t) => { if (!t) return false; const d = new Date(t * 1000), n = new Date(); return d.toDateString() === n.toDateString(); };
const msDone = () => (S.tyOrders?.packages || []).filter((p) => ['picking', 'shipped'].includes(p.tab) && msToday(p.packed_at) && (p.label_at || S.msSkip?.has(p.package_id)));
function msCutS() { const cut = S.settings?.ship_cutoff || '17:00', [h, m] = cut.split(':').map(Number), c = new Date(); c.setHours(h, m || 0, 0, 0); return Math.floor(c.getTime() / 1000); }
function msCutLeft() { const s = msCutS() - nowS(); if (s <= 0) return 'kargo saati geçti'; const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60); return `${h ? `${h} sa ` : ''}${m} dk kaldı`; }
function masaStrip(Q) {
  const due = Q.filter((p) => p.tab === 'new' && dueToday(effDeadline(p.deadline))), late = Q.filter((p) => effDeadline(p.deadline) && effDeadline(p.deadline) < nowS());
  const miss = Q.reduce((a, p) => a + Object.values(ordShort(p).by).filter((x) => x.miss).length, 0);
  const kar = Q.reduce((a, p) => a + (orderProfit(p)?.profit || 0), 0);
  const done = msDone().length, all = done + due.length;
  const snd = U('nf.sound') !== false;
  return `<div class="ms-cut"><span class="ms-clk">${icon('parcel')}<b>${esc(S.settings?.ship_cutoff || '17:00')}</b><span>kargo · <b id="ms-cd">${msCutLeft()}</b></span></span>
    <span class="ms-bar" title="Bugün çıkan ${done} / ${all}"><i style="width:${all ? Math.round(done / all * 100) : 100}%"></i></span>
    <span class="ms-sum"><span><b>${due.length}</b> bugün çıkacak</span>${late.length ? `<span class="bad"><b>${late.length}</b> gecikmiş</span>` : ''}${miss ? `<span class="bad"><b>${miss}</b> eksik ürün</span>` : ''}<span><b>${done}</b> bugün çıktı</span><span>sıradakilerin kârı <b>${fmtTL(kar)}</b></span></span>
    <button type="button" class="ms-snd${snd ? ' on' : ''}" data-act="masa-snd" title="Yeni sipariş düşünce kısa ses">${icon('bell')}<span>${snd ? 'Ses açık' : 'Ses kapalı'}</span></button></div>`;
}
// paketlerken dikkat şeridi: hediye / not / uyarı kuralı olan siparişte masanın en üstünde, gözden kaçmaz
function msAttn(p) {
  let hits = []; try { hits = orderRuleHits(p); } catch { /* */ }
  const edit = S.tyNoteEdit === p.order_number, nt = !!p.note && !edit, gift = !!p.gift && !hits.some((h) => h.tone === 'gift');
  if (!hits.length && !nt && !gift) return '';
  const no = esc(p.order_number), warn = hits.some((h) => h.tone === 'warn') || /acele|⚡/i.test(p.note || '');
  const em = { gift: '🎁', info: 'ℹ️', warn: '⚠️' };
  return `<div class="ms-attn${warn ? ' warn' : ''}" role="note"><span class="ms-attn-ic" aria-hidden="true">${warn ? '⚠️' : '🎁'}</span>
    <div class="ms-attn-tx"><small>Paketlerken dikkat</small>
      ${gift ? '<b>🎁 Hediye paketi</b>' : ''}${hits.map((h) => `<b class="t-${h.tone}">${em[h.tone] || '🎁'} ${esc(h.text)}</b>`).join('')}${nt ? `<b class="ms-attn-note">📝 ${esc(p.note).replace(/\n/g, '<br>')}</b>` : ''}</div>
    ${nt ? `<span class="tn-acts"><button type="button" class="linkish" data-act="tn-edit" data-no="${no}">Düzenle</button><button type="button" class="linkish" data-act="tn-del" data-no="${no}">Sil</button></span>` : ''}</div>`;
}
function masaHTML() {
  const Q = masaQueue();
  // açık sipariş kuyruktan çıktıysa (barkodu basıldı / iptal): listede ondan sonra gelen açılır, en üstteki değil
  if (!Q.find((p) => p.package_id === S.masaCur)) {
    const prev = S.msLastQ || [], i = prev.indexOf(S.masaCur), have = new Set(Q.map((p) => p.package_id));
    const nxt = i >= 0 ? (prev.slice(i + 1).find((k) => have.has(k)) ?? prev.slice(0, i).reverse().find((k) => have.has(k))) : null;
    S.masaCur = nxt ?? Q[0]?.package_id;
  }
  S.msLastQ = Q.map((p) => p.package_id);
  const p = Q.find((x) => x.package_id === S.masaCur);
  [...S.tyo.sel].forEach((k) => { if (!Q.some((x) => x.package_id === k)) S.tyo.sel.delete(k); });
  const nsel = S.tyo.sel.size, done = msDone();
  const thumbs = (x) => x.lines.filter((l) => !TY_CANCEL.has(l.status)).slice(0, 3).map((l) => `<span class="ms-th" style="${thumbStyle(l.thumbnail)}">${l.quantity > 1 ? `<i>×${l.quantity}</i>` : ''}</span>`).join('');
  const q = `<aside class="ms-q"><div class="ms-qh"><b>Sıradaki paketler</b><span class="ms-n">${Q.length}</span>${Q.length > 1 ? `<label class="ms-all" title="Hepsini seç"><input type="checkbox" id="ms-all" ${nsel && nsel === Q.length ? 'checked' : ''}> Toplu</label>` : ''}</div>
    <div class="ms-ql">${Q.map((x, i) => { const un = x.lines.filter((l) => !TY_CANCEL.has(l.status)).reduce((a, l) => a + l.quantity, 0), sh = Object.values(ordShort(x).by).some((y) => y.miss);
      return `<div class="ms-qi${x === p ? ' cur' : ''}${x.tab === 'picking' ? ' half' : ''}${x.micro ? ' is-mk' : ''}" data-act="masa-go" data-id="${esc(x.package_id)}" style="--i:${Math.min(i, 12)}" role="button" tabindex="0">
        <input type="checkbox" class="ms-sel" data-ms-sel="${esc(x.package_id)}" ${S.tyo.sel.has(x.package_id) ? 'checked' : ''} aria-label="Seç">
        <span class="ms-ths">${thumbs(x)}</span>
        <span class="ms-qt"><b>${mkBadge(x)}${esc(x.customer || x.order_number)}${tyRuleGift(x) ? ' 🎁' : ''}${x.note ? ' 📝' : ''}</b><small>${un} ürün · ${x.tab === 'picking' ? '<span class="ms-wait">barkod bekliyor</span>' : dlChip(effDeadline(x.deadline))}${sh ? ' · <span class="ms-miss">eksik</span>' : ''}</small></span></div>`; }).join('')}</div>
    ${done.length ? `<div class="ms-qh ms-dh"><b>Bugün çıkanlar</b><span class="ms-n">${done.length}</span></div><div class="ms-ql">${done.slice(0, 30).map((x) => `<div class="ms-qi done" data-act="masa-open" data-id="${esc(x.package_id)}" role="button" tabindex="0"><span class="ms-ok">${icon('check')}</span><span class="ms-qt"><b>${esc(x.customer || x.order_number)}</b><small>${fmtWhen(x.label_at)}</small></span></div>`).join('')}</div>` : ''}</aside>`;
  const bulk = nsel ? (() => { const sel = Q.filter((x) => S.tyo.sel.has(x.package_id)), np = sel.filter((x) => x.can_pick).length, nl = sel.filter((x) => x.tab === 'picking' && x.can_label).length;
    return `<div class="ms-bulk"><b>${nsel} sipariş seçili</b><span class="spacer"></span>${np ? `<button class="btn btn-sm" data-act="masa-pick-sel">${icon('pack')} Hazırlanıyor'a çek (${np})</button>` : ''}${nl ? `<button class="btn btn-sm btn-primary" data-act="masa-label-sel">${icon('print')} Barkodları bas (${nl})</button>` : ''}<button class="btn btn-sm btn-ghost" data-act="masa-unsel">Bırak</button></div>`; })() : '';
  let t;
  if (!p) t = `<section class="ms-t ms-empty"><div class="ms-fin">${icon('check')}</div><h2>${done.length ? 'Hepsi paketlendi' : 'Paketlenecek sipariş yok'}</h2><p class="muted">${done.length ? `Bugün ${done.length} paket çıktı. Kargo ${esc(S.settings?.ship_cutoff || '17:00')}.` : "Trendyol'da Yeni sipariş görünmüyor."}</p></section>`;
  else {
    const step = p.tab === 'picking' ? 3 : 1, idx = Q.indexOf(p);
    S.masaChk = true; let body; try { body = tyoBody(p); } finally { S.masaChk = false; }
    const attn = msAttn(p);
    t = `<section class="ms-t${attn ? ' has-attn' : ''}${p.micro ? ' is-mk' : ''}" data-pkg="${esc(p.package_id)}">${nearBand(p)}
      <div class="ms-steps" data-step="${step}">${[['Ürünleri kontrol et', 1], ["Hazırlanıyor'a çek", 2], ['Barkodu bas', 3]].map(([l, n], i) => `${i ? '<span class="ln"></span>' : ''}<span class="st" data-n="${n}"><i>${n}</i>${l}</span>`).join('')}</div>
      <div class="ms-who"><div>${p.micro ? `<div class="ms-mk">${mkBadge(p, true)}<span>Yurt dışına gidecek paket · faturada menşe ülke (Türkiye) yazmalı</span></div>` : ''}<small class="muted">${chBadge0(p)}#${esc(p.order_number)}${p.city ? ` · ${esc(p.city)}${p.district ? ` / ${esc(p.district)}` : ''}` : ''}${p.repeat?.prev?.length ? ` · ${p.repeat.prev.length + 1}. siparişi` : ''}</small><h2>${esc(p.customer || 'Müşteri')}</h2></div>
        <span class="spacer"></span>${p.tab === 'picking' ? '<span class="ms-wait big">Hazırlandı · barkod bekliyor</span>' : dlChip(effDeadline(p.deadline))}
        <span class="ms-nav"><button class="icon-btn" data-act="masa-step" data-d="-1" ${idx > 0 ? '' : 'disabled'} aria-label="Önceki">${icon('chevron-left')}</button><span class="faint">${idx + 1}/${Q.length}</span><button class="icon-btn" data-act="masa-step" data-d="1" ${idx < Q.length - 1 ? '' : 'disabled'} aria-label="Sonraki">${icon('chevron-right')}</button></span></div>
      ${attn}${body}${p.tab === 'picking' ? `<button type="button" class="linkish ms-elsewhere" data-act="masa-lbl-done" data-id="${esc(p.package_id)}">Barkodu başka yerden bastım, sıradakine geç</button>` : ''}</section>`;
  }
  return `<div class="msk${p ? '' : ' none'}">${typeof healthBar === 'function' ? healthBar() : ''}${masaStrip(Q)}${bulk}<div class="ms-w">${q}${t}</div></div>`;
}
// sipariş kartında hediye/not kuralı var mı (kuyruktaki 🎁 işareti)
function tyRuleGift(p) { try { return orderRuleHits(p).some((h) => h.tone === 'gift') || !!p.gift; } catch { return false; } }
function masaSteps() {
  const t = $('.ms-t[data-pkg]'); if (!t) return;
  const s = t.querySelector('.ms-steps'); let step = +s.dataset.step;
  if (step < 3) { const it = t.querySelectorAll('.oc-item[data-ock]'), ck = t.querySelectorAll('.oc-item.ck[data-ock]'); step = it.length && ck.length === it.length ? 2 : 1; }
  s.querySelectorAll('.st').forEach((x) => { const n = +x.dataset.n; x.classList.toggle('ok', n < step); x.classList.toggle('on', n === step); });
  t.querySelector('.oc-acts .oc-btn.pri')?.classList.toggle('ms-glow', step >= 2);
}
function masaBind() {
  // kuyruğun kaydırma konumu yenilemede korunur; açık sipariş görünür alanda tutulur
  const q = $('.ms-q');
  if (q) {
    if (S.msQTop) q.scrollTop = S.msQTop;
    q.addEventListener('scroll', () => { S.msQTop = q.scrollTop; }, { passive: true });
    const cur = q.querySelector('.ms-qi.cur'); if (cur) { const a = cur.getBoundingClientRect(), b = q.getBoundingClientRect(); if (a.top < b.top || a.bottom > b.bottom) cur.scrollIntoView({ block: 'nearest' }); }
  }
  const t = $('.ms-t[data-pkg]');
  if (t) {
    ocEnhance(t, t.dataset.pkg);
    // eksik ürüne "Hemen bas"
    t.querySelectorAll('.oc-item.out[data-ocp]').forEach((it) => {
      const pr = productById(+it.dataset.ocp); if (!pr || it.querySelector('.ms-bas')) return;
      it.querySelector('.oc-tx')?.insertAdjacentHTML('afterend', `<button type="button" class="btn btn-sm btn-primary ms-bas" data-act="masa-bas" data-pid="${pr.id}">${icon('send')} ${hasPlates(pr) ? 'Hemen bas' : 'Baskı ver'}</button>`);
    });
    t.querySelector('.oc-items')?.addEventListener('click', () => setTimeout(masaSteps, 0));
    masaSteps();
    // sipariş değiştiyse (tıklama, ok, barkod sonrası sıradaki) not kartı yanıp söner
    const pk = t.dataset.pkg, fresh = S.msPinged !== pk; if (fresh) { S.msPinged = pk; S.msPingW = { band: 1, card: 1 }; }
    orderPing(t, '.ms-attn:has(.ms-attn-note)', !fresh, S.msPingW);
  }
  $('#ms-all')?.addEventListener('change', (e) => { masaQueue().forEach((x) => (e.target.checked ? S.tyo.sel.add(x.package_id) : S.tyo.sel.delete(x.package_id))); tyoRes(); });
  $$('[data-ms-sel]').forEach((cb) => { cb.addEventListener('click', (e) => e.stopPropagation()); cb.addEventListener('change', () => { cb.checked ? S.tyo.sel.add(cb.dataset.msSel) : S.tyo.sel.delete(cb.dataset.msSel); tyoRes(); }); });
  clearInterval(S.msCdT); S.msCdT = setInterval(() => { const el = $('#ms-cd'); if (!el) return clearInterval(S.msCdT); el.textContent = msCutLeft(); }, 30000);
}
const _tyoResults = tyoResults, _tyoBindRes = tyoBindRes, _tyoPage = tyoPage;
tyoResults = function () { return masaOn() ? masaHTML() : _tyoResults(); };
tyoBindRes = function () { if (masaOn()) return masaBind(); return _tyoBindRes(); };
tyoPage = function (src) {
  const h = _tyoPage(src); if (!S.tyOrders || ordOld()) return h;
  const v = lsGet('tyoView', 'masa');
  const seg = `<div class="seg ms-view" role="group" aria-label="Görünüm">${[['masa', 'Masa', 'pack'], ['liste', 'Liste', 'list']].map(([k, l, ic]) => `<button type="button" data-act="masa-view" data-v="${k}" class="${v === k ? 'on' : ''}">${icon(ic)}<span>${l}</span></button>`).join('')}</div>`;
  return h.replace('<span class="spacer"></span>', `${S.tyo.tab === 'new' ? seg : ''}<span class="spacer"></span>`);
};
function masaGo(id) {
  S.masaCur = id; const sc = scrollY;
  const el = $('#tyo-res'); if (!el) return; el.innerHTML = tyoResults(); tyoBindRes(); tick(); scrollTo(0, sc);
  const t = $('.ms-t'); if (t && FX()) { t.classList.remove('ms-in'); void t.offsetWidth; t.classList.add('ms-in'); }
}
Object.assign(ACTIONS, {
  'masa-view': (el) => { lsSet('tyoView', el.dataset.v); S.tyo.sel.clear(); tyoRedraw(); },
  'masa-go': (el, e) => { if (e?.target?.closest('input,button:not([data-act="masa-go"]),a,[data-zoom]')) return; masaGo(el.dataset.id); },
  'masa-step': (el) => { const Q = masaQueue(), i = Q.findIndex((x) => x.package_id === S.masaCur), n = Q[i + +el.dataset.d]; if (n) masaGo(n.package_id); },
  'masa-open': (el) => drawerOpen('ty', el.dataset.id),
  'masa-pick-sel': () => tyoPick(masaQueue().filter((p) => p.can_pick && S.tyo.sel.has(p.package_id)).map((p) => p.package_id)),
  'masa-label-sel': (el) => { const ids = masaQueue().filter((p) => p.tab === 'picking' && p.can_label && S.tyo.sel.has(p.package_id)).map((p) => p.package_id); ids.forEach((i) => S.tyo.sel.delete(i)); tyLabel(ids, el); },
  'masa-lbl-done': async (el) => { const id = el.dataset.id; (S.msSkip ||= new Set()).add(id); try { await api('POST', '/api/trendyol/label-mark', { package_ids: [id] }); const p = S.tyOrders?.packages.find((x) => x.package_id === id); if (p) p.label_at = nowS(); } catch { /* yalnız bu oturumda atlanır */ } tyoRes(); },
  'masa-unsel': () => { S.tyo.sel.clear(); tyoRes(); },
  'masa-bas': (el) => { const pr = productById(+el.dataset.pid); if (!pr) return; hasPlates(pr) ? openSend(pr.id) : openNewPrint(pr.id); },
  'masa-snd': () => { const on = U('nf.sound') === false; uipSet('nf.sound', on); if (on) { try { soundOrder(); } catch { /* */ } } toast(on ? 'Yeni sipariş gelince ses çalar' : 'Sipariş sesi kapatıldı'); tyoRes(); },
});
// Liste görünümünde çekmece kapalıyken ↓ ilk, ↑ son siparişi açar (açıkken ↑ ↓ çekmecede sıradakine geçer)
document.addEventListener('keydown', (e) => {
  if (ordOld() || route() !== 'siparisler' || S.oSrc !== 'ty' || masaOn() || DRW.key || !['ArrowDown', 'ArrowUp'].includes(e.key)) return;
  if ($('#modal-root')?.children.length || e.target.closest('input, textarea, select, [contenteditable]')) return;
  const rows = DRAWER_KINDS.ty.rows(); if (!rows.length) return;
  e.preventDefault(); const r = e.key === 'ArrowDown' ? rows[0] : rows[rows.length - 1]; drawerOpen('ty', DRAWER_KINDS.ty.keyOf(r), 1);
});
// masada ↑ ↓ (ya da ← →) ile önceki / sonraki sipariş (çekmece kapalıyken)
document.addEventListener('keydown', (e) => {
  if (!masaOn() || route() !== 'siparisler' || DRW.key || $('#modal-root')?.children.length || e.defaultPrevented || e.target.closest('input, textarea, select, [contenteditable]')) return;
  const d = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
  if (d) { e.preventDefault(); const b = $(`[data-act="masa-step"][data-d="${d}"]`); if (b && !b.disabled) b.click(); }
});
