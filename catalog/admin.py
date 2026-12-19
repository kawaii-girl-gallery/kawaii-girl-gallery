import os
import json
import random
import re
from datetime import datetime
from django.contrib import admin, messages
from django.urls import path
from django.shortcuts import render, redirect
from django import forms
from django.http import JsonResponse
from django.utils import timezone
from django.db.models import Sum, Count
from django.utils.html import format_html
from django.utils.safestring import mark_safe
from django.apps import apps
from django.template.loader import render_to_string
from .models import Product, Show_ProductList_A4, Z_Archive_A4, Show_ProductList_TCG, Z_Archive_TCG, Sale, OrderManagement, NameReading

# ✨ 共通CSS定義
COMMON_STYLE = """
<style>
    @import url('https://fonts.googleapis.com/css2?family=Rounded+Mplus+1c:wght@700;900&display=swap');
    body, #header, #content, #nav-sidebar, h1, h2, h3, .module caption { font-family: 'Rounded Mplus 1c', sans-serif !important; }
    
    .messagelist { background: none !important; border: none !important; box-shadow: none !important; padding: 0 !important; margin: 0 !important; }
    .messagelist li { background: none !important; border: none !important; padding: 0 !important; color: transparent !important; margin-bottom: 0 !important; }
    .messagelist li > div { color: initial !important; }

    #header { background: #1a1c23 !important; padding: 15px 25px !important; border-bottom: 4px solid transparent !important; border-image: linear-gradient(to right, #ff4d94, #2684ff, #f0ad4e) 1 !important; position: sticky !important; top: 0 !important; z-index: 1000 !important; }
    #branding h1 { font-size: 28px !important; font-weight: 900 !important; display: flex !important; align-items: center !important; gap: 12px !important; background: linear-gradient(to right, #ff69b4, #2684ff, #f0ad4e) !important; -webkit-background-clip: text !important; -webkit-text-fill-color: transparent !important; }
    #branding h1::before { content: '💕'; -webkit-text-fill-color: initial !important; font-size: 26px; }
    #branding h1 a { color: inherit !important; text-decoration: none !important; }
    
    .app-catalog_pedia caption, .app-catalog_pedia h2, .pedia-mode h2, .pedia-mode caption { background: #6f42c1 !important; color: #fff !important; }
    .app-catalog_a4 caption, .app-catalog_a4 h2 { background: #ff4d94 !important; color: #fff !important; }
    .app-catalog_tcg caption, .app-catalog_tcg h2 { background: #2684ff !important; color: #fff !important; }
    .app-catalog_admin_custom caption, .app-catalog_admin_custom h2, .admin-custom-mode h2, .admin-custom-mode caption, .admin-custom-mode .period-title { background: #f0ad4e !important; color: #fff !important; }

    .home-tile-bg {
        position: fixed; top: 0; left: 0; width: 100vw; height: 100vh;
        display: grid; 
        grid-template-columns: repeat(auto-fill, minmax(110px, 1fr));
        gap: 0px; padding: 0; z-index: 0; opacity: 0.22; pointer-events: none; overflow: hidden; filter: blur(0.5px);
    }
    .home-tile-bg img { width: 100%; height: 160px; object-fit: cover; border-radius: 0px; }
    #container { height: auto !important; overflow: visible !important; }
    .results { overflow: visible !important; }
    #content { position: relative; z-index: 1; background: rgba(18, 18, 18, 0.85) !important; margin: 20px; border-radius: 15px; box-shadow: 0 10px 30px rgba(0,0,0,0.5); }
    #content-main { padding: 0 !important; }
    .changelist-form-container { padding: 0 !important; }
    #changelist.module { padding: 0 !important; margin: 0 !important; border: none !important; }
    #changelist-form { padding: 0 !important; }
    #content-main > * { padding-left: 0 !important; padding-right: 0 !important; }
    #changelist { margin: 0 !important; }
    .dashboard #content { background: rgba(18, 18, 18, 0.7) !important; }
    #header #user-tools a:not([href*="logout"]) { display: none !important; }
    #header #user-tools .divider { display: none !important; }
    #header #user-tools { font-size: 0 !important; }
    #header #user-tools strong, #header #user-tools form, #header #user-tools a[href*="logout"] { font-size: 13px !important; }
    #nav-sidebar .module caption a, #content-main .module caption a.section { pointer-events: none !important; cursor: default !important; text-decoration: none !important; color: inherit !important; }
    .breadcrumbs a:not([href="/admin/"]) { pointer-events: none !important; cursor: default !important; text-decoration: none !important; color: #aaa !important; }
    .breadcrumbs a:not([href="/admin/"]) { pointer-events: none !important; cursor: default !important; text-decoration: none !important; color: #ccc !important; }
    .breadcrumbs { position: sticky !important; top: 75px !important; z-index: 999 !important; background: #1a1c23 !important; }
    .breadcrumbs { background: #1a1c23 !important; color: #ccc !important; }
    .breadcrumbs a { color: #aaa !important; }
</style>
<script>
    if (location.pathname.includes('character-pedia')) {{
        document.body.classList.add('app-catalog_pedia');
    }}
</script>
<style>
</style>
"""

# ======================================================================
# 商品名のルール： 「キャラ名 作品名 管理番号」
#   ファイル名例: 鹿野千夏 アオのハコ A4 ファンアート miku003506
#   → 商品名  : 鹿野千夏 アオのハコ miku003506
#   ・管理番号 … 末尾の「英字＋数字2桁以上」（G075650 / miku003506 / miku12 など）
#   ・STOP_WORDS を含む語が出たら、そこから後ろ（管理番号の前まで）は商品名に入れない
# ======================================================================
ID_RE = re.compile(r'^[A-Za-z]+\d{2,}$')
ID_TAIL_RE = re.compile(r'([A-Za-z]+\d{2,})(?:_easel)?$', re.IGNORECASE)
STOP_WORDS = ('同人', 'A4', 'ファンアート', 'ポスター')


def is_stop_word(part):
    """商品名から外す語（同人・A4・ファンアート・ポスター など）ならTrue"""
    return any(w in part for w in STOP_WORDS)


def name_parts_until_stop(parts):
    """キャラ名・作品名の部分だけを取り出す（STOP_WORDS か 管理番号 が出たら終了）"""
    out = []
    for part in parts:
        if not part:
            continue
        if is_stop_word(part) or ID_RE.match(part):
            break
        out.append(part)
    return out


class MultipleFileInput(forms.FileInput):
    allow_multiple_selected = True

class MultipleFileField(forms.ImageField):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault("widget", MultipleFileInput(attrs={'multiple': True}))
        super().__init__(*args, **kwargs)
    def clean(self, data, initial=None):
        single_file_clean = super().clean
        if isinstance(data, (list, tuple)):
            result = [single_file_clean(d, initial) for d in data]
        else:
            result = single_file_clean(data, initial)
        return result

class BulkUploadForm(forms.Form):
    category = forms.ChoiceField(choices=[('A4', 'A4サイズポスター'), ('TCG', 'トレーディングカード')], label='種別')
    price = forms.IntegerField(label='一括設定金額', initial=500)
    duration_days = forms.DateField(
        label='掲載終了日',
        widget=forms.TextInput(attrs={'id': 'id_duration_days', 'placeholder': '日付を選択...', 'readonly': 'readonly'}),
        required=False,
    )
    add_watermark = forms.BooleanField(label='SAMPLEの透かしを追加', required=False, initial=True)
    images = MultipleFileField(label='画像ファイル選択')

