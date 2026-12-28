"""Testy parsovacej logiky nad uloženými snapshotmi stránok.

Zámerne nesiahajú na živé weby: keď test spadne, je chyba v kóde, nie na
internete. Snapshoty v tests/fixtures/ sa obnovujú ručne pri zmene eshopu.
"""
from __future__ import annotations

import gzip
import json
from pathlib import Path

import pytest

import adapters
import classify

FIXTURES = Path(__file__).parent / "fixtures"

SHOPS = {
    "cardstore": {"id": "cardstore-cz", "base": "https://www.cardstore.cz", "currency": "CZK"},
    "zardo": {"id": "zardo-cz", "base": "https://www.zardo.cards", "currency": "EUR"},
    "pompo": {"id": "pompo-cz", "base": "https://pompo.cz", "currency": "CZK"},
    "digihry": {"id": "digihry-sk", "base": "https://www.digihry.sk", "currency": "EUR"},
    "pgs": {"id": "pgs-sk", "base": "https://www.pgs.sk", "currency": "EUR"},
    "veselydrak": {"id": "vesely-drak-cz", "base": "https://www.vesely-drak.cz", "currency": "CZK"},
    "alza": {"id": "alza-sk", "base": "https://www.alza.sk", "currency": "EUR"},
    "cardyx": {"id": "cardyx-sk", "base": "https://www.cardyx.sk", "currency": "EUR"},
    "pokectcg": {"id": "pokectcg-cz", "base": "https://pokectcg.cz", "currency": "CZK"},
    "xzone": {"id": "xzone-sk", "base": "https://www.xzone.sk", "currency": "EUR"},
    "geekhall": {"id": "geekhall-cz", "base": "https://geekhall.cz", "currency": "CZK"},
    "dazzle": {"id": "dazzle-sk", "base": "https://www.dazzle.sk", "currency": "EUR"},
    "kartovo": {"id": "kartovo-net", "base": "https://www.kartovo.net", "currency": "EUR"},
    "konzoliste": {"id": "konzoliste-cz", "base": "https://www.konzoliste.cz", "currency": "CZK"},
    "sparkys": {"id": "sparkys-sk", "base": "https://www.sparkys.sk", "currency": "EUR"},
    "mobilonline": {"id": "mobilonline-sk", "base": "https://www.mobilonline.sk",
                    "currency": "EUR"},
    "pokeworld": {"id": "pokeworld-eu", "base": "https://poke-world.eu", "currency": "EUR"},
    "tolarie": {"id": "tolarie-cz", "base": "https://www.tolarie.cz", "currency": "CZK"},
    "vortex": {"id": "vortexstore-eu", "base": "https://www.vortexstore.eu",
               "currency": "CZK"},
}

ADAPTER_OF = {
    "cardstore": "shoptet", "zardo": "upgates", "pompo": "pompo", "digihry": "digihry",
    "pgs": "pgs", "veselydrak": "veselydrak", "alza": "alza", "cardyx": "shopify",
    "pokectcg": "woocommerce", "xzone": "xzone", "geekhall": "woocommerce",
    "dazzle": "opencart", "kartovo": "shoptet", "konzoliste": "shoptet",
    "sparkys": "sparkys", "mobilonline": "jsonld", "pokeworld": "shoptet",
    "vortex": "shopify", "tolarie": "tolarie",
}

MIN_OFFERS = {
    "cardstore": 10, "zardo": 8, "pompo": 20, "digihry": 30,
    "pgs": 20, "veselydrak": 18, "alza": 20, "cardyx": 25,
    "pokectcg": 40, "xzone": 20, "geekhall": 10, "dazzle": 18,
    "kartovo": 8, "konzoliste": 10, "sparkys": 15, "mobilonline": 20,
    "pokeworld": 25, "vortex": 200, "tolarie": 6,
}


def load(name: str) -> str:
    path = FIXTURES / f"{name}.html.gz"
    if not path.exists():
        path = FIXTURES / f"{name}.json.gz"
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        return fh.read()


def offers_for(name: str):
    return adapters.parse(ADAPTER_OF[name], load(name), SHOPS[name])


# ------------------------------------------------------------- adaptéry

@pytest.mark.parametrize("name", sorted(ADAPTER_OF))
def test_adapter_returns_offers(name):
    offers = offers_for(name)
    assert len(offers) >= MIN_OFFERS[name], f"{name}: len {len(offers)} položiek"


@pytest.mark.parametrize("name", sorted(ADAPTER_OF))
def test_offers_have_required_fields(name):
    for offer in offers_for(name):
        assert offer.name.strip(), f"{name}: prázdny názov"
        assert offer.price and offer.price > 0, f"{name}: {offer.name} bez ceny"
        assert offer.url.startswith("http"), f"{name}: {offer.name} má zlú URL {offer.url!r}"
        assert offer.currency in ("CZK", "EUR")


@pytest.mark.parametrize("name", sorted(ADAPTER_OF))
def test_stock_is_resolved(name):
    """Neznámy stav skladu je horší než zlý — vždy chceme True/False."""
    offers = offers_for(name)
    unknown = [o for o in offers if o.in_stock is None]
    assert len(unknown) <= len(offers) * 0.2, \
        f"{name}: {len(unknown)} z {len(offers)} ponúk bez stavu skladu"


@pytest.mark.parametrize("name", sorted(ADAPTER_OF))
def test_images_present(name):
    offers = offers_for(name)
    with_image = [o for o in offers if o.image.startswith("http")]
    assert len(with_image) >= len(offers) * 0.7, f"{name}: málo obrázkov"


# GeekHall má na prvej strane kategórie len blistre, tiny a plagáty; sledované
# formáty sú až na ďalších stranách. Snapshot je preto legitímne bez zhody.
NO_TRACKED_ON_PAGE_ONE = {"geekhall"}


@pytest.mark.parametrize("name", sorted(set(ADAPTER_OF) - NO_TRACKED_ON_PAGE_ONE))
def test_at_least_one_tracked_product(name):
    kept = [o for o in offers_for(name) if classify.classify(o.name)]
    assert kept, f"{name}: ani jeden sledovaný produkt"


@pytest.mark.parametrize("name", sorted(NO_TRACKED_ON_PAGE_ONE))
def test_classifier_survives_untracked_pages(name):
    """Aj strana bez jediného sledovaného produktu musí prejsť bez výnimky."""
    for offer in offers_for(name):
        classify.classify(offer.name)


def test_shoptet_known_offer():
    offers = {o.name: o for o in offers_for("cardstore")}
    box = next(o for n, o in offers.items() if "Pitch Black" in n and "Booster Box" in n)
    assert box.currency == "CZK"
    assert 3000 < box.price < 7000
    assert box.in_stock is False


def test_pgs_known_offer():
    offers = {o.name: o for o in offers_for("pgs")}
    booster = next(o for n, o in offers.items() if "Pitch Black" in n and "Booster" in n)
    assert booster.price == pytest.approx(5.99)
    assert booster.in_stock is True


def test_tolarie_cita_cenu_dostupnost_aj_hlbku_zasoby():
    """Tolarie.cz: vlastná platforma, karta je `article.slcard`.

    Fixture je zostrihnutý snapshot ozajstnej stránky — šesť skutočných kariet
    z kategórie Riftbound aj s pôvodným stránkovaním; vyhodené sú len popisy,
    SVG a tlačidlá do košíka, na ktorých parseru nezáleží.

    Dve veci, ktoré tu vedia potichu zlyhať:
      * cena má ako oddeľovač tisícov nedeliteľnú medzeru (3&nbsp;499 Kč),
      * dostupnosť je v triede (`--ok` / `--out`), nie len v texte.
    """
    offers = {o.name: o for o in offers_for("tolarie")}
    # V HTML má názov dve medzery za pomlčkou, `_text()` ich zlieva na jednu.
    box = offers["Riftbound - Origins Booster Box"]
    assert box.price == pytest.approx(5299.0), "nedeliteľná medzera rozbila cenu"
    assert box.in_stock is True
    assert box.stock_text == "Skladem 4+ ks"
    assert box.url == "https://www.tolarie.cz/koupit_produkty/katalog/riftbound-tcg-origins-booster-box"

    booster = offers["Riftbound - Radiance Booster"]
    assert booster.price == pytest.approx(149.0)
    assert booster.in_stock is True

    vypredane = offers["Riftbound - Origins Art Sleeves: Jinx"]
    assert vypredane.in_stock is False, "trieda --out sa musí prejaviť"


def test_tolarie_zaradi_svoje_produkty_spravne():
    """Názvy z Tolarie musia sadnúť na tie isté kľúče ako z iných eshopov,
    inak by nám ten istý box bežal pod vlastným kľúčom a medián by sa
    počítal z polovice ponúk. Obaly musia vypadnúť."""
    import classify
    zaradene = {}
    for o in offers_for("tolarie"):
        hit = classify.classify(o.name, require_brand=False)
        if hit:
            zaradene[f"{hit.edition.id}|{hit.format.id}"] = o.price
    assert "rb-origins|booster-box" in zaradene
    assert "rb-origins|booster" in zaradene
    assert "rb-radiance|booster-box" in zaradene
    assert "rb-spiritforged|booster-box" in zaradene
    # Art Sleeves sú doplnok, nie zapečatený produkt.
    assert not any(classify.classify(o.name, require_brand=False)
                   for o in offers_for("tolarie") if "Art Sleeves" in o.name)


def test_shopify_availability_flag_wins():
    """Cardyx má v šablóne fixný text — stav sa musí čítať z 'available'."""
    offers = {o.name: o for o in offers_for("cardyx")}
    assert any(o.in_stock for o in offers.values())
    assert any(o.in_stock is False for o in offers.values())


# ------------------------------------------------------------- stránkovanie

@pytest.mark.parametrize("name,expected", [
    ("cardstore", "strana-2"),
    ("pompo", "page=2"),
    ("digihry", "/18"),
    ("veselydrak", "page=2"),
    ("alza", "p2.htm"),
    # Tolarie stránkuje cez `?p=`, nie `?page=`, a odkazy sú relatívne („./?…").
    ("tolarie", "p=2"),
])
def test_pagination_detected(name, expected):
    url = adapters.next_page(ADAPTER_OF[name], load(name), SHOPS[name]["base"] + "/")
    assert url and expected in url, f"{name}: next_page = {url!r}"


def test_tolarie_nezacykli_sa_na_poslednej_strane():
    """Na poslednej strane už odkaz na `p=3` nie je — next_page musí vrátiť
    None, inak by sa sken točil dokola."""
    assert adapters.next_page(
        "tolarie", load("tolarie"),
        "https://www.tolarie.cz/koupit_produkty/katalog/100-riftbound/?p=2") is None


def test_xzone_pagination_is_blind():
    """Xzone nemá v HTML odkaz na ďalšiu stranu — ideme naslepo a scrape.py
    zastaví, keď strana nevráti ani jednu položku."""
    url = adapters.next_page("xzone", load("xzone"), "https://www.xzone.sk/pokemon")
    assert url == "https://www.xzone.sk/pokemon?s=60&page=2"


def test_opencart_does_not_double_count():
    """dazzle.sk vykreslí každý produkt v zozname aj v mriežke — adaptér smie
    čítať len jednu z tých dvoch podôb."""
    offers = offers_for("dazzle")
    assert len(offers) == 20, f"{len(offers)} položiek namiesto 20"
    assert len({o.url for o in offers}) == len(offers), "duplicitné URL"


def test_opencart_preorder_is_not_in_stock():
    """Predobjednávka sa na dazzle.sk tvári ako „Skladom > 5 ks“ — rozhodnúť
    musí stužka PREDOBJEDNÁVKA, inak by monitor hlásil dostupnosť, ktorá nie je."""
    offers = {o.name: o for o in offers_for("dazzle")}
    preorder = next(o for n, o in offers.items() if "30th Celebration" in n)
    assert preorder.in_stock is False
    assert "predobjedn" in preorder.stock_text.lower()
    assert any(o.in_stock for o in offers.values()), "nič nie je skladom?"


def test_woocommerce_oxygen_variant():
    """GeekHall beží na WooCommerce, ale šablóna z Oxygen Builderu negeneruje
    li.product — adaptér musí chytiť aj article.product_card."""
    offers = offers_for("geekhall")
    assert len(offers) == 12, f"{len(offers)} položiek namiesto 12"
    assert all(o.in_stock is not None for o in offers)
    assert all(o.image.startswith("http") for o in offers)


def test_woocommerce_stock_from_css_class():
    offers = offers_for("pokectcg")
    assert any(o.in_stock for o in offers)
    assert any(o.in_stock is False for o in offers)


def test_shopify_has_no_html_pagination():
    assert adapters.next_page("shopify", load("cardyx"), "https://www.cardyx.sk/") is None


# ------------------------------------------------------------- ceny a sklad

@pytest.mark.parametrize("text,expected", [
    ("1 399 Kč", 1399.0),
    ("5,99 €", 5.99),
    ("3399.00", 3399.0),
    ("1 286,27 €", 1286.27),
    ("30 999 Kč", 30999.0),
    ("", None),
    ("0 €", None),
])
def test_parse_price(text, expected):
    assert adapters.parse_price(text) == expected


@pytest.mark.parametrize("text,expected", [
    ("Skladem > 10 ks", True),
    ("Na sklade > 5 ks", True),
    ("In stock", True),
    ("Vyprodáno", False),
    ("Vypredané", False),
    ("Predobjednávka", False),
    ("Na objednávku", False),
    ("", None),
])
def test_stock_from_text(text, expected):
    assert adapters.stock_from_text(text) is expected


# ------------------------------------------------------------- klasifikácia

