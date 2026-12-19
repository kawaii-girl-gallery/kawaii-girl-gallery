(function () {
  const $ = (s) => document.querySelector(s);
  const $$ = (s) => document.querySelectorAll(s);
  const yen = (n) => '¥' + Number(n).toLocaleString('ja-JP');

  // ---------- お知らせ ----------
  const toastEl = $('#toast');
  let toastTimer;
  const toast = (msg) => {
    if (!toastEl) return;
    toastEl.textContent = msg;
    toastEl.classList.add('show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toastEl.classList.remove('show'), 1600);
  };

  // ---------- カート（PC版の管理画面と同じ保存場所を使うので、中身は共通） ----------
  const CART_KEY = 'pos_cart_data';
  const loadCart = () => { try { return JSON.parse(localStorage.getItem(CART_KEY)) || []; } catch (e) { return []; } };
  const saveCart = (c) => { try { localStorage.setItem(CART_KEY, JSON.stringify(c)); } catch (e) {} };
  let cart = loadCart();
  const inCart = (id) => cart.some((i) => String(i.product_id) === String(id));

  // ---------- シート（商品詳細・カート） ----------
  let openSheetEl = null;
  const openSheet = (el) => {
    if (openSheetEl) openSheetEl.classList.remove('is-open');
    openSheetEl = el;
    el.classList.add('is-open');
    el.scrollTop = 0;
    if (!document.body.classList.contains('sheet-open')) {
      document.body.classList.add('sheet-open');
      history.pushState({ sheet: 1 }, '');   // スマホの「戻る」で閉じる
    }
  };
  const hideSheet = () => {
    if (openSheetEl) openSheetEl.classList.remove('is-open');
    openSheetEl = null;
    document.body.classList.remove('sheet-open');
  };
  const closeSheet = () => {
    if (!document.body.classList.contains('sheet-open')) return;
    hideSheet();
    if (history.state && history.state.sheet) history.back();
  };
  window.addEventListener('popstate', hideSheet);

  // ---------- 商品詳細 ----------
  const sheet = $('#sheet');
  const addBtn = $('#add-btn');
  let current = null;

  const refreshAddBtn = () => {
    if (!addBtn || !current) return;
    const added = inCart(current.id);
    addBtn.disabled = added;
    addBtn.textContent = added ? 'カートに入っています' : 'カートに入れる';
  };

  const openDetail = (card) => {
    const d = card.dataset;
    current = d;
    sheet.querySelector('.sheet-img').src = d.full || d.img;
    sheet.querySelector('.sheet-name').textContent = d.name;
    sheet.querySelector('.sheet-price').textContent = yen(d.price);
    refreshAddBtn();
    openSheet(sheet);
  };

  if (addBtn) addBtn.addEventListener('click', () => {
    if (!current || inCart(current.id)) return;
    cart.push({
      name: current.name,
      price: parseInt(current.price, 10) || 0,
      url: current.full || current.img,
      category: current.cat,
      product_id: current.id,
    });
    saveCart(cart);
    renderCart();
    refreshAddBtn();
    toast('カートに入れました');
    setTimeout(closeSheet, 350);
  });

  // ---------- カート画面 ----------
  const cartSheet = $('#cart');
  const cartList = $('#cart-list');
  const badge = $('#cart-badge');
  const nameInput = $('#buyer-name');
  const checkoutBtn = $('#checkout-btn');

  const updateCheckoutBtn = () => {
    if (checkoutBtn) checkoutBtn.disabled = !(cart.length && nameInput && nameInput.value.trim());
  };

  function renderCart() {
    if (badge) {
      badge.textContent = cart.length;
      badge.hidden = cart.length === 0;
    }
    $$('.card').forEach((c) => c.classList.toggle('in-cart', inCart(c.dataset.id)));
    if (!cartList) return;

    cartList.innerHTML = '';
    if (!cart.length) {
      const p = document.createElement('p');
      p.className = 'cart-empty';
      p.textContent = 'カートは空です';
      cartList.appendChild(p);
    }
    cart.forEach((item, i) => {
      const row = document.createElement('div');
      row.className = 'cart-item';
      const img = document.createElement('img');
      img.src = item.url; img.alt = ''; img.draggable = false;
      const name = document.createElement('span');
      name.className = 'cart-item-name'; name.textContent = item.name;
      const price = document.createElement('span');
      price.className = 'cart-item-price'; price.textContent = yen(item.price);
      const del = document.createElement('button');
      del.className = 'cart-item-del'; del.type = 'button'; del.textContent = '×';
      del.setAttribute('aria-label', '削除');
      del.addEventListener('click', () => { cart.splice(i, 1); saveCart(cart); renderCart(); });
      row.append(img, name, price, del);
      cartList.appendChild(row);
    });
    const total = cart.reduce((s, i) => s + (Number(i.price) || 0), 0);
    const totalEl = $('#cart-total');
    if (totalEl) totalEl.textContent = yen(total);
    const co = $('#cart-checkout');
    if (co) co.hidden = !cart.length;
    updateCheckoutBtn();
  }

  if (nameInput) nameInput.addEventListener('input', updateCheckoutBtn);

  const clearBtn = $('#clear-btn');
  if (clearBtn) clearBtn.addEventListener('click', () => {
    if (!confirm('カートを空にしますか？')) return;
    cart = []; saveCart(cart); renderCart();
  });

  if (checkoutBtn) checkoutBtn.addEventListener('click', async () => {
    const buyerName = nameInput.value.trim();
    const platformEl = document.querySelector('input[name="platform"]:checked');
    if (!buyerName || !cart.length || !platformEl) return;
    checkoutBtn.disabled = true;
    checkoutBtn.textContent = '送信中…';
    try {
      const tokenEl = document.querySelector('input[name="csrfmiddlewaretoken"]');
      const res = await fetch('/admin/record-sale/', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': tokenEl ? tokenEl.value : '' },
        body: JSON.stringify({ items: cart, buyer_name: buyerName, platform: platformEl.value }),
      });
      if (!res.ok) throw new Error('HTTP ' + res.status);
      const data = await res.json();
      cart = []; saveCart(cart);
      location.href = '/admin/order-receipt/' + data.order_number + '/';
    } catch (e) {
      alert('送信できませんでした。電波の良いところでもう一度お試しください。');
      checkoutBtn.textContent = 'お迎えする';
      updateCheckoutBtn();
    }
  });

  // ---------- タップ操作 ----------
  document.addEventListener('click', (e) => {
    const card = e.target.closest('.card');
    if (card && sheet) { openDetail(card); return; }
    if (e.target.closest('[data-open-cart]') && cartSheet) { renderCart(); openSheet(cartSheet); return; }
    if (e.target.closest('[data-close]')) closeSheet();
  });

  // ---------- 絞り込み（カテゴリ＋検索） ----------
  let cat = (document.querySelector('.tab.is-active') || {}).dataset?.cat || 'all';
  const searchEl = $('#search');
  const noHit = $('#no-hit');
  const applyFilter = () => {
    const q = (searchEl ? searchEl.value : '').trim().toLowerCase().split(/\s+/).filter(Boolean);
    let shown = 0;
    $$('.card').forEach((c) => {
      const okCat = cat === 'all' || c.dataset.cat === cat;
      const name = c.dataset.name.toLowerCase();
      const okQ = q.every((w) => name.includes(w));
      c.hidden = !(okCat && okQ);
      if (!c.hidden) shown++;
    });
    if (noHit) noHit.hidden = shown > 0 || !$$('.card').length;
  };
  $$('.tab').forEach((t) => t.addEventListener('click', () => {
    $$('.tab').forEach((x) => x.classList.toggle('is-active', x === t));
    cat = t.dataset.cat;
    applyFilter();
    window.scrollTo({ top: 0 });
  }));
  if (searchEl) searchEl.addEventListener('input', applyFilter);

  // 他のタブ（PC版など）でカートが変わったら反映
  window.addEventListener('storage', (e) => { if (e.key === CART_KEY) { cart = loadCart(); renderCart(); } });
  // 戻るボタンでページが復元されたときも最新のカートに
  window.addEventListener('pageshow', () => { cart = loadCart(); renderCart(); });

  renderCart();
  applyFilter();

  // ---------- 「ホーム画面に追加」案内 ----------
  const banner = $('#install');
  if (banner) {
    const ua = navigator.userAgent;
    const isIOS = /iPhone|iPad|iPod/.test(ua) || (/Macintosh/.test(ua) && navigator.maxTouchPoints > 1);
    const standalone = matchMedia('(display-mode: standalone)').matches || navigator.standalone === true;
    let closed = false;
    try { closed = localStorage.getItem('kw_install_closed') === '1'; } catch (e) {}
    const text = $('#install-text');
    const btn = $('#install-btn');
    let deferred = null;

    if (!standalone && !closed) {
      if (isIOS) {
        text.textContent = 'Safariの共有ボタン →「ホーム画面に追加」でアプリとして使えます';
        banner.hidden = false;
      }
      window.addEventListener('beforeinstallprompt', (e) => {
        e.preventDefault();
        deferred = e;
        btn.hidden = false;
        banner.hidden = false;
      });
    }
    btn.addEventListener('click', async () => {
      if (!deferred) return;
      deferred.prompt();
      await deferred.userChoice;
      deferred = null;
      banner.hidden = true;
    });
    $('#install-close').addEventListener('click', () => {
      banner.hidden = true;
      try { localStorage.setItem('kw_install_closed', '1'); } catch (e) {}
    });
  }

  // ---------- PWA ----------
  if ('serviceWorker' in navigator) {
    navigator.serviceWorker.register('/sw.js').catch(() => {});
  }
})();
