"""What do junior data ads ask for? Counts skills in open ads for Turkey and Europe.

Source: the public read API of freehire.me (free for personal, non-commercial use). Only the counts are stored here,
never the ads. Each ad is counted once per skill, however often it repeats the word.

    python market-scan/scan.py            # writes skills_<today>.csv
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://freehire.me/api/v1/agent/jobs/search?"
AGENT = {"User-Agent": "data-portfolio/market-scan (personal, low-rate)"}
HERE = Path(__file__).resolve().parent

SKILLS = {
    "SQL": r"\bsql\b|t-sql|pl/sql|mysql|postgres|bigquery|snowflake",
    "Python": r"\bpython\b|pandas",
    "Reporting or dashboards": r"dashboard|raporla|reporting|rapport|berichts|visuali[sz]|görselleştir|visualisier",
    "Excel or MS Office": r"\bexcel\b(?! (?:at|in|as|your)\b)|ms.office|microsoft office|google sheets|spreadsheet|tabellenkalk",
    "Power BI": r"power ?-?bi\b|\bdax\b|power query",
    "Tableau, Looker or Qlik": r"tableau|looker|qlik|metabase|microstrategy",
    "Statistics (method or degree)": r"statisti|istatisti|hypothes|hipotez|regressi|regresyon",
    "Data pipelines or modelling": r"\betl\b|\belt\b|data pipeline|datenpipeline|airflow|\bdbt\b|veri ambar|data ?warehouse|veri model|data model",
    "Machine learning": r"machine learning|makine öğren|maschinelles lernen|apprentissage automatique|scikit|deep learning|predictive model",
    "AI tools": r"\bllms?\b|generative ai|\bgenai\b|gen ai|chatgpt|copilot|üretken yapay|\bai tools?\b|agentic|\bprompt|yapay zek|\bclaude\b",
    "Cloud (Azure, AWS, GCP)": r"\bazure\b|\baws\b|\bgcp\b|google cloud|databricks|\bfabric\b",
    "Forecasting": r"forecast|time[- ]series|zaman seri|talep tahmin|tahminleme|zeitreihe|prévision|prognos",
    "Git": r"\bgit\b|github|gitlab|version control|versionskontroll",
    "SAP or ERP": r"\bsap\b|\berp\b",
    "Customer analytics": r"\bcrm\b|churn|segmentasyon|segmentation|retention|müşteri analit|customer analyt|lifetime value|cohort",
    "A/B tests or experiments": r"a/b[ -]?test|ab[- ]test|experimentation|causal inference|deney tasar",
    "Pricing or revenue": r"pricing|fiyatland|revenue manag|gelir yönet|\badr\b|revpar",
    "R": r"(?<![\w&])r(?=\s*(?:,|/|\.|;|\)| or | and | ve | veya | oder | und | ou | et |studio))|\brstudio\b|tidyverse|ggplot",
    "SAS, SPSS or Stata": r"\bsas\b|\bspss\b|\bstata\b|minitab",
}
SIGNAL = r"\bsql\b|power ?bi|tableau|python|looker|qlik|\bexcel\b|dashboard|veri anali|data anal|analytics|istatisti|statisti|a/b test"
HIRING = r"[^.!?*]*(?:recruit|hiring process|applicant|candidate|başvuru)[^.!?*]*"        # 'AI tools may screen applicants'
TR_TITLE = (r"veri anali|data anal|veri bilim|data scien|raporlama|iş zek|business intel|\bbi\b|analitik|analytics|istatist|statisti|"
            r"aktüer|actuar|talep planla|demand plan|product analyst|fiyatlandırma|pricing anal|revenue (?:anal|manag)|insight|"
            r"product specialist|marketing specialist \(new|veri uzman|data specialist|analyst")
TR_NOT = (r"müdür|direktör|director|manager|yönetici|head of|\blead\b|principal|staff|architect|security|siber|cyber|soc |network|sap |erp|"
          r"system|iş analist|business analyst|muhasebe|accounting|\btax\b|vergi|investment|quality|\bqa\b|developer|engineer|mühendis|"
          r"analitik (?:geliştirme|metod|laboratuvar)|analytical develop|kimyager|valuation|threat|grc |immigration|billing|payment|"
          r"denetim|kdv|tfrs|esg|contract|intake|support analyst|process analyst|trainer|hris|hasar|alacak|ana veri")
TR_PLACE = (r"istanbul|ankara|izmir|antalya|bursa|kocaeli|türk|turk|\btr\b|adana|denizli|mersin|sakarya|tekirda|eskişehir|gebze|"
            r"kayseri|konya|manisa|gaziantep")
SENIOR = r"senior|\bsr\b|kıdemli|supervisor|professionals"


def norm(text: str | None) -> str:
    return re.sub(r"\s+", " ", (text or "").replace("İ", "i").replace("I", "i").lower()).strip()


def fetch(**params) -> list[dict]:
    out, offset = [], 0
    while True:
        query = urllib.parse.urlencode({**params, "limit": 100, "offset": offset, "description_format": "text"})
        with urllib.request.urlopen(urllib.request.Request(API + query, headers=AGENT), timeout=60) as resp:
            page = json.load(resp)
        out += page["data"]
        offset += 100
        time.sleep(0.7)
        if offset >= min(page["meta"]["total"], 1000) or not page["data"]:
            return out


def unique(ads: list[dict]) -> list[dict]:
    """The same ad is often posted for several cities: keep one per company and opening text."""
    seen = {}
    for ad in ads:
        seen.setdefault((norm(ad["company"]), norm(ad["description"])[:300]), ad)
    return list(seen.values())


def detail(ad: dict, field: str):
    return (ad.get("enrichment") or {}).get(field)


def europe() -> list[dict]:
    ads = [ad for cat in ("data_analytics", "data_science") for ad in fetch(regions="eu,uk", category=cat, seniority="junior")]
    return [ad for ad in unique(ads) if detail(ad, "employment_type") != "internship" and re.search(SIGNAL, norm(ad["description"]))]


def turkey() -> list[dict]:
    ads = [ad for cat in ("data_analytics", "data_science") for ad in fetch(countries="tr", category=cat)]
    for q in ("veri analisti", "data analyst", "raporlama", "iş zekası", "istatistik", "statistics", "talep planlama", "new grad", "revenue analyst",
              "analytics"):
        ads += fetch(countries="tr", q=q)
    ads = [ad for ad in unique(ads) if re.search(TR_TITLE, norm(ad["title"])) and not re.search(TR_NOT, norm(ad["title"]))]
    return [ad for ad in ads if re.search(TR_PLACE, norm(ad.get("location"))) and re.search(SIGNAL, norm(ad["description"]))
            and detail(ad, "experience_years_min") in (None, 0, 1) and not re.search(SENIOR, norm(ad["title"]))]


def share(ads: list[dict]) -> dict[str, float]:
    texts = [re.sub(HIRING, " ", norm(ad["title"] + " . " + ad["description"])) for ad in ads]
    return {name: sum(bool(re.search(p, t)) for t in texts) / len(texts) for name, p in SKILLS.items()}


def main() -> None:
    tr, eu = turkey(), europe()
    a, b = share(tr), share(eu)
    path = HERE / f"skills_{dt.date.today()}.csv"
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["skill", f"turkey_entry_level_n{len(tr)}", f"europe_junior_n{len(eu)}"])
        for name in sorted(SKILLS, key=lambda s: -(a[s] + b[s])):
            w.writerow([name, round(a[name], 3), round(b[name], 3)])
            print(f"{name:32s}{a[name]:7.0%}{b[name]:7.0%}")
    english = [ad for ad in eu if detail(ad, "posting_language") == "en"]
    visa = [ad for ad in eu if detail(ad, "visa_sponsorship")]
    print(f"Turkey {len(tr)}, Europe {len(eu)}, written in English {len(english)}, state visa sponsorship {len(visa)}")


if __name__ == "__main__":
    main()