@pytest.mark.parametrize("name,edition,fmt,packs", [
    ("Pokémon TCG: ME04 Chaos Rising Booster", "chaos-rising", "booster", 1),
    ("Pokémon TCG: SV8.5 Prismatic Evolutions Booster Bundle", "prismatic-evolutions", "bundle", 6),
    ("Pokémon TCG: Pitch Black - Booster Box", "pitch-black", "booster-box", 36),
    ("Pokémon TCG: ME03 Perfect Order Elite Trainer Box", "perfect-order", "etb", 9),
    ("Pokémon TCG: 30th Celebration Elite Trainer Box", "30th-celebration", "etb", 10),
    ("Pokemon TCG 30. výročie Booster Bundle", "30th-celebration", "bundle", 6),
    # rozšírenie na celú sériu SV a ME
    ("Pokémon TCG ME01 Mega Evolutions Booster Box", "mega-evolution", "booster-box", 36),
    ("Pokémon TCG: SV10 Destined Rivals - Booster box", "destined-rivals", "booster-box", 36),
    ("Pokémon TCG: SV6.5 - Shrouded fable - Booster Bundle", "shrouded-fable", "bundle", 6),
    ("Pokémon TCG: Temporal Forces SV05 Half Booster Box", "temporal-forces", "half-box", 18),
    ("Pokémon TCG: SV07 Stellar Crown - 3 Blister Booster", "stellar-crown", "blister-3", 3),
    ("Pokémon TCG: Scarlet & Violet 151 - Booster Bundle", "pokemon-151", "bundle", 6),
    ("Pokémon TCG: ME02.5 Ascended Heroes Mini Tin", "ascended-heroes", "mini-tin", 2),
    ("Pokémon TCG: SV8.5 Prismatic Evolutions Booster Bundle Display",
     "prismatic-evolutions", "bundle-display", 48),
    # séria Sword & Shield
    ("Pokémon TCG Shining Fates - Elite Trainer Box", "shining-fates", "etb", 9),
    ("Pokémon TCG: Evolving Skies Booster Box", "evolving-skies", "booster-box", 36),
    ("Pokémon TCG: Champion's Path Elite Trainer Box", "champions-path", "etb", 9),
    ("Pokémon TCG: SWSH12.5 Crown Zenith Booster", "crown-zenith", "booster", 1),
])
def test_classify_hits(name, edition, fmt, packs):
    hit = classify.classify(name)
    assert hit is not None, name
    assert hit.edition.id == edition
    assert hit.format.id == fmt
    assert hit.packs == packs


@pytest.mark.parametrize("name", [
    "Pokémon TCG: Storm Emeralda Booster Box - japonský",
    "Pokémon TCG: Pitch Black Booster Box Case (6x Booster Box)",
    "Spin Master Bitzee Bouda pro pejsky",
    "Album Ultimate Guard - Flexxfolio 360 18-vreckový",
    "Ampharos - 090/086 - ME04: Chaos Rising (CRI)",              # jednotlivá karta
])
def test_classify_rejects(name):
    assert classify.classify(name) is None, name


@pytest.mark.parametrize("name,variant", [
    ("Pokémon TCG: Mega Charizard X ex Ultra Premium Collection (2025)", "mega-charizard"),
    ("Pokémon TCG Mega Charizard X ex - Ultra Premium Collection", "mega-charizard"),
    ("Pokémon TCG: Terapagos EX Ultra Premium Collection", "terapagos"),
])
def test_standalone_premium_collections(name, variant):
    """Premiové kolekcie sa predávajú bez kódu setu. Nesmú vypadnúť — a zároveň
    sa nesmú zliať do jednej položky, preto ich rozlišuje `variant`."""
    hit = classify.classify(name)
    assert hit is not None, name
    assert hit.edition.id == "standalone"
    assert hit.format.id == "ultra-premium"
    assert hit.variant == variant


def test_formats_without_pack_count():
    """UPC a podobné kolekcie majú premenlivý počet balíčkov — radšej žiadny
    údaj než vymyslený, inak by cena za balíček klamala."""
    hit = classify.classify("Pokémon TCG: Terapagos EX Ultra Premium Collection")
    assert hit.packs is None


def test_30th_etb_has_ten_packs():
    """Výnimka: 30th Celebration ETB má 10 balíčkov, nie 9."""
    other = classify.classify("Pokémon TCG: Chaos Rising Elite Trainer Box")
    special = classify.classify("Pokémon TCG: 30th Celebration Elite Trainer Box")
    assert other.packs == 9 and special.packs == 10


def test_tiers_are_valid_and_series_complete():
    """Tier je nepovinný — sledujeme celú sériu, nie len investičné špičky."""
    assert {e.tier for e in classify.editions()} <= {"A", "B", "C", ""}
    assert any(e.tier == "A" for e in classify.editions())
    series = [e.series for e in classify.editions()]
    assert series.count("ME") >= 7, "chýbajú sety Mega Evolution"
    assert series.count("SV") >= 15, "chýbajú sety Scarlet & Violet"
    assert series.count("SWSH") >= 15, "chýbajú sety Sword & Shield"


def test_swsh_half_sets_win_over_base_sets():
    """SWSH4.5 sa nesmie chytiť na vzor pre SWSH04."""
    assert classify.classify("Pokémon TCG: SWSH4.5 Shining Fates - Booster") \
        .edition.id == "shining-fates"
    assert classify.classify("Pokémon TCG: SWSH04 Vivid Voltage - Booster") \
        .edition.id == "vivid-voltage"
    assert classify.classify("Pokémon TCG: SWSH12.5 Crown Zenith - Booster") \
        .edition.id == "crown-zenith"
    assert classify.classify("Pokémon TCG: SWSH12 Silver Tempest - Booster") \
        .edition.id == "silver-tempest"


def test_half_sets_win_over_base_sets():
    """SV8.5 sa nesmie chytiť na vzor pre SV08 — polovičné sety musia
    byť v konfigurácii nad základnými."""
    assert classify.classify("Pokémon TCG: SV8.5 Prismatic Evolutions - Booster") \
        .edition.id == "prismatic-evolutions"
    assert classify.classify("Pokémon TCG: SV08 Surging Sparks - Booster") \
        .edition.id == "surging-sparks"
    assert classify.classify("Pokémon TCG: ME02.5 Ascended Heroes - Booster") \
        .edition.id == "ascended-heroes"
    assert classify.classify("Pokémon TCG: ME02 Phantasmal Flames - Booster") \
        .edition.id == "phantasmal-flames"


def test_twin_sets_are_separate_products():
    """White Flare a Black Bolt zdieľajú kód SV10.5, ale sú to iné sety."""
    white = classify.classify("Pokémon TCG: SV10.5 White Flare - Elite Trainer Box")
    black = classify.classify("Pokémon TCG: SV10.5 Black Bolt - Elite Trainer Box")
    assert white.edition.id != black.edition.id
    assert white.edition.code == black.edition.code == "SV10.5"


# ------------------------------------------------------------- konfigurácia

def test_shops_config_is_sane():
    """Preklep v shops.yaml sa nemá prejaviť až pri nočnom behu."""
    import yaml
    from pathlib import Path
    from urllib.parse import urlparse

    config = yaml.safe_load((Path(__file__).parent.parent / "config" / "shops.yaml")
                            .read_text(encoding="utf-8"))
    shops = config["shops"]
    ids = [s["id"] for s in shops]
    assert len(ids) == len(set(ids)), "duplicitné id eshopu"

    known = set(adapters.PARSERS) | {"shopify"}
    for shop in shops:
        assert shop["adapter"] in known, f"{shop['id']}: neznámy adaptér {shop['adapter']}"
        assert shop["currency"] in ("CZK", "EUR"), shop["id"]
        assert shop["country"] in ("CZ", "SK"), shop["id"]
        # Eshop smie mať aj len riftboundové kategórie — Black Lotus predáva
        # z nášho záberu výhradne Riftbound.
        vsetky = list(shop["urls"]) + list(shop.get("riftbound_urls") or [])
        assert vsetky, f"{shop['id']}: žiadne vstupné URL"
        base_host = urlparse(shop["base"]).netloc.replace("www.", "")
        for url in vsetky:
            host = urlparse(url).netloc.replace("www.", "")
            assert host == base_host, f"{shop['id']}: {url} nesedí s base {shop['base']}"


def test_every_adapter_is_used_by_some_shop():
    import yaml
    from pathlib import Path
    config = yaml.safe_load((Path(__file__).parent.parent / "config" / "shops.yaml")
                            .read_text(encoding="utf-8"))
    used = {s["adapter"] for s in config["shops"]}
    assert used == set(adapters.PARSERS) | {"shopify"}, \
        f"nepoužité adaptéry: {(set(adapters.PARSERS) | {'shopify'}) - used}"


def test_every_adapter_has_a_fixture():
    assert set(ADAPTER_OF.values()) == set(adapters.PARSERS) | {"shopify"}


# ------------------------------------------------------------- poistky behu

def _result(shop_id, count, optional=False, error=""):
    offer = adapters.Offer(shop_id=shop_id, name="x", url="https://x/", price=1.0,
                           currency="EUR", in_stock=True)
    return {"shop": {"id": shop_id, "name": shop_id, "optional": optional},
            "offers": [offer] * count, "errors": [error] if error else []}


def _rows(shop_id, count, date="2026-08-30"):
    return [{"date": date, "shop_id": shop_id, "edition_id": "chaos-rising",
             "format_id": "bundle", "packs": 6, "name": "x", "url": "https://x/",
             "price": 40, "currency": "EUR", "price_eur": 40, "per_pack_eur": 6.7,
             "in_stock": "1", "image": ""} for _ in range(count)]


def test_health_single_shop_outage_is_only_a_warning():
    """Pri 26 eshopoch je výpadok jedného normálna prevádzka."""
    import scrape
    results = [_result(f"shop{i}", 5) for i in range(17)] + [_result("shop17", 0)]
    rows = sum([_rows(f"shop{i}", 5) for i in range(17)], [])
    fatal, warnings = scrape.check_health(results, [], rows)
    assert not fatal
    assert any("shop17" in w for w in warnings)


def test_health_fails_when_most_required_shops_are_down():
    import scrape
    results = [_result(f"shop{i}", 5) for i in range(10)] + \
              [_result(f"dead{i}", 0) for i in range(8)]
    rows = sum([_rows(f"shop{i}", 5) for i in range(10)], [])
    fatal, _ = scrape.check_health(results, [], rows)
    assert fatal and "povinných eshopov" in fatal[0]


def test_health_ignores_optional_shops_in_the_ratio():
    import scrape
    results = [_result(f"shop{i}", 5) for i in range(10)] + \
              [_result(f"opt{i}", 0, optional=True) for i in range(8)]
    rows = sum([_rows(f"shop{i}", 5) for i in range(10)], [])
    fatal, warnings = scrape.check_health(results, [], rows)
    assert not fatal
    assert sum("nepovinný" in w for w in warnings) == 8


def test_health_fails_on_big_total_drop():
    import scrape
    history = sum([_rows(f"shop{i}", 10, date="2026-08-29") for i in range(5)], [])
    results = [_result(f"shop{i}", 2) for i in range(5)]
    rows = sum([_rows(f"shop{i}", 2) for i in range(5)], [])
    fatal, _ = scrape.check_health(results, history, rows)
    assert fatal and "zaradených ponúk" in fatal[0]


def test_health_accepts_a_normal_day():
    import scrape
    history = sum([_rows(f"shop{i}", 10, date="2026-08-29") for i in range(5)], [])
    results = [_result(f"shop{i}", 10) for i in range(5)]
    rows = sum([_rows(f"shop{i}", 9) for i in range(5)], [])
    fatal, warnings = scrape.check_health(results, history, rows)
    assert not fatal and not warnings


# ------------------------------------------------------------- proxy

def test_via_proxy_is_off_without_env(monkeypatch):
    """Bez premenných sa nič nemení — proxy je doplnok, nie podmienka behu."""
    import scrape
    monkeypatch.setattr(scrape, "PROXY_URL", "")
    shop = {"id": "alza-cz", "proxy": True}
    assert scrape.via_proxy("https://www.alza.cz/x", shop) == "https://www.alza.cz/x"


def test_via_proxy_skips_unmarked_shops(monkeypatch):
    import scrape
    monkeypatch.setattr(scrape, "PROXY_URL", "https://proxy.workers.dev")
    monkeypatch.setattr(scrape, "PROXY_TOKEN", "tajne")
    shop = {"id": "pompo-cz"}
    assert scrape.via_proxy("https://pompo.cz/x", shop) == "https://pompo.cz/x"


def test_via_proxy_wraps_marked_shops(monkeypatch):
    import scrape
    monkeypatch.setattr(scrape, "PROXY_URL", "https://proxy.workers.dev/")
    monkeypatch.setattr(scrape, "PROXY_TOKEN", "taj ne&x")
    shop = {"id": "alza-cz", "proxy": True}
    built = scrape.via_proxy("https://www.alza.cz/a?b=1&c=2", shop)
    assert built.startswith("https://proxy.workers.dev?t=taj%20ne%26x&url=")
    assert "https%3A%2F%2Fwww.alza.cz%2Fa%3Fb%3D1%26c%3D2" in built


def test_proxied_shops_are_declared_in_config():
    """Každý eshop s `proxy: true` musí byť aj v ALLOWED_HOSTS Workera —
    zoznam sa generuje z tejto konfigurácie, tak nech sedí s realitou."""
    import yaml
    from pathlib import Path
    config = yaml.safe_load((Path(__file__).parent.parent / "config" / "shops.yaml")
                            .read_text(encoding="utf-8"))
    proxied = [s for s in config["shops"] if s.get("proxy")]
    assert proxied, "žiadny eshop nie je označený na proxy"
    for shop in proxied:
        assert shop.get("optional"), \
            f"{shop['id']}: eshop cez proxy musí zostať nepovinný, kým sa neoverí"


def test_history_rerun_replaces_same_day(tmp_path, monkeypatch):
    """Druhý beh v ten istý deň nesmie riadky zdvojiť — inak poistka porovná
    dnešok proti nafúknutému včerajšku a beh spadne na neexistujúci prepad."""
    import scrape
    monkeypatch.setattr(scrape, "DATA", tmp_path)

    scrape.append_history(_rows("shop1", 5, date="2026-08-28"))
    scrape.append_history(_rows("shop1", 4, date="2026-08-29"))
    scrape.append_history(_rows("shop1", 6, date="2026-08-29"))   # opakovaný beh

    history = scrape.read_history()
    assert sum(1 for r in history if r["date"] == "2026-08-28") == 5
    assert sum(1 for r in history if r["date"] == "2026-08-29") == 6


# ------------------------------------------------------------- portfólio

def _product(key, title, median, minimum):
    return {"key": key, "title": title, "median_eur": median, "min_eur": minimum,
            "min_any_eur": minimum or median}


def test_portfolio_computes_profit_and_loss():
    import scrape
    products = [_product("chaos-rising|booster-box", "Chaos Rising — Booster Box", 240.0, 219.0)]
    config = {"valuation": "median", "holdings": [
        {"key": "chaos-rising|booster-box", "qty": 2, "price": 200, "currency": "EUR"}]}
    fx = {"czk_eur": 1 / 24.0}
    portfolio = scrape.build_portfolio(products, config, fx)
    item = portfolio["items"][0]
    assert item["cost_eur"] == 400.0
    assert item["value_eur"] == 480.0
    assert item["pl_eur"] == 80.0
    assert item["pl_pct"] == 20.0
    assert portfolio["totals"]["pl_eur"] == 80.0


