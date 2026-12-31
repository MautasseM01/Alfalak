# -*- coding: utf-8 -*-
"""
قطاعاتُ غوكلان واختبارُ الخَلْط.

──────────────────────────────────────────────────────────────────
**القطاع ليس البيت.**

قسّم غوكلان **دورةَ اليوم** — لا دائرةَ البروج — إلى اثني عشر قطاعًا
(أو ستّةٍ وثلاثين)، مبدؤها الطالعُ وسيرُها مع الدوران اليوميّ. فالقطاع
الأوّل ما يلي طلوعَ الجرم، والرابعُ ما يلي توسّطَه السماء. **وهذان
هما «القطاعان المفتاحيّان»** اللذان ادّعى أنّ المريخ يكثر فيهما عند
الأبطال.

وتحسبها `swisseph` بـ`house_pos` و`hsys=G` فتردّ ١–٣٦، فتُقسَم على
ثلاثة. **ولا نحسبها بأيدينا**: ترقيمُ غوكلان اصطلاحيّ، ومن اخترع له
صيغةً خالف الجداول المنشورة في الحدود.

──────────────────────────────────────────────────────────────────
**ولماذا الخلط هو الحَكَم**

النزاعُ التاريخيّ كلُّه كان على سؤالٍ واحد: **ما المتوقَّع بالصدفة؟**
فموسميّةُ المواليد، وتوزيعُ ساعات الولادة، والبلد، والحقبة — كلُّها
تُحرّك التوزيعَ المتوقَّع، وكلُّ فريقٍ قدّره بطريقته.

والخلطُ يُسقط السؤال من أصله: **تبقى المواليد كما هي، ويُخلَط البروزُ
عليها.** فأيُّ تحيّزٍ يصيب الحقيقيَّ يصيب المخلوطَ سواءً بسواء —
ويبقى الفرقُ وحده.

**وهذا يشمل تقريبَ الساعة أيضًا**، وهو ٧٥٪ في هذه البيانات.
"""
from __future__ import annotations

import random
from datetime import datetime

import swisseph as swe

KEY_SECTORS = (1, 4)          # مقفولٌ في التسجيل المسبق — لا يُبدَّل


def sector36(when_ut: datetime, lat: float, lon: float,
             body: int = swe.MARS) -> float | None:
    """قطاعُ غوكلان من ٣٦ — أو `None` إن تعذّر الحساب."""
    try:
        jd = swe.julday(when_ut.year, when_ut.month, when_ut.day,
                        when_ut.hour + when_ut.minute / 60.0
                        + when_ut.second / 3600.0)
        armc = swe.houses_ex(jd, lat, lon, b'P')[1][2]
        eps = swe.calc_ut(jd, swe.ECL_NUT)[0][0]
        xx = swe.calc_ut(jd, body, swe.FLG_SWIEPH)[0]
        g = swe.house_pos(armc, lat, eps, (xx[0], xx[1]), b'G')
        return g if 1.0 <= g < 37.0 else None
    except Exception:
        return None


def sector12(g36: float) -> int:
    """من ٣٦ إلى ١٢ — ثلاثةُ أقسامٍ لكلّ قطاع."""
    return int((g36 - 1) // 3) + 1


def in_key(g36: float) -> bool:
    return sector12(g36) in KEY_SECTORS


# ══════════════════════════════════════════════════════════════════
# الاختبار
# ══════════════════════════════════════════════════════════════════
def rate_gap(em: list[int], key: list[int], cut: int = 3) -> float:
    """
    فرقُ النسبتين: (بروزٌ ≥ cut) − (بروزٌ < cut)، بالنقطة المئوية.

    والقطعُ عند ٣ **مقفولٌ في التسجيل**، ولا يُجرَّب غيرُه ثم يُختار
    أحسنُه — فتلك هي الحيلةُ بعينها.
    """
    hi = [k for e, k in zip(em, key) if e >= cut]
    lo = [k for e, k in zip(em, key) if e < cut]
    if not hi or not lo:
        return 0.0
    return (sum(hi) / len(hi) - sum(lo) / len(lo)) * 100.0


def permutation(em: list[int], key: list[int], n: int = 10_000,
                cut: int = 3, seed: int = 20261230) -> dict:
    """
    اختبارُ الخلط: يُخلَط البروزُ على الأفراد، والمواليدُ ثابتة.

    ويُردّ `p` ثنائيُّ الطرف بصيغة **(عدد ≥ المرصود + ١) / (العدد + ١)**
    — والواحدُ المضاف ليس تجميلًا: بدونه يمكن أن يخرج `p = 0`، وهو
    مستحيل. فأصغرُ ما نستطيع قولَه محدودٌ بعدد الخلطات.
    """
    rng = random.Random(seed)
    obs = rate_gap(em, key, cut)
    shuffled = list(em)
    ge = 0
    null = []
    for _ in range(n):
        rng.shuffle(shuffled)
        v = rate_gap(shuffled, key, cut)
        null.append(v)
        if abs(v) >= abs(obs):
            ge += 1
    null.sort()
    return {
        "observed": obs,
        "p": (ge + 1) / (n + 1),
        "n": len(em),
        "n_hi": sum(1 for e in em if e >= cut),
        "n_lo": sum(1 for e in em if e < cut),
        "rate_hi": sum(k for e, k in zip(em, key) if e >= cut)
                   / max(1, sum(1 for e in em if e >= cut)) * 100,
        "rate_lo": sum(k for e, k in zip(em, key) if e < cut)
                   / max(1, sum(1 for e in em if e < cut)) * 100,
        "rate_all": sum(key) / len(key) * 100,
        "null_sd": (sum(v * v for v in null) / len(null)) ** 0.5,
        "null_95": (null[int(.025 * len(null))], null[int(.975 * len(null))]),
        "perms": n,
    }
