from datetime import timedelta

from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.utils import timezone

from config.storage import get_optimized_url
from .models import Product
from .readings import load_dictionary, resolve, split_name, sync_new_names


# 登録から何日以内の商品に「NEW」を付けるか
NEW_DAYS = 7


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

    # 新しいキャラ・作品は辞書に「未確認」で自動追加（管理画面で読みを直せる）
    try:
        sync_new_names()
        dictionary = load_dictionary()
    except Exception:
        dictionary = {}

    new_since = timezone.now() - timedelta(days=NEW_DAYS)
    products = []
    for p in Product.objects.filter(category__in=allowed, is_archived=False).order_by('-created_at'):
        if not p.image_url:
            continue
        raw_char, raw_work = split_name(p.name)
        char, char_kana = resolve('char', raw_char, dictionary)
        work, work_kana = resolve('work', raw_work, dictionary)
        products.append({
            'id': p.id,
            'char': char,
            'work': work,
            'char_kana': char_kana,
            'work_kana': work_kana,
            'name': p.name,
            'price': p.price,
            'price_label': f'¥{p.price:,}',
            'category': p.category,
            'is_new': p.created_at >= new_since,
            'thumb': get_optimized_url(p.image_url, 'w-400,f-auto,q-auto'),
            'full': get_optimized_url(p.image_url, 'w-1080,f-auto,q-auto'),
        })

    return render(request, 'app/product_list.html', {
        'products': products,
        'tabs': tabs,
        'is_admin': is_admin,
    })
