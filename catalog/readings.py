"""キャラ名・作品名の読みがな辞書まわり（アプリ画面と管理画面で共通）"""
import re

from .models import NameReading, Product, ensure_namereading_table

_kakasi = None
_auto_cache = {}


def auto_reading(text):
    """辞書にない名前の仮の読み（漢字も自動でひらがなに直す）"""
    global _kakasi
    if text in _auto_cache:
        return _auto_cache[text]
    try:
        if _kakasi is None:
            import pykakasi
            _kakasi = pykakasi.kakasi()
        r = ''.join(x['hira'] for x in _kakasi.convert(text))
    except Exception:
        r = text
    _auto_cache[text] = r
    return r


def split_name(name):
    """商品名からキャラ名・作品名を取り出す（管理画面のキャラ・作品ボタンと同じルール）"""
    from .admin import name_parts_until_stop
    parts = re.split(r'[ _　]', name)
    char = re.sub(r'【.*?】', '', parts[0]).strip() if parts else ''
    if not char and len(parts) > 1:
        char = re.sub(r'【.*?】', '', parts[1]).strip()
    work = ' '.join(name_parts_until_stop(parts[1:])).strip() if len(parts) > 1 else ''
    return char or '不明', work or '単体作品'


def load_dictionary():
    """{(種類, 商品名での表記): (正式名, 読み)} を返す"""
    ensure_namereading_table()
    out = {}
    for r in NameReading.objects.all():
        official = r.official_name.strip() or r.name
        out[(r.kind, r.name)] = (official, r.reading.strip() or auto_reading(official))
    return out


def resolve(kind, name, dictionary):
    """正式名と読みを返す。辞書になければ自動判定"""
    if (kind, name) in dictionary:
        return dictionary[(kind, name)]
    return name, auto_reading(name)


def sync_new_names():
    """商品にあって辞書にまだない名前を「未確認」として追加する。追加した件数を返す"""
    ensure_namereading_table()
    existing = set(NameReading.objects.values_list('kind', 'name'))
    new = []
    for name in Product.objects.values_list('name', flat=True):
        char, work = split_name(name)
        for kind, n in (('char', char), ('work', work)):
            if n in ('不明', '単体作品') or (kind, n) in existing:
                continue
            existing.add((kind, n))
            new.append(NameReading(kind=kind, name=n, reading=auto_reading(n), checked=False))
    if new:
        NameReading.objects.bulk_create(new)
    return len(new)
