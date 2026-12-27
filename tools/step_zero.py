# -*- coding: utf-8 -*-
"""
الخطوة صفر — عدٌّ قبل أيّ وعد.

    python tools/step_zero.py data/ogdb-time.csv

──────────────────────────────────────────────────────────────────
**هذه الأداة تعدّ ولا تنظر.**

لا تحسب موضعَ كوكبٍ واحد، ولا تمسّ متغيّرًا تابعًا، ولا تقترب من
أيّ علاقة. تُجيب عن سؤالٍ واحد: **ما حجمُ ما نستطيع اختباره، وما
جودتُه؟** — ويُنشَر جوابُها **قبل** أن تُقفَل الفرضيات.

وذلك لأنّ من نظر في النتيجة ثم اختار عيّنته وجد ما أراد حتمًا.
وهو ما اتُّهم به غوكلان: أبلغ عن عشرين تصحيحًا **تُدخِل** أبطالًا
في قطاعات المريخ، ولم يُبلغ عن سبعةَ عشرَ **تُخرجهم**.

──────────────────────────────────────────────────────────────────
**وأهمُّ ما تقيسه: هل الساعات مقرَّبة؟**

قِيس بمحرّكنا أنّ خطأ ±٣٠ دقيقة يُبدّل **٣٧٫٥٪** من ديكانات
الطالع و**٨١٪** من الدويدات. وتقول OGDB عن نفسها إنّ الميلاد في
فرنسا كان يُقرَّب إلى الساعة حتى العشرينيّات.

فإن تكدّست الدقائق على `00` و`30`، فمنهج شرايب الديكانيّ **غير
قابلٍ للاختبار على هذه البيانات** — ويُقال ذلك ولا يُجمَّل.

──────────────────────────────────────────────────────────────────
الرخصة: CC-BY-SA-4.0. المصدر: opengauquelin.org (Thierry Graff)،
وجامعو البيانات الأصليّون: ميشيل وفرانسواز غوكلان، أرنو مولر،
زويتبرت إرتل، ولجان: بارا (١٩٧٦)، CSICOP (١٩٧٩)، CFEPP (١٩٩٦).
"""
from __future__ import annotations

import csv
import os
import sys
from collections import Counter

# ما نعدّه رياضةً — يُطبع الجدول كاملًا أيضًا كي يُراجَع الاختيار
SPORT_HINTS = (
    "sport", "athlet", "football", "soccer", "rugby", "boxer", "boxing",
    "cyclist", "cycling", "swimmer", "tennis", "basketball", "baseball",
    "golf", "ski", "skater", "wrestler", "fencer", "rower", "jockey",
    "motorcycle", "racing", "driver", "pelota", "handball", "volleyball",
    "weightlifter", "gymnast", "runner", "sprinter", "bobsled", "archer",
    "billard", "bowler", "badminton", "equestrian", "sailor", "shooter",
)


def is_sport(occu: str) -> bool:
    o = (occu or "").lower()
    return any(h in o for h in SPORT_HINTS)


def load(path: str) -> tuple[list[dict], str]:
    """يقرأ الملفّ أيًّا كان فاصلُه — فصيغتا ISO وSEP تختلفان."""
    with open(path, encoding="utf-8-sig", newline="") as f:
        head = f.readline()
    sep = ";" if head.count(";") > head.count(",") else ","
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=sep)), sep


def minute_of(row: dict) -> int | None:
    """الدقيقة من حقل DATE أو من عمودٍ مستقلّ."""
    d = (row.get("DATE") or "").strip()
    if " " in d:
        hm = d.split(" ", 1)[1]
        if ":" in hm:
            try:
                return int(hm.split(":")[1][:2])
            except ValueError:
                return None
    for k in ("MIN", "MINUTE", "MI"):
        if row.get(k, "").strip().isdigit():
            return int(row[k])
    return None


def bar(n: int, top: int, w: int = 34) -> str:
    return "█" * max(0, round(n / max(top, 1) * w))