def test_portfolio_converts_purchase_in_czk():
    import scrape
    products = [_product("pitch-black|etb", "Pitch Black — ETB", 80.0, 78.0)]
    config = {"holdings": [
        {"key": "pitch-black|etb", "qty": 1, "price": 1899, "currency": "CZK"}]}
    portfolio = scrape.build_portfolio(products, config, {"czk_eur": 1 / 24.0})
    assert portfolio["items"][0]["cost_eur"] == round(1899 / 24.0, 2)


def test_portfolio_valuation_basis_min_is_more_conservative():
    import scrape
    products = [_product("k|f", "X", 240.0, 219.0)]
    holding = {"key": "k|f", "qty": 1, "price": 200, "currency": "EUR"}
    fx = {"czk_eur": 1 / 24.0}
    by_median = scrape.build_portfolio(products, {"valuation": "median", "holdings": [holding]}, fx)
    by_min = scrape.build_portfolio(products, {"valuation": "min", "holdings": [holding]}, fx)
    assert by_min["items"][0]["value_eur"] < by_median["items"][0]["value_eur"]


def test_portfolio_flags_unknown_key():
    """Preklep v key sa musí ohlásiť, nie ticho spadnúť pod stôl."""
    import scrape
    portfolio = scrape.build_portfolio(
        [], {"holdings": [{"key": "preklep|xxx", "qty": 1, "price": 50}]},
        {"czk_eur": 1 / 24.0})
    assert portfolio["items"][0]["found"] is False
    assert portfolio["totals"]["unmatched"] == 1


def test_empty_portfolio_is_not_an_error():
    import scrape
    portfolio = scrape.build_portfolio([], {}, {"czk_eur": 1 / 24.0})
    assert portfolio["items"] == []
    assert portfolio["totals"]["cost_eur"] == 0


# ------------------------------------------------------------- investičné metriky

def test_launch_price_table_covers_core_formats():
    for fmt in ("booster", "bundle", "booster-box", "etb"):
        assert classify.launch_price(fmt), f"{fmt} nemá uvádzaciu cenu"
    assert classify.launch_price("ultra-premium") is None, \
        "UPC nemá jednotnú uvádzaciu cenu, nesmie tam byť vymyslená"


def test_release_dates_are_present_and_parseable():
    from datetime import date
    dated = [e for e in classify.editions() if e.released]
    assert len(dated) >= 20, "väčšina edícií má mať dátum vydania"
    for edition in dated:
        date.fromisoformat(edition.released)


def test_older_sets_are_marked_out_of_print():
    """Sety staršie než ~18 mesiacov už zvyčajne nie sú v tlači — to je pri
    zapečatených produktoch hlavný dôvod, prečo cena rastie."""
    import scrape
    from datetime import date, timedelta
    today = date.today().isoformat()
    old = (date.today() - timedelta(days=900)).isoformat()
    rows = [{"date": today, "shop_id": "s1", "edition_id": "obsidian-flames",
             "format_id": "etb", "variant": "", "packs": 9, "name": "x",
             "url": "https://x/", "price": 90, "currency": "EUR", "price_eur": 90,
             "per_pack_eur": 10, "in_stock": "1", "image": ""}]
    products, _ = scrape.build_products(rows, [], {}, today)
    assert products[0]["in_print"] is False
    assert products[0]["days_since_release"] > 550


def test_purchase_is_scored_against_cheapest_offer():
    """Kľúčová otázka portfólia: kúpil som pod cenou, za ktorú sa to dá kúpiť dnes?"""
    import scrape
    products = [_product("k|f", "X", 100.0, 90.0)]
    fx = {"czk_eur": 1 / 24.0}
    cheap = scrape.build_portfolio(products, {"holdings": [
        {"key": "k|f", "qty": 1, "price": 72, "currency": "EUR"}]}, fx)["items"][0]
    pricey = scrape.build_portfolio(products, {"holdings": [
        {"key": "k|f", "qty": 1, "price": 108, "currency": "EUR"}]}, fx)["items"][0]
    assert cheap["market_min_eur"] == 90.0
    assert cheap["vs_market_pct"] == -20.0     # kúpené o 20 % pod trhom
    assert pricey["vs_market_pct"] == 20.0


# ------------------------------------------------------------- odolnosť cien

def _offer_row(shop, price, today, in_stock="1"):
    return {"date": today, "shop_id": shop, "edition_id": "pitch-black",
            "format_id": "etb", "variant": "", "packs": 9, "name": "ETB",
            "url": f"https://{shop}/x", "price": price, "currency": "EUR",
            "price_eur": price, "per_pack_eur": round(price / 9, 2),
            "in_stock": in_stock, "image": ""}


def test_absurdly_cheap_offer_does_not_set_the_minimum():
    """Obaly vybrané z ETB za 4,10 € nesmú vyzerať ako najlacnejšie ETB.
    Ponuka zostane v tabuľke so značkou `overiť`, ale nerozhoduje o cene."""
    import scrape
    from datetime import date
    today = date.today().isoformat()
    rows = [_offer_row("zardo-cz", 4.10, today), _offer_row("alza-sk", 74.90, today),
            _offer_row("pompo-cz", 78.60, today), _offer_row("fyft-cz", 91.02, today)]
    product = scrape.build_products(rows, [], {}, today)[0][0]
    assert product["min_eur"] == 74.90, "minimum sa nesmie chytiť na chybnú ponuku"
    assert 74 < product["median_eur"] < 92
    assert any(o["price_eur"] == 4.10 and "overiť" in o["flag"] for o in product["offers"]), \
        "chybná ponuka má zostať viditeľná so značkou"


def test_history_ignores_absurd_points_but_keeps_launch_prices():
    """Historické minimum smie byť výrazne pod dnešnou cenou — tak vyzerá
    nákup pri vydaní. Zahodiť sa má len nezmysel pod štvrtinou mediánu."""
    import scrape
    from datetime import date, timedelta
    today = date.today().isoformat()
    older = (date.today() - timedelta(days=3)).isoformat()
    oldest = (date.today() - timedelta(days=5)).isoformat()
    history = [_offer_row("alza-sk", 60.00, older),      # legitímna nižšia cena
               _offer_row("zardo-cz", 4.10, oldest)]     # nezmysel
    rows = [_offer_row("alza-sk", 80.00, today), _offer_row("pompo-cz", 84.00, today)]
    product = scrape.build_products(rows, history, {}, today)[0][0]
    assert product["low_eur"] == 60.00
    assert all(point["v"] >= 20 for point in product["history"])


# ------------------------------------------------------------- staršie éry

@pytest.mark.parametrize("name,edition,fmt", [
    ("Pokémon TCG: Hidden Fates Elite Trainer Box", "hidden-fates", "etb"),
    ("Pokémon TCG: Cosmic Eclipse Booster Box", "cosmic-eclipse", "booster-box"),
    ("Pokémon TCG: Shining Legends Elite Trainer Box", "shining-legends", "etb"),
    ("Pokémon TCG: XY Evolutions Booster Box", "xy-evolutions", "booster-box"),
    ("Pokémon TCG: Roaring Skies Booster Box", "roaring-skies", "booster-box"),
    ("Pokémon TCG: Neo—Neo Genesis Booster Pack (Lugia)", "neo-genesis", "booster"),
    ("Pokémon TCG Base Set Booster Pack 1999", "base-set", "booster"),
])
def test_older_eras(name, edition, fmt):
    hit = classify.classify(name)
    assert hit is not None, name
    assert hit.edition.id == edition
    assert hit.format.id == fmt


def test_team_rocket_needs_a_period_marker():
    """SV10 Destined Rivals je celý o Team Rockete. Bez dobového znaku (1st edition,
    rok) sa "team rocket" nesmie zaradiť ku klasike z roku 2000."""
    assert classify.classify("Pokémon TCG: Team Rocket Tin - Persian") is None
    assert classify.classify(
        "Pokémon TCG: SV10 Destined Rivals Team Rocket's Mewtwo ex Box"
    ).edition.id == "destined-rivals"
    assert classify.classify(
        "Pokémon TCG: Team Rocket 1st Edition Booster Pack"
    ).edition.id == "team-rocket"


def test_japanese_sv10_name_is_excluded():
    """„Glory of Team Rocket" je japonský názov SV10 — ani klasika, ani sledovaný set."""
    assert classify.classify("Pokémon TCG: Glory of Team Rocket Booster Box") is None


def test_promo_boxes_group_by_year():
    """Pokémon Day nemá kód setu a každý eshop ho píše inak — kľúčom je
    ročník, aby sa ten istý produkt nerozpadol na tri položky."""
    names = ["Pokémon TCG: Pokémon Day 2026 Collection",
             "Pokémon TCG Pokémon Day 2026 Pikachu Promo Box",
             "Pokemon Day 2026 - 3 boostery a promo karta"]
    hits = [classify.classify(n) for n in names]
    assert all(h and h.format.id == "event-collection" for h in hits)
    assert len({h.variant for h in hits}) == 1, "ten istý ročník má mať jeden kľúč"
    other = classify.classify("Pokémon TCG: Poké Ball Tin 2024 (reprint)")
    assert other.variant != hits[0].variant


def test_every_era_is_represented():
    from collections import Counter
    counts = Counter(e.series for e in classify.editions())
    for series, minimum in (("ME", 7), ("SV", 15), ("SWSH", 15),
                            ("SM", 15), ("XY", 12), ("vintage", 8)):
        assert counts[series] >= minimum, f"séria {series} má len {counts[series]} setov"


# ------------------------------------------------------- odporúčania na nákup

def _rank_product(key="pitch-black|etb", tier="A", median=100.0, low=90.0,
             launch=None, in_print=None, history_len=14, offers=None,
             median_trusted=True):
    return {
        "key": key, "title": key, "image": "",
        "edition": {"id": key.split("|")[0], "name": key, "code": "X",
                    "tier": tier, "series": "ME"},
        "format": {"id": key.split("|")[1], "name": "ETB", "short": "ETB"},
        "median_eur": median, "low_eur": low, "launch_eur": launch,
        "median_trusted": median_trusted,
        "sellers_in_stock": 3 if median_trusted else 1,
        "in_print": in_print, "min_eur": min((o["price_eur"] for o in (offers or [])
                                              if o["in_stock"]), default=None),
        "history": [{"d": f"2026-01-{i+1:02d}", "v": median} for i in range(history_len)],
        "offers": offers or [],
    }


def _rank_offer(shop="alza-sk", price=100.0, in_stock=True, flag="", outlier=False):
    return {"shop_id": shop, "price": price, "currency": "EUR", "price_eur": price,
            "per_pack_eur": None, "in_stock": in_stock,
            "url": f"https://{shop}/x", "name": "ETB", "delta_pct": None,
            "flag": flag, "outlier": outlier}


def test_score_rewards_cheap_offers_more_than_expensive_ones():
    import scrape
    product = _rank_product(median=100.0, low=95.0)
    cheap, _ = scrape.score_offer(product, _rank_offer(price=75.0))
    dear, _ = scrape.score_offer(product, _rank_offer(price=99.0))
    assert cheap > dear


def test_score_caps_the_discount_bonus():
    """Ponuka 60 % pod trhom je skoro vždy chyba eshopu, nie príležitosť —
    nesmie preto vystreliť na vrchol rebríčka viac než reálna zľava 30 %."""
    import scrape
    product = _rank_product(median=100.0, low=95.0)
    at_cap, _ = scrape.score_offer(product, _rank_offer(price=70.0))
    absurd, _ = scrape.score_offer(product, _rank_offer(price=40.0))
    assert absurd == at_cap


def test_recommendations_skip_flagged_and_out_of_stock_offers():
    import scrape
    products = [_rank_product(key="a|etb", offers=[
        _rank_offer("zardo-cz", 4.10, flag="overiť — 95 % pod trhom"),
        _rank_offer("alza-sk", 74.0),
        _rank_offer("pompo-cz", 60.0, in_stock=False),
        _rank_offer("pgs-sk", 55.0, outlier=True),
    ])]
    top = scrape.build_recommendations(products)
    assert len(top) == 1
    assert top[0]["shop_id"] == "alza-sk"


def test_recommendations_do_not_let_one_shop_fill_the_list():
    import scrape
    products = [_rank_product(key=f"e{i}|etb", offers=[_rank_offer("alza-sk", 50.0 + i)])
                for i in range(8)]
    top = scrape.build_recommendations(products)
    assert len(top) == scrape.MAX_PER_SHOP


def test_recommendations_explain_themselves():
    import scrape
    products = [_rank_product(key="a|etb", median=100.0, low=70.0, launch=90.0,
                         in_print=False, offers=[_rank_offer("alza-sk", 70.0)])]
    reasons = scrape.build_recommendations(products)[0]["reasons"]
    assert any("pod mediánom" in r for r in reasons)
    assert any("uvádzacou" in r for r in reasons)
    assert "na historickom minime" in reasons
    assert "po ukončení tlače" in reasons


# ------------------------------------------------------------- cieľové ceny

def test_watchlist_splits_met_and_waiting():
    import scrape
    products = [
        _rank_product(key="a|etb", offers=[_rank_offer("alza-sk", 80.0)]),
        _rank_product(key="b|etb", offers=[_rank_offer("pgs-sk", 120.0)]),
    ]
    result = scrape.build_watchlist(products, [
        {"key": "a|etb", "target": 85},
        {"key": "b|etb", "target": 100},
    ])
    assert [e["key"] for e in result["met"]] == ["a|etb"]
    assert result["met"][0]["shop_id"] == "alza-sk"
    assert result["waiting"][0]["gap_pct"] == 20.0


def test_watchlist_survives_unknown_keys_and_nonsense_targets():
    import scrape
    result = scrape.build_watchlist([], [
        {"key": "nieco|etb", "target": 50},
        {"key": "", "target": 50},
        {"key": "a|etb", "target": 0},
    ])
    assert result["met"] == []
    assert len(result["waiting"]) == 1
    assert result["waiting"][0]["found"] is False


def test_watchlist_ignores_offers_that_are_not_in_stock():
    """Cieľová cena splnená ponukou, ktorú si nemôžeš kúpiť, je falošný poplach."""
    import scrape
    products = [_rank_product(key="a|etb", offers=[_rank_offer("alza-sk", 40.0, in_stock=False)])]
    result = scrape.build_watchlist(products, [{"key": "a|etb", "target": 50}])
    assert result["met"] == []
    assert result["waiting"][0]["price_eur"] is None


# --------------------------------------------------------- história portfólia

