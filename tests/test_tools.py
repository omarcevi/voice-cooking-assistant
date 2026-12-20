import pytest

from sous_chef.tools import convert_units, find_recipe, get_recipe, normalize_ingredient, set_timer


@pytest.mark.parametrize("spoken,key", [
    ("domatesler", "tomato"), ("Yumurtam", "egg"), ("eggs", "egg"), ("tomatoes", "tomato"),
    ("soğanım", "onion"), ("SOĞAN", "onion"), ("kabağı", "zucchini"), ("biberler", "green pepper"),
    ("pul biber", "pepper flakes"), ("yeşil soğanlar", "spring onion"), ("İrmik", "semolina"),
    ("ıspanak", "spinach"), ("zeytinyağı", "olive oil"), ("sütüm", "milk"), ("tavuk göğsü", "chicken"),
    ("peynir", "white cheese"), ("kıyma", "minced meat"),
])
def test_normalize(spoken, key):
    assert normalize_ingredient(spoken) == key


def test_unknown_ingredient():
    assert normalize_ingredient("uranyum") is None


def test_menemen_from_speech():
    result = find_recipe(["yumurta", "domatesler", "biber", "tereyağı"])
    assert result["recipes"][0]["id"] == "menemen"
    assert result["recipes"][0]["missing"] == []


def test_basics_not_required_and_string_input():
    result = find_recipe("eggs, tomatoes and peppers")
    ids = [r["id"] for r in result["recipes"]]
    assert "menemen" in ids


def test_near_match_lists_missing():
    result = find_recipe(["mercimek", "soğan"])
    soup = next(r for r in result["recipes"] if r["id"] == "mercimek-corbasi")
    assert soup["missing"] == ["carrot", "butter"]


def test_not_recognized_reported():
    assert find_recipe(["yumurta", "xyzzy"])["not_recognized"] == ["xyzzy"]


def test_get_recipe_by_name_and_fuzzy():
    assert get_recipe("Mercimek Çorbası")["id"] == "mercimek-corbasi"
    assert get_recipe("menemenn")["id"] == "menemen"
    assert "error" in get_recipe("pizza margherita xl")


def test_timer():
    t = set_timer("makarna", 10)
    assert t["status"] == "started" and t["seconds"] == 600
    assert "error" in set_timer("x", -1)


def test_convert():
    assert convert_units(2, "su bardağı", "ml")["result"] == 400
    assert convert_units(180, "C", "F")["result"] == 356
    assert convert_units(1, "cup", "gram", "un")["result"] == 127
    assert "error" in convert_units(1, "cup", "gram")


def test_timer_test_override(monkeypatch):
    monkeypatch.setenv("TIMER_TEST_SECONDS", "10")
    assert set_timer("domates", 5)["seconds"] == 10
    monkeypatch.delenv("TIMER_TEST_SECONDS")
    assert set_timer("domates", 5)["seconds"] == 300