def main(path: str) -> int:
    rows, sep = load(path)
    cols = list(rows[0].keys()) if rows else []
    print(f"الملفّ   : {os.path.basename(path)}  (الفاصل «{sep}»)")
    print(f"السجلّات : {len(rows):,}")
    print(f"الأعمدة  : {', '.join(cols)}\n")

    # ــ ١. المهن: يُطبع الجدول كي يُراجَع ما عددناه رياضة ــ
    occ = Counter()
    for r in rows:
        for code in (r.get("OCCU") or "").split("+"):
            if code.strip():
                occ[code.strip()] += 1
    sports = {c: n for c, n in occ.items() if is_sport(c)}
    print("═" * 64)
    print(f"المهن المعدودة رياضةً: {len(sports)} رمزًا، "
          f"{sum(sports.values()):,} إسنادًا")
    for c, n in sorted(sports.items(), key=lambda x: -x[1])[:16]:
        print(f"   {c:28} {n:6,}")
    other = [c for c in occ if not is_sport(c)]
    print(f"\n   (ورموزٌ أخرى لم تُعَدّ رياضة: {len(other)} — "
          f"أكثرها: {', '.join(sorted(other, key=lambda c: -occ[c])[:5])})")

    ath = [r for r in rows if is_sport(r.get("OCCU", ""))]
    print(f"\n**الرياضيّون: {len(ath):,} شخصًا**")

    # ــ ٢. الساعة: التقريب يُقاس ولا يُفترَض ــ
    print("\n" + "═" * 64)
    print("توزيع الدقائق — هل الساعات مقرَّبة؟\n")
    mins = [m for m in (minute_of(r) for r in ath) if m is not None]
    timed = len(mins)
    print(f"   بساعة: {timed:,} من {len(ath):,}")
    if not timed:
        print("   لا ساعات — لا شيء يُختبَر هنا.")
        return 1
    mc = Counter(mins)
    top = max(mc.values())
    for m in (0, 15, 30, 45):
        n = mc.get(m, 0)
        print(f"   :{m:02d}  {n:6,}  {n/timed*100:5.1f}٪  {bar(n, top)}")
    rounded = sum(mc.get(m, 0) for m in (0, 30))
    quarter = sum(mc.get(m, 0) for m in (0, 15, 30, 45))
    even = timed / 60.0
    print(f"\n   المتوقَّع لكلّ دقيقةٍ لو كان التوزيع مستويًا: {even:,.0f}")
    print(f"   على :00 و:30      → {rounded:,}  ({rounded/timed*100:.1f}٪ "
          f"بدل {2/60*100:.1f}٪)")
    print(f"   على الأرباع الأربعة → {quarter:,}  ({quarter/timed*100:.1f}٪ "
          f"بدل {4/60*100:.1f}٪)")

    clean = [r for r in ath
             if (m := minute_of(r)) is not None and m not in (0, 15, 30, 45)]
    print(f"\n**الصالح لمستوى الديكان (دقيقةٌ غير مقرَّبة): "
          f"{len(clean):,}**")

    # ــ ٣. الجسر إلى ويكي-بيانات: الطول والوزن ــ
    print("\n" + "═" * 64)
    wd_all = [r for r in ath if (r.get("WDID") or "").strip()]
    wd_clean = [r for r in clean if (r.get("WDID") or "").strip()]
    print(f"له معرّف ويكي-بيانات (فيُجلَب طولُه ووزنُه):")
    print(f"   من كلّ الرياضيّين      : {len(wd_all):,}")
    print(f"   ومن غير المقرَّبين وحدهم: {len(wd_clean):,}")

    # ــ ٤. بروز إرتل — متغيّر ف١ ــ
    em = [r for r in ath if (r.get("EM") or "").strip()]
    print(f"\nله مؤشّر بروزٍ عند إرتل (EM): {len(em):,}")

    # ــ ٥. البلدان والسنوات: الضوابط ــ
    print("\n" + "═" * 64)
    cy = Counter((r.get("CY") or "?").strip() for r in ath)
    print("البلدان: " + " · ".join(f"{c} {n:,}" for c, n in cy.most_common(8)))
    yrs = []
    for r in ath:
        d = (r.get("DATE") or r.get("YEAR") or "").strip()
        if d[:4].isdigit():
            yrs.append(int(d[:4]))
    if yrs:
        print(f"السنوات: {min(yrs)} ← {max(yrs)}")

    # ــ الحكم ــ
    print("\n" + "═" * 64)
    print("الحكم على الفرضيات الثلاث:\n")
    print(f"  ف١ أثر المريخ   : يحتاج ساعةً وبروزًا  → "
          f"{min(timed, len(em) or timed):,}")
    print(f"  ف٢ المزاج والبِنية: يحتاج ساعةً وويكي-بيانات → {len(wd_all):,}")
    print(f"  ف٣ ديكان شرايب  : يحتاج ساعةً غير مقرَّبة وويكي-بيانات → "
          f"{len(wd_clean):,}")
    print("\n**وما دون ٣٠٠ لا يُبنى عليه** — فيُسقَط ويُقال لِمَ أُسقط.")
    return 0


def survey(paths: list[str]) -> int:
    """
    مسحٌ سريع لعدّة ملفّات — **الأعمدة أوّلًا**.

    تبيّن أنّ التصدير العامّ `ogdb-time.csv` **لا يحوي `WDID` ولا
    `EM`**، وهما عمودان بُني عليهما جسرُ الطول والوزن ومتغيّرُ
    البروز. وصفحةُ التنزيل تقول إنّ ملفّات التجارب التاريخية
    «تحوي أحيانًا حقولًا من المصدر الأصلي» — **فـ«أحيانًا» تُقاس
    ولا تُفترَض.**
    """
    print(f"{'الملفّ':36}{'سجلّات':>8}{'رياضيّون':>10}"
          f"{'مقرَّبة':>9}{'  أعمدةٌ تهمّنا'}")
    print("─" * 96)
    WANT = ("WDID", "EM", "ERID", "CSID", "CPID", "CFID", "G55ID", "GQID")
    for p in paths:
        try:
            rows, _ = load(p)
        except Exception as e:
            print(f"{os.path.basename(p):36}  ✗ {str(e)[:40]}")
            continue
        cols = set(rows[0].keys()) if rows else set()
        ath = [r for r in rows if is_sport(r.get("OCCU", ""))]
        mins = [m for m in (minute_of(r) for r in rows) if m is not None]
        rnd = (sum(1 for m in mins if m in (0, 30)) / len(mins) * 100
               if mins else 0)
        have = [c for c in WANT if c in cols]
        print(f"{os.path.basename(p):36}{len(rows):>8,}{len(ath):>10,}"
              f"{rnd:>8.0f}٪  {', '.join(have) or '—'}")
    print("\n**العمود الذي لا يوجد لا يُبنى عليه** — "
          "وما لم يظهر فيه `WDID` فلا طولَ ولا وزن.")
    return 0


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    if not args:
        print(__doc__)
        print("python tools/step_zero.py data/ogdb-time.csv")
        print("python tools/step_zero.py --survey data/hist/*.csv")
        raise SystemExit(2)
    if "--survey" in sys.argv:
        raise SystemExit(survey(args))
    raise SystemExit(main(args[0]))
