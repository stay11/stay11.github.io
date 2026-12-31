#!/usr/bin/env python3
"""パスモンシリーズの一覧ページ（passmon/index.html）を作る。

App Store の公開情報（iTunes Lookup API）から、開発者のアプリのうち
「〜のたまご」「パスモン」「ホシタン」を含むものだけを集め、分野ごとに並べる。
アプリを足したり名前を変えたりしたら、これを実行し直して push するだけでよい。

    python3 tools/make_passmon.py
"""
import html, json, re, urllib.request
from datetime import date
from pathlib import Path

DEVELOPER_ID = 1584980968
# 配信停止にしたばかりで、App Store の情報からまだ消えていないアプリ（消えたら外してよい）
STOPPED = {6504126645, 6636545123,               # 浄化槽管理士・浄化槽設備士（2026-12-21）
           1604027474, 1606403811, 1606375640,   # TOEIC・ビジネス法則・脳トレ計算（2026-12-21）
           1607625619, 6748744035,               # イラスト英単語・イラスト-スペイン語（2026-12-21）
           1604124126, 6739155031, 1606604225,   # 対義語(英語)・獣医師・ヒンディー語（2026-12-21）
           1604779850,                           # 理容師（美容師・理容師 5.0 へ・2026-12-21）
           6739162254}                           # 知的財産管理技能2級（知財検定3級・2級 2.0 へ・2026-12-22）
OUT = Path(__file__).resolve().parent.parent / "passmon" / "index.html"

# 分野の判定（上から順に見て、最初に当てはまった分野に入れる）
CATEGORIES = [
    ("medical", "医療・福祉・栄養", ["看護", "医師", "歯科", "薬", "登録販売者", "介護", "ケアマネ", "保健師", "助産師", "理学療法",
                               "作業療法", "柔道整復", "鍼灸", "あん摩", "臨床", "放射線", "救急救命", "栄養", "心理", "獣医", "調理師"]),
    ("build", "建設・設備・電気・機械", ["施工管理", "ボイラー", "冷凍", "電気", "危険物", "消防", "測量", "建築", "クレーン", "エックス線",
                                 "管工事", "土木", "建設機械", "下水道", "浄化槽", "給水装置", "高圧ガス", "機械保全", "発破", "潜水",
                                 "公害防止", "小型船舶"]),
    ("law", "法律・不動産・会計・ビジネス", ["宅建", "管理業務", "不動産", "土地家屋", "弁理士", "知的財産", "知財", "行政書士", "社労士", "FP",
                                    "会計", "簿記", "勘定科目", "衛生管理者", "ビジネス", "ショートカット"]),
    ("it", "IT・情報処理", ["IT", "システム", "ネットワーク", "プロジェクトマネージャ", "エンベデッド", "情報処理", "基本情報"]),
    ("life", "美容・生活", ["美容", "理容"]),
    ("teach", "教育・受験", ["教員", "中学受験", "小学", "古文", "元素"]),
    ("lang", "語学・単語", ["語", "英単語", "TOEIC", "英検"]),
    ("culture", "教養・雑学", [""]),
]


