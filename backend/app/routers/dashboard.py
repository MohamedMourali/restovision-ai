import json

import httpx
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..deps import require_roles
from ..models import User
from ..schemas import AssistantIn
from ..services import stats
from .forecast import compute_forecast

router = APIRouter(prefix="/api", tags=["dashboard"])


@router.get("/dashboard")
def dashboard(days: int = Query(1, ge=1, le=90), user: User = Depends(require_roles("cashier")),
              db: Session = Depends(get_db)):
    return stats(db, user.restaurant_id, days)


def dt(m: int) -> str:
    return f"{m / 1000:.3f} DT"


INTENTS = [
    ("margin", ("marge", "rentab", "bénéf", "benef", "هامش", "ربح")),
    ("forecast", ("demain", "prévision", "prevision", "prévoir", "توقع", "غدا", "غداً")),
    ("dishes", ("plat", "vend", "top", "populaire", "طبق", "أطباق", "الأكثر")),
    ("revenue", ("chiffre", "vente", "recette", "encaiss", "revenu", "مبيعات", "إيراد", "مدخول")),
    ("stock", ("stock", "réappro", "reappro", "commander", "rupture", "acheter", "مخزون", "شراء")),
    ("late", ("retard", "attente", "cuisine", "تأخير", "مطبخ", "انتظار")),
    ("peak", ("heure", "pointe", "affluence", "rush", "ذروة", "ازدحام")),
]


def detect_intent(q: str) -> str | None:
    q = q.lower()
    for name, words in INTENTS:
        if any(w in q for w in words):
            return name
    return None


def rule_answer(q: str, s: dict, lang: str = "fr", f: dict | None = None) -> str:
    ar = lang == "ar"
    intent = detect_intent(q)
    days = s["period_days"]
    period = ("اليوم" if days == 1 else f"خلال {days} أيام") if ar else ("aujourd’hui" if days == 1 else f"sur {days} jours")
    if intent == "margin":
        m = s["dish_margins"]
        if not m:
            return "لا توجد أطباق بعد." if ar else "Aucun plat n’est encore configuré."
        if ar:
            return (f"أفضل هامش: {m[0]['name']} ({m[0]['margin_pct']}٪).\nأضعف هامش: {m[-1]['name']} ({m[-1]['margin_pct']}٪)."
                    f"\nالهامش الإجمالي {period}: {dt(s['gross_margin'])}.")
        return (f"Meilleure marge : {m[0]['name']} ({m[0]['margin_pct']} %).\n"
                f"Marge la plus faible : {m[-1]['name']} ({m[-1]['margin_pct']} %). Revoyez son prix ou sa recette.\n"
                f"Marge brute encaissée {period} : {dt(s['gross_margin'])}.")
    if intent == "forecast":
        if not f or not f["history_days"]:
            return "لا يوجد سجل كافٍ للتوقع بعد." if ar else "Pas encore assez d’historique pour prévoir."
        top = ", ".join(f"{d['name']} ({d['expected_qty']})" for d in f["dishes"][:3]) or "-"
        buy = ", ".join(f"{i['name']} ({i['suggested_purchase']} {i['unit']})" for i in f["ingredients"]
                        if i["suggested_purchase"] > 0)[:200] or ("لا شيء" if ar else "rien")
        if ar:
            return (f"غدًا ({f['date']}): حوالي {f['expected_orders']} طلب، {f['reservations_covers']} مقعد محجوز.\n"
                    f"الأطباق المتوقعة: {top}.\nللشراء: {buy}.\nالثقة: {f['confidence']} (تقدير بسيط من المتوسطات).")
        return (f"Demain ({f['date']}) : environ {f['expected_orders']} commandes, {f['reservations_covers']} couverts réservés.\n"
                f"Plats attendus : {top}.\nÀ acheter : {buy}.\nConfiance : {f['confidence']} (estimation simple par moyennes).")
    if intent == "dishes":
        t = s["top_dishes"]
        if not t:
            return f"لا مبيعات مسجلة {period}." if ar else f"Aucune vente enregistrée {period}."
        head = "الأكثر مبيعًا:\n" if ar else "Plats les plus vendus :\n"
        return head + "\n".join(f"{i + 1}. {x['name']} ({x['quantity']})" for i, x in enumerate(t))
    if intent == "revenue":
        if ar:
            return (f"الإيراد المحصّل {period}: {dt(s['revenue'])} من {s['paid_count']} طلب، "
                    f"متوسط الفاتورة {dt(s['avg_ticket'])}.")
        return (f"Chiffre d’affaires encaissé {period} : {dt(s['revenue'])} sur {s['paid_count']} commande(s), "
                f"ticket moyen {dt(s['avg_ticket'])}.")
    if intent == "stock":
        l = s["low_stock"]
        if not l:
            return "لا يوجد مكوّن تحت حدّ التنبيه." if ar else "Aucun ingrédient n’est sous son seuil d’alerte."
        head = "يجب إعادة التزوّد:\n" if ar else "À réapprovisionner :\n"
        return head + "\n".join(f"{i['name']} : {i['stock']} {i['unit']} ({'الحد' if ar else 'seuil'} {i['alert_threshold']})" for i in l)
    if intent == "late":
        l = s["late_orders"]
        if ar:
            return "لا توجد طلبات متأخرة." if not l else f"{len(l)} طلب متأخر: " + "، ".join(f"#{o['id']} (طاولة {o['table_number']})" for o in l)
        return ("Aucune commande en retard." if not l else
                f"{len(l)} commande(s) en retard : " + ", ".join(f"#{o['id']} (table {o['table_number']})" for o in l))
    if intent == "peak":
        h = s["orders_by_hour"]
        if not any(h):
            return f"لا طلبات كافية {period} لتحديد ساعة الذروة." if ar else f"Pas assez de commandes {period} pour identifier une heure de pointe."
        best = max(range(24), key=lambda i: h[i])
        return (f"ساعة الذروة {period}: {best} سا، بـ {h[best]} طلب." if ar
                else f"Heure de pointe {period} : {best} h, avec {h[best]} commande(s).")
    return ("أستطيع الإجابة عن الإيرادات والأطباق الأكثر مبيعًا والهوامش والمخزون والتأخير في المطبخ وساعات الذروة وتوقعات الغد."
            if ar else "Je peux répondre sur le chiffre d’affaires, les plats les plus vendus, les marges, le stock, "
            "les retards en cuisine, les heures de pointe et les prévisions de demain.")


