"""Static contract for self-contained account UI and its mirrored release files."""
import re
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids={}
        self.sources=[]
        self.duplicates=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if "id" in a:
            if a["id"] in self.ids:
                self.duplicates.append(a["id"])
            self.ids[a["id"]]=a
        if tag in ("script","link","img"):
            value=a.get("src") or a.get("href")
            if value:self.sources.append(value)

class UIContractTests(unittest.TestCase):
    def setUp(self):
        self.html=(ROOT/"step11/index.html").read_text(encoding="utf8")
        self.js=(ROOT/"step11/ui.js").read_text(encoding="utf8")
        self.css=(ROOT/"step11/theme.css").read_text(encoding="utf8")
        self.page=Page();self.page.feed(self.html)

    def test_unique_ids_and_static_bindings(self):
        self.assertFalse(self.page.duplicates)
        self.assertFalse(set(re.findall(r"\$\('([^']+)'\)",self.js))-self.page.ids.keys())

    def test_accessible_tabs(self):
        ids=self.page.ids
        for tab in ["Cart","Activity","Analytics","Decision"]:
            button,panel=ids["tab"+tab],ids["panel"+tab]
            self.assertEqual(button["role"],"tab")
            self.assertEqual(button["aria-controls"],"panel"+tab)
            self.assertEqual(panel["aria-labelledby"],"tab"+tab)
            self.assertEqual(panel["role"],"tabpanel")
            self.assertEqual("hidden" in panel,tab!="Cart")
        self.assertEqual(ids["themeToggle"]["aria-pressed"],"false")

    def test_local_assets_and_responsive_contract(self):
        self.assertEqual(set(self.page.sources),{"/account-theme.css","/account-ui.js","/account-voice.js"})
        for marker in ['max-width:850px','max-width:480px','prefers-reduced-motion','data-theme="dark"',':focus-visible']:
            self.assertIn(marker,self.css)

    def test_account_guidance_accessibility(self):
        ids=self.page.ids
        self.assertEqual(ids["username"]["aria-describedby"],"usernameHelp")
        self.assertEqual(ids["password"]["aria-describedby"],"passwordHelp")
        self.assertEqual(ids["showPassword"]["aria-pressed"],"false")
        self.assertEqual(ids["accountError"]["role"],"alert")
        self.assertEqual(ids["accountProgress"]["role"],"status")

    def test_mirrored_release(self):
        for filename in ("index.html","ui.js","theme.css"):
            self.assertEqual((ROOT/"step11"/filename).read_bytes(),(ROOT/"step12"/filename).read_bytes())
