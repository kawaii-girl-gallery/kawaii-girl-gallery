(function () {
  // ---------- 商品詳細シート ----------
  const sheet = document.getElementById('sheet');
  if (sheet) {
    const img = sheet.querySelector('.sheet-img');
    const name = sheet.querySelector('.sheet-name');
    const price = sheet.querySelector('.sheet-price');
    const form = sheet.querySelector('form');

    const open = (card) => {
      const d = card.dataset;
      img.src = d.full || d.img;
      img.alt = d.name;
      name.textContent = d.name;
      price.textContent = d.price;
      if (form && d.cartUrl) form.action = d.cartUrl;
      document.body.classList.add('sheet-open');
      history.pushState({ sheet: 1 }, '');   // スマホの「戻る」でシートを閉じる
    };
    const close = () => {
      if (!document.body.classList.contains('sheet-open')) return;
      document.body.classList.remove('sheet-open');
      if (history.state && history.state.sheet) history.back();
    };

    document.addEventListener('click', (e) => {
      const card = e.target.closest('.card');
      if (card) { open(card); return; }
      if (e.target.closest('[data-close]')) close();
    });
    window.addEventListener('popstate', () => document.body.classList.remove('sheet-open'));
  }

  // ---------- カテゴリ切り替え ----------
  const tabs = document.querySelectorAll('.tab');
  tabs.forEach((t) => t.addEventListener('click', () => {
    tabs.forEach((x) => x.classList.toggle('is-active', x === t));
    const cat = t.dataset.cat;
    document.querySelectorAll('.card').forEach((c) => {
      c.hidden = cat !== 'all' && c.dataset.cat !== cat;
    });
    window.scrollTo({ top: 0 });
  }));

  // ---------- 「ホーム画面に追加」案内 ----------
  const banner = document.getElementById('install');
  if (banner) {
    const ua = navigator.userAgent;
    const isIOS = /iPhone|iPad|iPod/.test(ua) || (/Macintosh/.test(ua) && navigator.maxTouchPoints > 1);
    const standalone = matchMedia('(display-mode: standalone)').matches || navigator.standalone === true;
    let closed = false;
    try { closed = localStorage.getItem('kw_install_closed') === '1'; } catch (e) {}
    const text = document.getElementById('install-text');
    const btn = document.getElementById('install-btn');
    let deferred = null;

    if (!standalone && !closed) {
      if (isIOS) {
        // iPhone・iPadはボタンでの追加ができないので手順を案内
        text.textContent = 'Safariの共有ボタン →「ホーム画面に追加」でアプリとして使えます';
        banner.hidden = false;
      }
      // Android（Chrome）は「追加」ボタン1つでインストールできる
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
    document.getElementById('install-close').addEventListener('click', () => {
      banner.hidden = true;
      try { localStorage.setItem('kw_install_closed', '1'); } catch (e) {}
    });
  }

  // ---------- PWA ----------
  if ('serviceWorker' in navigator) {
    navigator.serviceWorker.register('/sw.js').catch(() => {});
  }
})();
