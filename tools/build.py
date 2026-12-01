#!/usr/bin/env python3
"""Сборка сайта NATURA CIRCA NOS. Запуск: python3 tools/build.py  ->  папка _site/
Сборка НИКОГДА не останавливается из-за недостающих данных: проблемы выводятся списком замечаний."""
import json, re, shutil, html, datetime
from pathlib import Path
try:
    from PIL import Image, ImageChops
except ImportError:
    Image = None

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "_site"
CFG = json.loads((ROOT / "site.json").read_text("utf-8"))
BASE = CFG.get("base_url", "").rstrip("/")
IMG = {".jpg", ".jpeg", ".png", ".webp", ".avif", ".gif"}
WARN = []

def warn(m):
    WARN.append(m); print("ВНИМАНИЕ:", m)

def esc(s): return html.escape(str(s), quote=True)
def natural(p): return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", p.name)]

# ---------- мини-Markdown ----------
def inline(t):
    t = esc(t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"(?<!\*)\*(?!\s)(.+?)(?<!\s)\*(?!\*)", r"<em>\1</em>", t)
    t = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", r'<a href="\2">\1</a>', t)
    t = re.sub(r"\[((?:сверить|проверить|уточнить|добавить|заполнить|указать)[^\]]*)\]",
               r'<mark class="todo">[\1]</mark>', t, flags=re.I)
    return t

def md(text):
    out, para, lst = [], [], None
    def fp():
        nonlocal para
        if para: out.append("<p>" + inline(" ".join(para)) + "</p>"); para = []
    def fl():
        nonlocal lst
        if lst: out.append(f"</{lst}>"); lst = None
    for line in text.splitlines():
        s = line.strip()
        m = re.match(r"^(#{1,4})\s+(.*)", s)
        if not s: fp(); fl(); continue
        if m:
            fp(); fl(); n = max(3, min(len(m.group(1)), 4)); out.append(f"<h{n}>{inline(m.group(2))}</h{n}>"); continue
        b = re.match(r"^[-*]\s+(.*)", s); o = re.match(r"^\d+\.\s+(.*)", s)
        if b or o:
            fp(); tag = "ul" if b else "ol"
            if lst != tag: fl(); out.append(f"<{tag}>"); lst = tag
            out.append("<li>" + inline((b or o).group(1)) + "</li>"); continue
        if s.startswith(">"): fp(); fl(); out.append("<blockquote>" + inline(s[1:].strip()) + "</blockquote>"); continue
        fl(); para.append(s)
    fp(); fl()
    return "\n".join(out)

def frontmatter(text):
    meta = {}
    if text.startswith("---"):
        parts = text.split("---", 2)
        if len(parts) == 3:
            for l in parts[1].splitlines():
                if ":" in l: k, v = l.split(":", 1); meta[k.strip()] = v.strip()
            return meta, parts[2].strip()
    return meta, text