def test_portfolio_history_rerun_replaces_same_day(tmp_path, monkeypatch):
    import scrape
    monkeypatch.setattr(scrape, "DATA", tmp_path)
    portfolio = {"items": [{"key": "a|etb"}],
                 "totals": {"cost_eur": 100.0, "value_eur": 120.0,
                            "pl_eur": 20.0, "pl_pct": 20.0}}
    scrape.append_portfolio_history(portfolio, "2026-09-01")
    points = scrape.append_portfolio_history(portfolio, "2026-09-01")
    assert len(points) == 1, "druhý beh v ten istý deň nesmie pridať ďalší bod"
    points = scrape.append_portfolio_history(portfolio, "2026-09-02")
    assert [p["d"] for p in points] == ["2026-09-01", "2026-09-02"]
    assert points[-1]["value"] == 120.0 and points[-1]["cost"] == 100.0


def test_portfolio_history_stays_empty_without_holdings(tmp_path, monkeypatch):
    import scrape
    monkeypatch.setattr(scrape, "DATA", tmp_path)
    assert scrape.append_portfolio_history({"items": [], "totals": {}}, "2026-09-01") == []


# -------------------------------------------------------------- upozornenia

def test_alerts_cover_targets_drops_and_restocks():
    import scrape
    products = [_rank_product(key="a|etb", tier="A"), _rank_product(key="b|etb", tier="C")]
    movements = {
        "price_drop": [{"key": "a|etb", "product": "A", "price_eur": 70.0,
                        "delta": -14.0, "url": "u"},
                       {"key": "b|etb", "product": "B", "price_eur": 70.0,
                        "delta": -4.0, "url": "u"}],
        "restocked": [{"key": "a|etb", "product": "A", "price_eur": 70.0, "url": "u"},
                      {"key": "b|etb", "product": "B", "price_eur": 70.0, "url": "u"}],
    }
    watchlist = {"met": [{"key": "c|etb", "title": "C", "target_eur": 60.0,
                          "price_eur": 55.0, "url": "u"}], "waiting": []}
    kinds = {(a["key"], a["kind"]) for a in
             scrape.build_alerts(products, movements, watchlist)}
    assert ("c|etb", "target") in kinds
    assert ("a|etb", "drop") in kinds
    assert ("b|etb", "drop") not in kinds, "4 % pokles nie je dôvod na vyrušenie"
    assert ("a|etb", "restock") in kinds
    assert ("b|etb", "restock") not in kinds, "úroveň C nemá budiť telefón"


def test_alerts_wait_out_the_cooldown():
    import scrape
    alerts = [{"key": "a|etb", "kind": "drop", "title": "A", "text": "", "url": "u"},
              {"key": "b|etb", "kind": "drop", "title": "B", "text": "", "url": "u"}]
    log = [{"date": "2026-08-30", "key": "a|etb", "kind": "drop"},
           {"date": "2026-08-01", "key": "b|etb", "kind": "drop"}]
    due = scrape.due_alerts(alerts, log, "2026-09-02")
    assert [a["key"] for a in due] == ["b|etb"], \
        "nedávno poslané sa má preskočiť, staré poslať znova"


def test_alerts_are_not_duplicated_within_one_run():
    import scrape
    movements = {"price_drop": [{"key": "a|etb", "product": "A", "price_eur": 70.0,
                                 "delta": -20.0, "url": "u"}] * 3, "restocked": []}
    alerts = scrape.build_alerts([_rank_product(key="a|etb")], movements,
                                 {"met": [], "waiting": []})
    assert len(alerts) == 1


def test_alerts_ignore_half_price_jumps():
    """Pokles o 68 % za jeden deň býva zmena produktu pod tou istou adresou,
    nie zľava — takéto upozornenie by bolo len falošný poplach."""
    import scrape
    movements = {"price_drop": [{"key": "a|etb", "product": "A", "price_eur": 12.0,
                                 "delta": -68.0, "url": "u"}], "restocked": []}
    assert scrape.build_alerts([_rank_product(key="a|etb")], movements,
                               {"met": [], "waiting": []}) == []


def test_sparkys_reads_the_discounted_price_not_the_original():
    """Na Sparkys svieti vedľa seba prečiarknutá pôvodná a platná cena.
    Zapisovať sa musí tá, za ktorú dnes nakúpiš."""
    offers = {o.name: o for o in offers_for("sparkys")}
    etb = offers["Pokémon TCG: SV10 Destined Rivals - Elite Trainer Box"]
    assert etb.price == 179.99, "vzala sa prečiarknutá cena pred zľavou"
    assert etb.in_stock is True


def test_sparkys_keeps_the_full_name_from_the_title_attribute():
    """Text v karte býva skrátený troma bodkami — bez plného názvu
    by sa edícia nedala zaradiť."""
    for offer in offers_for("sparkys"):
        assert "…" not in offer.name and "..." not in offer.name


def test_new_shoptet_shops_classify_into_tracked_formats():
    """Kartovo aj Konzoliste sú Shoptet — ide o to, či ich názvy prejdú
    klasifikáciou, nie či sa naparsujú."""
    for name, minimum in (("kartovo", 8), ("konzoliste", 10)):
        hits = [o for o in offers_for(name) if classify.classify(o.name)]
        assert len(hits) >= minimum, f"{name}: len {len(hits)} zaradených"


def test_hyphen_does_not_split_ultra_premium_collection():
    """Časť eshopov píše „Ultra-Premium Collection" so spojovníkom. Kým to regex
    nezvládal, spadol taký názov na generický `premium-collection` a ten istý
    produkt sa v appke rozdelil na dve položky s vlastnými cenami — medián aj
    „najlacnejšie skladom" potom rátali z polovice ponúk."""
    names = [
        "Pokémon TCG: Mega Charizard X ex Ultra-Premium Collection",
        "Pokémon TCG: Mega Charizard X ex Ultra Premium Collection (2025)",
        "Pokémon TCG Mega Charizard X EX Ultra Premium Collection",
    ]
    hits = [classify.classify(n) for n in names]
    assert all(h and h.format.id == "ultra-premium" for h in hits)
    assert len({h.variant for h in hits}) == 1, "ten istý produkt má mať jeden kľúč"

    supers = [classify.classify("Pokémon TCG: Charizard ex Super-Premium Collection"),
              classify.classify("Pokémon TCG: Charizard ex Super Premium Collection")]
    assert all(h and h.format.id == "super-premium" for h in supers)
    assert len({h.variant for h in supers}) == 1

    plain = classify.classify("Pokémon TCG: Eevee Premium Collection")
    assert plain.format.id == "premium-collection", "generický formát musí zostať"


def test_jsonld_reads_price_currency_and_stock_from_structured_data():
    offers = {o.name: o for o in offers_for("mobilonline")}
    booster = offers["Pokémon TCG: SV10 Destined Rivals - Booster"]
    assert booster.price == 8.9
    assert booster.currency == "EUR"
    assert booster.in_stock is True
    assert booster.url.startswith("https://www.mobilonline.sk/produkt/")


def test_jsonld_paging_stops_on_the_last_page():
    """Bez zastavenia by sa posledná strana vracala donekonečna."""
    body = load("mobilonline")
    url = "https://www.mobilonline.sk/kategoria/gaming-a-hry/znacka/pokemon"
    assert adapters.next_page("jsonld", body, url) == url + "?page=2"
    last = body.replace('currentPage\\":1', 'currentPage\\":4')
    assert adapters.next_page("jsonld", last, url + "?page=4") is None


# --------------------------------------------- zlepené a rozdelené produkty
#
# Všetky prípady nižšie sa naozaj stali v ostrých dátach: ten istý produkt
# bežal pod dvoma kľúčmi (a medián sa rátal z polovice ponúk), alebo naopak
# dva rôzne produkty spadli do jedného koša (a medián nedával zmysel vôbec).

def _key(name):
    hit = classify.classify(name)
    return None if hit is None else f"{hit.edition.id}|{hit.format.id}|{hit.variant}"


def test_czech_card_game_prefix_does_not_make_a_second_product():
    """Xzone.cz píše „Karetní hra Pokémon TCG - …", Xzone.sk „Kartová hra …".
    České slovo chýbalo v zozname šumu, tak sa ten istý produkt z dvoch mutácií
    toho istého eshopu rozpadol na dva kľúče."""
    assert _key("Karetní hra Pokémon TCG - Mega Zygarde ex Premium Collection") == \
           _key("Pokémon TCG: Mega Zygarde ex Premium Collection")
    assert _key("Karetní hra Pokémon TCG - First Partner Illustration Collection Series 3") == \
           _key("Kartová hra Pokémon TCG - First Partner Illustration Collection Series 3")


def test_pokeball_spelled_as_one_word_is_the_same_tin():
    assert _key("Pokémon Pokéball Tin 2024 reprint") == \
           _key("Pokémon TCG: Poké Ball Tin 2024 Reprint")
    assert _key("Pokémon TCG: 2025 Poké Ball Tins") == \
           _key("Pokémon TCG: Poké Ball Tin 2025")
    assert _key("Pokémon TCG: Poké Ball Tin 2024") != _key("Pokémon TCG: Poké Ball Tin 2025"), \
        "ročníky sú rôzne produkty a musia zostať oddelené"


def test_series_number_keeps_illustration_collections_apart():
    """Číslo série stojí až ZA názvom formátu. Kým sa neťahalo, Series 2 a
    Series 3 splynuli do jedného produktu a medián sa počítal z cien oboch."""
    s2 = _key("Pokémon TCG: First Partner Illustration Collection – Series 2")
    s3 = _key("Pokémon TCG: First Partner Illustration Collection - Series 3")
    assert s2 != s3
    assert s3 == _key("Pokémon TCG: First Partners Illustration Collection - Series 3"), \
        "jednotné a množné číslo je ten istý produkt"


def test_plural_stemming_does_not_mangle_pokemon_names():
    """Plošné zhadzovanie koncového -s by z Terapagosa spravilo „Terapago"
    a z Moltresa „Moltre" — variant sa zobrazuje ako názov produktu."""
    assert classify.classify(
        "Pokémon TCG: Terapagos EX Ultra Premium Collection").variant == "terapagos"
    assert classify.classify(
        "Pokémon TCG: Zapdos ex Premium Collection").variant == "zapdos"
    # Koncové „ex" sa zhadzuje zámerne (eshopy ho striedavo píšu a nepíšu),
    # ale meno pokémona musí ostať celé.
    assert classify.classify(
        "Pokémon TCG: Moltres ex Team Rocket Ultra Premium Collection"
    ).variant.startswith("moltres")


def test_mini_tin_display_is_not_a_mini_tin():
    """Debna desiatich plechoviek za 280 € nesmie byť v koši s jednou za 8 €."""
    single = classify.classify("Pokémon TCG: Scarlet & Violet 151 Mini Tin")
    display = classify.classify("Pokémon TCG: 151 Mini Tin Display")
    assert single.format.id == "mini-tin"
    assert display.format.id == "mini-tin-display"
    assert classify.classify(
        "Pokémon Prismatic Evolutions Mini Tin Display Box").format.id == "mini-tin-display"


def test_bundle_display_survives_a_word_in_the_middle():
    """„Booster Bundle - Sealed Display" za 2 610 € sa zaraďovalo medzi
    jednotlivé bundle po 45 €."""
    assert classify.classify(
        "Pokémon TCG - Scarlet & Violet - 151 - Booster Bundle - Sealed Display"
    ).format.id == "bundle-display"
    assert classify.classify(
        "Pokémon TCG: Ascended Heroes - Booster Bundle").format.id == "bundle"


def test_damaged_boxes_are_excluded():
    """Pri zapečatených produktoch je stav krabice polovica hodnoty —
    ETB s odretou krabicou nie je tá istá položka."""
    for name in ("Pokémon TCG - Sword & Shield - Celebrations - Elite Trainer Box - Minor Imperfections",
                 "Pokémon TCG - Scarlet & Violet - Stellar Crown - Elite Trainer Box ( Small Imperfections )",
                 "Pokémon TCG - Sword and Shield - Elite Trainer Box - Zacian ( little imperfect )"):
        assert classify.classify(name) is None, name
    assert classify.classify("Pokémon TCG: Stellar Crown Elite Trainer Box") is not None


def test_short_history_does_not_grant_the_historic_low_bonus():
    """Po piatich dňoch behu je „najnižšie doteraz" pravda pri každom produkte —
    v ostrých dátach to platilo pre 19 z 19. Bonus preto začína až po 14 dňoch."""
    import scrape
    cheap = _rank_offer(price=70.0)
    mlady = _rank_product(low=70.0, history_len=5, offers=[cheap])
    stary = _rank_product(low=70.0, history_len=14, offers=[cheap])
    assert "na historickom minime" not in scrape.score_offer(mlady, cheap)[1]
    assert "na historickom minime" in scrape.score_offer(stary, cheap)[1]
    assert scrape.score_offer(stary, cheap)[0] > scrape.score_offer(mlady, cheap)[0]


def test_thin_market_does_not_count_as_below_market():
    """Medián z jednej ponuky je cena toho predajcu, nie trhu — nesmie z nej
    vzniknúť bonus za to, že je pod „trhom"."""
    import scrape
    offer = _rank_offer(price=70.0)
    tenky = _rank_product(median=100.0, median_trusted=False, offers=[offer])
    siroky = _rank_product(median=100.0, median_trusted=True, offers=[offer])
    assert not any("pod mediánom" in r for r in scrape.score_offer(tenky, offer)[1])
    assert any("pod mediánom" in r for r in scrape.score_offer(siroky, offer)[1])


def test_twin_shops_vote_once_into_the_median():
    """Pompo.cz a Pompo.sk sú jedna firma s jedným skladom. Kým hlasovali dvakrát,
    pri produkte s tromi ponukami určovala medián sama."""
    import scrape
    from datetime import date
    today = date.today().isoformat()
    rows = [_offer_row("pompo-cz", 100.0, today), _offer_row("pompo-sk", 102.0, today),
            _offer_row("alza-sk", 60.0, today)]
    product = scrape.build_products(rows, [], {}, today)[0][0]
    assert product["sellers_in_stock"] == 2, "dve firmy, nie tri ponuky"
    assert product["median_eur"] == 80.0, "medián z 60 a 100, nie z 60/100/102"
    assert product["median_trusted"] is False, "dvaja predajcovia na medián nestačia"


