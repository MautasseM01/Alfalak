# -*- coding: utf-8 -*-
"""
مطابقةُ رياضيّي OGDB بويكي-بيانات — لجلب الطول والوزن.

    python tools/match_wikidata.py data/hist/ertel-4384-athletes.csv

──────────────────────────────────────────────────────────────────
**لماذا؟**

ملفّات OGDB لا تحوي عمود `WDID` (فُحصت العشرة كلُّها). ودعوى شرايب
في **البِنية الجسدية**، ودعوى التراث العربي في **المزاج والبدن** —
وكلتاهما تحتاج مقياسًا للجسد. والطولُ والوزنُ منشوران في ويكي-بيانات
لكثيرٍ من المشاهير (`P2048`, `P2067`).

**وهذه الأداة تقيس نسبة النجاح قبل أن يُوعَد بشيء.** فإن لم يبلغ
المطابَقُ ٣٠٠، سقطت الفرضيتان وقيل لِمَ سقطتا.

──────────────────────────────────────────────────────────────────
**وطريقةُ المطابقة محافِظة عمدًا**

المفتاح: **الاسمُ المسوَّى + تاريخُ الميلاد بيومه**. ولا يُقبل تقاربٌ
في الاسم ولا تاريخٌ مقارب.

وذلك لأنّ المطابقة الفضفاضة تُدخل أشخاصًا ليسوا هم، **فتُضيف ضجيجًا
يُضعف أيَّ أثرٍ نحو الصفر** — فنخرج بـ«لا أثر» ونحن صنعناه. والضيقُ
يُنقص العدد، والفضفاضُ يُفسد النتيجة. **والنقصُ يُرى ويُقال، والفسادُ
لا يُرى.**

وتُسجَّل **كلُّ** حالةٍ التبس فيها اسمان على تاريخٍ واحد، وتُطرَح
كلتاهما — فلا نختار منهما ما يوافقنا.

──────────────────────────────────────────────────────────────────
الرخصة: بيانات ويكي-بيانات CC0. وOGDB تحت CC-BY-SA-4.0، فالمشتقّ
يُنشَر بها.
"""
from __future__ import annotations

import csv
import json
import os
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
from collections import Counter, defaultdict

ENDPOINT = "https://query.wikidata.org/sparql"
# معرّفٌ صريحٌ للعميل كما تطلب ويكي-بيانات — **ولا بريد ولا بياناتٍ
# شخصية فيه**، إنّما اسمُ المشروع وصفحتُه.
UA = "AlFalakResearch/0.1 (https://alfalak.vercel.app; astro-stats study)"
CACHE = "data/wd-cache"

# ══════════════════════════════════════════════════════════════════
# **الاستعلامُ خفيفٌ عمدًا — وأوّلُ صياغةٍ له أسقطت ٦٧ سنةً من ١٠٠**
#
# كتبتُه أوّلًا هكذا:
#
#     ?p wdt:P106/wdt:P279* wd:Q2066131 .      ← «رياضيٌّ أو أيُّ فرعٍ منه»
#
# و`P279*` يمشي على شجرة الأصناف كلِّها: لاعبُ كرةٍ ← رياضيّ ←
# ... آلافُ الفروع، لكلٍّ منها آلافُ الأشخاص. فيتجاوز مهلةَ الخادم
# العامّ فيردّ `500`. **وأعدتُ المحاولة أربعًا — بالاستعلام الثقيل
# نفسه** — فأخفقت أربعًا.
#
# والعلاج أن يُقلَب الشرط: **نسأل عمّن له طولٌ مسجَّل**، لا عمّن هو
# رياضيّ. فالطولُ نادرٌ في ويكي-بيانات، فالنتيجةُ صغيرةٌ والاستعلامُ
# يمرّ. **وهو ما نحتاجه أصلًا**: من لا طولَ له لا ينفع في اختبار
# البِنية، فلا معنى لجلبه.
#
# والمهنةُ تبقى **اختياريّة** تُجلَب ولا يُشترَط بها، كي تُستعمَل في
# تمييز المطابقات المشبوهة بعد المطابقة لا قبلها.
# ══════════════════════════════════════════════════════════════════
SPARQL = """
SELECT ?p ?pLabel ?dob ?height ?mass ?sexLabel WHERE {
  ?p wdt:P2048 ?height ;
     wdt:P569 ?dob .
  FILTER(?dob >= "%04d-%02d-01T00:00:00Z"^^xsd:dateTime)
  FILTER(?dob <  "%04d-%02d-01T00:00:00Z"^^xsd:dateTime)
  OPTIONAL { ?p wdt:P2067 ?mass }
  OPTIONAL { ?p wdt:P21 ?sex }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "en,fr,it,de,nl,es" }
}
"""


