"""部の自己紹介(/clubs/)を作る。

content/clubs/<id>.json のうち、部の了承(consent・consent_date・consent_by_role)がそろい、
入力の決まりを満たすものを掲載する。決まりは content/clubs/README.md。
generate_site から build_all(gs, stats) を呼ぶ。
"""
import datetime
import json
import re
import shutil
from html import escape
from pathlib import Path
from urllib.parse import urlsplit

from config import today_jst

CONTENT = Path(__file__).resolve().parent.parent / "content" / "clubs"

CONTACT_URL = ("https://media.tunakare.jp/contact/student/?utm_source=sports_clubs"
               "&utm_medium=referral&utm_campaign=club-intro")

# (キー, 表示名)。この並びで紹介ページに出す
FIELDS = [
    ("university", "大学"), ("sport", "競技"), ("gender", "男女"), ("members", "部員数"),
    ("practice_time", "練習日と時間"), ("practice_place", "練習場所"),
    ("beginners", "未経験者の受け入れ"), ("beginner_ratio", "初心者の割合"),
    ("cost", "費用の目安"), ("message", "雰囲気の一言"), ("visit", "見学の方法"),
    ("links", "公式SNS・サイト"), ("as_of", "情報の時点"),
]
REQUIRED = ("university", "sport", "gender", "as_of")
CONSENT_KEYS = ("consent", "consent_date", "consent_by_role")
ALLOWED_KEYS = {k for k, _ in FIELDS} | set(CONSENT_KEYS)

# 了承した人は役職で記録する。一覧にない書き方(氏名など)は受け付けない
ROLES = {"主将", "副将", "主務", "副務", "部長", "副部長", "監督", "顧問", "コーチ",
         "代表", "副代表", "マネージャー", "広報担当", "会計"}

EMAIL = re.compile(r"[\w.+-]+[@＠][\w-]+\.[\w.-]+")
PHONE = re.compile(r"(?<!\d)0\d{1,4}[-‐ー−() （）]?\d{1,4}[-‐ー−(） ）]?\d{3,4}(?!\d)")
BANNED_WORDS = ("自動", "協賛", "TUNAKARE", "唯一", "だけ", "準備中")