def test_pokemon_only_shops_do_not_need_the_brand_in_the_name():
    """Eshop, ktorý predáva výhradne Pokémon, značku v názvoch neopakuje —
    „Ascended Heroes - Booster Bundle" je platný názov. Kým sa slovo „Pokémon"
    vyžadovalo vždy, appka na poke-world.eu zahodila 29 z 34 položiek."""
    offers = offers_for("pokeworld")
    with_brand = [o for o in offers if classify.classify(o.name) is not None]
    without = [o for o in offers if classify.classify(o.name, require_brand=False) is not None]
    assert len(without) > len(with_brand) * 3, "uvoľnenie značky musí byť výrazné"
    assert classify.classify("Pitch Black - Booster Bundle") is None
    assert classify.classify("Pitch Black - Booster Bundle",
                             require_brand=False).format.id == "bundle"


def test_brand_is_still_required_by_default():
    """Na eshope s viacerými hrami by sa bez značky dostal do monitoru
    One Piece booster box."""
    assert classify.classify("One Piece Card Game OP-17 Booster Box") is None
    assert classify.classify("Lorcana Azurite Sea Elite Trainer Box") is None


def test_pack_blister_counts_the_right_number_of_boosters():
    """„3 Blister Booster" a „3-Pack Blister" je ten istý produkt. Kým druhý tvar
    padal na jednobalíčkový blister, ten istý tovar bežal v dvoch formátoch
    a cena za balíček bola trojnásobne mimo."""
    trojka = classify.classify("Pokémon TCG: Chaos Rising Charmeleon 3-Pack Blister")
    assert trojka.format.id == "blister-3" and trojka.packs == 3
    assert classify.classify("Pokémon TCG: ME04 Chaos Rising - 3 Blister Booster").format.id \
        == "blister-3"
    dvojka = classify.classify("Pokémon TCG: 30th Celebration 2-Pack Blister")
    assert dvojka.format.id == "blister-2" and dvojka.packs == 2
    jedna = classify.classify("Pokémon TCG: SV04 Paradox Rift - Premium Checklane Blister")
    assert jedna.format.id == "blister-1" and jedna.packs == 1


def test_error_messages_never_leak_the_proxy_token(monkeypatch):
    """Text chyby ide do docs/latest.json, ktorý je verejný. Hláška z httpx
    obsahuje celú adresu vrátane `?t=<PROXY_TOKEN>` — bez začiernenia by bol
    token na internete a Worker by cez neho vedel použiť ktokoľvek."""
    import scrape
    monkeypatch.setattr(scrape, "PROXY_TOKEN", "tajnyToken123")
    monkeypatch.setattr(scrape, "PORTFOLIO_TOKEN", "portfolioTajne")
    message = ("Client error '403 Forbidden' for url 'https://w.workers.dev"
               "?t=tajnyToken123&url=https%3A%2F%2Fx.sk'")
    clean = scrape.redact(message)
    assert "tajnyToken123" not in clean
    assert "***" in clean
    assert scrape.redact("heslo portfolioTajne tu") == "heslo *** tu"


def test_proxy_error_puts_the_response_body_first(monkeypatch):
    """403 cez proxy je dvojznačné — buď doména chýba v ALLOWED_HOSTS, alebo
    blokuje eshop. Rozlíši to telo odpovede, ale do latest.json ide len začiatok
    hlásenia, takže telo musí stáť pred textom výnimky."""
    import asyncio, httpx, scrape
    shop = {"id": "x", "base": "https://x.sk", "urls": ["https://x.sk/a/"],
            "adapter": "shoptet", "currency": "EUR", "proxy": True}

    def handler(request):
        return httpx.Response(403, text="host not allowed")

    async def run():
        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport) as client:
            monkeypatch.setattr(scrape, "RETRIES", 1)
            return await scrape.fetch_shop(client, shop, {"max_pages": 2})

    result = asyncio.run(run())
    assert result["offers"] == []
    message = result["errors"][0]
    assert "host not allowed" in message
    assert message.index("host not allowed") < 120, "telo musí byť na začiatku"


def test_spc_is_recognised_the_same_way_as_upc():
    """UPC malo skratku v regexe od začiatku, SPC nie — takže „SPC Charizard ex"
    prepadlo na generický Premium Collection a formát Super Premium sa
    v zozname vôbec neobjavil. Časť eshopov navyše píše „Superpremium" spolu."""
    varianty = ["Pokémon TCG: Charizard ex Super Premium Collection",
                "Pokémon TCG: Charizard ex Super-Premium Collection",
                "Pokémon TCG: Charizard ex Superpremium Collection",
                "Pokémon TCG: Charizard ex SPC",
                "Pokémon TCG: SPC Charizard ex"]
    hits = [classify.classify(n) for n in varianty]
    assert all(h and h.format.id == "super-premium" for h in hits)
    assert len({h.variant for h in hits}) == 1, "ten istý produkt má mať jeden kľúč"
    assert hits[0].variant == "charizard"


def test_abbreviation_before_the_name_does_not_become_the_key():
    """Keď formát stojí pred názvom, predmetom je to, čo nasleduje za ním —
    inak by všetky „UPC …" produkty splynuli do jedného kľúča `upc`."""
    a = classify.classify("Pokémon TCG: UPC Mega Charizard X ex")
    b = classify.classify("Pokémon TCG: UPC Terapagos ex")
    assert a.variant != b.variant
    assert a.variant == "mega-charizard"


def test_pokemon_only_shops_have_only_pokemon_categories():
    """Príznak vypína požiadavku na slovo „Pokémon" v názve, takže z takej
    kategórie by prešlo čokoľvek. Smie ho mať len eshop, ktorého všetky
    sledované kategórie sú pokémonie — inak by sa do monitoru dostal
    One Piece booster box."""
    import yaml
    from pathlib import Path
    config = yaml.safe_load((Path(__file__).parent.parent / "config" / "shops.yaml")
                            .read_text(encoding="utf-8"))
    # Eshopy, kde je pokémonia celá doména, nemusia mať slovo v ceste kategórie.
    POKEMON_DOMAINS = ("poke-world.eu", "rarepocket.sk", "pokemon4u.cz",
                       "pokectcg.cz", "pokelio.cz")
    # Kategórie pomenované podľa pokémonieho setu — slovo "pokemon" v ceste
    # nemajú, ale nič iné ako Pokémon v nich byť nemôže. Sem patrí len URL,
    # ktorú som naozaj otvoril a obsah overil.
    EDITION_CATEGORIES = (
        "https://www.konzoliste.cz/30th-celebration/",
        # Prešiel som 9. 10. 2026 všetkých 91 položiek tejto kolekcie —
        # je čisto pokémonia, hoci to z adresy nevidno.
        "https://cardanvil.sk/collections/sealed-produkty",
        "https://cardanvil.sk/collections/pok-mon-elite-trainer-boxes",
    )
    for shop in config["shops"]:
        if not shop.get("pokemon_only"):
            continue
        if any(d in shop["base"] for d in POKEMON_DOMAINS):
            continue
        for url in shop["urls"]:
            if url in EDITION_CATEGORIES:
                continue
            assert "pokemon" in url.lower(), \
                f"{shop['id']}: {url} nie je pokémonia kategória, príznak je nebezpečný"


# ------------------------------------------------- investičné hodnotenie 1–10

class _FakeEdition:
    """Hodnotenie potrebuje z edície len úroveň."""
    def __init__(self, tier):
        self.tier = tier


def _rating(tier, fmt_id, in_print=None, days=None):
    import scrape
    return scrape.investment_rating(_FakeEdition(tier), classify.format_by_id(fmt_id),
                                    in_print, days)


def test_rating_ranks_sealed_boxes_above_accessories():
    """Hodnotenie je o tom, či sa produkt oplatí držať — nie o dnešnej cene.
    Plagát z výbornej edície je stále plagát."""
    box = _rating("A", "booster-box")[0]
    etb = _rating("A", "etb")[0]
    booster = _rating("A", "booster")[0]
    poster = _rating("A", "poster-collection")[0]
    assert box > etb > booster > poster
    assert poster < 2, "plagát z edície úrovne A nesmie vyzerať ako investícia"


def test_rating_gives_the_ten_only_to_the_best_case():
    """Desiatku má dostať len booster box edície úrovne A, ktorá sa už netlačí.
    Bez normalizácie na strop narazilo šesť produktov naraz a navrchu sa
    stratilo poradie."""
    import scrape
    best = _rating("A", "booster-box", in_print=False)[0]
    assert best == 10.0
    assert _rating("A", "booster-box", in_print=True)[0] < 10.0
    assert _rating("B", "booster-box", in_print=False)[0] < 10.0


def test_rating_rewards_sets_that_stopped_printing():
    a = _rating("B", "etb", in_print=False)[0]
    b = _rating("B", "etb", in_print=True)[0]
    assert a > b
    assert "po ukončení tlače" in _rating("B", "etb", in_print=False)[1]


def test_rating_ignores_price_and_availability():
    """Do hodnotenia nesmie vstúpiť dnešná cena ani počet ponúk — to už rieši
    rebríček „Kúpiť dnes". Inak by číslo skákalo podľa toho, kto má výpredaj."""
    import inspect, scrape
    source = inspect.getsource(scrape.investment_rating)
    for zakazane in ("price", "median", "min_eur", "in_stock", "offer"):
        assert zakazane not in source, f"hodnotenie sa dotýka {zakazane}"


def test_pgs_and_smarty_count_as_one_seller():
    """PGS.sk a Smarty prevádzkuje tá istá firma (Smarty SK s.r.o., IČO 46818995)
    — rovnaký sklad aj cenotvorba. Do mediánu smú hlasovať raz."""
    import scrape
    assert scrape.SELLER_OF["pgs-sk"] == scrape.SELLER_OF["smarty-sk"]
    assert scrape.SELLER_OF["pgs-sk"] == scrape.SELLER_OF["smarty-cz"]


def test_vortexstore_prices_are_read_as_czech_crowns():
    """Doména je .eu, ale eshop účtuje v korunách — Evolving Skies Pokémon Center
    ETB stojí 38 990 Kč. Keby sa to čítalo ako eurá, cena by bola 25× mimo
    a produkt by zahltil medián celej edície."""
    offers = {o.name: o for o in offers_for("vortex")}
    etb = offers["Evolving Skies Pokémon Center Elite Trainer Box [FJUL]"]
    assert etb.price == 38990.0
    assert etb.currency == "CZK"


def test_vortexstore_drops_what_is_not_sealed_pokemon():
    """Predávajú aj Funko Pop, albumy a akrylové boxy — do monitoru nesmú."""
    zaradene = [o.name for o in offers_for("vortex") if classify.classify(o.name)]
    assert not any("Funko" in n for n in zaradene)
    assert not any("Akrylový" in n for n in zaradene)
    assert not any("Album" in n for n in zaradene)
    assert 20 <= len(zaradene) <= 120, f"zaradených {len(zaradene)}"


# ----------------------------------------------- 30th Celebration a podprodukty

def test_30th_celebration_lineup_lands_on_distinct_keys():
    """Výročný set má v jednom formáte viac rôznych produktov — Ultra-Premium
    Collection v prevedení Day aj Night (obe po 180 $) a ETB v bežnej aj
    Pokémon Center verzii. Kým sa pri rozpoznanej edícii nepočítal variant,
    splynuli do jedného kľúča a medián sa rátal z cien dvoch rôznych vecí."""
    def kluc(n):
        h = classify.classify(n)
        if h is None:
            return None
        return f"{h.edition.id}|{h.format.id}" + (f"|{h.variant}" if h.variant else "")

    lineup = [
        "Pokémon TCG: 30th Celebration Elite Trainer Box",
        "Pokémon TCG: 30th Celebration Pokémon Center Elite Trainer Box",
        "Pokémon TCG: 30th Celebration Ultra-Premium Collection - Day",
        "Pokémon TCG: 30th Celebration Ultra-Premium Collection - Night",
        "Pokémon TCG: 30th Celebration Ditto Premium Collection",
        "Pokémon TCG: 30th Celebration Mewtwo Figure Collection",
        "Pokémon TCG: 30th Celebration Mew Figure Collection",
        "Pokémon TCG: 30th Celebration Knock Out Collection",
        "Pokémon TCG: 30th Celebration Booster Bundle",
        "Pokémon TCG: 30th Celebration Pokémon ex Box",
        "Pokémon TCG: 30th Celebration Binder Collection",
        "Pokémon TCG: 30th Celebration Poster Collection",
    ]
    kluce = [kluc(n) for n in lineup]
    assert all(kluce), "celý sortiment musí byť zaradený"
    assert len(set(kluce)) == len(lineup), "každý produkt má mať vlastný kľúč"


def test_pokemon_center_edition_is_a_separate_product():
    """Pokémon Center verzia ETB je iný a drahší produkt než bežná — vo
    VortexStore stojí Evolving Skies PC ETB 38 990 Kč."""
    bezna = classify.classify("Pokémon TCG: Evolving Skies Elite Trainer Box")
    pc = classify.classify("Evolving Skies Pokémon Center Elite Trainer Box",
                           require_brand=False)
    assert bezna.format.id == pc.format.id == "etb"
    assert bezna.variant == "" and pc.variant == "pokemon-center"


def test_premium_figure_collection_stays_premium():
    """„Premium Figure Collection" je špecifickejší reťazec než „Figure
    Collection" — keď bol figure-collection v súbore vyššie, rozdelil
    Prismatic Evolutions Premium Figure Collection na dve položky."""
    a = classify.classify("Pokémon TCG: SV8.5 Prismatic Evolutions - Premium Figure Collection")
    b = classify.classify("Pokémon TCG: Prismatic Evolutions Lucario EX & Tyranitar EX Premium Collection")
    assert a.format.id == b.format.id == "premium-collection"
    assert classify.classify("Pokémon TCG: 30th Celebration Mew Figure Collection").format.id \
        == "figure-collection"


def test_ex_box_and_tin_variants_are_separate():
    """30th Celebration má ex Box aj ex Tin v prevedení Sylveon a Greninja —
    sú to štyri rôzne produkty, nie dva."""
    a = classify.classify("Pokémon TCG: 30th Celebration Greninja ex Box")
    b = classify.classify("Pokémon TCG: 30th Celebration Sylveon ex Box")
    assert a.format.id == b.format.id == "ex-box"
    assert a.variant == "greninja" and b.variant == "sylveon"


def test_day_marker_does_not_break_pokemon_day_promo():
    """Marker „day" rozlišuje Ultra-Premium Collection Day od Night. Nesmie ale
    chytiť „Pokémon Day 2026" — to je promo balenie, ktoré sa zoskupuje podľa
    ročníka, a jeden eshop ho uvádza ako „Pokémon Day 2026 Collection
    (30th Anniversary)"."""
    a = classify.classify("Pokémon TCG: Pokémon Day 2026 Collection")
    b = classify.classify("Pokémon TCG: Pokémon Day 2026 Collection (30th Anniversary)")
    assert a.variant == "day-2026"
    assert "day" not in b.variant.replace("day-2026", ""), b.variant
    upc = classify.classify("Pokémon TCG: 30th Celebration Ultra-Premium Collection - Day")
    assert upc.variant == "day"


