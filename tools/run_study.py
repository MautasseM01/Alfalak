# -*- coding: utf-8 -*-
"""
تشغيلُ الدراسة المسجَّلة مسبقًا.

    python tools/run_study.py

لا معاملات، ولا خيارات، ولا أعتاب تُجرَّب. **كلُّ ما يُقرَّر مكتوبٌ في
`PREREGISTRATION.md` وموقَّعٌ في `ef5819c` قبل أن يُحسَب شيء.**

وأداةٌ بلا خيارات مقصودة: الخيارُ بابُ التجريب، والتجريبُ بعد رؤية
النتيجة هو ما أسقط غوكلان.
"""
from __future__ import annotations

import csv
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from falak.mars_test import in_key, permutation, sector12, sector36  # noqa

HIST = "data/hist"
PERMS = 10_000
CUT = 3


def rows_of(name: str) -> list[dict]:
    p = os.path.join(HIST, name)
    with open(p, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


def prepare(rows: list[dict], label: str):
    """يُرجع (البروز، عضويّةُ القطاع المفتاحيّ) لمن تمّت شروطُه."""
    em, key, skipped = [], [], {"بلا ساعة": 0, "بلا بروز": 0,
                                "بلا موضع": 0, "تعذّر الحساب": 0}
    for r in rows:
        ut = (r.get("DATE-UT") or "").strip()
        if " " not in ut:
            skipped["بلا ساعة"] += 1
            continue
        e = (r.get("EM") or "").strip()
        if not e.isdigit():
            skipped["بلا بروز"] += 1
            continue
        try:
            lat, lon = float(r["LAT"]), float(r["LG"])
        except (KeyError, ValueError):
            skipped["بلا موضع"] += 1
            continue
        try:
            t = datetime.strptime(ut[:16], "%Y-%m-%d %H:%M")
        except ValueError:
            skipped["تعذّر الحساب"] += 1
            continue
        g = sector36(t, lat, lon)
        if g is None:
            skipped["تعذّر الحساب"] += 1
            continue
        em.append(int(e))
        key.append(1 if in_key(g) else 0)
    print(f"\n{label}")
    print(f"   دخل الاختبار: {len(em):,}")
    for k, v in skipped.items():
        if v:
            print(f"   طُرح — {k}: {v:,}")
    return em, key


def report(name: str, res: dict):
    o, p = res["observed"], res["p"]
    lo, hi = res["null_95"]
    print(f"\n{'═'*62}\n{name}\n{'═'*62}")
    print(f"   N = {res['n']:,}   (بروزٌ عالٍ {res['n_hi']:,} · "
          f"منخفض {res['n_lo']:,})")
    print(f"   نسبةُ القطاعين المفتاحيّين إجمالًا : {res['rate_all']:.2f}٪")
    print(f"      في البروز العالي (≥{CUT})        : {res['rate_hi']:.2f}٪")
    print(f"      في البروز المنخفض (<{CUT})       : {res['rate_lo']:.2f}٪")
    print(f"\n   **الفرق المرصود: {o:+.2f} نقطة مئوية**")
    print(f"   سحابةُ الخلط ({res['perms']:,} خلطة): "
          f"٩٥٪ منها بين {lo:+.2f} و {hi:+.2f}")
    print(f"   **p = {p:.4f}**  "
          f"{'← دالّ عند ٠٫٠٥' if p < 0.05 else '← غيرُ دالّ عند ٠٫٠٥'}")


def main() -> int:
    print("الدراسة المسجَّلة مسبقًا — أثر المريخ وتدرُّج البروز")
    print("التسجيل: PREREGISTRATION.md (ef5819c)")
    print(f"الخلطات: {PERMS:,} · القطع عند بروز {CUT} · ثنائيّ الطرف · α=٠٫٠٥")

    em1, k1 = prepare(rows_of("ertel-4384-athletes.csv"),
                      "ع١ — إرتل ٤٣٨٤")
    em2, k2 = prepare(rows_of("ogdb-skeptics.csv"),
                      "ع٢ — قوائم اللجان الثلاث")

    report("ف١ — تدرُّجُ البروز في ع١ (إرتل)",
           permutation(em1, k1, PERMS, CUT))
    report("ف٢ — تدرُّجُ البروز في ع٢ (المشكّكون)",
           permutation(em2, k2, PERMS, CUT))

    print(f"\n{'═'*62}")
    print("وتُقرأ هذه الأرقام مع ثلاثةٍ مكتوبةٍ في التسجيل قبلها:")
    print("   · درجةُ توثيق البيانات ٥ من ٥ — لا تستند إلى وثيقة رسمية.")
    print("   · ٧٥٪ من الساعات مقرَّبة، والتقريبُ يُضعف الأثر ولا يختلقه.")
    print("   · قوّتُنا في ع٢ ٥٥٪ على أثرٍ بقدر ٥ نقاط —")
    print("     **فالنتيجةُ غيرُ الدالّة فيها ليست نفيًا.**")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