class BaseProductAdmin(admin.ModelAdmin):
    list_display = ('display_name_jp', 'display_image_jp', 'display_price_jp', 'display_timer_jp')
    list_display_links = None 
    search_fields = ('name',)
    actions = ['move_to_archive', 'restore_from_archive']

    def _is_full_admin(self, request):
        return request.user.is_superuser or request.user.username == 'kawaii-girlgallery'

    def has_change_permission(self, request, obj=None):
        return self._is_full_admin(request) or super().has_change_permission(request, obj)

    def has_add_permission(self, request):
        return request.user.is_superuser or request.user.username == 'kawaii-girlgallery'

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser or request.user.username == 'kawaii-girlgallery'

    def has_view_permission(self, request, obj=None):
        return self._is_full_admin(request) or super().has_view_permission(request, obj)

    def get_actions(self, request):
        actions = super().get_actions(request)
        if 'delete_selected' in actions:
            actions['delete_selected'] = (actions['delete_selected'][0], actions['delete_selected'][1], "✅ 選択した商品を削除")
        if not self.has_change_permission(request): return {} 
        is_archive_page = 'Archive' in self.__class__.__name__
        if is_archive_page:
            if 'move_to_archive' in actions: del actions['move_to_archive']
        else:
            if 'restore_from_archive' in actions: del actions['restore_from_archive']
        return actions

    def get_urls(self):
        return [
            path('bulk-upload/', self.admin_site.admin_view(self.bulk_upload), name='bulk_upload'),
            path('bulk-upload-single/', self.admin_site.admin_view(self.bulk_upload_single), name='bulk_upload_single'),
        ] + super().get_urls()

    def bulk_upload_single(self, request):
        """1枚ずつAjaxでアップロードするエンドポイント"""
        if not (request.user.is_superuser or request.user.username == 'kawaii-girlgallery'):
            return JsonResponse({'status': 'error', 'message': '権限がありません'}, status=403)
        if request.method != 'POST':
            return JsonResponse({'status': 'error'}, status=405)
        try:
            import re as re_mod
            from django.utils import timezone as tz
            cat = request.POST.get('category', 'A4')
            pr = int(request.POST.get('price', 88))
            add_watermark = request.POST.get('add_watermark', 'true') == 'true'
            duration_str = request.POST.get('duration_days', '')
            if duration_str:
                from datetime import date
                end_date = date.fromisoformat(duration_str)
                # JSの計算 (created_at + duration_days日 の23:59:59) と整合させる
                duration_days = max(1, (end_date - tz.localdate()).days)
            else:
                duration_days = 6
            f = request.FILES.get('image')
            if not f:
                return JsonResponse({'status': 'error', 'message': 'ファイルがありません'}, status=400)
            raw_name = os.path.splitext(f.name)[0]
            id_match = ID_TAIL_RE.search(raw_name)
            id_number = id_match.group(1) if id_match else None
            base_name = raw_name[:id_match.start()] if id_match else raw_name
            parts = re_mod.split(r'[ _　]', base_name)
            # キャラ名・作品名だけ残し、「A4 ファンアート」「同人」などは外す
            name_parts = name_parts_until_stop(parts)
            if id_number: name_parts.append(id_number)
            product_name = ' '.join(name_parts)
            product = Product(name=product_name, category=cat, price=pr, image=f, duration_days=duration_days)
            product.save(add_watermark=add_watermark)
            return JsonResponse({'status': 'success', 'name': product_name})
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)}, status=500)

    def bulk_upload(self, request):
        if not (request.user.is_superuser or request.user.username == 'kawaii-girlgallery'): return redirect('..')
        return render(request, 'admin/catalog/bulk_upload.html', {
            **self.admin_site.each_context(request),
            'form': BulkUploadForm(initial={'category': 'A4' if 'a4' in request.path else 'TCG', 'add_watermark': True}),
            'title': '一括アップロード'
        })

    def display_name_jp(self, obj):
        import re as re_mod
        parts = obj.name.split(' ')
        if len(parts) >= 2:
            last = parts[-1]
            if ID_RE.match(last):
                middle = '<br>'.join(parts[1:-1]) if len(parts) > 2 else (parts[1] if len(parts) > 1 else '')
                return format_html(
                    '<div style="font-weight:800; text-align:center; line-height:1.8;">{}<br>{}<br><span style="color:#aaa;font-size:12px;">{}</span></div>',
                    parts[0], mark_safe(middle), last
                )
        return format_html('<div style="font-weight:800; text-align:center;">{}</div>', obj.name)
    display_name_jp.short_description = '商品名'
    def display_image_jp(self, obj):
        if not obj.image_url: return "なし"
        return format_html('<div class="cell-center" oncontextmenu="return false;"><img src="{}" style="max-height:150px;max-width:150px;border:3px solid #444; border-radius:10px; user-select:none; -webkit-user-drag:none; pointer-events:none;" draggable="false" loading="lazy"></div>', obj.thumb_url)
    display_image_jp.short_description = '画像'
    def display_price_jp(self, obj): return format_html('<div class="cell-center" style="font-weight: 900; color: #00ffcc;">¥{}</div>', obj.price)
    display_price_jp.short_description = '価格'
    def display_timer_jp(self, obj): return format_html('<div class="cell-center"><div class="timer-display" data-date="{}" data-duration="{}" style="font-weight: 800;">⏳ ...</div></div>', obj.created_at.isoformat(), obj.duration_days)
    display_timer_jp.short_description = '掲載期限'

    def changelist_view(self, request, extra_context=None):
        # 期限切れ商品を自動アーカイブ
        from django.utils import timezone as tz
        now = tz.localtime(tz.now())
        expired = Product.objects.filter(is_archived=False).exclude(duration_days=0)
        for p in expired:
            deadline = tz.localtime(p.created_at) + __import__('datetime').timedelta(days=p.duration_days)
            deadline = deadline.replace(hour=23, minute=59, second=59)
            if now > deadline:
                p.is_archived = True
                p.save(update_fields=['is_archived'])

        extra_context = extra_context or {}
        is_archive = 'Archive' in self.__class__.__name__
        app_config = apps.get_app_config('catalog')
        if "a4" in self.__class__.__name__.lower():
            cat_filter = 'A4'
            app_config.verbose_name = "A4サイズポスター"
        else:
            cat_filter = 'TCG'
            app_config.verbose_name = "トレーディングカード"
        extra_context['title'] = "保管庫" if is_archive else "商品一覧"
        
        cl = self.get_changelist_instance(request)
        from django.contrib.admin.templatetags.admin_list import pagination as pagination_tag
        pag_context = pagination_tag(cl)
        pagination_html = format_html('<div class="top-paginator">{}</div>', render_to_string('admin/pagination.html', pag_context))
        
        char_counts, work_counts = {}, {}
        full_qs = Product.objects.filter(category=cat_filter, is_archived=is_archive)
        
        for p in full_qs:
            parts = re.split(r'[ _　]', p.name)
            # 【】を含むものは除去、G数字も除去
            char_name = parts[0] if parts else "不明"
            char_name = re.sub(r'【.*?】', '', char_name).strip()
            if not char_name:
                char_name = re.sub(r'【.*?】', '', parts[1]).strip() if len(parts) > 1 else "不明"
            if char_name:
                char_counts[char_name] = char_counts.get(char_name, 0) + 1
            
            if len(parts) > 1:
                work_parts = name_parts_until_stop(parts[1:])  # 同人・A4・管理番号などで終了
                work_name = " ".join(work_parts).strip() if work_parts else "単体作品"
                if work_name:
                    work_counts[work_name] = work_counts.get(work_name, 0) + 1
        
        current_query = request.GET.get('q')
        back_btn_html = f'<a href="." style="text-decoration:none; margin-left:10px;"><div style="background:#ff4444; border:2px solid #ff6666; padding:4px 15px; border-radius:20px; color:#fff; font-size:12px; font-weight:900; display:inline-block;">⬅ 戻る</div></a>' if current_query else ""

        def make_btns(data, color, panel_id):
            sorted_data = sorted(data.items(), key=lambda x: x[0])
            return "".join([format_html(
                '<a href="?q={}" onclick="closePanel(\'{}\');" style="text-decoration:none; display:inline-block; margin-bottom:6px;"><div style="background:#222; border:2px solid {}; padding:4px 10px; border-radius:20px; color:#fff; font-size:11px; font-weight:800;">{} <span style="color:#00ffcc;">({})</span></div></a>',
                n, panel_id, "#00ffcc" if current_query == n else color, n, c
            ) for n, c in sorted_data])

        char_btns = make_btns(char_counts, "#ff69b4", "char-panel")
        work_btns = make_btns(work_counts, "#007bff", "work-panel")

        is_admin_flag = 'true' if (request.user.is_superuser or request.user.username == 'kawaii-girlgallery') else 'false'

        # アコーディオンパネルHTML + CSS + JS
        accordion_html = mark_safe(f'''
<style>
    /* アコーディオンタブ */
    .qs-tab-wrap {{
        position: fixed;
        right: 0;
        top: 50%;
        transform: translateY(-50%);
        display: flex;
        flex-direction: column;
        gap: 8px;
        z-index: 3000;
    }}
    .qs-tab {{
        writing-mode: vertical-rl;
        text-orientation: mixed;
        padding: 16px 8px;
        border-radius: 10px 0 0 10px;
        font-size: 12px;
        font-weight: 900;
        cursor: pointer;
        color: #fff;
        user-select: none;
        letter-spacing: 1px;
        border: 2px solid transparent;
        border-right: none;
        transition: opacity 0.2s;
    }}
    .qs-tab:hover {{ opacity: 0.85; }}
    .qs-tab-char {{ background: #ff69b4; border-color: #ff69b4; }}
    .qs-tab-work {{ background: #007bff; border-color: #007bff; }}

    /* パネル本体 */
    .qs-panel {{
        position: fixed;
        right: -420px;
        top: 0;
        width: 400px;
        height: 100vh;
        background: #111;
        z-index: 2999;
        display: flex;
        flex-direction: column;
        transition: right 0.3s ease;
        box-shadow: -4px 0 20px rgba(0,0,0,0.7);
    }}
    .qs-panel.open {{ right: 0; }}
    .qs-panel-header {{
        display: flex;
        align-items: center;
        justify-content: space-between;
        padding: 16px;
        border-bottom: 2px solid #333;
        flex-shrink: 0;
    }}
    .qs-panel-title {{
        font-size: 15px;
        font-weight: 900;
        display: flex;
        align-items: center;
        gap: 8px;
    }}
    .qs-panel-close {{
        background: #222;
        border: 1px solid #444;
        border-radius: 50%;
        width: 28px;
        height: 28px;
        display: flex;
        align-items: center;
        justify-content: center;
        cursor: pointer;
        color: #aaa;
        font-size: 14px;
        font-weight: 900;
    }}
    .qs-panel-close:hover {{ background: #333; color: #fff; }}
    .qs-panel-body {{
        flex: 1;
        overflow-y: auto;
        padding: 14px;
        display: flex;
        flex-wrap: wrap;
        gap: 6px;
        align-content: flex-start;
    }}
    /* スクロールバー */
    .qs-panel-body::-webkit-scrollbar {{ width: 6px; }}
    .qs-panel-body::-webkit-scrollbar-track {{ background: #1a1a1a; }}
    .qs-panel-body::-webkit-scrollbar-thumb {{ background: #444; border-radius: 3px; }}

    /* 元のクイック検索パネルを非表示 */
    .messagelist {{ display: none !important; }}
    .top-paginator {{ display: none !important; }}
</style>

<!-- キャラクタータブ -->
<div class="qs-tab-wrap">
    <div class="qs-tab qs-tab-char" onclick="togglePanel('char-panel')">👤 キャラクター検索</div>
    <div class="qs-tab qs-tab-work" onclick="togglePanel('work-panel')">🎬 原作作品検索</div>
</div>

<!-- キャラクター検索パネル -->
<div id="char-panel" class="qs-panel" style="border-left: 3px solid #ff69b4;">
    <div class="qs-panel-header">
        <div class="qs-panel-title" style="color: #ff69b4;">👤 キャラクター検索 {back_btn_html}</div>
        <div class="qs-panel-close" onclick="closePanel('char-panel')">✕</div>
    </div>
    <div class="qs-panel-body">{char_btns}</div>
</div>

<!-- 原作作品検索パネル -->
<div id="work-panel" class="qs-panel" style="border-left: 3px solid #007bff;">
    <div class="qs-panel-header">
        <div class="qs-panel-title" style="color: #007bff;">🎬 原作作品検索</div>
        <div class="qs-panel-close" onclick="closePanel('work-panel')">✕</div>
    </div>
    <div class="qs-panel-body">{work_btns}</div>
</div>

<script>
function togglePanel(id) {{
    var panel = document.getElementById(id);
    if (panel.classList.contains('open')) {{
        panel.classList.remove('open');
    }} else {{
        panel.classList.add('open');
    }}
}}
function closePanel(id) {{
    var panel = document.getElementById(id);
    if (panel) panel.classList.remove('open');
}}
</script>
''')

        custom_css = f"""<style>
            #result_list tbody td {{ text-align: center !important; vertical-align: middle !important; padding: 12px 5px !important; font-weight: 700; }}
            #result_list thead {{ display: none !important; }}
            .cell-center {{ display: flex; align-items: center; justify-content: center; height: 170px; width: 100%; }}
            .cell-center img {{ pointer-events: none !important; user-select: none !important; -webkit-user-drag: none !important; }}
            .cell-center img {{ -webkit-user-drag: none; user-select: none; -moz-user-select: none; }}

            /* 商品一覧タイトルを非表示 */
            #content h1 {{ display: none !important; }}
            img {{ -webkit-user-drag: none !important; user-select: none !important; }}
            #result_list img {{ pointer-events: none !important; }}

            /* 元の検索・ツールボックス・操作行・ページネーターを非表示 */
            #changelist-search {{ display: none !important; }}
            .object-tools {{ display: none !important; }}
            #changelist .actions {{ display: none !important; }}
            #toolbar {{ display: none !important; }}
            #changelist .actions + p,
            #changelist > div:has(> .actions),
            .changelist-form-wrapper > div:empty,
            #changelist hr,
            #changelist p.paginator {{ display: none !important; }}
            #changelist > div {{ background: none !important; border: none !important; box-shadow: none !important; padding: 0 !important; margin: 0 !important; }}
            #changelist-form > p {{ display: none !important; }}
            .top-paginator {{ display: none !important; }}
            #changelist .paginator {{ display: none !important; }}

            /* 検索窓行 */
            .smart-top-bar {{
                display: flex;
                align-items: center;
                gap: 6px;
                background: #1a1a1a;
                padding: 8px 12px;
                border-radius: 10px;
                margin-bottom: 4px;
                flex-wrap: nowrap;
                box-sizing: border-box;
            }}
            .smart-search-form {{ display: flex; align-items: center; gap: 6px; flex-shrink: 0; }}
            .smart-search-form input[type=text] {{
                background: #2a2a2a; border: 1px solid #555; color: #fff;
                border-radius: 8px; padding: 5px 8px; font-size: 12px; font-weight: 700; width: 100px;
            }}
            .smart-search-form input[type=submit] {{
                background: #333; border: 1px solid #555; color: #fff;
                border-radius: 8px; padding: 5px 12px; font-size: 12px; font-weight: 900; cursor: pointer;
            }}
            .smart-paginator {{ display: flex; align-items: center; gap: 2px; flex-shrink: 1; flex-wrap: nowrap; }}
            .smart-paginator a, .smart-paginator span.this-page {{
                display: inline-flex !important; align-items: center; justify-content: center;
                min-width: 22px; height: 22px; padding: 0 4px;
                background: #2a2a2a; border: 1px solid #444; border-radius: 4px;
                color: #00ffcc !important; font-weight: 900; font-size: 11px; text-decoration: none;
            }}
            .smart-paginator span.this-page {{
                background: #007bff; border-color: #007bff; color: #fff !important;
            }}
            .smart-paginator .total-count {{
                color: #aaa; font-size: 11px; font-weight: 700; white-space: nowrap; margin-left: 4px;
            }}
            .smart-top-bar-spacer {{ flex: 1; }}
            .smart-btn-group {{ display: flex; align-items: center; gap: 8px; flex-shrink: 0; }}

            /* 操作行 */
            .smart-action-bar {{
                display: flex;
                align-items: center;
                gap: 10px;
                background: #1a1a1a;
                padding: 8px 15px;
                border-radius: 10px;
                margin-bottom: 15px;
                flex-wrap: wrap;
                box-sizing: border-box;
            }}
            .smart-action-bar select {{
                background: #2a2a2a; border: 1px solid #555; color: #fff;
                border-radius: 8px; padding: 5px 10px; font-size: 13px; font-weight: 700;
            }}
            .smart-action-bar .run-btn {{
                background: #333; border: 1px solid #555; color: #fff;
                border-radius: 8px; padding: 5px 14px; font-size: 12px; font-weight: 900; cursor: pointer;
            }}
            .smart-action-bar .counter-label {{
                color: #aaa; font-size: 12px; font-weight: 700;
            }}

            #pos-modal {{ background-color: rgba(0, 0, 0, 0.98) !important; display: none; position: fixed !important; z-index: 20000 !important; top: 0; left: 0; width: 100vw; height: 100vh; }}
            .modal-nav {{ position: fixed !important; top: 50% !important; transform: translateY(-50%) !important; font-size: 80px !important; color: rgba(255,255,255,0.4) !important; z-index: 20020 !important; cursor: pointer; padding: 20px; }}
            .nav-prev {{ left: 2vw !important; }} .nav-next {{ right: 2vw !important; }}
            .modal-center-container {{ display: flex !important; justify-content: center !important; align-items: center !important; height: 100vh !important; width: 100vw !important; }}
            .modal-main-unit {{ display: flex !important; flex-direction: column !important; align-items: center !important; }}
            .modal-content {{ max-height: 70vh !important; max-width: 80vw !important; border: 3px solid #fff !important; border-radius: 0 !important; display: block !important; }}
            #modal-add-btn {{ position: fixed !important; top: 0 !important; left: 0 !important; width: 100% !important; height: 40px !important; background: rgba(40, 167, 69, 0.9) !important; color: white !important; font-size: 15px !important; font-weight: 900 !important; border: none !important; border-bottom: 2px solid #fff !important; z-index: 21000 !important; display: flex !important; align-items: center !important; justify-content: center !important; cursor: pointer !important; }}
            .close-btn {{ position: fixed !important; top: 50px !important; right: 30px !important; color: #fff !important; font-size: 50px !important; z-index: 21100 !important; cursor: pointer; }}

            /* ✨ スマホ用レイアウト (768px以下) */
            @media (max-width: 768px) {{
                /* 横スクロール禁止 */
                html, body {{ overflow-x: hidden !important; }}
                
                /* ヘッダーをコンパクトに */
                #header {{ padding: 8px 12px !important; }}
                #branding h1 {{ font-size: 18px !important; gap: 6px !important; }}
                .breadcrumbs {{ font-size: 11px !important; padding: 6px 12px !important; }}
                #content {{ margin: 8px !important; margin-left: 8px !important; }}
                #nav-sidebar {{ display: none !important; }}
                .home-tile-bg {{ display: none !important; }}
                
                /* 検索バー行(JSで固定処理) */
                .smart-top-bar {{
                    flex-wrap: wrap !important;
                    gap: 6px !important;
                    background: #1a1a1a !important;
                    margin-bottom: 8px !important;
                    padding: 8px 10px !important;
                }}
                .smart-search-form {{ flex: 1 1 100% !important; gap: 6px !important; }}
                .smart-search-form input[type=text] {{
                    flex: 1 !important; width: auto !important;
                    font-size: 14px !important; padding: 8px 10px !important;
                }}
                .smart-search-form input[type=submit] {{
                    font-size: 14px !important; padding: 8px 16px !important;
                }}
                .smart-paginator {{ flex: 1 1 100% !important; justify-content: center !important; }}
                .smart-paginator a, .smart-paginator span.this-page {{
                    min-width: 28px !important; height: 28px !important; font-size: 13px !important;
                }}
                .smart-top-bar-spacer {{ display: none !important; }}
                
                /* スライド・カートボタンを下の行に1行で */
                .smart-btn-group {{
                    flex: 1 1 100% !important;
                    justify-content: center !important;
                    gap: 6px !important;
                }}
                .smart-btn-group a {{
                    flex: 1 !important;
                    text-align: center !important;
                    white-space: nowrap !important;
                    font-size: 12px !important;
                    padding: 6px 8px !important;
                }}
                
                /* 管理者専用UI(全選択・プルダウン・Run・一括アップロード)を非表示 */
                .smart-action-bar {{ display: none !important; }}
                
                /* 右側固定タブを画面下に配置 */
                .qs-tab-wrap {{
                    right: auto !important;
                    bottom: 0 !important;
                    left: 0 !important;
                    top: auto !important;
                    transform: none !important;
                    flex-direction: row !important;
                    width: 100% !important;
                    gap: 0 !important;
                }}
                .qs-tab {{
                    writing-mode: horizontal-tb !important;
                    flex: 1 !important;
                    text-align: center !important;
                    padding: 10px 8px !important;
                    border-radius: 0 !important;
                    font-size: 12px !important;
                    border: none !important;
                }}
                .qs-panel {{
                    width: 100% !important;
                    right: -100% !important;
                    height: calc(100vh - 44px) !important;
                }}
                .qs-panel.open {{ right: 0 !important; }}
                .qs-panel-body {{ padding-bottom: 60px !important; }}
                
                /* 商品一覧をカード形式に */
                #result_list, #result_list tbody {{ display: block !important; }}
                #result_list thead {{ display: none !important; }}
                
                #result_list tr {{
                    display: grid !important;
                    grid-template-columns: auto 90px 1fr !important;
                    gap: 6px 12px !important;
                    align-items: center !important;
                    padding: 12px !important;
                    background: #1f1f1f !important;
                    border-radius: 12px !important;
                    margin: 0 8px 12px !important;
                    border: 1px solid #444 !important;
                }}
                #result_list td {{
                    padding: 0 !important;
                    border: none !important;
                    height: auto !important;
                    text-align: left !important;
                }}
                
                /* チェックボックス */
                #result_list td.action-checkbox {{
                    grid-column: 1; grid-row: 1 / span 3;
                }}
                .action-checkbox input {{
                    width: 20px !important; height: 20px !important;
                    accent-color: #00ffcc !important;
                }}
                
                /* 画像 */
                #result_list td.field-display_image_jp {{
                    grid-column: 2; grid-row: 1 / span 3;
                }}
                .field-display_image_jp .cell-center {{
                    height: auto !important; width: 90px !important;
                }}
                .field-display_image_jp img {{
                    max-width: 90px !important; max-height: 120px !important;
                }}
                
                /* 商品名 */
                #result_list td.field-display_name_jp {{
                    grid-column: 3; grid-row: 1;
                }}
                .field-display_name_jp > div {{
                    height: auto !important;
                    font-size: 13px !important;
                    line-height: 1.3 !important;
                    text-align: left !important;
                }}
                
                /* 価格 */
                #result_list td.field-display_price_jp {{
                    grid-column: 3; grid-row: 2;
                }}
                .field-display_price_jp .cell-center {{
                    height: auto !important;
                    font-size: 16px !important;
                    justify-content: flex-start !important;
                }}
                
                /* タイマー */
                #result_list td.field-display_timer_jp {{
                    grid-column: 3; grid-row: 3;
                }}
                .field-display_timer_jp .cell-center {{
                    height: auto !important;
                    font-size: 11px !important;
                    justify-content: flex-start !important;
                }}
            }}
        </style>
        <script>
            document.addEventListener('DOMContentLoaded', function() {{
                // ✨ スマホ判定
                var isMobile = window.innerWidth <= 768;
                
                // ✨ アコーディオンパネルとタブをbodyに移動（messagelistから脱出）
                var tabWrap = document.querySelector(".qs-tab-wrap");
                var charPanel = document.getElementById("char-panel");
                var workPanel = document.getElementById("work-panel");
                if (tabWrap) document.body.appendChild(tabWrap);
                if (charPanel) document.body.appendChild(charPanel);
                if (workPanel) document.body.appendChild(workPanel);

                var changelist = document.querySelector('#changelist');
                if (!changelist) return;

                var origSearchInput = document.querySelector('#searchbar');
                var origPaginator = document.querySelector('#changelist .paginator');
                var origActions = document.querySelector('#changelist .actions');

                // 検索窓行
                // すでに挿入済みの場合はスキップ
                if (document.querySelector('.smart-top-bar')) return;

                var topBar = document.createElement('div');
                topBar.className = 'smart-top-bar';

                var searchForm = document.createElement('form');
                searchForm.method = 'GET';
                searchForm.className = 'smart-search-form';
                var sInput = document.createElement('input');
                sInput.type = 'text';
                sInput.name = 'q';
                sInput.placeholder = '🔍 検索...';
                sInput.value = origSearchInput ? origSearchInput.value : '';
                var sSubmit = document.createElement('input');
                sSubmit.type = 'submit';
                sSubmit.value = '検索';
                searchForm.appendChild(sInput);
                searchForm.appendChild(sSubmit);
                topBar.appendChild(searchForm);

                if (origPaginator) {{
                    var pagDiv = document.createElement('div');
                    pagDiv.className = 'smart-paginator';
                    var lis = origPaginator.querySelectorAll('li');
                    if (lis.length > 0) {{
                        lis.forEach(function(li) {{
                            var a = li.querySelector('a');
                            var s = li.querySelector('span.this-page');
                            if (a) {{
                                var newA = document.createElement('a');
                                newA.href = a.href;
                                newA.textContent = a.textContent.trim();
                                pagDiv.appendChild(newA);
                            }} else if (s) {{
                                var newS = document.createElement('span');
                                newS.className = 'this-page';
                                newS.textContent = s.textContent.trim();
                                pagDiv.appendChild(newS);
                            }}
                        }});
                    }} else {{
                        origPaginator.querySelectorAll('a').forEach(function(a) {{
                            var newA = document.createElement('a');
                            newA.href = a.href;
                            newA.textContent = a.textContent.trim();
                            pagDiv.appendChild(newA);
                        }});
                    }}
                    var totalText = origPaginator.textContent.match(/\d+\s*商品一覧/);
                    if (totalText) {{
                        var countSpan = document.createElement('span');
                        countSpan.className = 'total-count';
                        countSpan.textContent = totalText[0];
                        pagDiv.appendChild(countSpan);
                    }}
                    topBar.appendChild(pagDiv);
                }}

                var spacer = document.createElement('div');
                spacer.className = 'smart-top-bar-spacer';
                topBar.appendChild(spacer);

                var btnGroup = document.createElement('div');
                btnGroup.className = 'smart-btn-group';

                var btnSlide = document.createElement('a');
                btnSlide.href = 'javascript:void(0)';
                btnSlide.setAttribute('onclick', 'bulkCarousel()');
                btnSlide.innerHTML = '🎥 スライド拡大確認';
                btnSlide.style.cssText = 'background:#007bff; color:#fff; padding:6px 16px; border-radius:20px; font-weight:900; text-decoration:none; font-size:13px; cursor:pointer;';
                btnGroup.appendChild(btnSlide);

                var btnCart = document.createElement('a');
                btnCart.href = 'javascript:void(0)';
                btnCart.setAttribute('onclick', 'bulkAddToCart()');
                btnCart.innerHTML = '🛒 カートへ追加';
                btnCart.style.cssText = 'background:#28a745; color:#fff; padding:6px 16px; border-radius:20px; font-weight:900; text-decoration:none; font-size:13px; cursor:pointer;';
                btnGroup.appendChild(btnCart);

                topBar.appendChild(btnGroup);

                // 操作行
                var actionBar = document.createElement('div');
                actionBar.className = 'smart-action-bar';

                if (origActions) {{
                    var sel = origActions.querySelector('select');
                    if (sel) {{
                        var newSel = sel.cloneNode(true);
                        newSel.addEventListener('change', function() {{ sel.value = this.value; }});
                        actionBar.appendChild(newSel);
                    }}
                    var runBtn = document.createElement('button');
                    runBtn.type = 'button';
                    runBtn.className = 'run-btn';
                    runBtn.textContent = 'Run';
                    runBtn.addEventListener('click', function() {{
                        var newSel = actionBar.querySelector('select');
                        if (sel && newSel) sel.value = newSel.value;
                        var actionForm = origActions.closest('form');
                        if (actionForm) actionForm.submit();
                    }});
                    actionBar.appendChild(runBtn);
                    var counter = origActions.querySelector('.action-counter');
                    if (counter) {{
                        var newCounter = document.createElement('span');
                        newCounter.className = 'counter-label';
                        newCounter.textContent = counter.textContent;
                        actionBar.appendChild(newCounter);
                    }}
                }}
                // 一括アップロードをactionBar右端に
                var actionSpacer = document.createElement('div');
                actionSpacer.style.flex = '1';
                actionBar.appendChild(actionSpacer);
                if ({is_admin_flag} === true) {{
                    var btnUpload2 = document.createElement('a');
                    btnUpload2.href = 'bulk-upload/';
                    btnUpload2.innerHTML = '📂 一括アップロード ＋';
                    btnUpload2.style.cssText = 'background:#f0ad4e; color:#fff; padding:6px 16px; border-radius:20px; font-weight:900; text-decoration:none; font-size:13px;';
                    actionBar.appendChild(btnUpload2);
                }}

                changelist.parentNode.insertBefore(actionBar, changelist);
                // ✨ ヘッダー・パンくず・サイドバーをfixedで固定
                var header = document.querySelector("#header");
                var breadcrumbsNav = document.querySelector(".breadcrumbs") ? document.querySelector(".breadcrumbs").parentElement : null;
                var breadcrumbs = document.querySelector(".breadcrumbs");
                var navSidebar = document.querySelector("#nav-sidebar");
                var headerH = header ? header.offsetHeight : 75;
                var breadcrumbsH = breadcrumbs ? breadcrumbs.offsetHeight : 41;
                var sidebarW = navSidebar ? navSidebar.offsetWidth : 277;

                // ヘッダーとパンくずはPC・スマホ両方で固定
                if (header) {{
                    header.style.cssText += "; position: fixed !important; top: 0 !important; left: 0 !important; right: 0 !important; width: 100% !important; z-index: 2000 !important;";
                }}
                if (breadcrumbs) {{
                    document.body.appendChild(breadcrumbs);
                    breadcrumbs.style.cssText = "position: fixed !important; top: " + headerH + "px !important; left: 0 !important; right: 0 !important; width: 100% !important; z-index: 1999 !important; background: #1a1c23 !important; padding: 8px 20px !important; margin: 0 !important;";
                }}
                // サイドバーはPCのみ
                if (navSidebar && !isMobile) {{
                    navSidebar.style.cssText += "; position: fixed !important; top: " + (headerH + breadcrumbsH) + "px !important; left: 0 !important; width: " + sidebarW + "px !important; height: calc(100vh - " + (headerH + breadcrumbsH) + "px) !important; overflow-y: auto !important; z-index: 1500 !important;";
                    var contentWrapper = document.querySelector("#content");
                    if (contentWrapper) contentWrapper.style.marginLeft = sidebarW + "px";
                }}
                // bodyにpaddingTopを追加してコンテンツが隠れないように
                document.body.style.paddingTop = (headerH + breadcrumbsH) + "px";
                var tabWrap = document.querySelector(".qs-tab-wrap");
                var charPanel = document.querySelector("#char-panel");
                var workPanel = document.querySelector("#work-panel");
                if (tabWrap) document.body.appendChild(tabWrap);
                if (charPanel) document.body.appendChild(charPanel);
                if (workPanel) document.body.appendChild(workPanel);
                // ✨ 全選択チェックボックスをactionBarに追加
                var selectAllWrap = document.createElement('label');
                selectAllWrap.style.cssText = 'display:flex; align-items:center; gap:6px; cursor:pointer; color:#aaa; font-size:12px; font-weight:900;';
                var selectAllChk = document.createElement('input');
                selectAllChk.type = 'checkbox';
                selectAllChk.style.cssText = 'width:16px; height:16px; cursor:pointer; accent-color:#007bff;';
                selectAllChk.addEventListener('change', function() {{
                    document.querySelectorAll('.action-select').forEach(function(cb) {{
                        cb.checked = selectAllChk.checked;
                    }});
                    var origToggle = document.querySelector('#action-toggle');
                    if (origToggle) origToggle.checked = selectAllChk.checked;
                }});
                var selectAllLabel = document.createElement('span');
                selectAllLabel.textContent = '全選択';
                selectAllWrap.appendChild(selectAllChk);
                selectAllWrap.appendChild(selectAllLabel);
                actionBar.insertBefore(selectAllWrap, actionBar.firstChild);

                changelist.parentNode.insertBefore(actionBar, changelist);
                changelist.parentNode.insertBefore(topBar, actionBar);
                
                // ✨ スマホでは最初から topBar を固定
                if (isMobile) {{
                    setTimeout(function() {{
                        var topBarH = topBar.offsetHeight;
                        topBar.style.position = "fixed";
                        topBar.style.top = (headerH + breadcrumbsH) + "px";
                        topBar.style.left = "0px";
                        topBar.style.width = window.innerWidth + "px";
                        topBar.style.zIndex = "600";
                        topBar.style.background = "#1a1a1a";
                        // topBarで隠れる分、bodyのpaddingを増やす
                        document.body.style.paddingTop = (headerH + breadcrumbsH + topBarH) + "px";
                    }}, 100);
                }}
                
                // DOMに挿入後に位置を計算
                var topBarOrigTop = topBar.getBoundingClientRect().top + window.scrollY;
                var fixedTopVal = header ? header.offsetHeight : 75;
                fixedTopVal += breadcrumbs ? breadcrumbs.offsetHeight : 37;
                var scrollBarW = window.innerWidth - document.documentElement.clientWidth;
                var topBarW = topBar.offsetWidth;
                var topBarLeft = topBar.getBoundingClientRect().left;
                // ✨ スクロールで検索窓行・操作行を固定 (PCのみ、スマホは既にfixed)

                window.addEventListener("scroll", function() {{
                    var scrollY = window.scrollY;
                    var isMobileNow = window.innerWidth <= 768;
                    if (isMobileNow) return;  // ✨ スマホでは既にfixed なので何もしない
                    if (scrollY > 44) {{
                        topBar.style.position = "fixed";
                        topBar.style.top = fixedTopVal + "px";
                        topBar.style.left = topBarLeft + "px";
                        var adjustedW = document.querySelector("#result_list") ? document.querySelector("#result_list").offsetWidth : topBarW;
                        topBar.style.width = adjustedW + "px";
                        topBar.style.zIndex = "600";
                        topBar.style.background = "#1a1a1a";
                        actionBar.style.position = "fixed";
                        actionBar.style.top = (fixedTopVal + topBar.offsetHeight) + "px";
                        actionBar.style.left = topBarLeft + "px";
                        actionBar.style.width = adjustedW + "px";
                        actionBar.style.zIndex = "599";
                        actionBar.style.background = "#1a1a1a";

                    }} else {{
                        topBar.style.position = "";
                        topBar.style.top = "";
                        topBar.style.left = "";
                        topBar.style.width = "";
                        topBar.style.background = "";
                        actionBar.style.position = "";
                        actionBar.style.top = "";
                        actionBar.style.left = "";
                        actionBar.style.width = "";
                        actionBar.style.background = "";

                    }}
                }});
            }});
        </script>"""
        
        storage = messages.get_messages(request)
        is_already_sent = any("キャラクタークイック検索" in str(m) for m in storage)
        storage.used = False 
        
        if not is_already_sent:
            self.message_user(request, mark_safe(COMMON_STYLE + custom_css + accordion_html + pagination_html))
            
        return super().changelist_view(request, extra_context)

    class Media: js = ('catalog/js/pos_system.js',)

    @admin.action(description="✅ 選択した商品を保管庫へ移動")
    def move_to_archive(self, request, queryset): queryset.update(is_archived=True)
    @admin.action(description="⏪ 選択した商品を商品一覧に戻す")
    def restore_from_archive(self, request, queryset):
        from django.utils import timezone as tz
        queryset.update(is_archived=False, created_at=tz.now())