def _is_date(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return False
    try:
        datetime.date.fromisoformat(value)
    except ValueError:
        return False
    return True


def is_web_url(value):
    if not isinstance(value, str) or re.search(r"[\s\x00-\x1f]", value):
        return False
    try:
        u = urlsplit(value)
        return u.scheme in ("http", "https") and bool(u.hostname) and u.username is None
    except ValueError:
        return False


def validate(club, today=None):
    """掲載できない理由の一覧を返す。空なら掲載できる。"""
    if not isinstance(club, dict):
        return ["内容がオブジェクトではありません"]
    today = today or today_jst()
    errors = []
    if club.get("consent") is not True:
        errors.append("部の了承(consent: true)がありません")
    date = club.get("consent_date")
    if not _is_date(date) or datetime.date.fromisoformat(date) > today:
        errors.append("了承した日(consent_date)がないか、正しくありません")
    role = club.get("consent_by_role")
    if not isinstance(role, str) or not role or any(p not in ROLES for p in role.split("・")):
        errors.append("了承した人の役職(consent_by_role)は決められた役職名で書いてください")
    unknown = sorted(set(club) - ALLOWED_KEYS)
    if unknown:
        errors.append("決められていない項目があります(氏名や連絡先は載せません): " + ", ".join(unknown))
    for key in REQUIRED:
        if not str(club.get(key, "")).strip():
            errors.append(f"必須の項目がありません: {key}")
    links = club.get("links", [])
    if not isinstance(links, list) or not all(is_web_url(u) for u in links):
        errors.append("links は http か https のURLの一覧にしてください")
    for key, value in club.items():
        if key == "links" or key in CONSENT_KEYS:
            continue
        if not isinstance(value, (str, int)) or isinstance(value, bool):
            errors.append(f"{key} は文字か数で書いてください")
            continue
        text = str(value)
        if EMAIL.search(text) or PHONE.search(text):
            errors.append(f"{key} に連絡先らしき文字があります")
        if any(w in text for w in BANNED_WORDS):
            errors.append(f"{key} にこのサイトで使わない語があります")
    return errors


def load_clubs(directory=None, today=None):
    """(掲載する部, {載せなかったファイル名: 理由}) を返す。"""
    directory = Path(directory or CONTENT)
    clubs, rejected = [], {}
    for f in sorted(directory.glob("*.json")):
        try:
            data = json.loads(f.read_text(encoding="utf-8-sig"))
        except (ValueError, OSError):
            rejected[f.name] = ["JSONとして読めません"]
            continue
        errors = validate(data, today)
        if not re.fullmatch(r"[a-z0-9-]+", f.stem) or f.stem == "index":
            errors.append("ファイル名(id)は半角の小文字・数字・ハイフンにしてください")
        if errors:
            rejected[f.name] = errors
        else:
            clubs.append(dict(data, id=f.stem))
    return clubs, rejected


def _title(club):
    return f'{club["university"]} {club["sport"]}部（{club["gender"]}）'


def _value(club, key):
    if key == "links":
        items = club.get("links") or []
        if not items:
            return "記載なし"
        return "<br>".join(
            f'<a href="{escape(u)}" rel="noopener nofollow" target="_blank">{escape(u)}</a>' for u in items)
    value = str(club.get(key, "")).strip()
    return escape(value) if value else "記載なし"


def render_detail(club):
    rows = "".join(f'<tr><th>{escape(label)}</th><td>{_value(club, key)}</td></tr>' for key, label in FIELDS)
    return (f'<h1>{escape(_title(club))}</h1>'
            '<p class="lead">部員が自分たちの部を紹介するページです。内容は部の了承を得て掲載しています。</p>'
            f'<div class="tbl"><table class="detail"><tbody>{rows}</tbody></table></div>')


def _groups(clubs, key, heading):
    names = sorted({str(c[key]) for c in clubs})
    out = [f"<h2>{escape(heading)}</h2>"]
    for name in names:
        lis = "".join(f'<li><a href="{c["id"]}/index.html">{escape(_title(c))}</a></li>'
                      for c in clubs if str(c[key]) == name)
        out.append(f"<h3>{escape(name)}</h3><ul>{lis}</ul>")
    return "".join(out)


def render_index(clubs):
    items = "".join(f"<tr><th>{escape(label)}</th><td>{escape(note)}</td></tr>" for label, note in [
        ("大学・競技・男女", "どの部の紹介かが分かる情報"),
        ("部員数", "人数と、数えた時点"),
        ("練習日と時間・練習場所", "曜日、時間帯、場所"),
        ("未経験者の受け入れ・初心者の割合", "受け入れの有無と、分かる範囲の割合"),
        ("費用の目安", "部費、用具、遠征などの目安"),
        ("雰囲気の一言", "部員の言葉で短く"),
        ("見学の方法", "見学できる時期と申し込み先（部の公式の窓口）"),
        ("公式SNS・サイト", "部が運営しているもの"),
        ("情報の時点", "内容を確認した年月")])
    body = ['<h1>部の自己紹介</h1>',
            '<p class="lead">大学の運動部を、部員のみなさんが自分たちの言葉で紹介するページです。</p>']
    if clubs:
        body.append(_groups(clubs, "sport", "競技から探す"))
        body.append(_groups(clubs, "university", "大学から探す"))
    body.append('<h2>掲載する部を募集しています</h2>'
                '<p>掲載の費用はかかりません。部の了承を得てから載せます。掲載の後でも取り下げができます。</p>'
                '<h2>掲載までの流れ</h2><ol><li>部から連絡する</li><li>内容を確認する</li>'
                '<li>部として了承する</li><li>掲載する</li></ol>'
                '<h2>載る項目</h2>'
                f'<div class="tbl"><table class="detail"><tbody>{items}</tbody></table></div>'
                '<h2>個人の情報について</h2>'
                '<p>部員の氏名、電話番号、メールアドレスなど、個人の連絡先は公開しません。'
                '了承した人は役職で記録し、公開するページには個人の名前を載せません。</p>'
                '<h2>連絡先</h2>'
                '<p>学生団体向けの問い合わせフォームから連絡してください。「お問い合わせ目的」は'
                '「取材のご相談」を選び、備考欄に「部の自己紹介の掲載」と書いてください。'
                '取り下げの連絡も同じフォームで受け付けます。</p>'
                f'<p><a class="cta" href="{escape(CONTACT_URL)}" rel="noopener">掲載について問い合わせる</a></p>')
    return "".join(body)


def build_all(gs, stats=None):
    clubs, rejected = load_clubs()
    # 取り下げた部のページが残らないように、毎回作り直す
    shutil.rmtree(gs.SITE / "clubs", ignore_errors=True)
    footer = "部の紹介は各部の申告をもとに、部の了承を得て掲載しています。最新の情報は各部の公式の発信でご確認ください。"
    gs.write_page("clubs/", gs.page(
        "clubs/", f"部の自己紹介 | {gs.SITE_NAME}", render_index(clubs),
        desc="大学の運動部を部員が紹介するページ。掲載する部を募集しています。",
        crumbs=[("index.html", "トップ")], footer_text=footer))
    for club in clubs:
        path = f"clubs/{club['id']}/"
        gs.write_page(path, gs.page(
            path, f"{_title(club)} | {gs.SITE_NAME}", render_detail(club),
            desc=f"{_title(club)}の練習日、部員数、見学の方法などを紹介します。",
            crumbs=[("index.html", "トップ"), ("clubs/index.html", "部の自己紹介")], footer_text=footer))
    for name, errors in rejected.items():
        print(f"clubs: {name} は掲載しません: {' / '.join(errors)}")
    return {"clubs": len(clubs), "rejected": len(rejected)}
