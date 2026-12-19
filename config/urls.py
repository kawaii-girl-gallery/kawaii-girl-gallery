from django.contrib import admin
from django.urls import path
from django.conf import settings
from django.conf.urls.static import static
from django.views.generic import TemplateView

from catalog import views as catalog_views

urlpatterns = [
    path('admin/', admin.site.urls),

    # スマホ・タブレット用アプリ画面
    path('app/', catalog_views.app_home, name='app_home'),
    # PWA（アプリ化）用。サイトの一番上で配信する必要がある
    path('sw.js', TemplateView.as_view(template_name='app/sw.js', content_type='application/javascript'), name='sw'),
]

# 開発環境で画像を表示するための設定
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
