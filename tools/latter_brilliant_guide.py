"""Assemble the two printable guides and the offline interactive page for R0.9.4."""
import argparse
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "docs/controls"
NAME = "DS2-R0.9.4-Latter-Brilliant"
LANGS = ("zh-Hans", "en")


def illustration(lang):
    svg = (ART / f"latter-brilliant.{lang}.svg").read_text(encoding="utf-8")
    node = ET.fromstring(svg)
    if node.get("viewBox") != "0 0 1120 1824" or svg.count('id="corner-key"') != 1:
        raise ValueError("Unexpected illustration dimensions or controls")
    if "Latter_Brilliant compat" not in svg or "R0.9.4" not in svg:
        raise ValueError("Unexpected preset or version")
    return svg.strip()


def offline_page():
    page = (ART / "latter-brilliant.template.html").read_text(encoding="utf-8")
    for lang, marker in zip(LANGS, ("<!--ZH_ART-->", "<!--EN_ART-->")):
        if page.count(marker) != 1:
            raise ValueError("Missing inline illustration slot")
        page = page.replace(marker, illustration(lang))
    return page.encode("utf-8")


def render(directory):
    from playwright.sync_api import sync_playwright

    directory.mkdir(exist_ok=True, parents=True)
    (directory / f"{NAME}.html").write_bytes(offline_page())
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1120, "height": 1824})
        for lang in LANGS:
            page.set_content("<style>html,body{background:#060f17;margin:0}svg{display:block}</style>"
                             + illustration(lang))
            page.evaluate("document.fonts.ready")
            page.screenshot(path=str(directory / f"{NAME}.{lang}.png"))
        browser.close()


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("directory", type=Path, help="Output directory for the HTML and localized PNGs")
    render(cli.parse_args().directory)
