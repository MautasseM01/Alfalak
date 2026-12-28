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

# استعلامٌ واحدٌ لكل سنةِ ميلاد: الرياضيّون بأسمائهم وطولهم ووزنهم
SPARQL = """
SELECT ?p ?pLabel ?dob ?height ?mass ?sexLabel WHERE {
  ?p wdt:P31 wd:Q5 ;
     wdt:P106/wdt:P279* wd:Q2066131 ;
     wdt:P569 ?dob .
  OPTIONAL { ?p wdt:P2048 ?height }
  OPTIONAL { ?p wdt:P2067 ?mass }
  OPTIONAL { ?p wdt:P21 ?sex }
  FILTER(YEAR(?dob) = %d)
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


def fetch_year(year: int, pause: float = 1.2) -> list[dict]:
    os.makedirs(CACHE, exist_ok=True)
    path = os.path.join(CACHE, f"{year}.json")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    url = ENDPOINT + "?" + urllib.parse.urlencode(
        {"format": "json", "query": SPARQL % year})
    req = urllib.request.Request(url, headers={"User-Agent": UA,
                                               "Accept": "application/json"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                data = json.load(r)
            break
        except Exception as e:
            if attempt == 3:
                print(f"   ✗ {year}: {str(e)[:60]}")
                return []
            # **المهلة تتضاعف**: الخادم عامٌّ ومجّاني، والإلحاح عليه
            # سوءُ أدبٍ قبل أن يكون خطأً تقنيًّا.
            time.sleep(4 * (attempt + 1))
    rows = []
    for b in data["results"]["bindings"]:
        rows.append({
            "qid": b["p"]["value"].rsplit("/", 1)[-1],
            "name": b.get("pLabel", {}).get("value", ""),
            "dob": b["dob"]["value"][:10],
            "height": b.get("height", {}).get("value"),
            "mass": b.get("mass", {}).get("value"),
            "sex": b.get("sexLabel", {}).get("value", ""),
        })
    with open(path, "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False)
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
    print(f"يُجلَب من ويكي-بيانات سنةً سنة (ويُخزَّن في {CACHE}/)\n")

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