# ---------- подписи интерфейса ----------
LB = {
 "ru": dict(home="Главная", plants="Растения", family="Семейство", toc="На странице", sources="Источники", checked="Проверено",
            draft="Материал в работе: тексты требуют сверки с источниками. Жёлтым отмечены места, которые ещё нужно проверить.",
            plate="Таблица", photo="В природе", gallery="Дополнительные изображения", months="Когда собирать",
            legend_h="сбор", legend_f="цветение", editor="редактор", articles="Статьи",
            sec=dict(description="Ботаническое описание и как узнать", safety="Безопасность и двойники", habitat="Где растёт",
                     calendar="Когда собирать", use="Использование", recipes="Рецепты", harvest="Сбор и заготовка",
                     medicine="Применение в народной медицине")),
 "en": dict(home="Home", plants="Plants", family="Family", toc="On this page", sources="Sources", checked="Reviewed",
            draft="Work in progress: texts need checking against sources.", plate="Plate", photo="In nature",
            gallery="More images", months="When to harvest", legend_h="harvest", legend_f="flowering", editor="editor", articles="Articles",
            sec=dict(description="Botanical description and identification", safety="Safety and look-alikes", habitat="Habitat",
                     calendar="When to harvest", use="Uses", recipes="Recipes", harvest="Harvesting and preserving",
                     medicine="Traditional medicine")),
 "fr": dict(home="Accueil", plants="Plantes", family="Famille", toc="Sur cette page", sources="Sources", checked="Vérifié",
            draft="Contenu en cours de rédaction : textes à vérifier avec les sources.", plate="Planche", photo="Dans la nature",
            gallery="Autres images", months="Quand récolter", legend_h="récolte", legend_f="floraison", editor="éditeur", articles="Articles",
            sec=dict(description="Description botanique et identification", safety="Sécurité et sosies", habitat="Habitat",
                     calendar="Quand récolter", use="Usages", recipes="Recettes", harvest="Récolte et conservation",
                     medicine="Médecine traditionnelle")),
}
CATL = {"ru": dict(edible="Съедобное", berry="Ягоды", nut="Орехи", spice="Пряное", medicinal="Лекарственное", poisonous="Ядовитое"),
        "en": dict(edible="Edible", berry="Berries", nut="Nuts", spice="Spice", medicinal="Medicinal", poisonous="Poisonous"),
        "fr": dict(edible="Comestible", berry="Baies", nut="Noix", spice="Épice", medicinal="Médicinale", poisonous="Toxique")}
ORDER = ["description", "safety", "habitat", "calendar", "use", "recipes", "harvest", "medicine"]
MONTHS = {"ru": "ЯФМАМИИАСОНД", "en": "JFMAMJJASOND", "fr": "JFMAMJJASOND"}
GROUPS = ["plate", "photo", "detail", "double", "recipe"]

# ---------- шапка и подвал из index.html ----------
INDEX = (ROOT / "index.html").read_text("utf-8")
def block(name):
    m = re.search(rf"<!--{name}-->(.*?)<!--/{name}-->", INDEX, re.S)
    return m.group(1) if m else ""
def deep(s, up="../../../"):
    return s.replace('"./', f'"{up}').replace(" ./assets/", f" {up}assets/")
HDR, FTR = deep(block("HEADER")), deep(block("FOOTER"))
HEAD_FONTS = '<link href="https://fonts.googleapis.com/css2?family=Spectral:ital,wght@0,400;0,600;1,400&family=Inter:wght@400;500;600&display=swap" rel="stylesheet">'

def url(path): return f"{BASE}/{path}" if BASE else f"/{path}"

# ---------- загрузка растений ----------
def img_group(name):
    for g in GROUPS:
        if name.startswith(g + "-"): return g
    return "other"


NAME_OK = re.compile(r"^(?:(?:plate|photo|detail)-\d{2}|(?:double|recipe)-[a-z0-9]+(?:-[a-z0-9]+)*-\d{2})\.(?:jpg|webp)$")
RATIO = {"plate": 2 / 3, "double": 2 / 3, "photo": 4 / 3, "detail": 4 / 3, "recipe": 4 / 3}
MINPX = {"plate": (800, 1200), "double": (800, 1200), "photo": (1000, 750), "detail": (1000, 750), "recipe": (1000, 750)}