# --------------------------------- 30th Celebration: čo ukázalo reálne vydanie

def _kluc(n, require_brand=True):
    h = classify.classify(n, require_brand=require_brand)
    if h is None:
        return None
    return f"{h.edition.id}|{h.format.id}" + (f"|{h.variant}" if h.variant else "")


def test_mini_tiny_ostavaju_jeden_produkt():
    """Xzone predáva deväť mini plechoviek osobitne, zvyšok trhu jednu
    generickú „Mini Tin". Všetky stoja rovnako.

    Kým markery platili aj tu, rozdelili sa štyri z deviatich (Espeon, Mewtwo,
    Mew, Greninja) do vlastných kľúčov s jedinou ponukou a bez mediánu —
    a s generickou plechovkou sa už nikdy nestretli. Zvyšok splynul. Taký
    polovičný rozpad je horší než nerozdeliť nič."""
    tiny = [
        "Pokémon TCG: 30th Celebration Mini Tin",
        "Kartová hra Pokémon TCG: 30th Celebration - Mini Tin Mewtwo & Psyduck",
        "Kartová hra Pokémon TCG: 30th Celebration - Mini Tin Moltres & Articuno",
        "Kartová hra Pokémon TCG: 30th Celebration - Mini Tin Pikachu & Vivillo",
        "Kartová hra Pokémon TCG: 30th Celebration - Mini Tin Exeggutor & Mew",
        "Kartová hra Pokémon TCG: 30th Celebration - Mini Tin Lapras & Drifloon",
        "Kartová hra Pokémon TCG: 30th Celebration - Mini Tin Pikachu & Toxtricity",
        "Kartová hra Pokémon TCG: 30th Celebration - Mini Tin Espeon & Meowth",
        "Kartová hra Pokémon TCG: 30th Celebration - Mini Tin Zapdos & Zorua",
        "Kartová hra Pokémon TCG: 30th Celebration - Mini Tin Greninja & Illumise",
    ]
    kluce = {_kluc(n) for n in tiny}
    assert kluce == {"30th-celebration|mini-tin"}, kluce
    # Debna desiatich plechoviek zostáva oddelená — to je iná cenová hladina.
    assert _kluc("Pokémon TCG: 30th Celebration Mini Tin Display") \
        == "30th-celebration|mini-tin-display"


def test_spolocna_ponuka_oboch_preveden_nie_je_treti_produkt():
    """Cardstore predáva obe plechovky pod jednou položkou („Tin - Greninja ex,
    Sylveon ex"), 64ka tiež („Sylveon ex Tin / Greninja ex Tin"). Keď sa rátali
    všetky nájdené mená, vznikol tretí kľúč `sylveon-greninja`, ktorý nemal
    s čím porovnávať cenu. Dve mená naraz preto znamenajú generický formát."""
    assert _kluc("Pokémon TCG: 30th Celebration Tin - Greninja ex, Sylveon ex") \
        == "30th-celebration|ex-tin"
    assert _kluc("30th Celebration Sylveon ex Tin / Greninja ex Tin", require_brand=False) \
        == "30th-celebration|ex-tin"
    # Jedno meno sa naďalej rozlišuje.
    assert _kluc("Pokémon TCG: 30th Celebration Sylveon ex Tin") \
        == "30th-celebration|ex-tin|sylveon"
    assert _kluc("Pokémon TCG: 30th Celebration Greninja ex Tin") \
        == "30th-celebration|ex-tin|greninja"


def test_battle_deck_je_vlastny_format():
    """Battle Deck je hotová paluba za 35–45 €, nie zapečatené boostery.
    Kým formát neexistoval, xzone aj digihry ich appka ticho zahodila."""
    espeon = classify.classify("Pokémon TCG: 30th Celebration Battle Deck Espeon Ex")
    umbreon = classify.classify(
        "Kartová hra Pokémon TCG: 30th Celebration - Battle Deck: Umbreon ex")
    assert espeon.format.id == umbreon.format.id == "battle-deck"
    assert espeon.edition.id == umbreon.edition.id == "30th-celebration"
    assert espeon.variant == "espeon" and umbreon.variant == "umbreon"
    assert espeon.packs == 0, "paluba neobsahuje boostery, nesmie kaziť cenu za balíček"


def test_64ka_nepise_znacku_do_nazvov():
    """64ka má obe sledované kolekcie čisto pokémonie a značku do názvov
    nepíše. Bez `pokemon_only` jej appka zahodila celú 30th Celebration."""
    nazvy = [
        "30th Celebration Binder Collection",
        "30th Celebration Poster Collection",
        "30th Celebration: Eevee 2-Pack Blister",
        "30th Celebration: Sylveon ex Box",
        "30th Celebration Booster Bundle",
    ]
    assert all(_kluc(n) is None for n in nazvy), "s kontrolou značky sa zahodia"
    kluce = [_kluc(n, require_brand=False) for n in nazvy]
    assert all(kluce), kluce
    assert len(set(kluce)) == len(nazvy)


def test_eevee_blister_splyva_s_bezným():
    """„2-Pack Blister Eevee" a „2-Pack Blister" je ten istý produkt — Eevee je
    len meno promo karty na obale, nie druhé prevedenie."""
    assert _kluc("Pokémon TCG: 30th Celebration 2-Pack Blister") \
        == _kluc("Pokémon TCG: 30th Celebration 2-Pack Blister Eevee") \
        == "30th-celebration|blister-2"


def test_anniversary_a_celebration_su_ta_ista_edicia():
    """Eshopy set volajú raz „30th Celebration", raz „30th Anniversary
    Celebrations". Musia skončiť na jednom kľúči, inak má ETB dva mediány."""
    assert _kluc("Pokémon TCG: 30th Celebration Elite Trainer Box") \
        == _kluc("Pokémon TCG - 30th Anniversary Celebrations - Elite Trainer Box") \
        == _kluc("Pokémon 30th Anniversary Elite Trainer Box") \
        == "30th-celebration|etb"
    assert _kluc("Pokémon 30th Anniversary Ultra Premium Collection Umbreon") \
        == "30th-celebration|ultra-premium|umbreon"


def test_battle_deck_nezobera_cudzie_produkty():
    """Nový formát nesmie prebrať položky, ktoré patria inam."""
    assert classify.classify(
        "Pokémon TCG: Prismatic Evolutions Booster Bundle").format.id == "bundle"
    assert classify.classify(
        "Pokémon TCG: 30th Celebration Elite Trainer Box").format.id == "etb"
    # Deck Build Box appka nesleduje vôbec — nový formát to nesmie zmeniť.
    assert classify.classify("Pokémon TCG: Mega Evolution Deck Build Box") is None


def test_kazdy_format_ma_vlastne_investicne_hodnotenie():
    """Nový formát v editions.yaml bez riadku v INVESTMENT_FORMAT ticho spadne
    na náhradnú hodnotu 0.30. Tak sa stalo Figure Collection aj Knock Out
    Collection — obe mesiace bežali s cudzím číslom a nikde to nebolo vidieť."""
    import scrape
    chyba = [f.id for f in classify.formats() if f.id not in scrape.INVESTMENT_FORMAT]
    assert not chyba, f"formáty bez investičného hodnotenia: {chyba}"


def test_akrylove_vitriny_nie_su_produkt():
    """Prázdna akrylová vitrína „pre Prismatic Evolutions SPC Box" za 30 €
    sedela s edíciou aj formátom, usadila sa medzi Super Premium Collection za
    267–430 € a stala sa najlacnejšou ponukou skladom. To je chyba, ktorá
    stojí peniaze.

    Druhá polovica problému je opačná: „ETB + akrylový obal" produkt naozaj
    obsahuje, ale cena je za dve veci, takže medián nadvihne. Ani jedno nie je
    porovnateľná cena, preto von ide oboje."""
    vitriny = [
        "CardyX premium akrylový ochranný box pre Pokémon Prismatic Evolutions SPC Box",
        "Krabička The Acrylic Box - Premium 6MM Pokémon Super Premium Collection Prismatic Evolutions",
        "Pokémon TCG: 30th Celebration - Elite Trainer Box + Akrylový obal",
        "Pokémon TCG: Sword and Shield - Evolving Skies Booster Box + Akrylový Ochranný Box",
        # Cardyx má v názve preklep „akrilový" — vzor musí zvládnuť aj ten.
        "Pokémon TCG: Fusion Strike - Elite Trainer Box + akrilový ochranný box",
    ]
    for n in vitriny:
        assert classify.is_excluded(n), n
        assert classify.classify(n) is None, n


def test_vylucenie_vitrin_nezobralo_skutocne_produkty():
    """Vzor na vitríny nesmie chytiť zapečatený produkt. Najbližšie k hrane sú
    názvy so slovom „box" a „collection", ktorých je v katalógu najviac."""
    ozaj = [
        "Pokémon TCG: SV8.5 Prismatic Evolutions - Super-Premium Collection",
        "Pokémon TCG: Prismatic Evolutions Elite Trainer Box",
        "Pokémon TCG: 30th Celebration Binder Collection",
        "Pokémon TCG: Evolving Skies Booster Box",
        "Pokémon TCG: 30th Celebration Sylveon ex Box",
    ]
    for n in ozaj:
        assert not classify.is_excluded(n), n
        assert classify.classify(n) is not None, n


def test_nazov_produktu_obsahuje_ediciu_aj_format():
    """Kým sa variant bral ako celý názov, mala 30th Celebration v zozname dva
    rôzne produkty menom „Greninja" — ex Box za 59,99 € a ex Tin za 57,19 €.
    Z názvu sa nedalo zistiť, ktorý je ktorý."""
    import scrape
    ed = classify.edition_by_id("30th-celebration")
    box = scrape.product_title(ed, classify.format_by_id("ex-box"), "greninja")
    tin = scrape.product_title(ed, classify.format_by_id("ex-tin"), "greninja")
    assert box != tin
    assert box == "30th Celebration — ex Box (Greninja)"
    assert tin == "30th Celebration — ex Tin (Greninja)"
    # Bez variantu sa názov nemení.
    assert scrape.product_title(ed, classify.format_by_id("etb"), "") \
        == "30th Celebration — Elite Trainer Box"
    # Zberná edícia nemá meno, ktoré by sa dalo predradiť, tak názov nesie
    # predmet a formát. Samotný predmet je málo: po zhodení koncového „ex"
    # ostala karte z Charizard ex Super-Premium Collection hlavička
    # „Charizard" a nedala sa odlíšiť od ostatných Charizardov.
    assert scrape.product_title(classify.edition_by_id("standalone"),
                                classify.format_by_id("ultra-premium"),
                                "mega-charizard") == "Mega Charizard — Ultra Premium Collection"
    assert scrape.product_title(classify.edition_by_id("standalone"),
                                classify.format_by_id("super-premium"),
                                "charizard") == "Charizard — Super Premium Collection"


# ------------------------------------------------------- Riftbound (druhá hra)

def _rb(n):
    h = classify.classify(n)
    if h is None:
        return None
    return f"{h.edition.id}|{h.format.id}" + (f"|{h.variant}" if h.variant else "")


def test_riftbound_sa_rozpozna_ako_vlastna_hra():
    h = classify.classify("Riftbound: League of Legends TCG - Unleashed - Booster Box")
    assert h.game == "riftbound"
    assert h.edition.id == "rb-unleashed" and h.format.id == "booster-box"
    p = classify.classify("Pokémon TCG: Prismatic Evolutions Elite Trainer Box")
    assert p.game == "pokemon"


def test_riftbound_edicie_maju_predponu():
    """Kľúč produktu je `edícia|formát`. Bez predpony `rb-` by sa riftboundová
    edícia mohla raz zraziť s pokémoniou a prepísať jej históriu cien."""
    assert all(e.id.startswith("rb-") for e in classify.editions("riftbound"))
    poke = {e.id for e in classify.editions("pokemon")}
    rift = {e.id for e in classify.editions("riftbound")}
    assert not (poke & rift)


def test_showdown_ma_jeden_kluc_bez_ohladu_na_poradie_mien():
    """Eshopy píšu šampiónov pred aj za názov formátu, spájajú ich raz „vs",
    raz „&", dávajú ich do zátvorky a Black Lotus ich píše v opačnom poradí.
    Je to jeden produkt — deväť zápisov, jeden kľúč.

    Dvojica sa zoraďuje podľa abecedy, preto `shen-vs-zed`, nie `zed-vs-shen`.
    """
    zapisy = [
        "Riftbound League of Legends TCG: Vendetta Showdown Zed vs. Shen",
        "Riftbound: League of Legends TCG - Vendetta - Showdown Zed vs Shen",
        "Riftbound League of Legends TCG - Vendetta Showdown Decks - Zed vs Shen",
        "Karetní hra Riftbound TCG - Vendetta - Zed vs. Shen Showdown Deck",
        "Riftbound | League of Legends - Vendetta Showdown Zed vs Shen Deck",
        "Riot Games Riftbound League of Legends TCG: Vendetta Showdown - Zed vs Shen",
        # Black Lotus má mená v opačnom poradí — to isté balenie.
        "Riftbound: League of Legends TCG - Vendetta Showdown Decks - Shen vs Zed",
        # Wombat Games dáva dvojicu do zátvorky.
        "Riftbound: League of Legends Vendetta – Showdown Decks (Zed vs Shen)",
        "Riftbound: Vendetta – Showdown Deck Zed vs Shen",
    ]
    kluce = {_rb(n) for n in zapisy}
    assert kluce == {"rb-vendetta|showdown-deck|shen-vs-zed"}, kluce
    # „&" a „vs" je to isté spojenie.
    assert _rb("Riftbound League of Legends TCG: Radiance Showdown Evelynn vs. Seraphine") \
        == _rb("Karetní hra Riftbound TCG - Radiance - Evelynn & Seraphine Showdown Deck") \
        == "rb-radiance|showdown-deck|evelynn-vs-seraphine"