@admin.register(Show_ProductList_A4)
class A4PosterAdmin(BaseProductAdmin):
    def get_queryset(self, request): return super().get_queryset(request).filter(category='A4', is_archived=False)
@admin.register(Z_Archive_A4)
class A4ArchiveAdmin(BaseProductAdmin):
    def get_queryset(self, request): return super().get_queryset(request).filter(category='A4', is_archived=True)
@admin.register(Show_ProductList_TCG)
class TCGCardAdmin(BaseProductAdmin):
    def get_queryset(self, request): return super().get_queryset(request).filter(category='TCG', is_archived=False)
@admin.register(Z_Archive_TCG)
class TCGArchiveAdmin(BaseProductAdmin):
    def get_queryset(self, request): return super().get_queryset(request).filter(category='TCG', is_archived=True)

def character_pedia_view(request):
    mode = request.GET.get('mode', 'char')
    page_title = "原作作品一覧" if mode == 'work' else "キャラクター一覧"
    app_config = apps.get_app_config('catalog')
    app_config.verbose_name = "一覧表"
    is_admin = request.user.is_superuser or request.user.username == 'kawaii-girlgallery'
    show_a4 = is_admin or request.user.has_perm('catalog.view_show_productlist_a4')
    show_tcg = is_admin or request.user.has_perm('catalog.view_show_productlist_tcg')
    context = {
        **admin.site.each_context(request),
        'title': page_title,
        'cl_class': 'pedia-mode', 
        'show_a4': show_a4,
        'show_tcg': show_tcg,
    }
    qs = Product.objects.filter(is_archived=False)
    data = {}
    for p in qs:
        parts = re.split(r'[ _　]', p.name)
        if mode == 'work':
            work_parts = []
            if len(parts) > 1:
                work_parts = name_parts_until_stop(parts[1:])  # 同人・A4・管理番号などで終了
            key = " ".join(work_parts).strip() if work_parts else "単体作品"
        else:
            char_name = parts[0] if parts else "不明"
            char_name = re.sub(r'【.*?】', '', char_name).strip()
            if not char_name and len(parts) > 1:
                char_name = re.sub(r'【.*?】', '', parts[1]).strip()
            key = char_name if char_name else "不明"
            
        if key not in data: 
            data[key] = {'A4': 0, 'TCG': 0, 'total': 0, 'images': [], 'a4_url': f"/admin/catalog/show_productlist_a4/?q={key}", 'tcg_url': f"/admin/catalog/show_productlist_tcg/?q={key}"}
        if 'A4' in str(p.category).upper(): data[key]['A4'] += 1
        elif 'TCG' in str(p.category).upper(): data[key]['TCG'] += 1
        data[key]['total'] += 1
        if p.image_url: data[key]['images'].append(p.thumb_url)
    char_list = [(k, v, random.choice(v['images']) if v['images'] else None) for k, v in data.items()]
    context['char_list'] = sorted(char_list, key=lambda x: x[1]['total'], reverse=True)
    messages.info(request, mark_safe(COMMON_STYLE))
    return render(request, 'admin/catalog/character_pedia.html', context)