# 1つのアプリに入っている資格・分野。一覧の名前の下に出し、検索にもかける。
#   「出す」＝カードに見せる名前 ／「検索だけ」＝略称・読み・昔の名前など、見せないが検索で見つかる言葉
# 公開中のバージョンに入っているものだけを書く。次のバージョンで増える資格は ADDED に書いておくと、
# App Store のアプリ名にその言葉が入った日から自動で足される。
INCLUDED = {
    1609821660: (["ITパスポート", "基本情報技術者", "情報セキュリティマネジメント", "応用情報技術者（午前）", "高度試験 午前Ⅰ",
                  "情報処理安全確保支援士", "ネットワークスペシャリスト", "データベーススペシャリスト", "プロジェクトマネージャ",
                  "システムアーキテクト", "システム監査技術者", "エンベデッドシステムスペシャリスト", "ITストラテジスト", "ITサービスマネージャ"],
                 "アイパス iパス IPA FE AP SG SC NW DB PM SA AU ES ST SM セキスペ 情報処理技術者試験 応用情報 基本情報 情報セキュリティ 高度試験 午前2 午前1 じょうほうしょり"),
    1609748443: (["第三種冷凍機械責任者", "2級ボイラー技士", "危険物取扱者 乙種第4類・甲種・丙種", "第二種電気工事士・第一種電気工事士（学科）",
                  "電験三種", "ビル管理士", "エネルギー管理士 課目I", "消防設備士 甲種第4類・乙種第4類・第6類・第7類"],
                 "ビルメン ビルメンテナンス 4点セット 三種の神器 三冷 3冷 第3種冷凍 二級ボイラー 乙4 乙四 電工 電気工事士 第2種電気工事士 第1種電気工事士 電気主任技術者 第三種電気主任技術者 電験3種 ビル管 建築物環境衛生管理技術者 エネ管 消防設備士 甲4 乙6 乙7"),
    1610513378: (["管工事施工管理技士 1級・2級", "土木施工管理技士 1級・2級", "建築施工管理技士 1級・2級", "電気工事施工管理技士 1級・2級",
                  "電気通信工事施工管理技士 1級・2級", "造園施工管理技士 1級・2級", "建設機械施工管理技士 1級・2級（第1種・第2種・第4種）"],
                 "施工管理技士補 一次検定 第一次検定 セコカン 建設機械施工技士"),
    6739162385: (["工事担任者 総合通信・第1級デジタル通信・第2級デジタル通信", "電気通信主任技術者 伝送交換・線路"],
                 "工担 工担者 こうじたんにんしゃ AI・DD総合種 DD1種 DD3種 電通主任 電気通信の工事担任者"),
    6739159753: (["機械保全技能士 2級・3級", "自主保全士 1級・2級", "QC検定 2級・3級"], "品質管理検定 技能検定"),
    6753636042: (["丙種化学（液石・特別）", "乙種化学", "乙種機械", "第一種販売主任者", "第二種販売主任者"],
                 "高圧ガス製造保安責任者 液化石油ガス LPガス 第1種販売 第2種販売"),
    1604396677: (["介護福祉士", "社会福祉士", "精神保健福祉士"], "ソーシャルワーカー PSW MHSW ふりがな かいご"),
    6739155015: (["看護師", "准看護師", "保健師", "助産師"], "看護師国家試験 看護学生 かんごし"),
    6739160234: (["FP技能検定 2級・3級", "社会保険労務士", "貸金業務取扱主任者"], "貸金 かしきん ファイナンシャルプランナー ファイナンシャル・プランニング技能士 FP2級 FP3級 社労士"),
    6636516410: (["司法試験（短答式）", "司法試験予備試験（短答式）", "弁理士（短答式）"], "弁護士 知的財産 特許"),
    6739162707: (["行政書士", "司法書士", "土地家屋調査士"], "調査士 測量士"),
    6444084448: (["賃貸不動産経営管理士", "管理業務主任者", "マンション管理士"], "賃管 管業 マン管"),
    1609752914: (["1級ボイラー技士", "特級ボイラー技士", "普通ボイラー溶接士", "特別ボイラー溶接士", "ボイラー整備士"], "一級ボイラー"),
    1609697004: (["第二種冷凍機械責任者", "第一種冷凍機械責任者"], "二冷 2冷 一冷 1冷 第2種冷凍 第1種冷凍 高圧ガス"),
    1609565225: (["測量士補", "測量士（午前）"], ""),
    6639586525: (["小型船舶操縦士 1級・2級・特殊", "第二級海上特殊無線技士"], "ボート免許 船舶免許 水上オートバイ ジェットスキー 二級海上特殊無線"),
    6739161296: (["下水道技術検定 第1種・第2種・第3種", "下水道管理技術認定試験（管路施設）"], "下水道1種 下水道2種 下水道3種"),
    6739158381: (["大気関係 第1〜4種", "水質関係 第1〜4種", "特定粉じん", "一般粉じん"], "公害防止管理者 大気1種 水質1種 大気4種 水質4種"),
    1610102828: (["クレーン・デリック運転士（クレーン限定）", "クレーン・デリック運転士（限定なし）"], "天井クレーン"),
    1609756726: (["エックス線作業主任者", "ガンマ線透過写真撮影作業主任者"], "X線 レントゲン"),
    1603961995: (["はり師", "きゅう師", "あん摩マッサージ指圧師"], "鍼灸 はりきゅう あんま あマ指"),
    1608359883: (["理学療法士", "作業療法士"], "PT OT リハビリ"),
    1608763027: (["臨床工学技士", "第2種ME技術実力検定試験"], "CE ME2種 第2種ME"),
    6754498244: (["教職教養", "一般教養"], "教員採用試験 教採 先生 教師"),
    6630366560: (["中学受験の理科", "中学受験の社会"], "小学生 小学理科 小学社会 小3 小4 小5 小6 地理 歴史 公民"),
    1609064784: (["中学 古文・漢文", "高校 古文単語", "古典文法", "古文常識・文学史", "漢文", "百人一首"], "国語 古典"),
    1609535902: (["物理", "化学", "生物", "地学", "元素記号・化学式"], "高校理科 周期表 理科"),
    1604085204: (["慣用句", "ことわざ", "四字熟語", "故事成語", "対義語・類義語", "カタカナ語", "漢字（漢検10級〜1級の目安）"], "漢検 漢字検定 国語 語彙"),
    6748816633: (["暮らしのなぜ", "宇宙・天文", "人体・健康", "生き物", "地球・天気", "化学・物理", "科学の歴史", "テクノロジー"], "雑学 豆知識 理科"),
    1606464963: (["Windows", "Mac"], "ウィンドウズ マック Excel エクセル パソコン"),
    # 単語アプリのホシタン
    6796210199: (["学年別 小学〜大学・社会人", "英検 5級〜1級", "TOEIC", "IELTS", "TOEFL"], "ほしたん 英語 英単語 英熟語 中学英語 高校英語 大学受験 トーイック"),
    1606509100: (["西検 6級〜3級", "DELE A1〜B1相当"], "ほしたん スペイン語検定 スペイン語技能検定"),
    1606909055: (["ドイツ語（独検5〜2級相当）", "韓国語（ハン検5〜準2級相当）", "中国語（HSK1〜4級相当）", "フランス語（仏検5〜準2級相当）"],
                 "ほしたん ドイツ語検定 ハングル検定 TOPIK 中検 フランス語検定"),
    1608742136: (["イタリア語（伊検5〜準2級相当）", "ロシア語（露検4〜2級相当）", "ポルトガル語（ブラジル）"], "ほしたん イタリア語検定 ロシア語検定"),
    1606589821: (["ベトナム語（ベト検準6〜4級相当）", "インドネシア語（E〜B級相当）", "タイ語（5〜準2級相当）"],
                 "ほしたん ベトナム語検定 インドネシア語検定 タイ語検定"),
    # 1つの資格のアプリは、略称と読みだけ
    1584980966: ([], "宅地建物取引士 宅建試験 たっけん 不動産"),
    1607538465: ([], "介護支援専門員 ケアマネジャー ケアマネージャー"),
    6444859963: ([], "登販 医薬品 とうろくはんばいしゃ"),
    1604045679: ([], "第一種衛生管理者 衛生管理者1種 一種衛生 えいせいかんりしゃ"),
    1604048354: ([], "第二種衛生管理者 衛生管理者2種 二種衛生 えいせいかんりしゃ"),
    1607822035: ([], "医学部 国試 CBT"),
    1608529643: ([], "放射線技師 レントゲン"),
    1604147404: ([], "検査技師"),
    1609550063: ([], "栄養士 かんりえいようし"),
    1606493151: ([], "心理士 こうにんしんりし"),
    6739161185: ([], "給水 水道"),
    6636471389: ([], "CPA 企業法 監査論 財務会計論 管理会計論"),
    1608025690: ([], "日商簿記 簿記3級 簿記2級 仕訳 ぼき"),
    6739162226: (["知的財産管理技能検定 3級・2級（学科・実技）"], "知財検定 知的財産管理技能士 知財3級 知財2級 ちざい 特許 著作権 商標"),
    1610118902: ([], "移動式クレーン ラフター"),
}

