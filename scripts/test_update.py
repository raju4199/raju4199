import re
import unittest
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import date

from update import DAY, ROOT, activity, posts, replace_section


class ProfileTest(unittest.TestCase):
    def test_calendar(self):
        # Cover each possible start weekday and a leap day.
        for offset in range(7):
            days = {date(2024, 1, 1) + (n + offset) * DAY: 0 for n in range(365)}
            body, desktop, mobile = activity(days, 0, Counter())
            self.assertIn("Streak (days) 0", body)
            self.assertIn("Best (days) 0", body)
            for svg in desktop, mobile:
                cells = [r for r in ET.fromstring(svg).iter() if r.get("rx") == "3"]
                self.assertEqual(len(cells), 365)
                self.assertEqual(len({(c.get("x"), c.get("y")) for c in cells}), 365)

            for i in [0, 1, 2, 363, 364]:
                days[list(days)[i]] = 2
            body, _, _ = activity(days, 9, Counter({"C++": 2}))
            for value in ("Streak (days) 2", "Best (days) 3", "C++ (2)", "Contributions 10"):
                self.assertIn(value, body)

    def test_feed(self):
        item = """<item><title>Foo &amp; &lt;bar&gt;</title>
            <link>https://raju4199.github.io/blog/test/</link>
            <pubDate>Wed, 07 Oct 2026 09:00:00 GMT</pubDate></item>"""
        xml = f"<rss><channel>{item}{item}</channel></rss>"
        self.assertEqual(posts(xml).count("Foo &amp; &lt;bar&gt;"), 1)
        for bad in ("<rss/>", "<bad", xml.replace("raju4199.github.io", "example.org")):
            with self.assertRaises((ValueError, ET.ParseError)):
                posts(bad)

    def test_readme(self):
        text = (ROOT / "README.md").read_text(encoding="utf-8")
        for name in ("posts", "activity"):
            body = text.split(f"<!-- {name}:start -->")[1].split(f"<!-- {name}:end -->")[0]
            self.assertEqual(replace_section(text, name, body.strip()), text)
            with self.assertRaises(ValueError):
                replace_section(text + text, name, body)
        for path in re.findall(r"assets/[\w/-]+\.svg", text):
            ET.parse(ROOT / path)


if __name__ == "__main__":
    unittest.main()