def sales_dashboard_view(request):
    if request.method == 'POST' and request.POST.get('reset_sales') == 'true':
        if request.user.is_superuser or request.user.username == 'kawaii-girlgallery':
            Sale.objects.all().delete()
            messages.success(request, "売上データをすべてリセットしました。")
            return redirect(request.path)

    s_dt, e_dt, period = get_date_range(request)
    sales_qs = Sale.objects.filter(sold_at__range=(s_dt, e_dt))

    def calc_stats(qs):
        total_customers = qs.values('user').distinct().count()
        total_items = qs.count()
        return {
            'total_revenue': qs.aggregate(Sum('price'))['price__sum'] or 0,
            'total_items': total_items,
            'total_customers': total_customers,
            'avg_items': round(total_items / total_customers, 1) if total_customers > 0 else 0
        }

    stats_all = calc_stats(sales_qs)
    stats_a4 = calc_stats(sales_qs.filter(category='A4'))
    stats_tcg = calc_stats(sales_qs.filter(category='TCG'))

    return render(request, 'admin/catalog/sales_dashboard.html', {
        **admin.site.each_context(request),
        'stats': stats_all,
        'stats_a4': stats_a4,
        'stats_tcg': stats_tcg,
        'period_title': period,
        'start_date': s_dt.strftime('%Y-%m-%d'),
        'end_date': e_dt.strftime('%Y-%m-%d'),
        'is_admin': request.user.is_superuser or request.user.username == 'kawaii-girlgallery',
        'cl_class': 'admin-custom-mode'
    })