SYSTEM = ("Tu es l’assistant d’un gérant de restaurant. Réponds uniquement à partir des données JSON fournies, "
          "de façon courte et concrète, dans la langue demandée ({lang}). "
          "Les montants sont en millimes (1000 millimes = 1 DT) : convertis-les en DT. Les heures sont locales. "
          "Les prévisions sont de simples moyennes : dis-le. Si la donnée manque, dis-le sans inventer.")


def llm_answer(question: str, s: dict, f: dict, lang: str) -> str | None:
    if not settings.anthropic_api_key:
        return None
    try:
        r = httpx.post(
            "https://api.anthropic.com/v1/messages",
            headers={"x-api-key": settings.anthropic_api_key, "anthropic-version": "2023-06-01",
                     "content-type": "application/json"},
            json={"model": settings.anthropic_model, "max_tokens": 700,
                  "system": SYSTEM.format(lang="arabe" if lang == "ar" else "français"),
                  "messages": [{"role": "user", "content": "Statistiques :\n" + json.dumps(s, ensure_ascii=False)
                                + "\n\nPrévisions :\n" + json.dumps(f, ensure_ascii=False) + f"\n\nQuestion : {question}"}]},
            timeout=30,
        )
        r.raise_for_status()
        return "".join(b.get("text", "") for b in r.json()["content"]).strip() or None
    except Exception:
        return None


@router.post("/assistant")
def assistant(data: AssistantIn, user: User = Depends(require_roles()), db: Session = Depends(get_db)):
    days = 1 if ("aujourd" in data.question.lower() or "اليوم" in data.question) else 7
    s = stats(db, user.restaurant_id, days)
    f = compute_forecast(db, user.restaurant_id)
    answer = llm_answer(data.question, s, f, data.lang)
    if answer:
        return {"answer": answer, "source": "llm"}
    return {"answer": rule_answer(data.question, s, data.lang, f), "source": "rules"}
