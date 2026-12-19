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

  // 詳細を開いたときに一覧に並んでいる商品（カテゴリ・キャラ・作品で絞った後）を左右で送れる
  let detailList = [];
  let detailIdx = 0;
  const prevBtn = $('#prev-btn');
  const nextBtn = $('#next-btn');
  const counter = $('#sheet-counter');

  const preload = (card) => { if (card) { const i = new Image(); i.src = card.dataset.full || card.dataset.img; } };

  const showDetail = (idx) => {
    const card = detailList[idx];
    if (!card) return;
    detailIdx = idx;
    const d = card.dataset;
    current = d;
    sheet.querySelector('.sheet-img').src = d.full || d.img;
    sheet.querySelector('.sheet-name').textContent = d.name;
    sheet.querySelector('.sheet-price').textContent = yen(d.price);
    const many = detailList.length > 1;
    if (prevBtn) prevBtn.hidden = !many || idx === 0;
    if (nextBtn) nextBtn.hidden = !many || idx === detailList.length - 1;
    if (counter) { counter.hidden = !many; counter.textContent = (idx + 1) + ' / ' + detailList.length; }
    refreshAddBtn();
    preload(detailList[idx + 1]);
    preload(detailList[idx - 1]);
  };

  const openDetail = (card) => {
    detailList = Array.from($$('#grid .card')).filter((c) => !c.hidden);
    const idx = detailList.indexOf(card);
    showDetail(idx < 0 ? 0 : idx);
    openSheet(sheet);
  };

  const step = (dir) => {
    const idx = detailIdx + dir;
    if (idx < 0 || idx >= detailList.length) return;
    showDetail(idx);
    sheet.scrollTop = 0;
  };
  if (prevBtn) prevBtn.addEventListener('click', (e) => { e.stopPropagation(); step(-1); });
  if (nextBtn) nextBtn.addEventListener('click', (e) => { e.stopPropagation(); step(1); });

  // 画像を左右にスワイプしても送れる
  const media = $('#sheet-media');
  if (media) {
    let sx = 0, sy = 0, tracking = false;
    media.addEventListener('touchstart', (e) => {
      const t = e.touches[0]; sx = t.clientX; sy = t.clientY; tracking = true;
    }, { passive: true });
    media.addEventListener('touchend', (e) => {
      if (!tracking) return;
      tracking = false;
      const t = e.changedTouches[0];
      const dx = t.clientX - sx, dy = t.clientY - sy;
      if (Math.abs(dx) > 50 && Math.abs(dx) > Math.abs(dy) * 1.5) step(dx < 0 ? 1 : -1);
    }, { passive: true });
  }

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
    const tile = e.target.closest('.tile');
    if (tile) { location.hash = tile.dataset.mode + '/' + encodeURIComponent(tile.dataset.key); return; }
    if (e.target.closest('[data-open-cart]') && cartSheet) { renderCart(); openSheet(cartSheet); return; }
    if (e.target.closest('[data-open-guide]')) { const g = $('#guide'); if (g) openSheet(g); return; }
    if (e.target.closest('[data-close]')) closeSheet();
  });

  // ---------- 画面の切り替え（ホーム／キャラ別／作品別） ----------
  // URLの # で切り替えるので、スマホの「戻る」でひとつ前の画面に戻れる
  //   #home … 全商品   #char … キャラ一覧   #char/名前 … そのキャラの商品
  //   #work … 作品一覧 #work/名前 … その作品の商品
  const grid = $('#grid');
  const tileGrid = $('#tile-grid');
  const listHead = $('#list-head');
  const subhead = $('#subhead');
  const noHit = $('#no-hit');
  const cards = Array.from($$('.card'));
  let cat = (document.querySelector('.tab.is-active') || { dataset: {} }).dataset.cat || 'all';
  let sortMode = 'count';
  const scrollMemo = {};
  let lastHash = null;

  // 五十音の行（あ・か・さ…）
  const ROWS = [['あ', 'ぁ', 'お'], ['か', 'か', 'ご'], ['さ', 'さ', 'ぞ'], ['た', 'た', 'ど'], ['な', 'な', 'の'],
    ['は', 'は', 'ぽ'], ['ま', 'ま', 'も'], ['や', 'ゃ', 'よ'], ['ら', 'ら', 'ろ'], ['わ', 'ゎ', 'ゖ']];
  const ROWS_RE = /^[ぁ-ゖ]/;
  const kanaRow = (kana) => {
    const ch = kana.charAt(0);
    if (ch === 'ゔ') return 'あ';
    for (const [label, from, to] of ROWS) if (ch >= from && ch <= to) return label;
    return '英数字・その他';
  };

  const parseHash = () => {
    const h = decodeURIComponent(location.hash.slice(1));
    const i = h.indexOf('/');
    const mode = i < 0 ? h : h.slice(0, i);
    return {
      mode: ['char', 'work'].includes(mode) ? mode : 'home',
      key: i < 0 ? '' : h.slice(i + 1),
    };
  };

  const render = () => {
    const { mode, key } = parseHash();
    const inCat = cards.filter((c) => cat === 'all' || c.dataset.cat === cat);

    // 下のナビの選択状態
    $$('[data-nav]').forEach((a) => a.classList.toggle('is-active', a.dataset.nav === mode));

    if (mode !== 'home' && !key) {
      // ---- キャラ一覧・作品一覧（タイル）----
      const groups = new Map();
      inCat.forEach((c) => {
        const k = c.dataset[mode];
        if (!groups.has(k)) groups.set(k, { name: k, kana: c.dataset[mode + 'Kana'] || k, count: 0, img: c.dataset.img, hasNew: false });
        const g = groups.get(k);
        g.count++;
        if (c.dataset.new === '1') g.hasNew = true;
      });
      const list = Array.from(groups.values());
      const byKana = (a, b) => {
        // ひらがなで始まる名前を先に、英数字などは最後に
        const ra = ROWS_RE.test(a.kana) ? 0 : 1, rb = ROWS_RE.test(b.kana) ? 0 : 1;
        if (ra !== rb) return ra - rb;
        return a.kana < b.kana ? -1 : a.kana > b.kana ? 1 : 0;
      };
      if (sortMode === 'count') list.sort((a, b) => b.count - a.count || byKana(a, b));
      else list.sort(byKana);

      tileGrid.innerHTML = '';
      let lastRow = null;
      list.forEach((g) => {
        if (sortMode === 'name') {
          // 名前順のときは「あ」「か」「さ」…の見出しを入れる
          const row = kanaRow(g.kana);
          if (row !== lastRow) {
            const h = document.createElement('p');
            h.className = 'tile-row';
            h.textContent = row;
            tileGrid.appendChild(h);
            lastRow = row;
          }
        }
        const t = document.createElement('button');
        t.type = 'button';
        t.className = 'tile';
        t.dataset.mode = mode;
        t.dataset.key = g.name;
        const img = document.createElement('img');
        img.src = g.img; img.alt = ''; img.loading = 'lazy'; img.draggable = false;
        const name = document.createElement('span');
        name.className = 'tile-name'; name.textContent = g.name;
        const count = document.createElement('span');
        count.className = 'tile-count'; count.textContent = g.count;
        t.append(img, name, count);
        if (g.hasNew) {
          // 新しく登録された商品があるキャラ・作品に「NEW」のスタンプ
          const stamp = document.createElement('span');
          stamp.className = 'new-stamp'; stamp.textContent = 'NEW';
          t.appendChild(stamp);
        }
        tileGrid.appendChild(t);
      });

      $('#list-title').textContent = (mode === 'char' ? 'キャラ一覧 ' : '作品一覧 ') + list.length + (mode === 'char' ? '人' : '作品');
      listHead.hidden = false;
      subhead.hidden = true;
      tileGrid.hidden = false;
      grid.hidden = true;
      noHit.hidden = list.length > 0;
      return;
    }

    // ---- 商品の一覧（全商品／選んだキャラ・作品）----
    let shown = 0;
    cards.forEach((c) => {
      const ok = (cat === 'all' || c.dataset.cat === cat) && (mode === 'home' || c.dataset[mode] === key);
      c.hidden = !ok;
      if (ok) shown++;
    });
    if (mode === 'home') {
      subhead.hidden = true;
    } else {
      $('#subhead-title').textContent = key;
      $('#subhead-count').textContent = shown + '点';
      subhead.hidden = false;
    }
    listHead.hidden = true;
    tileGrid.hidden = true;
    grid.hidden = false;
    noHit.hidden = shown > 0;
  };

  // 画面が変わるとき：今のスクロール位置を覚えておき、戻ってきたら元の位置に
  const route = () => {
    if (lastHash !== null) scrollMemo[lastHash] = window.scrollY;
    lastHash = location.hash || '#home';
    render();
    window.scrollTo(0, scrollMemo[lastHash] || 0);
  };
  window.addEventListener('hashchange', route);

  $$('.tab').forEach((t) => t.addEventListener('click', () => {
    $$('.tab').forEach((x) => x.classList.toggle('is-active', x === t));
    cat = t.dataset.cat;
    render();
    window.scrollTo(0, 0);
  }));
  $$('.sort-btn').forEach((b) => b.addEventListener('click', () => {
    $$('.sort-btn').forEach((x) => x.classList.toggle('is-active', x === b));
    sortMode = b.dataset.sort;
    render();
    window.scrollTo(0, 0);
  }));
  const backBtn = $('#back-btn');
  if (backBtn) backBtn.addEventListener('click', () => {
    const { mode } = parseHash();
    if (history.length > 1 && lastHashFromList) history.back();
    else location.hash = mode;
  });
  // キャラ一覧→キャラを選んだときは「戻る」で履歴を戻る（スクロール位置も戻る）
  let lastHashFromList = false;
  window.addEventListener('hashchange', (e) => {
    const prev = new URL(e.oldURL).hash;
    lastHashFromList = /^#(char|work)$/.test(prev);
  });

  // 他のタブ（PC版など）でカートが変わったら反映
  window.addEventListener('storage', (e) => { if (e.key === CART_KEY) { cart = loadCart(); renderCart(); } });
  // 戻るボタンでページが復元されたときも最新のカートに
  window.addEventListener('pageshow', () => { cart = loadCart(); renderCart(); });

  renderCart();
  route();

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
