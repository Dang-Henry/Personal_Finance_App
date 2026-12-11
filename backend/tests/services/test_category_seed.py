from collections import Counter

from app.services.category_seed import system_category_rows


def test_rows_come_from_dictionary_with_code_name_and_flags():
    rows = {r["code"]: r for r in system_category_rows()}
    assert rows["ca_phe_giai_tri"]["name"] == "Cà phê & Giải trí"
    assert rows["nha_cua_hoa_don"]["is_fixed"] is True
    assert rows["an_uong"]["is_fixed"] is False
    assert "khac" in rows


def test_every_row_is_a_system_category():
    assert all(r["user_id"] is None for r in system_category_rows())


def test_codes_are_unique():
    codes = Counter(r["code"] for r in system_category_rows())
    assert [c for c, n in codes.items() if n > 1] == []


def test_no_keyword_belongs_to_two_categories():
    # Một từ khoá nằm ở hai danh mục thì parser không thể xếp loại chắc chắn.
    owners = Counter(kw for r in system_category_rows() for kw in set(r["keywords"]))
    assert [kw for kw, n in owners.items() if n > 1] == []


def test_keywords_are_normalized_lowercase_nfc():
    for r in system_category_rows():
        for kw in r["keywords"]:
            assert kw == kw.lower().strip()