def strip_marks(s: str) -> str:
    """يُزيل الحركات واللواحق التشكيلية — «Müller» و«Muller» واحد."""
    n = unicodedata.normalize("NFKD", s)
    return "".join(c for c in n if not unicodedata.combining(c))


def key_of(name: str) -> str:
    """
    مفتاحُ الاسم: حروفٌ صغيرةٌ بلا علاماتٍ ولا ترتيب.

    **والترتيب يُهمَل عمدًا**: OGDB تفصل الكنية عن الاسم، وويكي-بيانات
    تضعهما سطرًا واحدًا بترتيبٍ يختلف بالبلد. فـ«Abadie Alain» و
    «Alain Abadie» شخصٌ واحد، ومن طابق بالترتيب خسر نصف العيّنة.
    """
    s = strip_marks(name).lower()
    # **الفاصلةُ العليا تُحذف ولا تُستبدَل بفراغ.** جُرِّبت فإذا
    # «O'Brien» لا تُطابق «OBrien»: الفراغُ يقطع الاسم شقّين،
    # فيُطرَح «o» لقصره ويبقى «brien» فلا يوافق «obrien». وهي
    # شائعةٌ في الأيرلندية والفرنسية — `D'Amato`, `L'Hermite`.
    s = s.replace("'", "").replace("\u2019", "").replace("-", " ")
    s = "".join(c if c.isalnum() or c.isspace() else " " for c in s)
    toks = [t for t in s.split() if len(t) > 1]
    return " ".join(sorted(toks))


FAILED: list[str] = []          # **يُرفَع إلى الخلاصة، ولا يُبتلَع**


def cache_dir() -> str:
    """
    **الذاكرةُ المؤقّتة موسومةٌ ببصمة الاستعلام.**

    بُدِّل الاستعلامُ مرّةً (من «رياضيّ» إلى «من له طول») والذاكرةُ
    القديمة باقية. ولو قُرئت لأعطت نتائجَ الاستعلام الأوّل على أنّها
    نتائجُ الثاني — **فتخرج «لم يُطابَق» كاذبةً لا يكشفها شيء**.

    ولا يُعالَج هذا بتحذيرٍ في دليلٍ يُنسى. فاسمُ المجلّد يحمل بصمة
    الاستعلام: **فإن تبدّل الاستعلام تبدّل المجلّد**، وتُهمَل القديمة
    من نفسها.
    """
    import hashlib
    h = hashlib.sha256(SPARQL.encode()).hexdigest()[:8]
    return f"{CACHE}-{h}"


def _ask(y0: int, m0: int, y1: int, m1: int, tries: int = 3):
    """نداءٌ واحد بمدّةٍ محدودة. يردّ القائمة أو `None` عند الإخفاق."""
    q = SPARQL % (y0, m0, y1, m1)
    # **POST لا GET**: الاستعلام طويل، وبعض الوسطاء يقصّ الروابط
    # الطويلة فيصل مشوَّهًا — وهو من أسباب أخطاء التحليل التي ظهرت.
    body = urllib.parse.urlencode({"format": "json", "query": q}).encode()
    req = urllib.request.Request(ENDPOINT, data=body, headers={
        "User-Agent": UA, "Accept": "application/sparql-results+json",
        "Content-Type": "application/x-www-form-urlencoded"})
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                data = json.loads(r.read().decode("utf-8"))
            return [{
                "qid": b["p"]["value"].rsplit("/", 1)[-1],
                "name": b.get("pLabel", {}).get("value", ""),
                "dob": b["dob"]["value"][:10],
                "height": b.get("height", {}).get("value"),
                "mass": b.get("mass", {}).get("value"),
                "sex": b.get("sexLabel", {}).get("value", ""),
            } for b in data["results"]["bindings"]]
        except Exception:
            if attempt < tries - 1:
                time.sleep(5 * (attempt + 1))
    return None