# 次のバージョンで増える資格： id → (アプリ名に入る言葉, 足す名前, 検索だけの言葉)
ADDED = {
    6753636042: ("ガス主任", ["ガス主任技術者 甲種・乙種・丙種"], "都市ガス"),
    6754498244: ("保育士", ["保育士"], "ほいくし 保育"),
    1604048354: ("運行管理者", ["第2種衛生管理者", "運行管理者 貨物・旅客"], "運管 うんこうかんりしゃ"),
    1604077408: ("理容師", ["美容師", "理容師"], ""),
    1608025690: ("3級・2級", ["日商簿記3級", "日商簿記2級（商業・工業）", "勘定科目"], ""),
}


# 「勉強のおとも」：資格のアプリではないが、いちばん上に載せる自作アプリ（2026-12-24 利用者の決定）。
# id → (アプリ名に入る言葉（この名前になるまで載せない）, 出す名前, 一言, 検索だけの言葉)
COMPANIONS = {
    6795430807: ("スピードロック", "スピードロック", "勉強中、パスモン以外のアプリを決めた時間だけロック",
                 "スマホ制限 アプリ制限 集中 ポモドーロ スクリーンタイム"),
}


def included_of(app):
    show, hidden = INCLUDED.get(app["trackId"], ([], ""))
    if app["trackId"] in ADDED:
        word, more, more_hidden = ADDED[app["trackId"]]
        if word in app["trackName"]:
            show, hidden = show + more, hidden + " " + more_hidden
    return show, hidden