def test_riftbound_cesky_balicek_je_booster():
    """Hokejové kartičky píšu „Radiance balíček" bez slova booster. Bez
    českého vzoru položka prepadne a o ponuku prídeme."""
    assert _rb("Riftbound: League of Legends TCG - Radiance balíček") \
        == "rb-radiance|booster"
    assert _rb("Riftbound: League of Legends TCG - Origins balicek") \
        == "rb-origins|booster"
    # Špecifickejšie formáty sa musia trafiť skôr než generický booster.
    assert _rb("Riftbound: League of Legends TCG - Radiance booster box") \
        == "rb-radiance|booster-box"
    assert _rb("Riftbound: League of Legends TCG - Radiance vault box") \
        == "rb-radiance|vault"


def test_riftbound_preklep_spiritforced():
    """Eshop má v dvoch názvoch „Spiritforced" namiesto Spiritforged.
    Oba zápisy musia skončiť na tom istom kľúči."""
    assert _rb("Riftbound: League of Legends TCG - Spiritforced balíček") \
        == _rb("Riftbound: League of Legends TCG - Spiritforged Booster") \
        == "rb-spiritforged|booster"
    assert _rb("Riftbound: League of Legends TCG - Spiritforced booster box") \
        == "rb-spiritforged|booster-box"


def test_flowing_fists_sa_zaradi_este_pred_vydanim():
    """ME07 Flowing Fists vychádza až 5. 2. 2027, ale PGS.sk ho inzeruje od
    20. 11. 2026. Predobjednávka sa musí zaradiť, inak nám set padá do
    unknown.csv a prvé ceny na trhu nevidíme."""
    def _k(n):
        h = classify.classify(n)
        return f"{h.edition.id}|{h.format.id}" if h else None
    assert _k("Pokémon TCG: ME07 Flowing Fists - Elite Trainer Box") \
        == "flowing-fists|etb"
    assert _k("Pokémon Flowing Fists Booster Box") == "flowing-fists|booster-box"
    assert _k("Pokémon ME07 Booster") == "flowing-fists|booster"
    # Kód susedného setu sa nesmie pliecť do ME07.
    assert _k("Pokémon TCG: ME06 Delta Reign - Elite Trainer Box") \
        == "delta-reign|etb"


def test_nevydany_set_nehlasi_zaporny_vek():
    """Edícia s dátumom v budúcnosti nesmie vyzerať ako vyradená z tlače —
    `in_print` musí zostať True, inak by dostala bonus za ukončenú tlač."""
    from datetime import date
    import scrape
    e = classify.edition_by_id("flowing-fists")
    assert e is not None and e.released
    dni = (date.today() - date.fromisoformat(e.released)).days
    in_print = dni < scrape.IN_PRINT_DAYS
    assert in_print is True, "nevydaný set sa tvári ako po ukončení tlače"
    fmt = classify.format_by_id("booster-box")
    rating, preco = scrape.investment_rating(e, fmt, in_print, dni)
    assert "po ukončení tlače" not in preco
    assert "na trhu vyše roka" not in preco


def test_delta_reign_preklep_delta_rain():
    """Set ME06 sa volá Delta Reign; hokejovekarticky.cz píše „Delta Rain".
    Im to dnes prejde len vďaka kódu ME06 v názve — iný eshop s tým istým
    preklepom by prepadol, preto je preklep vo vzore."""
    def _k(n):
        h = classify.classify(n)
        return f"{h.edition.id}|{h.format.id}" if h else None
    assert _k("Pokémon Delta Rain Booster Box") == "delta-reign|booster-box"
    assert _k("Pokémon Delta Rain Elite Trainer Box") == "delta-reign|etb"
    assert _k("Pokémon TCG: Mega Evolution—Delta Reign Booster Bundle") \
        == "delta-reign|bundle"


def test_riftbound_evelyn_je_evelynn():
    """Jeden eshop píše „Evelyn", ostatní „Evelynn" — ten istý showdown deck.
    Bez zjednotenia mena vznikne druhý kľúč a medián sa počíta z polovice."""
    assert _rb("Riftbound: League of Legends TCG - Radiance Evelyn vs Seraphine showdown deck") \
        == _rb("Riftbound League of Legends TCG: Radiance Showdown Evelynn vs. Seraphine") \
        == _rb("Karetní hra Riftbound TCG - Radiance - Evelynn & Seraphine Showdown Deck") \
        == "rb-radiance|showdown-deck|evelynn-vs-seraphine"


def test_showdown_bez_mien_nerobi_variant_zo_slova_decks():
    """„Showdown Decks" bez mena šampióna nesmie dať variant.

    Regex si zo slova „Decks" bral „deck" + „s" a to „s" robil menom
    šampióna — vznikol kľúč `rb-vendetta|showdown-deck|s` z dvoch ponúk,
    ktoré patria ku generickému kľúču.
    """
    assert _rb("Riftbound: Vendetta Showdown Decks") == "rb-vendetta|showdown-deck"
    assert _rb("Riftbound: Radiance Showdown Deck") == "rb-radiance|showdown-deck"


def test_nazov_setu_pred_formatom_nie_je_sampion():
    """V „Unleashed Champion Deck - Vi" je pred formátom názov setu. Kým sa
    meno hľadalo najprv pred formátom, stal sa variantom „unleashed" a všetky
    palubky edície splynuli do jednej."""
    assert _rb("Riftbound: League of Legends TCG - Unleashed - Champion Deck - Vi") \
        == "rb-unleashed|champion-deck|vi"
    assert _rb("Riftbound League of Legends TCG: Unleashed Champion Deck - Vex") \
        == "rb-unleashed|champion-deck|vex"


def test_champion_deck_bez_nazvu_setu_najde_edicu_podla_sampiona():
    """Nekonečno predáva „Champion Deck - Lee Sin" bez názvu setu. Šampión set
    jednoznačne určuje, tak sa doplní — inak by tá istá paluba bežala raz pod
    Origins a raz pod zbernou edíciou a medián by rátal z polovice ponúk."""
    assert _rb("Riftbound League of Legends TCG: Champion Deck - Lee Sin") \
        == _rb("Riftbound: League of Legends TCG - Set One: Origins Champion Deck - Lee Sin") \
        == "rb-origins|champion-deck|lee-sin"


def test_deck_display_nie_je_jedna_paluba():
    """Debna štyroch palúb stojí 1 899 Kč, jedna 599 Kč. V jednom koši by bol
    medián mimo pre obe."""
    display = _rb("Riftbound: League of Legends TCG - Unleashed Champion Deck Vi Display (4 decks) - EN (Riot Games)")
    jedna = _rb("Riftbound: Unleashed Champion Deck - Vi")
    assert display == "rb-unleashed|champion-deck-display|vi"
    assert jedna == "rb-unleashed|champion-deck|vi"


def test_sleeved_booster_nie_je_obal_na_karty():
    """Globálny vzor na obaly sedel aj vnútri slova „Sleeved", takže appka
    zahodila zapečatené balíčky v ozdobnom obale."""
    assert _rb("Riftbound League of Legends TCG: Origins Sleeved Booster Pack") \
        == "rb-origins|sleeved-booster"
    assert classify.is_excluded("Riftbound League of Legends TCG: Vendetta Art Sleeves 1")
    assert classify.is_excluded("Pokémon Card Sleeves Pikachu")


def test_riftbound_prislusenstvo_je_von():
    """Riftboundové eshopy predávajú viac príslušenstva než kariet."""
    von = [
        "Riftbound - Leblanc - Bound Edge 24\"x14\" - Playmat",
        "Riftbound League of Legends TCG: Bulk Runes",
        "Leona, Radiant Dawn - Riftbound Organized Play Promotional Cards (OPP)",
        "Aspirant's Climb - Riftbound Promotional Cards (PR)",
        "The Acrylic Box - Acrylic Case - Riftbound - Booster Box",
        "Riftbound: League of Legends TCG - Origins - Slim Booster Pack (Chinese)",
        "Riftbound: League of Legends TCG - Origins - Booster Box Case",
        "Enframed 35 pt Card Holders (5 ks v balení)",
    ]
    for n in von:
        assert classify.classify(n) is None, n


def test_riftbound_hodnotenie_nepouziva_urovne():
    """Pre Riftbound neexistuje investičný rozbor edícií, tak sa hodnotenie
    počíta len z typu balenia a veku — nesmie predstierať úroveň A/B/C."""
    import scrape
    ed = classify.edition_by_id("rb-unleashed")
    box = classify.format_by_id("booster-box", "riftbound")
    booster = classify.format_by_id("booster", "riftbound")
    vysoke, why = scrape.investment_rating(ed, box, True, 200, "riftbound")
    nizke, _ = scrape.investment_rating(ed, booster, True, 200, "riftbound")
    assert vysoke > nizke
    assert not any("úroveň" in w for w in why), why
    chyba = [f.id for f in classify.formats("riftbound")
             if f.id not in scrape.INVESTMENT_FORMAT_RIFTBOUND]
    assert not chyba, f"riftboundové formáty bez hodnotenia: {chyba}"


def test_riftbound_kategorie_v_eshopoch_hovoria_o_riftbounde():
    """Rovnaká poistka ako pri `pokemon_only`: kategória v zlom zozname by
    natiahla do hry cudzie produkty."""
    import yaml
    from pathlib import Path
    config = yaml.safe_load((Path(__file__).parent.parent / "config" / "shops.yaml")
                            .read_text(encoding="utf-8"))
    # URL, ktoré slovo „riftbound" neobsahujú, a predsa sú správne. Každá tu
    # musí byť overená ručne, inak poistka stráca zmysel:
    #   path=_143_184 — Xzone čísluje kategórie, názov v URL nie je
    #   /uvs-games/   — FYFT nemá Riftbound kategóriu, vedie ho pod značkou
    #                   vydavateľa (UVS Games) a inú hru tej značky nepredáva
    #   league-of-legends-4c14735 — PGS.sk pomenoval kategóriu podľa hry
    #                   („League of Legends TCG"), čo je celý názov Riftboundu
    #   /ostatne-tcg/ — Poketrov Riftbound do Pokémon kategórií nedal; sú tam
    #                   aj Lorcana a Altered, ktoré classify() zahodí
    VYNIMKY = ("path=_143_184", "/uvs-games/",
               "league-of-legends-4c14735", "/ostatne-tcg/")
    najdene = 0
    for shop in config["shops"]:
        for url in shop.get("riftbound_urls") or []:
            najdene += 1
            assert "riftbound" in url.lower() or any(v in url for v in VYNIMKY), \
                f"{shop['id']}: {url} nevyzerá ako riftboundová kategória"
    assert najdene >= 8, "riftboundové kategórie sa stratili z konfigurácie"


# ------------------------ zberná edícia: predmet za názvom formátu (1.24)

def _var(n):
    h = classify.classify(n, require_brand=False)
    return h.variant if h else None


def test_predmet_smie_stat_za_nazvom_formatu():
    """Kým sa text za názvom formátu bral len pri skratke (UPC, SPC), spadli
    všetky takto písané názvy do koša pomenovaného podľa formátu. V ostrých
    dátach v ňom ležal Charizard za 37,80 € spolu s Armarouge za 64,99 €
    a medián 62,44 € neplatil ani pre jedného."""
    assert _var("Pokémon TCG Premium Collection Box Charizard Ex") == "charizard"
    assert _var("Pokémon TCG - Premium Collection - Armarouge ex (SK)") == "armarouge"
    assert _var("Pokémon TCG Ultra Premium Collection Mega Charizard X") == "mega-charizard"
    # Žiadny z nich sa už nesmie volať podľa formátu.
    for n in ("Pokémon TCG Premium Collection Box Charizard Ex",
              "Pokémon TCG Ultra Premium Collection Mega Charizard X",
              "Pokémon: Illustration Collection First Partner Series 3"):
        assert "collection" not in _var(n), n


def test_mega_charizard_upc_je_jeden_produkt():
    """Najdrahší sledovaný tovar. Pred opravou bežal ako tri kľúče: deväť
    ponúk pod `mega-charizard-ex`, dve pod `mega-charizard` a jedna za 295 €
    sama v koši pomenovanom podľa formátu."""
    zapisy = [
        "Mega Charizard X ex Ultra-Premium Collection",
        "Pokémon TCG: Mega Charizard X ex Ultra Premium Collection (2025)",
        "Pokémon TCG - Mega Charizard Ultra Premium Collection",
        "Pokémon TCG Ultra Premium Collection Mega Charizard X",
    ]
    assert len({_var(n) for n in zapisy}) == 1, {n: _var(n) for n in zapisy}


def test_sword_shield_charizard_upc_je_jeden_produkt():
    """Tovar za 540–1 018 € bežal ako štyri produkty po jednej ponuke, takže
    nemal medián a appka o jeho cenovom rozpätí nepovedala nič."""
    zapisy = [
        "Pokémon | Sword & Shield Charizard - Ultra Premium Collection",
        "The Pokémon TCG - Sword & Shield Charizard - Ultra Premium Collection",
        "Pokémon Meč a štít Ultra Premium Collection",
        "Pokémon TCG 2022 Ultra Premium Collection Charizard",
        "Pokémon TCG: Charizard – Ultra Premium Collection (EN)",
    ]
    assert {_var(n) for n in zapisy} == {"sword-shield-charizard"}, \
        {n: _var(n) for n in zapisy}


def test_alias_plati_len_vo_svojom_formate():
    """`charizard` v Ultra Premium Collection je Sword & Shield Charizard UPC
    za 540 €. `charizard` v Premium Collection je iný tovar za 38 € a alias ho
    nesmie prepísať."""
    upc = classify.classify("Pokémon TCG: Charizard – Ultra Premium Collection (EN)")
    pc = classify.classify("Pokémon TCG Premium Collection Box Charizard Ex")
    assert upc.variant == "sword-shield-charizard"
    assert pc.variant == "charizard"


def test_promo_balenia_sa_nerozdelia_podla_popisu():
    """Promo balenia majú `subject_after: false`: ich identitou je formát
    a ročník. Text za názvom formátu je v každom eshope iný popis obsahu —
    keby sa bral, rozdelil by jeden produkt na toľko kusov, koľko je ponúk."""
    zapisy = [
        "Pokémon TCG: Pokémon Day 2026 Collection",
        "Pokémon TCG: Pokémon Day 2026 Collection - Pikachu with Grey Felt Hat",
        "Pokémon TCG Pokémon Day 2026 Collection box s promo kartou",
    ]
    assert {_var(n) for n in zapisy} == {"day-2026"}, {n: _var(n) for n in zapisy}
    # Poké Ball Tin to isté: popis plechovky sa v eshopoch líši, ročník nie.
    assert _var("Pokémon TCG: Poké Ball Tin 2025") \
        == _var("Pokémon TCG: Poké Ball Tin 2025 - Great Ball") == "poke-ball-tin-2025"


