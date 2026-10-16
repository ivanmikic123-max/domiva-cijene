import re
from csv import DictWriter
from decimal import Decimal
from logging import getLogger
from os import makedirs
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

from common.barcodes import normalize_barcode

from .cities import normalize_city
from .models import Store

logger = getLogger(__name__)

STORE_COLUMNS = [
    "store_id",
    "type",
    "address",
    "city",
    "zipcode",
]

PRODUCT_COLUMNS = [
    "product_id",
    "barcode",
    "name",
    "brand",
    "category",
    "unit",
    "quantity",
]

PRICE_COLUMNS = [
    "store_id",
    "product_id",
    "price",
    "unit_price",
    "best_price_30",
    "anchor_price",
    "special_price",
]


def transform_products(
    stores: list[Store],
) -> tuple[list[dict], list[dict], list[dict]]:
    """
    Transform store data into a structured format for CSV export.

    Args:
        stores: List of Store objects containing product data.

    Returns:
        Tuple containing:
            - List of store dictionaries with STORE_COLUMNS
            - List of product dictionaries with PRODUCT_COLUMNS
            - List of price dictionaries with PRICE_COLUMNS
    """
    store_list = []
    product_map = {}
    price_list = []

    def maybe(val: Decimal | None) -> Decimal | str:
        return val if val is not None else ""

    for store in stores:
        store_data = {
            "store_id": store.store_id,
            "type": store.store_type,
            "address": store.street_address,
            "city": normalize_city(store.city),
            "zipcode": store.zipcode or "",
        }
        store_list.append(store_data)

        for product in store.items:
            key = f"{store.chain}:{product.product_id}"
            if key not in product_map:
                product_map[key] = {
                    "barcode": normalize_barcode(product.barcode) or key,
                    "product_id": product.product_id,
                    "name": product.product,
                    "brand": product.brand,
                    "category": product.category,
                    "unit": product.unit,
                    "quantity": product.quantity,
                }
            price_list.append(
                {
                    "store_id": store.store_id,
                    "product_id": product.product_id,
                    "price": product.price,
                    "unit_price": maybe(product.unit_price),
                    "best_price_30": maybe(product.best_price_30),
                    "anchor_price": maybe(product.anchor_price),
                    "special_price": maybe(product.special_price),
                }
            )

    return store_list, list(product_map.values()), price_list


def normalize_whitespace(value: str) -> str:
    """
    Normalize whitespace in a string by replacing multiple whitespace
    characters (spaces, tabs, newlines, etc.) with a single space.

    Args:
        value: String to normalize

    Returns:
        String with normalized whitespace
    """
    return re.sub(r"\s+", " ", value)


def save_csv(path: Path, data: list[dict], columns: list[str]):
    """
    Save data to a CSV file.

    Args:
        path: Path to the CSV file.
        data: List of dictionaries containing the data to save.
        columns: List of column names for the CSV file.
    """
    if not data:
        logger.warning(f"No data to save at {path}, skipping")
        return

    if set(columns) != set(data[0].keys()):
        raise ValueError(
            f"Column mismatch: expected {columns}, got {list(data[0].keys())}"
        )
        return

    with open(path, "w", newline="") as f:
        writer = DictWriter(f, fieldnames=columns)
        writer.writeheader()
        for row in data:
            writer.writerow(
                {
                    k: normalize_whitespace(str(v).strip()) if v is not None else ""
                    for k, v in row.items()
                }
            )


def save_chain(chain_path: Path, stores: list[Store]):
    """
    Save retail chain data to CSV files.

    This function creates a directory for the retail chain and saves:

    * stores.csv - containing store information with STORE_COLUMNS
    * products.csv - containing product information with PRODUCT_COLUMNS
    * prices.csv - containing price information with PRICE_COLUMNS

    Args:
        chain_path: Path to the directory where CSV files will be saved
            (will be created if it doesn't exist).
        stores: List of Store objects containing product data.
    """

    makedirs(chain_path, exist_ok=True)
    store_list, product_list, price_list = transform_products(stores)

    # Sort data before writing to CSV
    store_list.sort(key=lambda x: str(x["store_id"]))
    product_list.sort(key=lambda x: str(x["product_id"]))
    price_list.sort(key=lambda x: (str(x["store_id"]), str(x["product_id"])))

    save_csv(chain_path / "stores.csv", store_list, STORE_COLUMNS)
    save_csv(chain_path / "products.csv", product_list, PRODUCT_COLUMNS)
    save_csv(chain_path / "prices.csv", price_list, PRICE_COLUMNS)


def _csv_red(row: dict) -> dict:
    return {k: normalize_whitespace(str(v).strip()) if v is not None else "" for k, v in row.items()}


def save_chain_iter(chain_path: Path, stores) -> tuple[int, int, int]:
    """
    Kao save_chain, ali za poslovnice koje dolaze jedna po jedna (Domiva, manje memorije).

    Cijene svake poslovnice odmah idu u privremenu datoteku; na kraju se spoje redom
    store_id, pa su stores.csv, products.csv i prices.csv isti kao iz save_chain.
    Vraća (broj poslovnica, broj različitih proizvoda, broj cijena).
    """
    makedirs(chain_path, exist_ok=True)
    dijelovi = chain_path / ".cijene-po-poslovnici"
    makedirs(dijelovi, exist_ok=True)
    store_list: list[dict] = []
    product_map: dict[str, dict] = {}
    product_ids: set = set()
    datoteke: list[tuple[str, Path]] = []
    n_prices = 0

    for store in stores:
        s_list, p_list, price_list = transform_products([store])
        store_list.extend(s_list)
        for p in p_list:  # prva pojava proizvoda u lancu pobjeđuje, kao u transform_products
            product_map.setdefault(f"{store.chain}:{p['product_id']}", p)
            product_ids.add(p["product_id"])
        price_list.sort(key=lambda x: str(x["product_id"]))
        dio = dijelovi / f"{len(datoteke):05d}.csv"
        with open(dio, "w", newline="") as f:
            writer = DictWriter(f, fieldnames=PRICE_COLUMNS)
            for row in price_list:
                writer.writerow(_csv_red(row))
        datoteke.append((str(store.store_id), dio))
        n_prices += len(price_list)
        store.items = []  # oslobodi memoriju prije sljedeće poslovnice

    store_list.sort(key=lambda x: str(x["store_id"]))
    product_list = sorted(product_map.values(), key=lambda x: str(x["product_id"]))
    save_csv(chain_path / "stores.csv", store_list, STORE_COLUMNS)
    save_csv(chain_path / "products.csv", product_list, PRODUCT_COLUMNS)
    if n_prices:
        with open(chain_path / "prices.csv", "w", newline="") as out:
            DictWriter(out, fieldnames=PRICE_COLUMNS).writeheader()
            for _, dio in sorted(datoteke, key=lambda x: x[0]):
                with open(dio, newline="") as f:
                    out.write(f.read())
    for _, dio in datoteke:
        dio.unlink()
    dijelovi.rmdir()
    return len(store_list), len(product_ids), n_prices


def copy_archive_info(path: Path):
    archive_info = open(Path(__file__).parent / "archive-info.txt", "r").read()
    with open(path / "archive-info.txt", "w") as f:
        f.write(archive_info)


def create_archive(path: Path, output: Path):
    """
    Create a ZIP archive of price files for a given date.

    Args:
        path: Path to the directory to archive.
        output: Path to the output ZIP file.
    """
    with ZipFile(output, "w", compression=ZIP_DEFLATED, compresslevel=9) as zf:
        for file in path.rglob("*"):
            zf.write(file, arcname=file.relative_to(path))