def fetch_apps():
    url = f"https://itunes.apple.com/lookup?id={DEVELOPER_ID}&entity=software&country=jp&limit=300"
    with urllib.request.urlopen(url, timeout=30) as r:
        data = json.load(r)["results"]
    apps = [a for a in data if a.get("wrapperType") == "software"]
    apps = [a for a in apps if a["trackId"] not in STOPPED]
    companions = [a for a in apps if a["trackId"] in COMPANIONS and COMPANIONS[a["trackId"]][0] in a["trackName"]]
    return [a for a in apps if any(w in a["trackName"] for w in ("たまご", "パスモン", "ホシタン"))], companions


def is_hoshitan(a) -> bool:
    """単語アプリのホシタン。語学・単語の先頭に、名前の「ホシタン」を残して並べる"""
    return "ホシタン" in a["trackName"]


def display_name(name: str) -> str:
    import unicodedata
    name = unicodedata.normalize("NFKC", name)
    name = re.sub(r"[-ー－]\s*パスモン$", "", name)
    # どの名前にも付く「過去問」「問題集」は出さない（検索では見つかるように main で足す・2026-12-31）
    name = re.sub(r"\s+(過去問|問題集)(?=\s|$)", "", name)
    return name.strip()


def category_of(name: str) -> str:
    import unicodedata
    name = unicodedata.normalize("NFKC", name)   # 濁点が分かれた文字（ボ＝ホ＋゛）などをそろえてから見る
    # 「語」は「用語」「単語」などにも入るので、語学は国の名前つき・英単語・TOEIC だけにする
    for key, _, words in CATEGORIES:
        for w in words:
            if key == "lang" and w == "語" and not re.search(r"(英|中国|韓国|スペイン|フランス|ドイツ|イタリア|ロシア|ポルトガル|タイ|ベトナム|ヒンディー|インドネシア)語", name):
                continue
            if w in name:
                return key
    return "culture"


def card(a, name, words, sub):
    icon = a.get("artworkUrl100", "").replace("100x100bb", "120x120bb")
    link = f"https://apps.apple.com/jp/app/id{a['trackId']}"
    return (f'<a class="app" href="{link}" data-name="{html.escape(name)}" data-words="{html.escape(words)}">'
            f'<img src="{html.escape(icon)}" alt="" width="56" height="56" loading="lazy">'
            f'<span class="name">{html.escape(name)}{sub}</span>'
            f'<span class="get">入手</span></a>')