def check_image(slug, f, group):
    """Проверка требований к изображениям. Только замечания, сборка не останавливается."""
    n = f"{slug}/{f.name}"
    if group == "other" or not NAME_OK.match(f.name):
        warn(f"{n}: имя не по правилам (латиница в нижнем регистре, plate-01.jpg, photo-01.jpg, detail-01.jpg, double-название-01.jpg, recipe-01.jpg)")
    if f.suffix.lower() not in {".jpg", ".webp"}:
        warn(f"{n}: используйте формат JPG (или WebP), PNG слишком тяжёлый")
    kb = f.stat().st_size // 1024
    if kb > 450: warn(f"{n}: файл весит {kb} КБ, нужно не больше 450 КБ")
    if Image is None: return
    try:
        im = Image.open(f); w, h = im.size
    except Exception as e:
        warn(f"{n}: файл не открывается ({e})"); return
    r = RATIO.get(group)
    if r and abs(w / h / r - 1) > 0.025:
        warn(f"{n}: пропорции {w}x{h}; нужны {'2:3 (книжный)' if r < 1 else '4:3 (альбомный)'}. Запустите tools/prepare_image.py")
    mn = MINPX.get(group)
    if mn and (w < mn[0] or h < mn[1]): warn(f"{n}: размер {w}x{h} меньше допустимого минимума {mn[0]}x{mn[1]}, найдите оригинал побольше")
    if max(w, h) > 2400: warn(f"{n}: слишком большая картинка {w}x{h}, уменьшите до 1800 px (tools/prepare_image.py)")
    if group in ("plate", "double"):
        box = ImageChops.difference(im.convert("RGB"), Image.new("RGB", im.size, (255, 255, 255))).convert("L").point(lambda v: 255 if v > 14 else 0).getbbox()
        if box:
            m = max(box[0] / w, 1 - box[2] / w, box[1] / h, 1 - box[3] / h)
            if m > 0.10: warn(f"{n}: широкие белые поля ({int(m * 100)}%), запустите tools/prepare_image.py")

def load_plants():
    plants = []
    for d in sorted((ROOT / "plants").iterdir()):
        if not d.is_dir() or d.name.startswith("_") or not (d / "plant.json").exists(): continue
        try: p = json.loads((d / "plant.json").read_text("utf-8"))
        except Exception as e: warn(f"{d.name}: plant.json не читается ({e})"); continue
        p["slug"] = p.get("slug") or d.name
        if p["slug"] != d.name: warn(f"{d.name}: slug в plant.json ({p['slug']}) не совпадает с именем папки")
        files = sorted([f for f in (d / "images").glob("*") if f.suffix.lower() in IMG], key=natural) if (d / "images").exists() else []
        p["_dir"] = d; p["_imgs"] = []
        meta = p.get("images", {})
        for f in files:
            m = meta.get(f.name, {})
            p["_imgs"].append(dict(file=f, name=f.name, group=img_group(f.name), src=f"media/{p['slug']}/{f.name}", **{k: m.get(k, "") for k in ("alt", "caption", "credit", "license", "source")}, ai=m.get("ai", False)))
        for i in p["_imgs"]: check_image(p["slug"], i["file"], i["group"])
        groups = {i["group"] for i in p["_imgs"]}
        if "plate" not in groups: warn(f"{p['slug']}: нет иллюстрации (файл plate-01.jpg)")
        if "photo" not in groups: warn(f"{p['slug']}: нет фото в природе (файл photo-01.jpg)")
        for i in p["_imgs"]:
            if i["group"] in ("photo", "detail") and ("УКАЗАТЬ" in i["license"] or not i["license"]):
                warn(f"{p['slug']}/{i['name']}: не указана лицензия или автор фото")
        if not p.get("sources"): warn(f"{p['slug']}: нет источников")
        p["_langs"] = [l.name for l in d.iterdir() if l.is_dir() and l.name in LB and any(l.glob("*.md"))]
        plants.append(p)
    return plants

def title(p, lang): return p.get("names", {}).get(lang, p.get("names", {}).get("ru", {})).get("title", p["latin"])

def month_strip(months, lang):
    h, f = set(months.get("harvest", [])), set(months.get("flowering", []))
    cells = "".join(f'<span class="{"h" if i in h else ""} {"f" if i in f else ""}">{ch}</span>' for i, ch in enumerate(MONTHS[lang], 1))
    L = LB[lang]
    return (f'<div class="months" aria-label="{esc(L["months"])}">{cells}</div>'
            f'<p class="cap"><span class="chip on" style="padding:0 8px">{L["legend_h"]}</span> <span class="chip" style="padding:0 8px;border-color:var(--gold)">{L["legend_f"]}</span> {esc(months.get("note",""))}</p>')