def analysis_sheet_view(request):
    if request.method == 'POST' and request.POST.get('reset_sales') == 'true':
        if request.user.is_superuser or request.user.username == 'kawaii-girlgallery':
            Sale.objects.all().delete()
            messages.success(request, "売上データをすべてリセットしました。")
            return redirect(request.path)

    s_dt, e_dt, period = get_date_range(request)
    sales_all = Sale.objects.filter(sold_at__range=(s_dt, e_dt))

    def calc_analysis(sales):
        char_s, work_s = {}, {}
        weekday_list = [{"name": n, "revenue": 0, "count": 0} for n in ["月", "火", "水", "木", "金", "土", "日"]]
        for s in sales:
            parts = re.split(r'[ _　]', s.product_name)
            # キャラクター名：【】除去、空なら次のパーツを使う
            c = re.sub(r'【.*?】', '', parts[0] if parts else '').strip()
            if not c and len(parts) > 1:
                c = re.sub(r'【.*?】', '', parts[1]).strip()
            c = c or "不明"
            # 作品名：同人・G数字で終了
            work_parts = []
            if len(parts) > 1:
                work_parts = name_parts_until_stop(parts[1:])  # 同人・A4・管理番号などで終了
            w = " ".join(work_parts).strip() if work_parts else "単体作品"
            if c not in char_s: char_s[c] = {'count': 0, 'revenue': 0}
            char_s[c]['count'] += 1; char_s[c]['revenue'] += s.price
            if w not in work_s: work_s[w] = {'count': 0, 'revenue': 0}
            work_s[w]['count'] += 1; work_s[w]['revenue'] += s.price
            idx = timezone.localtime(s.sold_at).weekday()
            weekday_list[idx]['revenue'] += s.price; weekday_list[idx]['count'] += 1
        return {
            'char_sales': sorted(char_s.items(), key=lambda x: x[1]['revenue'], reverse=True),
            'work_sales': sorted(work_s.items(), key=lambda x: x[1]['revenue'], reverse=True),
            'weekday_sales': weekday_list,
        }

    data_all = calc_analysis(sales_all)
    data_a4 = calc_analysis(sales_all.filter(category='A4'))
    data_tcg = calc_analysis(sales_all.filter(category='TCG'))

    return render(request, 'admin/catalog/analysis_sheet.html', {
        **admin.site.each_context(request),
        'char_sales': data_all['char_sales'],
        'work_sales': data_all['work_sales'],
        'weekday_sales': data_all['weekday_sales'],
        'char_sales_a4': data_a4['char_sales'],
        'work_sales_a4': data_a4['work_sales'],
        'char_sales_tcg': data_tcg['char_sales'],
        'work_sales_tcg': data_tcg['work_sales'],
        'weekday_sales_a4': data_a4['weekday_sales'],
        'weekday_sales_tcg': data_tcg['weekday_sales'],
        'period_title': period,
        'start_date': s_dt.strftime('%Y-%m-%d'),
        'end_date': e_dt.strftime('%Y-%m-%d'),
        'is_admin': request.user.is_superuser or request.user.username == 'kawaii-girlgallery',
        'cl_class': 'admin-custom-mode'
    })