def main():
    apps, companions = fetch_apps()
    groups = {key: [] for key, _, _ in CATEGORIES}
    for a in apps:
        groups["lang" if is_hoshitan(a) else category_of(a["trackName"])].append(a)
    for g in groups.values():
        g.sort(key=lambda a: (not is_hoshitan(a), a["trackId"] != 6796210199, display_name(a["trackName"])))

    chips, sections = [], []
    for key, label, _ in CATEGORIES:
        items = groups[key]
        if not items:
            continue
        chips.append(f'<a class="chip" href="#{key}">{html.escape(label)}<span>{len(items)}</span></a>')
        cards = []
        for a in items:
            name = display_name(a["trackName"])
            show, hidden = included_of(a)
            kinds = [w for w in ("過去問", "問題集") if w in a["trackName"]]
            words = " ".join([name] + show + [hidden] + kinds).strip()
            sub = f'<small>{"／".join(f"<i>{html.escape(x)}</i>" for x in show)}</small>' if show else ""
            cards.append(card(a, name, words, sub))
        sections.append(f'<section id="{key}"><h2>{html.escape(label)}<span>{len(items)}本</span></h2>'
                        f'<div class="grid">{"".join(cards)}</div></section>')

    if companions:   # 本数には数えない
        cards = []
        for a in companions:
            _, name, note, hidden = COMPANIONS[a["trackId"]]
            cards.append(card(a, name, f"{name} {note} {hidden}", f"<small>{html.escape(note)}</small>"))
        sections.insert(0, f'<section id="companion"><h2>勉強のおとも</h2><div class="grid">{"".join(cards)}</div></section>')

    page = TEMPLATE.replace("{{COUNT}}", str(len(apps))) \
                   .replace("{{CHIPS}}", "".join(chips)) \
                   .replace("{{SECTIONS}}", "".join(sections)) \
                   .replace("{{UPDATED}}", date.today().strftime("%Y年%-m月%-d日"))
    OUT.write_text(page, encoding="utf-8")
    print(f"{len(apps)} apps → {OUT}")


