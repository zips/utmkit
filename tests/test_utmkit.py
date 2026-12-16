import pytest

import utmkit
from utmkit import LinkError, audit, build, check, links_in, slug

GOOD = "https://shop.test/sale?utm_source=newsletter&utm_medium=email&utm_campaign=spring-sale"


def test_slug_gives_one_spelling():
    assert slug("  Spring Sale 2026! ") == "spring-sale-2026"
    assert slug("Facebook_Ads") == "facebook-ads" and slug("v1.2") == "v1.2" and slug("---") == ""


def test_build_tags_a_link_and_cleans_the_values():
    assert build("shop.test/sale", "Newsletter", "Email", "Spring Sale") == GOOD
    assert build("https://shop.test", "x", "cpc", "y", content="Blue Button") == "https://shop.test/?utm_source=x&utm_medium=cpc&utm_campaign=y&utm_content=blue-button"


def test_build_keeps_other_parameters_and_replaces_old_tags():
    url = "https://shop.test/p?id=7&utm_source=old&UTM_Medium=old&ref=a#reviews"
    assert build(url, "newsletter", "email", "launch") == "https://shop.test/p?id=7&ref=a&utm_source=newsletter&utm_medium=email&utm_campaign=launch#reviews"


@pytest.mark.parametrize("url, source, message", [("ftp://x.test", "a", "not a web address"), ("https://x.test", " ", "source is required")])
def test_build_refuses_bad_input(url, source, message):
    with pytest.raises(LinkError, match=message):
        build(url, source, "email", "c")


def test_check_passes_a_clean_link():
    assert check(GOOD) == []


def test_check_finds_each_kind_of_problem():
    assert check("https://shop.test/") == ["no UTM parameters"]
    problems = check("https://shop.test/?utm_source=Facebook&utm_medium=banner&utm_source=fb&utm_campain=x&utm_term=")
    assert "utm_source='Facebook' should be 'facebook'" in problems
    assert "utm_source appears twice ('Facebook' and 'fb')" in problems
    assert "utm_campain is not a UTM parameter analytics tools read" in problems
    assert "utm_term is empty" in problems and "utm_campaign is missing" in problems
    assert any("not a standard medium" in p for p in problems)
    assert check("https://shop.test/#utm_source=a&utm_medium=email&utm_campaign=b") == ["no UTM parameters"]
    assert "UTM parameters are after the # and will be ignored" in check(GOOD + "#utm_content=x")


def test_audit_groups_spellings_of_the_same_value():
    urls = [
        "https://a.test/?utm_source=facebook&utm_medium=social&utm_campaign=spring-sale",
        "https://a.test/?utm_source=Facebook&utm_medium=social&utm_campaign=spring_sale",
        "https://a.test/?utm_source=face-book&utm_medium=social&utm_campaign=springsale",
        "https://a.test/?utm_source=google&utm_medium=cpc&utm_campaign=brand",
    ]
    findings = audit(urls)
    assert findings == [
        "utm_campaign: spring-sale, spring_sale, springsale look like one value written 3 ways",
        "utm_source: Facebook, face-book, facebook look like one value written 3 ways",
    ]
    assert audit(urls[-1:]) == []


def test_links_are_found_in_any_text():
    html = f'<a href="{GOOD}">Sale</a> and (https://shop.test/about). Again: {GOOD}'
    assert links_in(html) == [GOOD, "https://shop.test/about"]


def test_cli_build(capsys):
    assert utmkit.main(["build", "shop.test/sale", "-s", "Newsletter", "-m", "Email", "-c", "Spring Sale"]) == 0
    assert capsys.readouterr().out.strip() == GOOD
    assert utmkit.main(["build", "shop.test", "-s", "a", "-m", "Banner", "-c", "b"]) == 0
    assert "not a standard medium" in capsys.readouterr().err
    assert utmkit.main(["build", "ftp://x", "-s", "a", "-m", "email", "-c", "b"]) == 2


def test_cli_check_reads_files_and_sets_the_exit_code(tmp_path, capsys):
    page = tmp_path / "newsletter.html"
    page.write_text(f'<a href="{GOOD}">ok</a> <a href="https://shop.test/x?utm_source=News_Letter&utm_medium=email&utm_campaign=c">bad</a> <a href="https://shop.test/plain">plain</a>')
    assert utmkit.main(["check", GOOD]) == 0
    capsys.readouterr()
    assert utmkit.main(["check", str(page), "--only-tagged"]) == 1
    out, err = capsys.readouterr()
    assert "utm_source='News_Letter' should be 'news-letter'" in out and "shop.test/plain" not in out
    assert "3 links checked, 1 with problems" in err
    assert utmkit.main(["check", str(tmp_path / "missing.html")]) == 2