def generate_order_number():
    """注文番号を生成する KG-YYYYMMDD-XXX"""
    from django.utils import timezone
    today = timezone.localtime().strftime('%Y%m%d')
    count = Sale.objects.filter(sold_at__date=timezone.localtime().date()).count() + 1
    return f"KG-{today}-{count:03d}"

def generate_order_number():
    """注文番号を生成する KG-YYYYMMDD-XXX"""
    from django.utils import timezone as tz
    today = tz.localtime(tz.now()).strftime('%Y%m%d')
    count = Sale.objects.filter(sold_at__date=tz.localtime(tz.now()).date()).values('order_number').distinct().count() + 1
    return f"KG-{today}-{count:03d}"

def order_receipt_view(request, order_number):
    """お迎え証明書ページ"""
    sales = Sale.objects.filter(order_number=order_number)
    if not sales.exists():
        from django.http import Http404
        raise Http404
    total = sum(s.price for s in sales)
    buyer_name = sales.first().buyer_name
    sold_at = sales.first().sold_at
    order = OrderManagement.objects.filter(order_number=order_number).first()
    platform = order.platform if order else ''
    return render(request, 'admin/catalog/order_receipt.html', {
        'order_number': order_number,
        'platform': platform,
        'sales': sales,
        'total': total,
        'buyer_name': buyer_name,
        'sold_at': sold_at,
    })