TEMPLATE = """<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>パスモンシリーズ</title>
<meta name="description" content="過去問・単語・教養を、たまごからモンスターを育てながら学べる「パスモン」シリーズと、単語アプリ「ホシタン」の一覧です。">
<style>
:root{--bg:#F3F5FA;--card:#FFFFFF;--border:#DCE3F0;--text:#1C2845;--sub:#5B6785;--accent:#4263EB;--chip:#E7EDFF;--field:#FFFFFF}
@media (prefers-color-scheme: dark){:root{--bg:#00071F;--card:#1A2442;--border:#28355E;--text:#FFFFFF;--sub:#A9B4D0;--accent:#6F8BFF;--chip:#1D2D66;--field:#24315C}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);font-family:-apple-system,BlinkMacSystemFont,"Hiragino Sans","Hiragino Kaku Gothic ProN",sans-serif;line-height:1.6}
header{padding:28px 16px 8px;max-width:960px;margin:0 auto}
h1{font-size:26px;margin:0 0 4px;font-weight:800}
.search{position:sticky;top:0;z-index:2;background:var(--bg);padding:12px 16px;max-width:960px;margin:0 auto}
.search label{display:block;font-size:14px;font-weight:800;margin:0 0 6px}
.box{display:flex;align-items:center;gap:10px;background:var(--field);border:2px solid var(--accent);border-radius:14px;padding:0 6px 0 14px;box-shadow:0 2px 10px rgba(66,99,235,.18)}
.box:focus-within{box-shadow:0 0 0 4px rgba(66,99,235,.28)}
.box svg{flex:none;color:var(--accent)}
.box input{flex:1;min-width:0;font-size:17px;padding:13px 0;border:0;outline:0;background:transparent;color:var(--text);-webkit-appearance:none;appearance:none}
.box input::-webkit-search-cancel-button{display:none}
.box input::placeholder{color:var(--sub);opacity:1}
.box button{flex:none;width:40px;height:40px;border:0;background:transparent;color:var(--sub);cursor:pointer;display:none;align-items:center;justify-content:center}
.box.on button{display:flex}
.count{font-size:13px;color:var(--sub);margin:8px 0 0;display:none}
.chips{display:flex;gap:8px;overflow-x:auto;padding:4px 16px 12px;max-width:960px;margin:0 auto;scrollbar-width:none}
.chip{flex:none;text-decoration:none;color:var(--text);background:var(--chip);border-radius:999px;padding:6px 12px;font-size:13px;font-weight:700}
.chip span{margin-left:6px;color:var(--sub);font-weight:600}
main{max-width:960px;margin:0 auto;padding:0 16px 40px}
section{margin-top:18px;scroll-margin-top:72px}
h2{font-size:17px;margin:0 0 10px;display:flex;align-items:baseline;gap:8px}
h2 span{font-size:12px;color:var(--sub);font-weight:600}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:10px}
.app{display:flex;align-items:center;gap:12px;padding:10px 12px;background:var(--card);border:1px solid var(--border);border-radius:16px;text-decoration:none;color:var(--text)}
.app img{border-radius:13px;flex:none;background:var(--border)}
.name{flex:1;font-size:15px;font-weight:700;min-width:0}
.name small{display:block;margin-top:3px;font-size:12px;font-weight:500;line-height:1.55;color:var(--sub)}
.name i{font-style:normal}
.name i.hit{color:var(--accent);font-weight:800}
.get{flex:none;font-size:13px;font-weight:800;color:var(--accent);background:var(--chip);border-radius:999px;padding:5px 14px}
.empty{color:var(--sub);text-align:center;padding:24px 0;display:none}
footer{max-width:960px;margin:0 auto;padding:0 16px 32px;color:var(--sub);font-size:12px}
</style>
</head>
<body>
<header>
<h1>パスモンシリーズ</h1>
</header>
<div class="search">
<label for="q">アプリを検索</label>
<div class="box" id="box"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5 21 21"/></svg>
<input id="q" type="search" placeholder="資格名・科目名を入力" autocomplete="off" enterkeyhint="search">
<button type="button" id="clear" aria-label="入力を消す"><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"/></svg></button></div>
<p class="count" id="count" role="status"></p>
</div>
<nav class="chips">{{CHIPS}}</nav>
<main>{{SECTIONS}}<p class="empty" id="empty">見つかりませんでした。別の言葉でお試しください。</p></main>
<footer>App Store の情報をもとに作成（{{UPDATED}}更新）。リンク先は App Store です。<br><a href="terms.html" style="color:inherit">利用規約</a>　／　<a href="privacy.html" style="color:inherit">プライバシーポリシー</a></footer>
<script>
const $=id=>document.getElementById(id),q=$('q'),empty=$('empty'),count=$('count'),box=$('box');
// 全角・半角、大文字・小文字、ひらがな・カタカナ、「・」や空白の違いを無視して探す。空白で区切った言葉はすべて含むもの
const norm=s=>s.normalize('NFKC').toLowerCase().replace(/[\\u3041-\\u3096]/g,c=>String.fromCharCode(c.charCodeAt(0)+0x60)).replace(/[\\s・･()（）]/g,'');
const apps=[...document.querySelectorAll('.app')].map(el=>({el,parts:el.dataset.words.split(' ').map(norm),all:norm(el.dataset.words),tags:[...el.querySelectorAll('i')].map(t=>[t,norm(t.textContent)])}));
function search(){const words=q.value.split(/[\\s\\u3000]+/).map(norm).filter(Boolean);let n=0;
apps.forEach(a=>{const hit=words.every(w=>/^[a-z0-9]{1,2}$/.test(w)?a.parts.some(p=>p.startsWith(w)):a.all.includes(w));a.el.style.display=hit?'':'none';if(hit)n++;
a.tags.forEach(([t,v])=>t.classList.toggle('hit',words.some(w=>v.includes(w))));});
document.querySelectorAll('section').forEach(s=>{s.style.display=[...s.querySelectorAll('.app')].some(a=>a.style.display!=='none')?'':'none';});
const on=words.length>0;box.classList.toggle('on',q.value!=='');empty.style.display=n?'none':'block';document.querySelector('.chips').style.display=on?'none':'';
count.style.display=on&&n?'block':'none';count.textContent=n+'本見つかりました';}
q.addEventListener('input',search);$('clear').addEventListener('click',()=>{q.value='';search();q.focus();});
if(q.value)search();
</script>
</body>
</html>
"""

if __name__ == "__main__":
    main()