def fig(i, lang):
    cap = esc(i["caption"] or i["alt"])
    extra = " · ".join(x for x in [i["credit"], i["license"]] if x)
    extra = inline(extra) if extra else ""
    tag = f'<img loading="lazy" src="../../../{i["src"]}" alt="{esc(i["alt"])}">'
    return tag, f'{cap}{"<br>" + extra if extra else ""}'

def plant_page(p, lang):
    L, d = LB[lang], p["_dir"] / lang
    ttl, slug = title(p, lang), p["slug"]
    secs = {}
    for k in ORDER:
        if k == "calendar":
            if p.get("months", {}).get("harvest") or p.get("months", {}).get("flowering"): secs[k] = month_strip(p["months"], lang)
            continue
        f = d / f"{k}.md"
        if f.exists() and f.read_text("utf-8").strip() and "[ЗАПОЛНИТЬ]" not in f.read_text("utf-8"):
            secs[k] = md(f.read_text("utf-8"))
    imgs = p["_imgs"]
    plate = next((i for i in imgs if i["group"] == "plate"), None); photo = next((i for i in imgs if i["group"] == "photo"), None)
    pair = ""
    for key, i, lab in (("plate", plate, L["plate"]), ("photo", photo, L["photo"])):
        if i:
            tag, cap = fig(i, lang)
            pair += f'<figure id="im-{key}"><div>{tag}</div><figcaption class="cap"><b>{lab}.</b> {cap}</figcaption></figure>'
    rest = [i for i in imgs if i is not plate and i is not photo]
    gal = ""
    if rest:
        cells = "".join(f'<figure style="margin:0"><div>{fig(i, lang)[0]}</div><figcaption class="cap">{fig(i, lang)[1]}</figcaption></figure>' for i in rest)
        gal = f'<h3 style="margin-top:22px">{L["gallery"]}</h3><div class="gal">{cells}</div>'
    toc = "".join(f'<a href="#{k}">{L["sec"][k]}</a>' for k in secs) + (f'<a href="#sources">{L["sources"]}</a>' if p.get("sources") else "")
    body = "".join(f'<section id="{k}" class="prose"><h2>{L["sec"][k]}</h2>{v}</section>' for k, v in secs.items())
    src = ""
    if p.get("sources"):
        src = f'<section id="sources" class="prose"><h2>{L["sources"]}</h2><ol>' + "".join(f'<li><a href="{esc(s["url"])}" rel="noopener">{esc(s["title"])}</a></li>' for s in p["sources"]) + "</ol>"
        src += f'<p class="cap">{L["checked"]}: {esc(p.get("reviewed") or "—")}, {L["editor"]}: {esc(p.get("editor") or "—")}</p></section>'
    wmsg = p.get("warning", {}).get(lang) or p.get("warning", {}).get("ru", "")
    hz = {"caution": "", "danger": " danger"}.get(p.get("hazard"), None)
    warnbox = f'<div class="warn{hz}"><b>{esc(wmsg)}</b></div>' if (wmsg and hz is not None) else ""
    draft = f'<div class="note">{esc(L["draft"])}</div>' if p.get("status") == "draft" else ""
    chips = " ".join(f'<span class="chip ok">{esc(CATL[lang].get(c, c))}</span>' for c in p.get("categories", []))
    summary = p.get("summary", {}).get(lang) or p.get("summary", {}).get("ru", "")
    path = f"{lang}/plants/{slug}/"
    alts = "".join(f'<link rel="alternate" hreflang="{l}" href="{url(f"{l}/plants/{slug}/")}">' for l in p["_langs"])
    ogimg = url(plate["src"]) if plate else url("assets/brand/og-image-1200x630.jpg")
    ld = json.dumps({"@context": "https://schema.org", "@type": "Article", "headline": f"{ttl} ({p['latin']})", "inLanguage": lang,
                     "description": summary, "image": ogimg, "about": {"@type": "Taxon", "name": p["latin"]},
                     "dateModified": datetime.date.today().isoformat(), "publisher": {"@type": "Organization", "name": CFG["name"]}}, ensure_ascii=False)
    disc = CFG["disclaimer"].get(lang, CFG["disclaimer"]["ru"])
    page = f'''<!doctype html>
<html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{esc(ttl)} ({esc(p["latin"])}) — {CFG["name"]}</title>
<meta name="description" content="{esc(summary)}">
<link rel="canonical" href="{url(path)}">{alts}
<meta property="og:type" content="article"><meta property="og:title" content="{esc(ttl)} — {CFG["name"]}"><meta property="og:description" content="{esc(summary)}"><meta property="og:image" content="{ogimg}"><meta name="twitter:card" content="summary_large_image">
<script type="application/ld+json">{ld}</script>
{HEAD_FONTS}<link rel="stylesheet" href="../../../assets/site.css"></head>
<body data-root="../../../" data-page="plant">
{HDR}
<div class="wrap"><div class="cap" style="padding:16px 0"><a href="../../../">{L["home"]}</a> / <a href="../../../#plants">{L["plants"]}</a> / {esc(ttl)}</div>
{warnbox}{draft}
<div class="layout"><main>
<div class="lab">{esc(p.get("family",""))} · {L["family"]}</div>
<h1 style="font-size:clamp(36px,6vw,54px);margin:6px 0">{esc(ttl)}</h1>
<i style="font:italic 22px Spectral,serif;color:var(--mut)">{esc(p["latin"])}</i>
<p class="cap">{esc(", ".join(p.get("names", {}).get(lang, {}).get("also", [])))}</p>
<div style="margin:12px 0">{chips}</div>
<div class="tog" role="group" aria-label="view"><button class="on" data-m="plate">{L["plate"]}</button><button data-m="photo">{L["photo"]}</button></div>
<div class="pair">{pair}</div>{gal}
<div style="height:20px"></div>{body}{src}
<div class="note">{esc(disc)}</div>
</main><aside><div class="lab">{L["toc"]}</div>{toc}</aside></div></div>
{FTR}
<script src="../../../assets/site.js"></script>
<script>(function(){{var t=document.querySelector('.tog');if(!t)return;t.onclick=function(e){{var m=e.target.dataset.m;if(!m)return;[].forEach.call(t.children,function(b){{b.classList.toggle('on',b===e.target)}});['plate','photo'].forEach(function(k){{var f=document.getElementById('im-'+k);if(f&&innerWidth<=700)f.style.display=k===m?'block':'none'}})}};
function init(){{if(innerWidth<=700){{var f=document.getElementById('im-photo');if(f)f.style.display='none'}}}}init()}})();</script>
</body></html>'''
    todo = page.count('class="todo"')
    if todo: warn(f"{slug}/{lang}: {todo} мест отмечено как «проверить/сверить»")
    (OUT / lang / "plants" / slug).mkdir(parents=True, exist_ok=True)
    (OUT / lang / "plants" / slug / "index.html").write_text(page, "utf-8")
    return path

