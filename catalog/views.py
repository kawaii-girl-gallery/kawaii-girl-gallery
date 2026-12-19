import re
from datetime import timedelta

from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.utils import timezone

from config.storage import get_optimized_url
from .models import Product


_kakasi = None
_reading_cache = {}


def _reading(text):
    """名前順に並べるための読み（ひらがな）。漢字も読みに直す（初音ミク → はつねみく）"""
    global _kakasi
    if text in _reading_cache:
        return _reading_cache[text]
    try:
        if _kakasi is None:
            import pykakasi
            _kakasi = pykakasi.kakasi()
        r = ''.join(x['hira'] for x in _kakasi.convert(text))
    except Exception:
        r = text
    _reading_cache[text] = r
    return r


def _split_name(name):
    """商品名からキャラ名・作品名を取り出す（管理画面のキャラ・作品ボタンと同じルール）"""
    from .admin import name_parts_until_stop
    parts = re.split(r'[ _　]', name)
    char = re.sub(r'【.*?】', '', parts[0]).strip() if parts else ''
    if not char and len(parts) > 1:
        char = re.sub(r'【.*?】', '', parts[1]).strip()
    work = ' '.join(name_parts_until_stop(parts[1:])).strip() if len(parts) > 1 else ''
    return char or '不明', work or '単体作品'


def _is_full_admin(user):
    return user.is_superuser or user.username == 'kawaii-girlgallery'


def _archive_expired():
    """掲載期限切れの商品を保管庫へ（管理画面の商品一覧と同じ処理）"""
    now = timezone.localtime(timezone.now())
    for p in Product.objects.filter(is_archived=False).exclude(duration_days=0):
        deadline = timezone.localtime(p.created_at) + timedelta(days=p.duration_days)
        deadline = deadline.replace(hour=23, minute=59, second=59)
        if now > deadline:
            p.is_archived = True
            p.save(update_fields=['is_archived'])


@login_required
def app_home(request):
    """スマホ・タブレット用のアプリ画面（/app/）"""
    _archive_expired()

    user = request.user
    is_admin = _is_full_admin(user)

    # アカウントごとに見られる種別だけ出す（管理画面と同じルール）
    tabs = []
    if is_admin or user.has_perm('catalog.view_show_productlist_a4'):
        tabs.append(('A4', 'A4ポスター'))
    if is_admin or user.has_perm('catalog.view_show_productlist_tcg'):
        tabs.append(('TCG', 'トレカ'))
    allowed = [code for code, _ in tabs]

    products = []
    for p in Product.objects.filter(category__in=allowed, is_archived=False).order_by('-created_at'):
        if not p.image_url:
            continue
        char, work = _split_name(p.name)
        products.append({
            'id': p.id,
            'char': char,
            'work': work,
            'char_kana': _reading(char),
            'work_kana': _reading(work),
            'name': p.name,
            'price': p.price,
            'price_label': f'¥{p.price:,}',
            'category': p.category,
            'thumb': get_optimized_url(p.image_url, 'w-400,f-auto,q-auto'),
            'full': p.optimized_image_url,
        })

    return render(request, 'app/product_list.html', {
        'products': products,
        'tabs': tabs,
        'is_admin': is_admin,
    })
