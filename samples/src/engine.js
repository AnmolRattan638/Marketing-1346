(() => {
  const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const clamp = n => Math.min(1, Math.max(0, n));
  const $$ = s => [...document.querySelectorAll(s)];

  $$('[data-split]').forEach(el => {
    let i = 0;
    const words = el.textContent.trim().split(/\s+/);
    el.setAttribute('aria-label', words.join(' '));
    el.innerHTML = words.map(w => `<span class="w" aria-hidden="true"><span style="--i:${i++}">${w}</span></span>`).join(' ');
  });
  const io = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); } }), { threshold: 0, rootMargin: '0px 0px -8% 0px' });
  $$('[data-split]').forEach(el => io.observe(el));
  // a fully clipped element never counts as visible, so watch the parent instead
  const wio = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { e.target.querySelectorAll(':scope>[data-wipe]').forEach(c => c.classList.add('in')); wio.unobserve(e.target); } }), { rootMargin: '0px 0px -10% 0px' });
  $$('[data-wipe]').forEach(el => wio.observe(el.parentElement));

  // data-scene: 0..1 while a pinned section is scrolled through. data-view: 0..1 while an element crosses the screen.
  const items = [...$$('[data-scene]').map(el => ({ el, pinned: true, now: -1 })), ...$$('[data-view]').map(el => ({ el, pinned: false, now: -1 }))];
  const bar = document.querySelector('.bar');
  function frame() {
    const h = innerHeight;
    for (const it of items) {
      const r = it.el.getBoundingClientRect();
      if (!still && it.now >= 0 && (r.bottom < -h || r.top > 2 * h)) continue;
      const goal = still ? 1 : clamp(it.pinned ? -r.top / Math.max(1, r.height - h) : (h - r.top) / (h + r.height));
      const next = it.now < 0 || Math.abs(goal - it.now) < 0.001 ? goal : it.now + (goal - it.now) * 0.14;
      if (next !== it.now) {
        it.now = next;
        it.el.style.setProperty('--p', next.toFixed(4));
        it.el.dispatchEvent(new CustomEvent('p', { detail: next }));
      }
    }
    bar?.classList.toggle('solid', scrollY > 40);
    document.documentElement.style.setProperty('--sp', clamp(scrollY / Math.max(1, document.documentElement.scrollHeight - h)).toFixed(4));
    requestAnimationFrame(frame);
  }
  window.sampleStill = still;
  requestAnimationFrame(frame);

  const burger = document.querySelector('.burger');
  const shut = () => { document.body.classList.remove('menu-open'); burger?.setAttribute('aria-expanded', 'false'); };
  burger?.addEventListener('click', () => burger.setAttribute('aria-expanded', String(document.body.classList.toggle('menu-open'))));
  $$('.bar ul a').forEach(a => a.addEventListener('click', shut));
  addEventListener('keydown', e => { if (e.key === 'Escape') shut(); });

  // A floating total that follows the visitor until they reach the booking section.
  window.sampleTray = (text, target, label) => {
    let el = document.querySelector('.tray');
    if (!el) {
      el = document.body.appendChild(Object.assign(document.createElement('div'), { className: 'tray' }));
      el.innerHTML = '<span></span><a class="btn"></a>';
      addEventListener('scroll', () => el.classList.toggle('near', document.querySelector(el.lastChild.getAttribute('href')).getBoundingClientRect().top < innerHeight * .65), { passive: true });
    }
    el.firstChild.textContent = text; el.lastChild.textContent = label || 'Book now'; el.lastChild.href = target;
    el.classList.toggle('show', !!text);
  };
  window.rupees = n => '₹' + n.toLocaleString('en-IN');
  // Stay calculator: a room price and per-night extras, times the number of nights.
  $$('form[data-stay]').forEach(f => {
    const nights = f.querySelector('[name=Nights]'), out = f.querySelector('[data-total]');
    const draw = () => {
      const n = Math.max(1, +nights.value || 1);
      const a = [...f.querySelectorAll('input:checked[data-price]')].reduce((s, i) => s + +i.dataset.price, 0);
      out.value = window.rupees(a * n);
      f.querySelector('[data-nights]').textContent = `${n} ${n === 1 ? 'night' : 'nights'}`;
    };
    f.addEventListener('input', draw);
    f.querySelectorAll('[data-step]').forEach(b => b.addEventListener('click', () => { nights.value = Math.min(14, Math.max(1, +nights.value + +b.dataset.step)); draw(); }));
    draw();
  });

  // Forms hand the request to WhatsApp as a readable message: a static site has no server to receive it.
  $$('form[data-wa]').forEach(f => f.addEventListener('submit', e => {
    e.preventDefault();
    const lines = [...new FormData(f)].filter(([, v]) => v).map(([k, v]) => `${k}: ${v}`);
    const total = f.querySelector('[data-total]');
    if (total) lines.push(`Estimate: ${total.value}`);
    open(window.WA + encodeURIComponent(`${f.dataset.wa}\n${lines.join('\n')}`), '_blank', 'noopener');
  }));
})();