# ---------- статьи ----------
def build_articles():
    arts = []
    base = ROOT / "articles"
    if not base.exists(): return arts
    for d in sorted(base.iterdir()):
        if not d.is_dir() or d.name.startswith("_"): continue
        for f in d.glob("*.md"):
            lang = f.stem
            if lang not in LB: warn(f"articles/{d.name}/{f.name}: имя файла должно быть кодом языка (ru.md, en.md)"); continue
            meta, text = frontmatter(f.read_text("utf-8"))
            ttl = meta.get("title", d.name); L = LB[lang]
            path = f"{lang}/articles/{d.name}/"
            page = f'''<!doctype html><html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(ttl)} — {CFG["name"]}</title><meta name="description" content="{esc(meta.get("summary",""))}"><link rel="canonical" href="{url(path)}">
{HEAD_FONTS}<link rel="stylesheet" href="../../../assets/site.css"></head><body data-root="../../../" data-page="article">{HDR}
<div class="wrap"><main class="prose" style="padding:30px 0"><div class="cap">{esc(meta.get("date",""))}</div><h1 style="font-size:clamp(34px,6vw,50px);margin:8px 0 18px">{esc(ttl)}</h1>{md(text)}<div class="note">{esc(CFG["disclaimer"].get(lang, CFG["disclaimer"]["ru"]))}</div></main></div>{FTR}<script src="../../../assets/site.js"></script></body></html>'''
            (OUT / lang / "articles" / d.name).mkdir(parents=True, exist_ok=True)
            (OUT / lang / "articles" / d.name / "index.html").write_text(page, "utf-8")
            arts.append(dict(slug=d.name, lang=lang, title=ttl, summary=meta.get("summary", ""), date=meta.get("date", ""), url=path))
    return arts