def test_rocniky_ostavaju_oddelene():
    """Automatické zlučovanie podľa podobnosti by spojilo Poké Ball Tin 2020
    s 2024 (94 % zhoda) a adventný kalendár 2024 s 2025. Sú to rôzne produkty."""
    roky = {_var(f"Pokémon TCG: Poké Ball Tin {r}") for r in (2020, 2021, 2024, 2025)}
    assert len(roky) == 4, roky


def test_stupen_karty_na_konci_nerozdeluje():
    """Eshopy koncové „ex" striedavo píšu a nepíšu. „ex Premium Collection
    Mega Venusaur" a „Mega Venusaur ex Premium Collection" je ten istý tovar."""
    assert _var("Pokémon TCG: ex Premium Collection Mega Venusaur") \
        == _var("Pokémon TCG: Mega Venusaur ex Premium Collection") == "mega-venusaur"
    # Samotné „ex" nesmie byť kľúčom — v tom koši ležal Charizard s Venusaurom.
    assert _var("Pokémon TCG: Ex Premium Collection Box - Charizard") == "charizard"


def test_znacka_funguje_na_obe_strany():
    """Appka strážila len podozrivo nízku cenu, takže ponuka za 244 % trhu
    (Destined Rivals ETB za 367 € pri mediáne 150 €) prešla bez slova."""
    import scrape
    assert "pod trhom" in scrape.flag_offer(75.0, 100.0)
    assert scrape.flag_offer(65.0, 100.0).startswith("overiť")
    assert "nad trhom" in scrape.flag_offer(150.0, 100.0)
    assert scrape.flag_offer(367.0, 150.0).startswith("overiť")
    # Bežný rozptyl trhu značku nedostane.
    assert scrape.flag_offer(103.0, 100.0) == ""
    assert scrape.flag_offer(120.0, 100.0) == ""


def test_predrazena_ponuka_nedviha_median():
    """Jeden predajca za dvojnásobok trhu posúval medián všetkým ostatným.
    Orezáva sa, len kým zostanú aspoň tri ceny — inak by sa z malej ponuky
    dal vyrobiť ľubovoľný medián."""
    import statistics, scrape
    ceny = [100.0, 102.0, 105.0, 108.0, 400.0]
    median = statistics.median(ceny)
    bez = [p for p in ceny if p <= median * (1 + scrape.OVER_MARKET_MAX)]
    assert len(bez) >= scrape.MIN_FOR_MEDIAN
    assert statistics.median(bez) < median
    # Pri troch cenách sa neorezáva nič, zostali by dve.
    male = [100.0, 102.0, 400.0]
    m2 = statistics.median(male)
    bez2 = [p for p in male if p <= m2 * (1 + scrape.OVER_MARKET_MAX)]
    assert len(bez2) < scrape.MIN_FOR_MEDIAN, "pri troch cenách sa orezať nesmie"


def test_promo_booster_nie_je_bezny_balicek():
    """Cardstore predáva „Origins Nexus Night Promo Booster" za 32,66 €, kým
    obyčajný Origins booster stojí 7–10 €. V jednom koši z toho bol nezmyselný
    medián a jediná skladová ponuka vyzerala ako trhová cena."""
    promo = classify.classify("Riftbounds: Origins Nexus Night Promo Booster")
    bezny = classify.classify("Riftbound League of Legends TCG: Origins Booster Pack")
    assert promo.format.id == "promo-booster"
    assert bezny.format.id == "booster"
    assert promo.edition.id == bezny.edition.id == "rb-origins"


# ------------------------------- UPC a SPC: úplnosť a dostupnosť (1.25)

UPC_SPC = [
    ("Pokémon TCG: Shining Legends Ultra-Premium Collection", "ultra-premium"),
    ("Pokémon TCG: Hidden Fates Ultra-Premium Collection", "ultra-premium"),
    ("Pokémon TCG: Sword & Shield Zacian & Zamazenta Ultra-Premium Collection", "ultra-premium"),
    ("Pokémon TCG: Celebrations Ultra-Premium Collection", "ultra-premium"),
    ("Pokémon TCG: Sword & Shield Charizard Ultra-Premium Collection", "ultra-premium"),
    ("Pokémon TCG: Arceus VSTAR Ultra-Premium Collection", "ultra-premium"),
    ("Pokémon TCG: Pokémon 151 Ultra-Premium Collection Mew", "ultra-premium"),
    ("Pokémon TCG: Greninja ex Ultra-Premium Collection", "ultra-premium"),
    ("Pokémon TCG: Terapagos ex Ultra-Premium Collection", "ultra-premium"),
    ("Pokémon TCG: Mega Charizard X ex Ultra-Premium Collection", "ultra-premium"),
    ("Pokémon TCG: Team Rocket's Moltres ex Ultra-Premium Collection", "ultra-premium"),
    ("Pokémon TCG: 30th Celebration Ultra-Premium Collection (Espeon)", "ultra-premium"),
    ("Pokémon TCG: 30th Celebration Ultra-Premium Collection (Umbreon)", "ultra-premium"),
    ("Pokémon TCG: Charizard ex Super-Premium Collection", "super-premium"),
    ("Pokémon TCG: Prismatic Evolutions Super-Premium Collection", "super-premium"),
]


@pytest.mark.parametrize("meno,format_id", UPC_SPC)
def test_vsetky_upc_a_spc_sa_zaradia(meno, format_id):
    """Zoznam všetkých vydaných Ultra- a Super-Premium Collection. Je to
    najdrahší sledovaný tovar (122–1 000 €), takže tichá diera v zaraďovaní
    tu stojí najviac."""
    hit = classify.classify(meno)
    assert hit is not None, meno
    assert hit.format.id == format_id, (meno, hit.format.id)


def test_upc_a_spc_maju_rozdielne_kluce():
    """Pätnásť balení, pätnásť kľúčov. Keby dve splynuli, medián by rátal ceny
    dvoch rôznych vecí — a pri tomto tovare je rozdiel aj 800 €."""
    kluce = set()
    for meno, _ in UPC_SPC:
        h = classify.classify(meno)
        kluce.add(f"{h.edition.id}|{h.format.id}" + (f"|{h.variant}" if h.variant else ""))
    assert len(kluce) == len(UPC_SPC), sorted(kluce)


def test_team_rocket_moltres_zvlada_oba_slovosledy():
    """Oficiálne „Team Rocket's Moltres ex", Cardyx to píše opačne."""
    a = classify.classify("Pokémon TCG: Team Rocket's Moltres ex Ultra-Premium Collection")
    b = classify.classify("Pokémon TCG: Moltres ex Team Rocket's Ultra-Premium Collection")
    assert a.variant == b.variant == "moltres-ex-team-rocket"


def test_zastupna_cena_nie_je_najlacnejsia_ponuka():
    """Cardstore drží obe 30th Celebration UPC za 1 Kč, kým im nenastaví cenu.
    Keby sa taká položka naskladnila, stala by sa „najlacnejšou ponukou
    skladom" pre tovar za 266 €."""
    import scrape
    assert scrape.PLACEHOLDER_MAX_EUR == 1.00
    assert 0.04 < scrape.PLACEHOLDER_MAX_EUR
    # Najlacnejší skutočne sledovaný tovar je booster okolo 3 €.
    assert scrape.PLACEHOLDER_MAX_EUR < 3.0


# ------------------------------------------- 21 nových eshopov (1.26)

def test_woocommerce_najde_produkty_aj_mimo_li():
    """WooCommerce dáva karte dvojicu tried `product type-product`, ale element
    nie je vždy `li`. Témy na mieru (poketrov.sk, dragon-world.store) stavajú
    mriežku z `div`-ov a parser pri `li.product` vracal nulu, hoci produkty na
    stránke boli."""
    html = """<div class="products">
      <div class="product type-product instock">
        <a class="woocommerce-LoopProduct-link" href="/p/1"></a>
        <h2 class="woocommerce-loop-product__title">Pokémon TCG: Pitch Black Elite Trainer Box</h2>
        <span class="woocommerce-Price-amount">49,90&nbsp;€</span>
      </div>
      <li class="product type-product outofstock">
        <a class="woocommerce-LoopProduct-link" href="/p/2"></a>
        <h2 class="woocommerce-loop-product__title">Pokémon TCG: Chaos Rising Booster Box</h2>
        <span class="woocommerce-Price-amount">159,00&nbsp;€</span>
      </li></div>"""
    shop = {"id": "t", "base": "https://t.sk", "currency": "EUR", "adapter": "woocommerce"}
    offers = adapters.parse("woocommerce", html, shop)
    assert len(offers) == 2, [o.name for o in offers]
    assert {o.in_stock for o in offers} == {True, False}


def test_zastupna_cena_eshopu_sa_zahodi():
    """CardAnvil dáva všetkému vypredanému 10 001 €. Bez tohto by sa taká
    hodnota dostala do histórie aj do rozpätia „od–do"."""
    import yaml
    from pathlib import Path
    config = yaml.safe_load((Path(__file__).parent.parent / "config" / "shops.yaml")
                            .read_text(encoding="utf-8"))
    cardanvil = next(s for s in config["shops"] if s["id"] == "cardanvil-sk")
    assert cardanvil.get("placeholder_price") == 10001.0


def test_fyft_sk_je_dvojicka_fyft_cz():
    """Tá istá firma nesmie v mediáne hlasovať dvakrát — rovnako ako
    Pompo.cz/Pompo.sk alebo Veselý drak CZ/SK."""
    import scrape
    assert scrape.SELLER_OF.get("fyft-sk") == scrape.SELLER_OF.get("fyft-cz") == "fyft"


def test_mobilonline_ide_cez_http1():
    """Ich server rozbíja HTTP/2 spojenie (`StreamReset`), čím sken padal."""
    import yaml
    from pathlib import Path
    config = yaml.safe_load((Path(__file__).parent.parent / "config" / "shops.yaml")
                            .read_text(encoding="utf-8"))
    shop = next(s for s in config["shops"] if s["id"] == "mobilonline-sk")
    assert shop.get("http1") is True


def test_poskodeny_obal_a_kombo_su_von():
    """Bulbazard predáva „Darkness Ablaze Elite Trainer Box - vada obalu" za
    zlomok ceny a kombá dvoch balení pod jednou cenou. Ani jedno sa nedá
    porovnať s bežným kusom."""
    assert classify.is_excluded("Darkness Ablaze Elite Trainer Box - vada obalu")
    assert classify.is_excluded(
        "KOMBI 30th Celebration Elite Trainer Box & Gem Pack Vol. 4 Booster Box")
    assert not classify.is_excluded("Pokémon TCG: Darkness Ablaze Elite Trainer Box")


def test_vsetky_nove_eshopy_su_volitelne():
    """Nový eshop nesmie zhodiť celý sken, kým sa neukáže ako spoľahlivý."""
    import yaml
    from pathlib import Path
    config = yaml.safe_load((Path(__file__).parent.parent / "config" / "shops.yaml")
                            .read_text(encoding="utf-8"))
    NOVE = {"cardanvil-sk", "pokemall-cz", "pokeshop-cz", "pokedrop-cz", "bulbazard-cz",
            "poringcards-eu", "wombatgames-cz", "pandastic-cz", "hrananetu-cz",
            "pokecenter-sk", "shadowball-cz", "pulllab-cz", "pokeone-cz", "tcgshop-cz",
            "cardmania-sk", "jokycardland-cz", "poketrov-sk", "dragon-world-cz",
            "fyft-sk", "kantokarty-sk", "blacklotus-cz"}
    podla_id = {s["id"]: s for s in config["shops"]}
    chyba = NOVE - set(podla_id)
    assert not chyba, f"nové eshopy zmizli z konfigurácie: {sorted(chyba)}"
    nie_volitelne = [i for i in NOVE if not podla_id[i].get("optional")]
    assert not nie_volitelne, nie_volitelne


# ------------------------------- história a trend (1.27)

def test_denna_cena_zahodi_vykyv_ako_karta():
    """Graf bral holú najnižšiu cenu, karta najnižšiu po odfiltrovaní výkyvov.
    Pri 12 produktoch zo 404 preto graf ukazoval až dvaapolkrát nižšiu cenu —
    ponuka „ETB — Príď si k nám zahrať" za 60 € stiahla krivku 30th Celebration
    zo 190 na 60, hoci karta vedľa ukazovala 164 €."""
    import scrape
    assert scrape.denna_cena([60.0, 150.0, 170.0, 180.0, 200.0]) == 150.0
    # Bežný rozptyl sa nezahadzuje.
    assert scrape.denna_cena([150.0, 170.0, 180.0]) == 150.0
    # Pri jednej či dvoch cenách sa nefiltruje — medián z nich nie je o čom.
    assert scrape.denna_cena([60.0, 200.0]) == 60.0
    assert scrape.denna_cena([42.0]) == 42.0


def test_trend_potrebuje_dost_dni():
    """Z dvoch bodov vznikne „trend", ktorý len hovorí, že raz mal lacný eshop
    sklad a potom nemal."""
    import scrape
    maly = [("2026-10-01", 100.0), ("2026-10-13", 200.0)]
    assert scrape.zmena_za(maly, 30) is None
    plny = [(f"2026-09-{d:02d}", 100.0) for d in range(14, 30)] + [("2026-10-13", 120.0)]
    assert scrape.zmena_za(plny, 30) == 20.0
    # Okno musí siahať dozadu: tri dni histórie nie sú mesačný trend.
    kratke = [(f"2026-10-{d:02d}", 100.0 + d) for d in range(10, 16)]
    assert scrape.zmena_za(kratke, 30) is None


def test_booster_bundle_box_nie_je_display():
    """Cardyx tak volá obyčajný bundle za 49,99 € a sedel vo formáte, kde
    ostatné položky stoja 614–2 610 €. Všetky skutočné displaye majú v názve
    slovo „display" — overené na osemnástich ponukách zo siedmich eshopov."""
    box = classify.classify("Pokémon TCG: Mega Evolution Chaos Rising Booster Bundle Box")
    display = classify.classify("Pokémon TCG: Prismatic Evolutions - Booster Bundle Display")
    assert box.format.id == "bundle"
    assert display.format.id == "bundle-display"


def test_ponuka_na_hranie_v_predajni_je_von():
    """Card Empire ponúka 30th Celebration ETB za 60 € pri trhu 179 € — nie je
    to maloobchodná cena, ale hranie v predajni."""
    assert classify.is_excluded(
        "Pokémon TCG - 30th Anniversary Celebrations - ETB - Príď si k nám zahrať")
    assert not classify.is_excluded("Pokémon TCG: 30th Celebration Elite Trainer Box")