def order_management_view(request):
    from django.utils import timezone as tz
    from django.db.models import Q

    if request.method == 'POST' and request.POST.get('reset_all') == 'true':
        if request.user.is_superuser or request.user.username == 'kawaii-girlgallery':
            Sale.objects.all().delete()
            OrderManagement.objects.all().delete()
            messages.success(request, "売上・注文データをすべてリセットしました。")
            return redirect(request.path)

    # リセット処理
    if request.method == 'POST' and request.POST.get('reset_all') == 'true':
        if request.user.is_superuser or request.user.username == 'kawaii-girlgallery':
            Sale.objects.all().delete()
            OrderManagement.objects.all().delete()
            messages.success(request, "売上・注文データをすべてリセットしました。")
            return redirect(request.path)
    import calendar

    # リセット処理
    if request.method == 'POST' and request.POST.get('reset_all') == 'true':
        if request.user.is_superuser or request.user.username == 'kawaii-girlgallery':
            Sale.objects.all().delete()
            OrderManagement.objects.all().delete()
            messages.success(request, "全データをリセットしました。")
            return redirect(request.path)

    now = tz.localtime(tz.now())
    year = int(request.GET.get('year', now.year))
    month = int(request.GET.get('month', now.month))
    search = request.GET.get('q', '')
    status = request.GET.get('status', 'all')
    page = int(request.GET.get('page', 1))
    per_page = 20

    qs = OrderManagement.objects.filter(sold_at__year=year, sold_at__month=month)
    if search:
        qs = qs.filter(buyer_name__icontains=search)
    if status == 'done':
        qs = qs.filter(check_listed=True, check_sold=True, check_shipped=True)
    elif status == 'undone':
        qs = qs.exclude(check_listed=True, check_sold=True, check_shipped=True)

    total_count = qs.count()
    total_pages = max(1, (total_count + per_page - 1) // per_page)
    orders = qs[(page-1)*per_page:page*per_page]

    # 月リスト生成（最初の注文から現在まで）
    first = OrderManagement.objects.order_by('sold_at').first()
    month_list = []
    if first:
        cur = first.sold_at.replace(day=1)
        end = now.replace(day=1)
        while cur <= end:
            month_list.append({'year': cur.year, 'month': cur.month, 'label': f"{cur.year}年{cur.month}月"})
            if cur.month == 12:
                cur = cur.replace(year=cur.year+1, month=1)
            else:
                cur = cur.replace(month=cur.month+1)
        month_list.reverse()

    return render(request, 'admin/catalog/order_management.html', {
        **admin.site.each_context(request),
        'orders': orders,
        'total_count': total_count,
        'total_pages': total_pages,
        'current_page': page,
        'year': year,
        'month': month,
        'search': search,
        'status': status,
        'month_list': month_list,
        'current_label': f"{year}年{month}月",
        'is_admin': request.user.is_superuser or request.user.username == 'kawaii-girlgallery',
        'cl_class': 'admin-custom-mode',
    })

def order_management_update_view(request):
    """注文管理のAjax更新エンドポイント"""
    if request.method != 'POST':
        return JsonResponse({'status': 'error'}, status=405)
    data = json.loads(request.body)
    order_number = data.get('order_number')
    try:
        order = OrderManagement.objects.get(order_number=order_number)
        if 'yahoo_url' in data:
            order.yahoo_url = data['yahoo_url']
        if 'check_listed' in data:
            order.check_listed = data['check_listed']
        if 'check_sold' in data:
            order.check_sold = data['check_sold']
        if 'check_shipped' in data:
            order.check_shipped = data['check_shipped']
        order.save()
        return JsonResponse({'status': 'success', 'is_completed': order.is_completed})
    except OrderManagement.DoesNotExist:
        return JsonResponse({'status': 'error', 'message': '注文が見つかりません'}, status=404)

def send_line_notification(message):
    """LINE Messaging APIで管理者に通知を送る"""
    try:
        import requests as req
        token = os.environ.get('LINE_CHANNEL_ACCESS_TOKEN')
        user_id = os.environ.get('LINE_USER_ID')
        if not token or not user_id:
            print("LINE credentials not set")
            return
        req.post(
            'https://api.line.me/v2/bot/message/push',
            headers={'Authorization': f'Bearer {token}', 'Content-Type': 'application/json'},
            json={'to': user_id, 'messages': [{'type': 'text', 'text': message}]}
        )
    except Exception as e:
        print(f"LINE notification error: {e}")

def record_sale_view(request):
    if request.method == 'POST':
        data = json.loads(request.body)
        items = data.get('items', [])
        buyer_name = data.get('buyer_name', '')
        platform = data.get('platform', 'メルカリ')
        order_number = generate_order_number()
        for i in items:
            Sale.objects.create(
                product_name=i['name'],
                price=i['price'],
                category=i.get('category', ''),
                buyer_name=buyer_name,
                order_number=order_number,
                user=request.user if request.user.is_authenticated else None
            )
        # LINE通知
        total = sum(i['price'] for i in items)
        item_lines = '\n'.join([f"・{i['name']} ¥{i['price']}" for i in items])
        message = f"💖 お迎え完了!\n購入者:{buyer_name}\n{item_lines}\n合計: ¥{total:,}\n注文番号:{order_number}"
        send_line_notification(message)
        # 注文管理レコード作成
        from django.utils import timezone as tz
        product_names = '\n'.join([i['name'] for i in items])
        OrderManagement.objects.create(
            order_number=order_number,
            buyer_name=buyer_name,
            total_price=total,
            product_names=product_names,
            sold_at=tz.now(),
            platform=platform,
        )
        return JsonResponse({'status': 'success', 'order_number': order_number, 'buyer_name': buyer_name})
    return JsonResponse({'status': 'error'}, status=405)


def has_management_id(name):
    """商品名の最後が管理番号（英字＋数字2桁以上）ならTrue"""
    parts = [p for p in re.split(r'[ _　]', name or '') if p]
    return bool(parts) and bool(ID_RE.match(parts[-1]))


def no_id_products_view(request):
    """管理番号がない商品の一覧と一括削除"""
    if not (request.user.is_superuser or request.user.username == 'kawaii-girlgallery'):
        return redirect('/admin/')

    labels = {'A4': 'A4ポスター', 'TCG': 'トレカ'}
    category = request.POST.get('category') or request.GET.get('category') or 'TCG'
    if category not in ('A4', 'TCG', 'all'):
        category = 'TCG'

    def targets(cat):
        qs = Product.objects.all() if cat == 'all' else Product.objects.filter(category=cat)
        return [p for p in qs.order_by('-created_at') if not has_management_id(p.name)]

    if request.method == 'POST' and request.POST.get('agree') == 'yes':
        ids = [p.id for p in targets(category)]
        deleted = 0
        # 1件ずつ削除（ImageKitの画像も一緒に消える）
        for p in Product.objects.filter(id__in=ids):
            p.delete()
            deleted += 1
        return redirect(f'/admin/no-id-products/?category={category}&deleted={deleted}')

    items = targets(category)
    counts = {c: len(targets(c)) for c in ('A4', 'TCG')}
    return render(request, 'admin/catalog/no_id_products.html', {
        **admin.site.each_context(request),
        'title': '管理番号チェック',
        'category': category,
        'category_label': labels.get(category, 'すべて'),
        'counts': counts,
        'total': counts['A4'] + counts['TCG'],
        'items': items[:300],
        'item_count': len(items),
        'deleted': request.GET.get('deleted'),
    })


def get_custom_urls(self):
    return [
        path('sales-dashboard/', self.admin_view(sales_dashboard_view)),
        path('analysis-sheet/', self.admin_view(analysis_sheet_view)),
        path('character-pedia/', self.admin_view(character_pedia_view)),
        path('record-sale/', self.admin_view(record_sale_view)),
        path('order-receipt/<str:order_number>/', order_receipt_view, name='order_receipt'),
        path('order-management/', self.admin_view(order_management_view)),
        path('order-management/update/', self.admin_view(order_management_update_view)),
        path('no-id-products/', self.admin_view(no_id_products_view)),
    ] + self.get_urls_original()

if not hasattr(admin.AdminSite, 'get_urls_original'):
    admin.AdminSite.get_urls_original = admin.AdminSite.get_urls
    admin.AdminSite.get_urls = get_custom_urls

def get_date_range(request):
    now = timezone.now()
    s_str, e_str = request.GET.get('start_date'), request.GET.get('end_date')
    s_dt = timezone.make_aware(datetime.strptime(s_str, '%Y-%m-%d')) if s_str else now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    e_dt = timezone.make_aware(datetime.strptime(e_str, '%Y-%m-%d')).replace(hour=23, minute=59, second=59) if e_str else now.replace(hour=23, minute=59, second=59, microsecond=999999)
    return s_dt, e_dt, f"{s_dt.year}年{s_dt.month}月" if not s_str else f"{s_str}〜{e_str}"

def get_app_list(self, request, app_label=None):
    app_dict = self._build_app_dict(request, app_label)
    catalog = app_dict.get('catalog')
    is_admin = request.user.is_superuser or request.user.username == 'kawaii-girlgallery'
    show_a4 = is_admin or request.user.has_perm('catalog.view_show_productlist_a4')
    show_tcg = is_admin or request.user.has_perm('catalog.view_show_productlist_tcg')
    if not catalog: return list(app_dict.values()) if is_admin else []
    m_list = catalog['models']
    def get_m(name): return next((m for m in m_list if m['object_name'] == name), None)
    pedia_models = [{'name': '原作一覧', 'admin_url': '/admin/character-pedia/?mode=work'}, {'name': 'キャラクター一覧', 'admin_url': '/admin/character-pedia/?mode=char'}]

    final_list = [{'name': '一覧表', 'app_label': 'catalog_pedia', 'models': pedia_models, 'has_module_permission': True}]

    if show_a4:
        a4_models = [get_m('Show_ProductList_A4')]
        if is_admin: a4_models.append(get_m('Z_Archive_A4'))
        final_list.append({'name': 'A4サイズポスター', 'app_label': 'catalog_a4', 'models': a4_models, 'has_module_permission': True})

    if show_tcg:
        tcg_models = [get_m('Show_ProductList_TCG')]
        if is_admin: tcg_models.append(get_m('Z_Archive_TCG'))
        final_list.append({'name': 'トレーディングカード', 'app_label': 'catalog_tcg', 'models': tcg_models, 'has_module_permission': True})

    if is_admin:
        lib_models = [{'name': 'ユーザー認証', 'admin_url': '/admin/auth/user/'}, {'name': '売上ダッシュボード', 'admin_url': '/admin/sales-dashboard/'}, {'name': 'インサイト分析', 'admin_url': '/admin/analysis-sheet/'}, {'name': '注文管理', 'admin_url': '/admin/order-management/'}, {'name': '読みがな辞書', 'admin_url': '/admin/catalog/namereading/'}, {'name': '管理番号チェック', 'admin_url': '/admin/no-id-products/'}]
        if get_m('Sale'): lib_models.append(get_m('Sale'))
        final_list.append({'name': '図鑑管理', 'app_label': 'catalog_admin_custom', 'models': lib_models, 'has_module_permission': True})
    return final_list

admin.AdminSite.get_app_list = get_app_list

def index_view_custom(self, request, extra_context=None):
    base_products = list(Product.objects.only('image_url').filter(is_archived=False).order_by('?')[:50])
    full_list = base_products * 5 
    random.shuffle(full_list)
    tiles_html = '<div class="home-tile-bg">'
    for p in full_list:
        if p.image_url: tiles_html += f'<img src="{p.thumb_url}" loading="lazy">'
    tiles_html += '</div>'
    messages.info(request, mark_safe(COMMON_STYLE + tiles_html))
    return self.index_original(request, extra_context)

if not hasattr(admin.AdminSite, 'index_original'):
    admin.AdminSite.index_original = admin.AdminSite.index
    admin.AdminSite.index = index_view_custom

admin.site.site_header = mark_safe('💕 kawaii女の子図鑑')
admin.site.index_title = '図鑑管理ダッシュボード'


# ======================================================================
# 読みがな辞書（アプリのキャラ別・作品別の正式名と並び順）
# ======================================================================
import csv
import io as _io
from django.http import HttpResponse


class NameReadingCsvForm(forms.Form):
    csv_file = forms.FileField(label='CSVファイル')


@admin.register(NameReading)
class NameReadingAdmin(admin.ModelAdmin):
    list_display = ('kind', 'name', 'official_name', 'reading', 'checked', 'updated_at')
    list_editable = ('official_name', 'reading', 'checked')
    list_display_links = ('name',)
    list_filter = ('checked', 'kind')
    search_fields = ('name', 'official_name', 'reading')
    list_per_page = 200
    actions = ['mark_checked', 'export_csv']
    change_list_template = 'admin/catalog/namereading_change_list.html'

    def _ok(self, request):
        return request.user.is_superuser or request.user.username == 'kawaii-girlgallery'
    def has_module_permission(self, request): return self._ok(request)
    def has_view_permission(self, request, obj=None): return self._ok(request)
    def has_change_permission(self, request, obj=None): return self._ok(request)
    def has_add_permission(self, request): return self._ok(request)
    def has_delete_permission(self, request, obj=None): return self._ok(request)

    def get_urls(self):
        return [
            path('import-csv/', self.admin_site.admin_view(self.import_csv), name='namereading_import_csv'),
        ] + super().get_urls()

    def changelist_view(self, request, extra_context=None):
        from .readings import sync_new_names
        sync_new_names()  # 新しいキャラ・作品を「未確認」で追加
        apps.get_app_config('catalog').verbose_name = '図鑑管理'
        return super().changelist_view(request, extra_context)

    @admin.action(description='選んだものを「確認済み」にする')
    def mark_checked(self, request, queryset):
        queryset.update(checked=True)

    @admin.action(description='選んだものをCSVでダウンロード')
    def export_csv(self, request, queryset):
        res = HttpResponse(content_type='text/csv; charset=utf-8-sig')
        res['Content-Disposition'] = 'attachment; filename="name_readings.csv"'
        w = csv.writer(res)
        w.writerow(['種類', '商品名での表記', '正式名', '読み'])
        for r in queryset:
            w.writerow([r.get_kind_display(), r.name, r.official_name, r.reading])
        return res

    def import_csv(self, request):
        """CSV（種類,商品名での表記,正式名,読み）をまとめて登録。取り込んだものは確認済みになる"""
        from .models import ensure_namereading_table
        ensure_namereading_table()
        if request.method == 'POST':
            form = NameReadingCsvForm(request.POST, request.FILES)
            if form.is_valid():
                raw = form.cleaned_data['csv_file'].read()
                text = raw.decode('utf-8-sig', errors='replace')
                kinds = {'キャラ': 'char', 'char': 'char', '作品': 'work', 'work': 'work'}
                done = 0
                for row in csv.reader(_io.StringIO(text)):
                    if len(row) < 4 or row[0].strip() not in kinds:
                        continue  # 見出し行や空行は飛ばす
                    kind = kinds[row[0].strip()]
                    name, official, reading = row[1].strip(), row[2].strip(), row[3].strip()
                    if not name:
                        continue
                    NameReading.objects.update_or_create(
                        kind=kind, name=name,
                        defaults={'official_name': official, 'reading': reading, 'checked': True},
                    )
                    done += 1
                return redirect('..')
        else:
            form = NameReadingCsvForm()
        return render(request, 'admin/catalog/namereading_import.html', {
            **self.admin_site.each_context(request),
            'form': form,
            'title': '読みがな辞書：CSVで一括登録',
        })