# ---------- главная сборка ----------
def main():
    if OUT.exists(): shutil.rmtree(OUT)
    OUT.mkdir()
    shutil.copytree(ROOT / "assets", OUT / "assets")
    plants = load_plants(); cards = []; pages = ["", ]
    for p in plants:
        shutil.copytree(p["_dir"] / "images", OUT / "media" / p["slug"]) if (p["_dir"] / "images").exists() else None
        for lang in p["_langs"]:
            pages.append(plant_page(p, lang))
        cover = next((i["src"] for i in p["_imgs"] if i["group"] == "plate"), next((i["src"] for i in p["_imgs"]), ""))
        if "ru" in p["_langs"] or p["_langs"]:
            first = "ru" if "ru" in p["_langs"] else p["_langs"][0]
            cards.append(dict(slug=p["slug"], latin=p["latin"], family=p.get("family", ""), categories=p.get("categories", []),
                              hazard=p.get("hazard", "none"), title={l: title(p, l) for l in p["_langs"]}, also=" ".join(p.get("names", {}).get("ru", {}).get("also", [])),
                              cover=cover, url=f"{first}/plants/{p['slug']}/"))
        else: warn(f"{p['slug']}: нет папки с текстами (например ru/description.md): страница не создана")
    for c in cards: c["title"].setdefault("ru", next(iter(c["title"].values())))
    arts = build_articles(); pages += [a["url"] for a in arts]
    (OUT / "data").mkdir()
    (OUT / "data" / "plants.json").write_text(json.dumps(dict(plants=cards), ensure_ascii=False, indent=1), "utf-8")
    (OUT / "data" / "articles.json").write_text(json.dumps(dict(articles=[a for a in arts if a["lang"] == "ru"]), ensure_ascii=False, indent=1), "utf-8")
    (OUT / "data" / "site.json").write_text(json.dumps(dict(disclaimer=CFG["disclaimer"]), ensure_ascii=False), "utf-8")
    (OUT / "index.html").write_text(INDEX.replace("{{SITE_URL}}", BASE), "utf-8")
    (OUT / "404.html").write_text('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>404</title><p style="font:18px sans-serif;padding:40px">Страница не найдена. <a href="./">На главную</a></p>', "utf-8")
    (OUT / ".nojekyll").write_text("")
    if (ROOT / "CNAME").exists(): shutil.copy(ROOT / "CNAME", OUT / "CNAME")
    if BASE:
        sm = "".join(f"<url><loc>{BASE}/{p}</loc></url>" for p in pages)
        (OUT / "sitemap.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{sm}</urlset>', "utf-8")
        (OUT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {BASE}/sitemap.xml\n", "utf-8")
    else:
        warn("в site.json не указан base_url: sitemap.xml и абсолютные ссылки не созданы (укажите адрес сайта после первой публикации)")
    print(f"\nГотово: растений {len(cards)}, статей {len(arts)}, страниц {len(pages)}. Замечаний: {len(WARN)}. Результат в папке _site/")

if __name__ == "__main__":
    main()