def fetch_year(year: int, pause: float = 1.0) -> list[dict]:
    """
    سنةٌ كاملة، **وإن أخفقت قُسّمت أرباعًا ثم أشهرًا**.

    وهذا هو الإصلاح الثاني: أوّلُ صياغةٍ أعادت الاستعلام الثقيل نفسه
    أربع مرّات، **فأخفقت أربعًا**. والإعادةُ بلا تغييرٍ ليست محاولةً
    ثانية، إنّما هي الأولى مكرَّرة. فإن ضاق الخادمُ بالمدّة، تُصغَّر
    المدّة لا تُعاد.
    """
    cd = cache_dir()
    os.makedirs(cd, exist_ok=True)
    path = os.path.join(cd, f"{year}.json")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)

    rows = _ask(year, 1, year + 1, 1)
    if rows is None:
        # ══════════════════════════════════════════════════════════
        # **وما نجح من الأشهر يُحفَظ وحده.**
        #
        # أوّل صياغةٍ لم تحفظ إلّا السنة التامّة. فإن أخفق شهرٌ
        # واحدٌ ضاع الأحد عشر الناجحة معه، **فتُسأل من جديد في كل
        # إعادة — وقد تُخفق فيها أشهرٌ أخرى**. فلا يقترب التشغيل من
        # التمام أبدًا، إنّما يدور.
        #
        # فيُحفَظ كلُّ شهرٍ بملفّه: **كلُّ إعادةٍ تُنقص الباقي ولا
        # تعيده**، فتنتهي حتمًا.
        # ══════════════════════════════════════════════════════════
        rows, ok = [], True
        for m in range(1, 13):
            mp = os.path.join(cd, f"{year}-{m:02d}.json")
            if os.path.exists(mp):
                with open(mp, encoding="utf-8") as f:
                    rows += json.load(f)
                continue
            yy, mm = (year, m + 1) if m < 12 else (year + 1, 1)
            one = _ask(year, m, yy, mm)
            if one is None:
                FAILED.append(f"{year}-{m:02d}")
                ok = False
            else:
                rows += one
                with open(mp, "w", encoding="utf-8") as f:
                    json.dump(one, f, ensure_ascii=False)
            time.sleep(pause)
        if not ok:
            return rows                    # السنةُ لا تُختَم وهي ناقصة
    with open(path, "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False)
    # وإذ تمّت السنة، تُنظَّف ملفّاتُ أشهرها
    for m in range(1, 13):
        mp = os.path.join(cd, f"{year}-{m:02d}.json")
        if os.path.exists(mp):
            os.remove(mp)
    time.sleep(pause)
    return rows


def load_ogdb(path: str) -> list[dict]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        head = f.readline()
    sep = ";" if head.count(";") > head.count(",") else ","
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=sep))


