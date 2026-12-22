import datetime

from crawler.store.dukat import DukatCrawler

OLD = "/media/documents/trgovina-velike-sredice-11-43000-bjelovar-730026-482-21-12-2026-07-04.csv"
NEW = "/media/documents/TRGOVINAIvana_Gunduli%C4%87a_18_35000_Slavonski_Brod73260048322.12.202607-03.CSV"


def test_old_and_new_filenames_on_index():
    html = f'<a href="https://dukat.hr{OLD}">x</a><a href="https://dukat.hr{NEW}">y</a>'
    c = DukatCrawler()
    assert c.parse_index(html, datetime.date(2026, 12, 21)) == ["https://dukat.hr" + OLD]
    assert c.parse_index(html, datetime.date(2026, 12, 22)) == ["https://dukat.hr" + NEW]


def test_new_filename_store():
    store = DukatCrawler().parse_store_from_url("https://dukat.hr" + NEW)
    assert store.store_id == "732600"
    assert store.city == "Slavonski Brod"
    assert store.street_address == "Ivana Gundulića 18"
    assert store.zipcode == "35000"
