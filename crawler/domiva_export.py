#!/usr/bin/env python3
"""
Domiva izvoz — omotač oko `crawler.cli.crawl`.

Pokrene senkov crawler, a njegov CSV izlaz preslika u NDJSON koji Domivin uvoz
čita (`packages/shared/src/sheme/cjenik.ts`). To je JEDINA dodirna točka između
ovog repozitorija i Domive — nikad uvoz koda (CLAUDE.md, tvrdo pravilo 3).

Zapisuje:
    {RAW_STORAGE_DIR}/raw/{YYYY-MM-DD}/{chain}/prices.ndjson.gz
    {RAW_STORAGE_DIR}/raw/{YYYY-MM-DD}/{chain}/stores.ndjson.gz

Oznake lanaca su iste s obje strane, pa nema mape.

Uporaba:
    python -m domiva_export --out /podaci [--date 2026-08-27] [--chains konzum,lidl]
    DOMIVA_API_URL / DOMIVA_CRAWLER_SECRET u okolini → javi `chain-ready` po lancu
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import gzip
import json
import logging
import os
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

from crawler.crawl import crawl_chain, get_chains

logger = logging.getLogger("domiva_export")

# senkov `unit` (velikim slovom, bazna mjera) → Domivin enum
UNIT_MAP = {
    "G": "g",
    "KG": "kg",
    "ML": "ml",
    "L": "l",
    "KOM": "kom",
    "KOS": "kom",
    "PCS": "kom",
    "KOM.": "kom",
}


def to_float(raw: str | None) -> float | None:
    """'0,15' ili '0.37' → float; prazno → None."""
    if raw is None:
        return None
    s = raw.strip().replace(",", ".")
    if s == "":
        return None
    try:
        return float(s)
    except ValueError:
        return None


def positive_or_none(raw: str | None) -> float | None:
    """Kao `to_float`, ali 0 i negativno → None.

    senkov `quantity` zna biti '0' ili '-1' kad lanac ne objavljuje neto
    količinu; Domivina shema traži > 0, pa to mora biti None, a ne 0.
    """
    val = to_float(raw)
    return val if val is not None and val > 0 else None


def clean_ean(raw: str | None) -> str | None:
    """
    Domiva traži 8–14 znakova, ne provjerava kontrolnu znamenku. senkov
    fallback je `chain:product_id` (nosi dvotočku) — to nije EAN.
    """
    if raw is None:
        return None
    s = raw.strip()
    if not s.isdigit():
        return None
    if len(s) < 8 or len(s) > 14:
        return None
    return s


def norm_unit(raw: str | None) -> str | None:
    if raw is None:
        return None
    return UNIT_MAP.get(raw.strip().upper())


def none_if_blank(raw: str | None) -> str | None:
    if raw is None:
        return None
    s = raw.strip()
    return s if s else None


def read_csv(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_ndjson_gz(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")))
            f.write("\n")


def transform_chain(
    chain: str, src: Path, out_root: Path, date: str
) -> tuple[int, int]:
    """Vrati (broj_redaka_cijena, broj_poslovnica)."""
    products = {p["product_id"]: p for p in read_csv(src / "products.csv")}
    raw_stores = read_csv(src / "stores.csv")

    store_rows: list[dict] = []
    for s in raw_stores:
        city = none_if_blank(s.get("city"))
        name = " ".join(x for x in (chain.title(), city) if x) or none_if_blank(
            s.get("address")
        )
        store_rows.append(
            {
                "store_code": s["store_id"].strip(),
                "name": name or s["store_id"].strip(),
                "address": none_if_blank(s.get("address")),
                "city": city,
                "zip_code": none_if_blank(s.get("zipcode")),
                "lat": None,  # senkov per-lanac izvoz nema koordinate; one dolaze
                "lng": None,  # kroz `pnpm poslovnice` iz enrichment/stores.csv
            }
        )

    dest = out_root / "raw" / date / chain
    write_ndjson_gz(dest / "stores.ndjson.gz", store_rows)

    # Cijene se čitaju i pišu redak po redak: Plodine imaju ~6 M redaka, pa učitavanje cijelog
    # prices.csv (i još jedne kopije za izlaz) treba >7 GB — više nego GitHubov runner ima.
    seen: set[str] = set()
    broj = 0
    prices_csv = src / "prices.csv"
    dest.mkdir(parents=True, exist_ok=True)
    with gzip.open(dest / "prices.ndjson.gz", "wt", encoding="utf-8") as out:
        if prices_csv.exists():
            with prices_csv.open(newline="", encoding="utf-8") as f:
                for pr in csv.DictReader(f):
                    store_id = pr["store_id"].strip()
                    product_id = pr["product_id"].strip()
                    key = store_id + "\t" + product_id
                    if key in seen:  # senkov prices.csv zna ponoviti isti redak
                        continue
                    seen.add(key)
                    prod = products.get(pr["product_id"])
                    if prod is None:
                        continue
                    price = to_float(pr.get("price"))
                    if price is None or price < 0 or price > 10_000:
                        continue
                    row = {
                        "store_code": store_id,
                        "external_code": product_id,
                        "ean": clean_ean(prod.get("barcode")),
                        "name": (prod.get("name") or "").strip()[:500] or prod["product_id"],
                        "brand": (none_if_blank(prod.get("brand")) or None),
                        "net_quantity": positive_or_none(prod.get("quantity")),
                        "unit": norm_unit(prod.get("unit")),
                        "category_raw": none_if_blank(prod.get("category")),
                        "price": price,
                        "unit_price": to_float(pr.get("unit_price")),
                        "special_price": to_float(pr.get("special_price")),
                        "best_price_30": to_float(pr.get("best_price_30")),
                        "anchor_price": to_float(pr.get("anchor_price")),
                    }
                    out.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")))
                    out.write("\n")
                    broj += 1
    return broj, len(store_rows)


def notify_ready(chain: str, date: str, price_rows: int, store_rows: int) -> None:
    base = os.getenv("DOMIVA_API_URL", "").strip().rstrip("/")
    secret = os.getenv("DOMIVA_CRAWLER_SECRET", "").strip()
    if not base or not secret:
        return
    body = json.dumps(
        {
            "chain": chain,
            "date": date,
            "price_rows": price_rows,
            "store_rows": store_rows,
        }
    ).encode()
    req = urllib.request.Request(
        f"{base}/internal/ingest/chain-ready",
        data=body,
        method="POST",
        headers={
            "content-type": "application/json",
            # Domivin API očekuje ovo zaglavlje (usporedba je timing-safe).
            "x-domiva-crawler-secret": secret,
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            logger.info("chain-ready %s → %s", chain, resp.status)
    except urllib.error.URLError as err:
        logger.warning("chain-ready %s nije prošao: %s", chain, err)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--out",
        type=Path,
        default=Path(os.getenv("RAW_STORAGE_DIR", "/podaci")),
        help="korijen pohrane (RAW_STORAGE_DIR)",
    )
    ap.add_argument("--date", default=None, help="YYYY-MM-DD (zadano: danas)")
    ap.add_argument(
        "--chains", default=None, help="zarezom odvojeni popis (zadano: svi)"
    )
    ap.add_argument("--verbose", default="info")
    args = ap.parse_args()

    logging.basicConfig(
        level=getattr(logging, args.verbose.upper(), logging.INFO),
        format="%(asctime)s:%(name)s:%(levelname)s:%(message)s",
        stream=sys.stderr,
    )

    date = args.date or dt.date.today().strftime("%Y-%m-%d")
    date_obj = dt.date.fromisoformat(date)
    chains = (
        [c.strip() for c in args.chains.split(",")] if args.chains else get_chains()
    )

    # Lanac po lanac, ne svi odjednom: senkov `crawl_chain` sam hvata svoje
    # greške i vraća prazno, a mi svaki uspješan lanac odmah pretvorimo i
    # zapišemo. Pad ili prekid usred posla tako ne odnosi već gotove lance.
    total_prices = 0
    failed: list[str] = []
    for chain in chains:
        with tempfile.TemporaryDirectory(prefix=f"domiva-{chain}-") as tmp:
            src = Path(tmp) / chain
            result = crawl_chain(chain, date_obj, src)
            if result.n_stores == 0 or not src.exists():
                logger.warning("%s: nema izlaza, preskačem", chain)
                failed.append(chain)
                continue
            n_prices, n_stores = transform_chain(chain, src, args.out, date)
            total_prices += n_prices
            logger.info("%s: %d cijena, %d poslovnica", chain, n_prices, n_stores)
            notify_ready(chain, date, n_prices, n_stores)

    logger.info(
        "gotovo: %d cijena, %d/%d lanaca, pali: %s",
        total_prices,
        len(chains) - len(failed),
        len(chains),
        ", ".join(failed) or "-",
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