def main(path: str) -> int:
    rows = load_ogdb(path)
    people = []
    for r in rows:
        d = (r.get("DATE") or "").strip()
        if len(d) < 10:
            continue
        nm = f"{r.get('GNAME','')} {r.get('FNAME','')}".strip()
        if not nm:
            continue
        people.append({**r, "_date": d[:10], "_key": key_of(nm), "_name": nm,
                       "_timed": " " in d})
    years = sorted({int(p["_date"][:4]) for p in people})
    print(f"رياضيّو الملفّ: {len(people):,}  ·  سنوات: "
          f"{years[0]}–{years[-1]} ({len(years)} سنة)")
    print(f"يُجلَب من ويكي-بيانات سنةً سنة → {cache_dir()}/\n")

    # ــ الفهرسة: (التاريخ، مفتاح الاسم) ← مرشّحون ــ
    index: dict[tuple, list[dict]] = defaultdict(list)
    got = 0
    for i, y in enumerate(years, 1):
        wd = fetch_year(y)
        got += len(wd)
        for w in wd:
            index[(w["dob"], key_of(w["name"]))].append(w)
        if i % 10 == 0 or i == len(years):
            print(f"   {i:3}/{len(years)}  سنة {y}  ·  مجموع السجلّات "
                  f"{got:,}")

    # ــ المطابقة ــ
    stat = Counter()
    out = []
    for p in people:
        cands = index.get((p["_date"], p["_key"]), [])
        if not cands:
            stat["لم يُطابَق"] += 1
            continue
        if len(cands) > 1:
            # **التباسٌ يُطرَح، ولا يُختار منه** — انظر رأس الملفّ
            stat["ملتبس (طُرح)"] += 1
            continue
        w = cands[0]
        stat["طوبق"] += 1
        if w["height"]:
            stat["وله طول"] += 1
        if w["mass"]:
            stat["وله وزن"] += 1
        if w["height"] and p["_timed"]:
            stat["طول + ساعة"] += 1
        out.append({**{k: p.get(k, "") for k in
                       ("OGID", "ERID", "GQID", "EM", "DATE", "CY", "OCCU")},
                    "FNAME": p.get("FNAME", ""), "GNAME": p.get("GNAME", ""),
                    "WDID": w["qid"], "WD_NAME": w["name"],
                    "HEIGHT_CM": w["height"] or "", "MASS_KG": w["mass"] or "",
                    "SEX": w["sex"]})

    # ══════════════════════════════════════════════════════════════
    # **خلاصةٌ على بياناتٍ ناقصة أسوأُ من لا خلاصة**
    #
    # أوّل تشغيلٍ أخفقت فيه ٦٧ سنةً من ١٠٠، **والأداة طبعت الإخفاقات
    # ثم جمعت النتيجة كأنّها تامّة**: «طوبق ١٢٫٧٪ · لم يُطابَق
    # ٨٥٫٥٪». وأكثرُ «لم يُطابَق» لم يُسأل عنه أصلًا.
    #
    # ورقمٌ كهذا يُقرأ فيُبنى عليه قرار. فالحارس هنا **يمنع الطبع**
    # لا يُنبّه إليه: من أخفقت عنده مدّة فلا خلاصة له.
    # ══════════════════════════════════════════════════════════════
    if FAILED:
        print("\n" + "✗" * 60)
        print(f"**أخفقت {len(FAILED)} مدّةً — ولا تُطبَع خلاصة.**")
        print("   " + ", ".join(FAILED[:14])
              + (" …" if len(FAILED) > 14 else ""))
        print("\nوالمجلوبُ منها محفوظٌ في الذاكرة المؤقّتة، "
              f"فأعِد التشغيل ليُكمِل ما نقص:\n   {cache_dir()}/")
        return 1

    print("\n" + "═" * 60)
    for k in ("طوبق", "ملتبس (طُرح)", "لم يُطابَق", "وله طول", "وله وزن",
              "طول + ساعة"):
        n = stat[k]
        print(f"   {k:16} {n:6,}   {n/len(people)*100:5.1f}٪")

    dest = "data/matched-" + os.path.basename(path)
    with open(dest, "w", encoding="utf-8", newline="") as f:
        if out:
            w = csv.DictWriter(f, fieldnames=list(out[0]), delimiter=";")
            w.writeheader()
            w.writerows(out)
    print(f"\n✓ {dest}  ({len(out):,} سطرًا)")

    n = stat["طول + ساعة"]
    print("\n" + "═" * 60)
    print(f"**الصالح لاختبار البِنية (طولٌ وساعة): {n:,}**")
    print("  فوق ٣٠٠ → تُسجَّل الفرضية.  دونها → تُسقَط ويُقال لِمَ."
          if n else "")
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        raise SystemExit(2)
    raise SystemExit(main(sys.argv[1]))
