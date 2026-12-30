import tempfile
import unittest
from pathlib import Path
from app import app, db


class Desk(unittest.TestCase):
    def setUp(self):
        from unittest.mock import patch
        from werkzeug.security import generate_password_hash

        if hasattr(__import__("app"), "generate_password_hash"):
            hasher = patch(
                "app.generate_password_hash",
                side_effect=lambda value: generate_password_hash(
                    value, method="pbkdf2:sha256:1000"
                ),
            )
            hasher.start()
            self.addCleanup(hasher.stop)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        app.config.update(TESTING=True, DATABASE=Path(folder.name) / "test.db")
        self.client = app.test_client()

    def test_ready(self):
        self.assertTrue(self.client.get("/health").json["ready"])

    def test_home(self):
        self.assertIn(b"BenchDesk", self.client.get("/").data)

    def post(self, path, **fields):
        self.client.get("/")
        with self.client.session_transaction() as state:
            fields["csrf"] = state["csrf"]
        return self.client.post(path, data=fields, follow_redirects=True)

    def user(self, name="alex", staff=False):
        from app import create_user

        with app.app_context():
            create_user(name, "test-pass-123", staff)
        return self.post("/login", name=name, password="test-pass-123")

    def test_csrf(self):
        self.assertEqual(self.client.post("/login").status_code, 400)

    def test_member(self):
        fields = dict(name="alex", password="test-pass-123", staff="1")
        self.post("/register", **fields)
        self.assertIn(b"taken", self.post("/register", **fields).data)
        self.assertIn(b"Member", self.post("/login", **fields).data)
        self.assertIn(b"Sign in", self.post("/logout").data)

    def test_bad_password(self):
        self.user()
        self.post("/logout")
        self.assertIn(
            b"Invalid", self.post("/login", name="alex", password="wrong").data
        )

    def asset(self, tag="CAM-01", title="Camera"):
        return self.post("/assets", tag=tag, title=title, category="Media")

    def setup_asset(self):
        self.user(staff=True)
        self.asset()

    def test_staff_only(self):
        self.user()
        self.assertEqual(self.asset().status_code, 403)

    def test_tags(self):
        self.setup_asset()
        self.assertIn(b"already", self.asset("cam-01").data)
        self.assertIn(b"Check the asset", self.asset("bad tag").data)
        self.assertIn(b"&lt;b&gt;", self.asset("CAM-02", "<b>").data)

    def checkout(self):
        self.setup_asset()
        return self.post("/borrow/1")

    def test_exclusive(self):
        self.assertIn(b"On loan", self.checkout().data)
        self.assertIn(b"unavailable", self.post("/borrow/1").data)
        self.assertIn(b"unavailable", self.post("/borrow/999").data)

    def test_private_loans(self):
        self.checkout()
        page = self.user("sara").data
        self.assertNotIn(b"alex", page)
        self.assertIn(b"No active loans", page)

    def test_return(self):
        self.checkout()
        self.assertIn(b"Return recorded", self.post("/receive/1").data)
        self.assertIn(b"No open loan", self.post("/receive/1").data)
        self.assertIn(b"Checked out", self.post("/borrow/1").data)

    def test_false_return(self):
        self.checkout()
        self.user("mira")
        self.assertEqual(self.post("/receive/1").status_code, 403)

    def test_search(self):
        self.setup_asset()
        self.assertIn(b"Camera", self.client.get("/?q=cam-0&category=Media").data)
        self.asset("STR-01", "Stra\u00dfe Lens")
        self.assertIn("Stra\u00dfe Lens".encode(), self.client.get("/?q=STRASSE").data)
        for query in ["q=%25", "category=Books", "q=tripod"]:
            self.assertIn(b"No equipment", self.client.get("/?" + query).data)

    def test_available(self):
        self.checkout()
        self.assertIn(b"No equipment", self.client.get("/?free=1").data)

    def test_catalog_sort_reverse_alphabetical(self):
        import re

        def catalog_items(query=""):
            html = self.client.get("/" + query).text
            return re.findall(
                r"<small>[^<]+ / ([^<]+)</small>.*?<h3>([^<]+)</h3>",
                html,
                re.DOTALL,
            )

        self.user(staff=True)
        self.asset("CAM-02", "Camera")
        self.asset("TRP-01", "Tripod")
        self.asset("CAM-01", "Camera")
        self.asset("AMP-01", "Amplifier")

        expected_default = [
            ("AMP-01", "Amplifier"),
            ("CAM-01", "Camera"),
            ("CAM-02", "Camera"),
            ("TRP-01", "Tripod"),
        ]
        self.assertEqual(catalog_items(), expected_default)
        self.assertEqual(
            catalog_items("?sort=title;DROP%20TABLE%20assets--"), expected_default
        )

        desc_html = self.client.get("/?sort=title_desc").text
        self.assertIn('value="title_desc" selected', desc_html)
        self.assertEqual(
            catalog_items("?sort=title_desc"),
            [
                ("TRP-01", "Tripod"),
                ("CAM-01", "Camera"),
                ("CAM-02", "Camera"),
                ("AMP-01", "Amplifier"),
            ],
        )

    def test_catalog_sort_with_filters(self):
        import re

        def catalog_items(query):
            html = self.client.get("/" + query).text
            return re.findall(
                r"<small>[^<]+ / ([^<]+)</small>.*?<h3>([^<]+)</h3>",
                html,
                re.DOTALL,
            )

        self.user(staff=True)
        self.post("/assets", tag="M-01", title="Meter", category="Lab")
        self.post("/assets", tag="S-01", title="Scope", category="Lab")
        self.post("/assets", tag="T-01", title="Tripod", category="Media")
        self.post("/assets", tag="Z-01", title="Zapper", category="Lab")
        self.post("/assets", tag="L-01", title="Lamp", category="Lab")

        self.post("/location/1", room="Lab A")
        self.post("/location/2", room="Lab A")
        self.post("/location/3", room="Lab A")
        self.post("/location/4", room="Lab B")
        self.post("/location/5", room="Lab A")

        # Borrow Lamp (asset 5) so it is unavailable and can be watched.
        self.post("/borrow/5")
        self.post("/watch/5", action="start")
        # Save Meter (asset 1) and Scope (asset 2).
        self.post("/favorites/1", action="save")
        self.post("/favorites/2", action="save")

        # Category + room + available only + sort Z-A
        self.assertEqual(
            catalog_items("?category=Lab&room=Lab+A&free=1&sort=title_desc"),
            [("S-01", "Scope"), ("M-01", "Meter")],
        )
        # Search query + sort Z-A
        self.assertEqual(
            catalog_items("?q=e&category=Lab&room=Lab+A&sort=title_desc"),
            [("S-01", "Scope"), ("M-01", "Meter")],
        )
        # Saved only + sort Z-A
        self.assertEqual(
            catalog_items("?saved=1&sort=title_desc"),
            [("S-01", "Scope"), ("M-01", "Meter")],
        )
        # Watching + sort Z-A
        self.assertEqual(
            catalog_items("?watching=1&sort=title_desc"),
            [("L-01", "Lamp")],
        )

    def test_copy_tag_controls(self):
        self.user(staff=True)
        self.asset("CAM-01", "Camera")
        self.asset("TRP-02", "Tripod")

        response = self.client.get("/?sort=title_desc")
        html = response.text

        # External CSP-compliant script is linked and served.
        self.assertIn('<script src="/static/copy-tag.js" defer></script>', html)
        self.assertNotIn("onclick=", html)
        with self.client.get("/static/copy-tag.js") as script:
            self.assertEqual(script.status_code, 200)
            self.assertIn("clipboard", script.text)

        # Each equipment row has its own Copy button and accessible feedback slot.
        for tag in ("CAM-01", "TRP-02"):
            self.assertIn(
                f'<button type="button" class="link copy-tag" data-tag="{tag}" '
                f'aria-label="Copy equipment tag {tag}">Copy</button>',
                html,
            )
        self.assertEqual(
            html.count('<span class="copy-feedback" role="status" aria-live="polite" hidden></span>'),
            2,
        )
        # Filtered/sorted catalog preserves Copy controls.
        self.assertLess(html.index('data-tag="TRP-02"'), html.index('data-tag="CAM-01"'))
        filtered = self.client.get("/?q=CAM-01").text
        self.assertIn('data-tag="CAM-01"', filtered)
        self.assertNotIn('data-tag="TRP-02"', filtered)

    def test_copy_location_controls(self):
        self.user(staff=True)
        self.asset("CAM-01", "Camera")
        self.asset("TRP-02", "Tripod")
        self.asset("MIC-03", "Microphone")
        self.post("/location/1", room="Lab A", shelf="Shelf 2")
        self.post("/location/2", room="Lab B & C", shelf='Bin "1"')

        html = self.client.get("/?sort=title_desc").text

        # CSP-compliant external script serves location copy handler.
        self.assertIn('<script src="/static/copy-tag.js" defer></script>', html)
        self.assertNotIn("onclick=", html)
        with self.client.get("/static/copy-tag.js") as script:
            self.assertEqual(script.status_code, 200)
            self.assertIn("copyEquipmentLocation", script.text)

        # Room + shelf item copies exact displayed location.
        self.assertIn("<p>Lab A · Shelf 2</p>", html)
        self.assertIn(
            '<button type="button" class="link copy-location" '
            'data-location="Lab A · Shelf 2" '
            'aria-label="Copy location Lab A · Shelf 2 for CAM-01">Copy Location</button>',
            html,
        )
        # Special characters in room/shelf are safely escaped.
        self.assertIn(
            'data-location="Lab B &amp; C · Bin &#34;1&#34;"',
            html,
        )
        # Item without a location does not render a Copy Location button.
        self.assertEqual(html.count("copy-location"), 2)
        self.assertNotIn("for MIC-03", html)

        # Room-only location omits the shelf separator.
        self.post("/location/3", room="Studio 1", shelf="")
        room_only_html = self.client.get("/?q=MIC-03").text
        self.assertIn("<p>Studio 1</p>", room_only_html)
        self.assertIn(
            'data-location="Studio 1" '
            'aria-label="Copy location Studio 1 for MIC-03"',
            room_only_html,
        )
        self.assertNotIn("Studio 1 ·", room_only_html)

        # Existing room filter and reverse sort preserve copy-location controls.
        self.assertLess(
            html.index('data-tag="TRP-02"'), html.index('data-tag="CAM-01"')
        )
        filtered = self.client.get("/?room=Lab+A").text
        self.assertIn('data-location="Lab A · Shelf 2"', filtered)
        self.assertNotIn('data-tag="TRP-02"', filtered)

    def test_clear_catalog_filters(self):
        import re

        def catalog_items(html):
            return re.findall(
                r"<small>[^<]+ / ([^<]+)</small>.*?<h3>([^<]+)</h3>",
                html,
                re.DOTALL,
            )

        self.user(staff=True)
        self.post("/assets", tag="Z-01", title="Zapper", category="Media")
        self.post("/assets", tag="M-01", title="Meter", category="Lab")
        self.post("/assets", tag="L-01", title="Lamp", category="Lab")
        self.post("/assets", tag="S-01", title="Scope", category="Lab")
        self.post("/location/2", room="Lab A")
        self.post("/location/3", room="Lab A")
        self.post("/location/4", room="Lab A")
        self.post("/borrow/3")
        self.post("/watch/3", action="start")
        self.post("/favorites/2", action="save")
        self.post("/favorites/4", action="save")

        # Apply all 7 supported catalog query parameters at once.
        filtered_url = (
            "/?q=e&category=Lab&room=Lab+A&free=1&saved=1&watching=1&sort=title_desc"
        )
        filtered_html = self.client.get(filtered_url).text
        self.assertEqual(catalog_items(filtered_html), [])
        self.assertIn('value="e"', filtered_html)
        self.assertIn('value="Lab A"', filtered_html)
        self.assertIn('value="title_desc" selected', filtered_html)

        # Extract the Clear Filters link from the catalog form.
        match = re.search(
            r'<a href="([^"]+)" class="clear-filters" '
            r'aria-label="Clear all catalog filters">Clear Filters</a>',
            filtered_html,
        )
        self.assertIsNotNone(match)
        clear_href = match.group(1)
        self.assertEqual(clear_href, "/")
        self.assertNotIn("?", clear_href)

        # Following the link resets all filters and restores default A-Z ordering.
        cleared_html = self.client.get(clear_href).text
        self.assertEqual(
            catalog_items(cleared_html),
            [
                ("L-01", "Lamp"),
                ("M-01", "Meter"),
                ("S-01", "Scope"),
                ("Z-01", "Zapper"),
            ],
        )
        self.assertIn('<input name="q" placeholder="Name or tag" value="">', cleared_html)
        self.assertIn('<input name="room" value="" placeholder="Lab A">', cleared_html)
        self.assertNotIn("<option selected>", cleared_html)
        self.assertNotIn('value="title_desc" selected', cleared_html)
        for param in ("free", "saved", "watching"):
            self.assertRegex(
                cleared_html,
                rf'<input type="checkbox" name="{param}" value="1"\s*>',
            )

        # Default catalog pages remain unaffected on other routes.
        self.assertIn(
            '<a href="/repairs" class="clear-filters" aria-label="Clear repair history filters">Clear Filters</a>',
            self.client.get("/repairs").text,
        )
        self.assertIn('<a href="/kits">Clear</a>', self.client.get("/kits").text)

    def test_catalog_sort_category_alphabetical(self):
        import re

        def catalog_items(query=""):
            html = self.client.get("/" + query).text
            return re.findall(
                r"<small>([^<]+) / ([^<]+)</small>.*?<h3>([^<]+)</h3>",
                html,
                re.DOTALL,
            )

        self.user(staff=True)
        self.post("/assets", tag="M-02", title="Tripod", category="Media")
        self.post("/assets", tag="A-02", title="Mic", category="Audio")
        self.post("/assets", tag="L-01", title="Scope", category="Lab")
        self.post("/assets", tag="A-01", title="Mic", category="Audio")
        self.post("/assets", tag="A-03", title="Amplifier", category="Audio")
        self.post("/assets", tag="M-01", title="Camera", category="Media")

        # Default ordering remains title ASC, tag ASC.
        expected_default = [
            ("Audio", "A-03", "Amplifier"),
            ("Media", "M-01", "Camera"),
            ("Audio", "A-01", "Mic"),
            ("Audio", "A-02", "Mic"),
            ("Lab", "L-01", "Scope"),
            ("Media", "M-02", "Tripod"),
        ]
        self.assertEqual(catalog_items(), expected_default)
        self.assertEqual(
            catalog_items("?sort=category;DROP%20TABLE%20assets--"), expected_default
        )

        # Existing Z-A sorting remains intact.
        self.assertEqual(
            catalog_items("?sort=title_desc"),
            [
                ("Media", "M-02", "Tripod"),
                ("Lab", "L-01", "Scope"),
                ("Audio", "A-01", "Mic"),
                ("Audio", "A-02", "Mic"),
                ("Media", "M-01", "Camera"),
                ("Audio", "A-03", "Amplifier"),
            ],
        )

        # Category: A-Z sorts by category ASC, title ASC, tag ASC.
        cat_html = self.client.get("/?sort=category_asc").text
        self.assertIn('value="category_asc" selected', cat_html)
        self.assertEqual(
            catalog_items("?sort=category_asc"),
            [
                ("Audio", "A-03", "Amplifier"),
                ("Audio", "A-01", "Mic"),
                ("Audio", "A-02", "Mic"),
                ("Lab", "L-01", "Scope"),
                ("Media", "M-01", "Camera"),
                ("Media", "M-02", "Tripod"),
            ],
        )

        # Combine Category: A-Z with room, availability, search, saved, watching, and category filters.
        self.post("/location/1", room="Lab A")
        self.post("/location/2", room="Lab A")
        self.post("/location/3", room="Lab A")
        self.post("/location/4", room="Lab A")
        self.post("/location/5", room="Lab B")
        self.post("/location/6", room="Lab A")
        self.post("/borrow/3")  # L-01 Scope
        self.post("/watch/3", action="start")
        self.post("/favorites/2", action="save")  # A-02 Mic
        self.post("/favorites/6", action="save")  # M-01 Camera

        self.assertEqual(
            catalog_items("?room=Lab+A&free=1&sort=category_asc"),
            [
                ("Audio", "A-01", "Mic"),
                ("Audio", "A-02", "Mic"),
                ("Media", "M-01", "Camera"),
                ("Media", "M-02", "Tripod"),
            ],
        )
        self.assertEqual(
            catalog_items("?q=c&room=Lab+A&free=1&sort=category_asc"),
            [
                ("Audio", "A-01", "Mic"),
                ("Audio", "A-02", "Mic"),
                ("Media", "M-01", "Camera"),
            ],
        )
        self.assertEqual(
            catalog_items("?saved=1&sort=category_asc"),
            [
                ("Audio", "A-02", "Mic"),
                ("Media", "M-01", "Camera"),
            ],
        )
        self.assertEqual(
            catalog_items("?watching=1&sort=category_asc"),
            [("Lab", "L-01", "Scope")],
        )
        self.assertEqual(
            catalog_items("?category=Audio&sort=category_asc"),
            [
                ("Audio", "A-03", "Amplifier"),
                ("Audio", "A-01", "Mic"),
                ("Audio", "A-02", "Mic"),
            ],
        )

        # Clear Filters link resets category_asc back to default ordering.
        self.assertIn(
            'class="clear-filters" aria-label="Clear all catalog filters">Clear Filters</a>',
            cat_html,
        )
        cleared_html = self.client.get("/").text
        self.assertNotIn('value="category_asc" selected', cleared_html)
        self.assertEqual(catalog_items(), expected_default)

    def test_catalog_on_loan_filter(self):
        import re

        def catalog_items(query=""):
            html = self.client.get("/" + query).text
            return re.findall(
                r"<small>([^<]+) / ([^<]+)</small>.*?<h3>([^<]+)</h3>",
                html,
                re.DOTALL,
            )

        self.user(staff=True)
        self.post("/assets", tag="M-01", title="Meter", category="Lab")
        self.post("/assets", tag="S-01", title="Scope", category="Lab")
        self.post("/assets", tag="T-01", title="Tripod", category="Media")
        self.post("/assets", tag="R-01", title="Rig", category="Media")
        self.post("/assets", tag="C-01", title="Cable", category="Media")
        self.post("/location/1", room="Lab A")
        self.post("/location/2", room="Lab A")
        self.post("/location/3", room="Lab B")
        self.post("/location/4", room="Lab A")

        # Borrow & return Meter twice so multiple historical loan records exist, then borrow again.
        self.post("/borrow/1")
        self.post("/receive/1")
        self.post("/borrow/1")
        self.post("/receive/2")
        self.post("/borrow/1")  # active loan 3 on M-01 Meter

        # Borrow & return Scope (returned loan should NOT show as on loan).
        self.post("/borrow/2")
        self.post("/receive/4")

        # Active loan on Tripod.
        self.post("/borrow/3")

        # Repair hold on Rig (should NOT show as on loan).
        self.post("/repair/4", reason="Broken clamp")

        # Simulate a cancelled/removed loan record on Cable (no unreturned row remains).
        self.post("/borrow/5")
        with app.app_context(), db():
            db().execute("DELETE FROM loans WHERE asset=5")

        on_loan_html = self.client.get("/?on_loan=1").text
        self.assertRegex(
            on_loan_html,
            r'<input type="checkbox" name="on_loan" value="1"\s*checked\s*>',
        )
        # Only Meter (once, despite 3 loan rows) and Tripod appear.
        self.assertEqual(
            catalog_items("?on_loan=1"),
            [
                ("Lab", "M-01", "Meter"),
                ("Media", "T-01", "Tripod"),
            ],
        )

        # Sorting works with on_loan=1.
        self.assertEqual(
            catalog_items("?on_loan=1&sort=title_desc"),
            [
                ("Media", "T-01", "Tripod"),
                ("Lab", "M-01", "Meter"),
            ],
        )
        self.assertEqual(
            catalog_items("?on_loan=1&sort=category_asc"),
            [
                ("Lab", "M-01", "Meter"),
                ("Media", "T-01", "Tripod"),
            ],
        )

        # Combine with q, category, room, saved, watching, and mutually exclusive free=1.
        self.post("/favorites/1", action="save")
        self.post("/watch/1", action="start")
        self.assertEqual(
            catalog_items("?on_loan=1&q=met&category=Lab&room=Lab+A&saved=1&watching=1"),
            [("Lab", "M-01", "Meter")],
        )
        self.assertEqual(catalog_items("?on_loan=1&free=1"), [])

        # Clear Filters resets on_loan=1 back to unchecked and shows all equipment.
        match = re.search(
            r'<a href="([^"]+)" class="clear-filters" '
            r'aria-label="Clear all catalog filters">Clear Filters</a>',
            on_loan_html,
        )
        self.assertIsNotNone(match)
        cleared_html = self.client.get(match.group(1)).text
        self.assertRegex(
            cleared_html,
            r'<input type="checkbox" name="on_loan" value="1"\s*>',
        )
        self.assertEqual(len(catalog_items()), 5)

        # Regular member sees on-loan status without leaking borrower identity.
        self.user("nina")
        member_html = self.client.get("/?on_loan=1").text
        self.assertEqual(
            catalog_items("?on_loan=1"),
            [
                ("Lab", "M-01", "Meter"),
                ("Media", "T-01", "Tripod"),
            ],
        )
        self.assertNotIn("alex", member_html)

    def test_catalog_missing_location_filter(self):
        import re

        def catalog_items(query=""):
            html = self.client.get("/" + query).text
            return re.findall(
                r"<small>([^<]+) / ([^<]+)</small>.*?<h3>([^<]+)</h3>",
                html,
                re.DOTALL,
            )

        self.user(staff=True)
        self.post("/assets", tag="N-01", title="No Room", category="Lab")
        self.post("/assets", tag="S-01", title="Spaces Room", category="Lab")
        self.post("/assets", tag="T-01", title="Tab Room", category="Media")
        self.post("/assets", tag="P-01", title="Populated", category="Lab")
        self.post("/assets", tag="R-01", title="Room Only", category="Media")

        # Insert whitespace-only rooms directly to bypass form .strip().
        with app.app_context(), db():
            db().execute(
                "INSERT INTO locations(asset,room,shelf) VALUES(2,'   ','A1')"
            )
            db().execute(
                "INSERT INTO locations(asset,room,shelf) VALUES(3,'\t\n\r ','B2')"
            )
        self.post("/location/4", room="Lab A", shelf="Shelf 1")
        self.post("/location/5", room="Lab B", shelf="")

        missing_html = self.client.get("/?missing_location=1").text
        self.assertRegex(
            missing_html,
            r'<input type="checkbox" name="missing_location" value="1"\s*checked\s*>',
        )
        # Missing row, spaces-only room, and tabs/newlines-only room appear once each.
        self.assertEqual(
            catalog_items("?missing_location=1"),
            [
                ("Lab", "N-01", "No Room"),
                ("Lab", "S-01", "Spaces Room"),
                ("Media", "T-01", "Tab Room"),
            ],
        )

        # Sorting works with missing_location=1.
        self.assertEqual(
            catalog_items("?missing_location=1&sort=title_desc"),
            [
                ("Media", "T-01", "Tab Room"),
                ("Lab", "S-01", "Spaces Room"),
                ("Lab", "N-01", "No Room"),
            ],
        )
        self.assertEqual(
            catalog_items("?missing_location=1&sort=category_asc"),
            [
                ("Lab", "N-01", "No Room"),
                ("Lab", "S-01", "Spaces Room"),
                ("Media", "T-01", "Tab Room"),
            ],
        )

        # Combine with q, category, on_loan, free, saved, watching, and room.
        self.post("/borrow/1")  # N-01 on loan
        self.post("/favorites/1", action="save")
        self.post("/watch/1", action="start")
        self.assertEqual(
            catalog_items(
                "?missing_location=1&q=no&category=Lab&on_loan=1&saved=1&watching=1"
            ),
            [("Lab", "N-01", "No Room")],
        )
        self.assertEqual(
            catalog_items("?missing_location=1&free=1"),
            [
                ("Lab", "S-01", "Spaces Room"),
                ("Media", "T-01", "Tab Room"),
            ],
        )
        self.assertEqual(catalog_items("?missing_location=1&room=Lab+A"), [])

        # Clear Filters resets missing_location=1 and restores all 5 items.
        match = re.search(
            r'<a href="([^"]+)" class="clear-filters" '
            r'aria-label="Clear all catalog filters">Clear Filters</a>',
            missing_html,
        )
        self.assertIsNotNone(match)
        cleared_html = self.client.get(match.group(1)).text
        self.assertRegex(
            cleared_html,
            r'<input type="checkbox" name="missing_location" value="1"\s*>',
        )
        self.assertEqual(len(catalog_items()), 5)

    def test_overdue_only_loan_filter(self):
        import re
        from datetime import date, timedelta

        def loan_tags(html):
            # Extract tags rendered inside the active loans rows (<strong>Title · TAG</strong>).
            return re.findall(
                r'<div class="panel row"><strong>[^<]+ · ([^<]+)</strong>', html
            )

        today = date.today()
        d = lambda offset: (today + timedelta(days=offset)).isoformat()

        self.user(staff=True)  # alex (id=1)
        from app import create_user

        with app.app_context():
            create_user("nina", "test-pass-123", False)  # id=2
            create_user("sara", "test-pass-123", False)  # id=3

        self.post("/assets", tag="OV-01", title="Past Due", category="Lab")
        self.post("/assets", tag="OV-02", title="Yesterday", category="Lab")
        self.post("/assets", tag="TD-01", title="Today Loan", category="Lab")
        self.post("/assets", tag="TM-01", title="Tomorrow Loan", category="Lab")
        self.post("/assets", tag="FT-01", title="Future Loan", category="Media")
        self.post("/assets", tag="RT-01", title="Returned Late", category="Lab")

        with app.app_context(), db():
            # alex has OV-01 (overdue), TD-01 (due today), TM-01 (due tomorrow), RT-01 (returned)
            # nina has OV-02 (overdue), FT-01 (future)
            rows = [
                (1, 1, d(-9), d(-2), None),
                (2, 2, d(-8), d(-1), None),
                (3, 1, d(-7), d(0), None),
                (4, 1, d(-6), d(1), None),
                (5, 2, d(-2), d(5), None),
                (6, 1, d(-17), d(-10), d(-3)),
            ]
            db().executemany(
                "INSERT INTO loans(asset,borrower,issued,due,returned) VALUES(?,?,?,?,?)",
                rows,
            )

        # Default staff view shows all 5 active loans (returned excluded).
        all_html = self.client.get("/").text
        self.assertEqual(
            loan_tags(all_html), ["OV-01", "OV-02", "TD-01", "TM-01", "FT-01"]
        )

        # Overdue Only shows only OV-01 and OV-02 while preserving full counts.
        overdue_html = self.client.get("/?overdue_only=1").text
        self.assertEqual(loan_tags(overdue_html), ["OV-01", "OV-02"])
        self.assertIn("All active loans · 2 overdue of 5", overdue_html)
        self.assertRegex(
            overdue_html,
            r'<input type="checkbox" name="overdue_only" value="1"\s*checked\s*>',
        )
        self.assertIn("<small>OVERDUE</small><h2>2</h2>", overdue_html)
        self.assertIn("<small>DUE TODAY</small><h2>1</h2>", overdue_html)
        self.assertIn("<small>DUE TOMORROW</small><h2>1</h2>", overdue_html)
        self.assertIn(
            '<a href="/" class="clear-filters" aria-label="Reset loan filters">Show all loans</a>',
            overdue_html,
        )

        # Combining Overdue Only with catalog filters/sorting preserves both directions.
        combined_html = self.client.get(
            "/?overdue_only=1&q=OV&category=Lab&sort=title_desc"
        ).text
        self.assertEqual(loan_tags(combined_html), ["OV-01", "OV-02"])
        self.assertIn('<input type="hidden" name="overdue_only" value="1">', combined_html)
        self.assertIn('<input type="hidden" name="q" value="OV">', combined_html)
        self.assertIn('<input type="hidden" name="category" value="Lab">', combined_html)
        self.assertIn(
            '<input type="hidden" name="sort" value="title_desc">', combined_html
        )
        match = re.search(
            r'<a href="([^"]+)" class="clear-filters" aria-label="Reset loan filters">Show all loans</a>',
            combined_html,
        )
        self.assertIsNotNone(match)
        reset_href = match.group(1).replace("&amp;", "&")
        self.assertNotIn("overdue_only", reset_href)
        self.assertIn("q=OV", reset_href)
        self.assertIn("category=Lab", reset_href)
        self.assertIn("sort=title_desc", reset_href)
        reset_html = self.client.get(reset_href).text
        self.assertEqual(
            loan_tags(reset_html), ["OV-01", "OV-02", "TD-01", "TM-01", "FT-01"]
        )
        self.assertIn('value="OV"', reset_html)
        self.assertIn('value="title_desc" selected', reset_html)

        # Member permissions and borrowing limit remain accurate.
        self.post("/login", name="nina", password="test-pass-123")
        nina_html = self.client.get("/?overdue_only=1").text
        self.assertEqual(loan_tags(nina_html), ["OV-02"])
        self.assertNotIn("alex", nina_html)
        self.assertIn("My loans · 1 overdue of 2", nina_html)
        self.assertIn("Your borrowing limit · 2 of 3 in use.", nina_html)

        # Empty state when user has no overdue loans.
        self.post("/login", name="sara", password="test-pass-123")
        sara_html = self.client.get("/?overdue_only=1").text
        self.assertEqual(loan_tags(sara_html), [])
        self.assertIn("No overdue loans.", sara_html)

    def test_due_today_loan_filter(self):
        import re
        from datetime import date, timedelta

        def loan_tags(html):
            return re.findall(
                r'<div class="panel row"><strong>[^<]+ · ([^<]+)</strong>', html
            )

        today = date.today()
        d = lambda offset: (today + timedelta(days=offset)).isoformat()

        self.user(staff=True)  # alex (id=1)
        from app import create_user

        with app.app_context():
            create_user("nina", "test-pass-123", False)  # id=2
            create_user("sara", "test-pass-123", False)  # id=3

        self.post("/assets", tag="OV-01", title="Past Due", category="Lab")
        self.post("/assets", tag="TD-01", title="Today Alex", category="Lab")
        self.post("/assets", tag="TD-02", title="Today Nina", category="Media")
        self.post("/assets", tag="TM-01", title="Tomorrow Loan", category="Lab")
        self.post("/assets", tag="FT-01", title="Future Loan", category="Media")
        self.post("/assets", tag="RT-01", title="Returned Today", category="Lab")

        with app.app_context(), db():
            rows = [
                (1, 1, d(-9), d(-2), None),
                (2, 1, d(-7), d(0), None),
                (3, 2, d(-7), d(0), None),
                (4, 1, d(-6), d(1), None),
                (5, 2, d(-2), d(5), None),
                (6, 1, d(-7), d(0), d(0)),  # returned today: must not appear
            ]
            db().executemany(
                "INSERT INTO loans(asset,borrower,issued,due,returned) VALUES(?,?,?,?,?)",
                rows,
            )

        # Due Today only shows unreturned loans due on date.today().
        today_html = self.client.get("/?due_today=1").text
        self.assertEqual(loan_tags(today_html), ["TD-01", "TD-02"])
        self.assertIn("All active loans · 2 due today of 5", today_html)
        self.assertRegex(
            today_html,
            r'<input type="checkbox" name="due_today" value="1"\s*checked\s*>',
        )
        self.assertIn("<small>OVERDUE</small><h2>1</h2>", today_html)
        self.assertIn("<small>DUE TODAY</small><h2>2</h2>", today_html)
        self.assertIn("<small>DUE TOMORROW</small><h2>1</h2>", today_html)

        # Simultaneous selection shows the union (Overdue OR Due Today) ordered by due, id.
        both_html = self.client.get(
            "/?overdue_only=1&due_today=1&q=Today&sort=category_asc"
        ).text
        self.assertEqual(loan_tags(both_html), ["OV-01", "TD-01", "TD-02"])
        self.assertIn("All active loans · 3 overdue or due today of 5", both_html)
        self.assertRegex(
            both_html,
            r'<input type="checkbox" name="overdue_only" value="1"\s*checked\s*>',
        )
        self.assertRegex(
            both_html,
            r'<input type="checkbox" name="due_today" value="1"\s*checked\s*>',
        )
        self.assertIn('<input type="hidden" name="overdue_only" value="1">', both_html)
        self.assertIn('<input type="hidden" name="due_today" value="1">', both_html)
        self.assertIn('<input type="hidden" name="q" value="Today">', both_html)
        self.assertIn(
            '<input type="hidden" name="sort" value="category_asc">', both_html
        )

        # Reset link removes both loan filters while preserving catalog parameters.
        match = re.search(
            r'<a href="([^"]+)" class="clear-filters" aria-label="Reset loan filters">Show all loans</a>',
            both_html,
        )
        self.assertIsNotNone(match)
        reset_href = match.group(1).replace("&amp;", "&")
        self.assertNotIn("overdue_only", reset_href)
        self.assertNotIn("due_today", reset_href)
        self.assertIn("q=Today", reset_href)
        self.assertIn("sort=category_asc", reset_href)
        reset_html = self.client.get(reset_href).text
        self.assertEqual(
            loan_tags(reset_html), ["OV-01", "TD-01", "TD-02", "TM-01", "FT-01"]
        )
        self.assertIn('value="Today"', reset_html)
        self.assertIn('value="category_asc" selected', reset_html)

        # Member permissions and borrowing limit remain accurate.
        self.post("/login", name="nina", password="test-pass-123")
        nina_html = self.client.get("/?due_today=1").text
        self.assertEqual(loan_tags(nina_html), ["TD-02"])
        self.assertNotIn("alex", nina_html)
        self.assertIn("My loans · 1 due today of 2", nina_html)
        self.assertIn("Your borrowing limit · 2 of 3 in use.", nina_html)

        # Empty states for due-today only and combined filters.
        self.post("/login", name="sara", password="test-pass-123")
        self.assertIn("No loans due today.", self.client.get("/?due_today=1").text)
        self.assertIn(
            "No overdue or due-today loans.",
            self.client.get("/?overdue_only=1&due_today=1").text,
        )

    def test_loan_due_date_sorting(self):
        import re
        from datetime import date, timedelta

        def loan_tags(html):
            return re.findall(
                r'<div class="panel row"><strong>[^<]+ · ([^<]+)</strong>', html
            )

        today = date.today()
        d = lambda offset: (today + timedelta(days=offset)).isoformat()

        self.user(staff=True)  # alex (id=1)
        from app import create_user

        with app.app_context():
            create_user("nina", "test-pass-123", False)  # id=2

        for tag in ("L-01", "L-02", "L-03", "L-04", "L-05"):
            self.post("/assets", tag=tag, title=f"Item {tag}", category="Lab")

        # IDs 1..5: equal due dates on today (2, 3) and future (4, 5) verify ID ASC tie-breaker.
        with app.app_context(), db():
            rows = [
                (1, 1, d(-9), d(-2), None),  # overdue
                (2, 1, d(-7), d(0), None),   # due today, id 2
                (3, 2, d(-7), d(0), None),   # due today, id 3
                (4, 2, d(-3), d(5), None),   # future, id 4
                (5, 1, d(-2), d(5), None),   # future, id 5
            ]
            db().executemany(
                "INSERT INTO loans(asset,borrower,issued,due,returned) VALUES(?,?,?,?,?)",
                rows,
            )

        # Default and untrusted sort values preserve earliest-first with ID ASC tie-breaker.
        expected_asc = ["L-01", "L-02", "L-03", "L-04", "L-05"]
        default_html = self.client.get("/").text
        self.assertEqual(loan_tags(default_html), expected_asc)
        self.assertNotIn("Show all loans", default_html)
        bad_sort_html = self.client.get("/?loan_sort=due;DROP%20TABLE%20loans--").text
        self.assertEqual(loan_tags(bad_sort_html), expected_asc)
        self.assertNotIn('value="due_desc" selected', bad_sort_html)

        # Latest-first sorts due DESC with loan ID ASC tie-breaker.
        desc_html = self.client.get("/?loan_sort=due_desc").text
        self.assertEqual(
            loan_tags(desc_html), ["L-04", "L-05", "L-02", "L-03", "L-01"]
        )
        self.assertIn('value="due_desc" selected', desc_html)
        self.assertIn(
            '<a href="/" class="clear-filters" aria-label="Reset loan filters">Show all loans</a>',
            desc_html,
        )

        # Works with Overdue Only + Due Today filters and preserves catalog params.
        combined_html = self.client.get(
            "/?overdue_only=1&due_today=1&loan_sort=due_desc&q=Item&sort=title_desc"
        ).text
        self.assertEqual(loan_tags(combined_html), ["L-02", "L-03", "L-01"])
        self.assertIn('<input type="hidden" name="loan_sort" value="due_desc">', combined_html)
        self.assertIn('<input type="hidden" name="overdue_only" value="1">', combined_html)
        self.assertIn('<input type="hidden" name="due_today" value="1">', combined_html)
        self.assertIn('<input type="hidden" name="q" value="Item">', combined_html)
        self.assertIn('<input type="hidden" name="sort" value="title_desc">', combined_html)

        # Show all loans resets loan_sort and status filters while keeping catalog params.
        match = re.search(
            r'<a href="([^"]+)" class="clear-filters" aria-label="Reset loan filters">Show all loans</a>',
            combined_html,
        )
        self.assertIsNotNone(match)
        reset_href = match.group(1).replace("&amp;", "&")
        self.assertNotIn("loan_sort", reset_href)
        self.assertNotIn("overdue_only", reset_href)
        self.assertNotIn("due_today", reset_href)
        self.assertIn("q=Item", reset_href)
        self.assertIn("sort=title_desc", reset_href)
        reset_html = self.client.get(reset_href).text
        self.assertEqual(loan_tags(reset_html), expected_asc)
        self.assertIn('value="title_desc" selected', reset_html)

        # Member permissions preserved under latest-first sorting.
        self.post("/login", name="nina", password="test-pass-123")
        nina_html = self.client.get("/?loan_sort=due_desc").text
        self.assertEqual(loan_tags(nina_html), ["L-04", "L-03"])
        self.assertNotIn("alex", nina_html)

    def test_copy_loan_due_date_controls(self):
        from datetime import date, timedelta
        from flask import render_template
        from app import create_user

        today = date.today()
        d = lambda offset: (today + timedelta(days=offset)).isoformat()
        due_a = d(-1)
        due_b = d(0)

        self.user(staff=True)  # alex (id=1)
        with app.app_context():
            create_user("nina", "test-pass-123", False)  # id=2
        self.post("/assets", tag="OV-01", title="Past Item", category="Lab")
        self.post("/assets", tag="TD-01", title="Today Item", category="Lab")

        with app.app_context(), db():
            db().executemany(
                "INSERT INTO loans(asset,borrower,issued,due,returned) VALUES(?,?,?,?,?)",
                [
                    (1, 1, d(-8), due_a, None),
                    (2, 2, d(-7), due_b, None),
                ],
            )

        html = self.client.get("/?loan_sort=due_desc").text
        self.assertIn('<script src="/static/copy-tag.js" defer></script>', html)
        self.assertNotIn("onclick=", html)
        with self.client.get("/static/copy-tag.js") as script:
            self.assertEqual(script.status_code, 200)
            self.assertIn("copyLoanDueDate", script.text)

        # Each active loan has its own Copy Due Date button with exact due date and accessible label.
        for tag, due in (("OV-01", due_a), ("TD-01", due_b)):
            self.assertIn(f'<time datetime="{due}">{due}</time>', html)
            self.assertIn(
                f'<button type="button" class="link copy-due-date" '
                f'data-due-date="{due}" '
                f'aria-label="Copy due date {due} for {tag}">Copy Due Date</button>',
                html,
            )
        # Sorting order preserved.
        self.assertLess(
            html.index(f'data-due-date="{due_b}"'),
            html.index(f'data-due-date="{due_a}"'),
        )

        # Overdue Only filter keeps only OV-01's Copy Due Date button.
        filtered = self.client.get("/?overdue_only=1").text
        self.assertIn(f'data-due-date="{due_a}"', filtered)
        self.assertNotIn(f'data-due-date="{due_b}"', filtered)

        # Member permissions preserved.
        self.post("/login", name="nina", password="test-pass-123")
        nina_html = self.client.get("/").text
        self.assertIn(f'data-due-date="{due_b}"', nina_html)
        self.assertNotIn(f'data-due-date="{due_a}"', nina_html)

        # Control is omitted if a loan has no due date.
        with app.test_request_context("/"):
            from flask import g, session

            g.user = {"id": 2, "name": "nina", "staff": 0}
            session["csrf"] = "test-token"
            no_due_html = render_template(
                "home.html",
                ready=[],
                categories=[],
                loans=[
                    {
                        "id": 99,
                        "borrower": 2,
                        "title": "No Due",
                        "tag": "ND-01",
                        "due": "",
                        "status": "On schedule",
                        "renewed": None,
                        "batch": None,
                    }
                ],
                shown_loans=[
                    {
                        "id": 99,
                        "borrower": 2,
                        "title": "No Due",
                        "tag": "ND-01",
                        "due": "",
                        "status": "On schedule",
                        "renewed": None,
                        "batch": None,
                    }
                ],
                overdue_only=False,
                due_today=False,
                loan_sort="",
                reset_loans_url="/",
                assets=[],
            )
        self.assertNotIn("copy-due-date", no_due_html)
        self.assertNotIn("Copy Due Date", no_due_html)

    def test_repairs(self):
        self.setup_asset()
        self.post("/repair/1", reason="Broken lens")
        self.assertIn(b"unavailable", self.post("/borrow/1").data)
        self.assertIn(b"No equipment", self.client.get("/?free=1").data)
        self.post("/restore/1")
        self.assertIn(b"Checked out", self.post("/borrow/1").data)
        self.assertIn(b"Cannot place", self.post("/repair/1", reason="Lens").data)

    def test_private_note(self):
        self.setup_asset()
        self.post("/repair/1", reason="Broken lens")
        self.assertNotIn(b"Broken lens", self.user("rohan").data)
        self.assertEqual(self.post("/restore/1").status_code, 403)

    def test_deadlines(self):
        from app import due_status, date

        today = date(2028, 2, 29)
        for day, label in [
            ("2028-02-28", "Overdue"),
            ("2028-02-29", "Due today"),
            ("2028-03-01", "Due tomorrow"),
            ("2028-03-02", "On schedule"),
        ]:
            self.assertEqual(due_status(day, today), label)

    def test_overdue(self):
        self.checkout()
        with app.app_context(), db():
            db().execute("UPDATE loans SET issued='2020-01-01',due='2020-01-08'")
        self.assertIn(b"Overdue", self.client.get("/").data)

    def test_history(self):
        self.assertEqual(self.client.get("/history").status_code, 403)
        self.checkout()
        self.post("/receive/1")
        self.assertIn(b"On time", self.client.get("/history").data)
        self.user("sam")
        self.assertNotIn(b"Camera", self.client.get("/history").data)
        self.assertEqual(self.client.get("/history?key=-1").status_code, 400)

    def test_history_pages(self):
        self.setup_asset()
        with app.app_context(), db():
            for _ in range(21):
                db().execute(
                    "INSERT INTO loans(asset,borrower,issued,due,returned) VALUES(1,1,'2026-01-01','2026-01-08','2026-01-09')"
                )
        self.assertEqual(self.client.get("/history").data.count(b"Late return"), 20)
        self.assertEqual(
            self.client.get("/history?day=2026-01-09&key=2").data.count(b"Late return"),
            1,
        )

    def test_history_tag_search(self):
        import re

        def history_tags(html):
            return re.findall(
                r'<article class="panel"><strong>[^<]+ · ([^<]+)</strong>', html
            )

        # Anonymous access remains forbidden even with a tag query.
        self.assertEqual(self.client.get("/history?tag=CAM-01").status_code, 403)

        self.user(staff=True)  # alex (id=1)
        from app import create_user

        with app.app_context():
            create_user("sam", "test-pass-123", False)  # id=2

        self.post("/assets", tag="CAM-01", title="Camera One", category="Media")
        self.post("/assets", tag="CAM-02", title="Camera Two", category="Media")
        self.post("/assets", tag="MIC-01", title="Microphone", category="Audio")
        self.post("/assets", tag="CAM-99", title="Active Cam", category="Media")

        with app.app_context(), db():
            db().executemany(
                "INSERT INTO loans(asset,borrower,issued,due,returned) VALUES(?,?,?,?,?)",
                [
                    (1, 1, "2026-01-01", "2026-01-08", "2026-01-05"),  # CAM-01 alex
                    (2, 2, "2026-01-02", "2026-01-09", "2026-01-06"),  # CAM-02 sam
                    (3, 1, "2026-01-03", "2026-01-10", "2026-01-07"),  # MIC-01 alex
                    (4, 1, "2026-01-04", "2026-01-11", None),  # active, excluded
                ],
            )

        # Exact, trimmed, and case-insensitive match.
        exact_html = self.client.get("/history?tag=%20cam-01%20").text
        self.assertEqual(history_tags(exact_html), ["CAM-01"])
        self.assertIn('value="cam-01"', exact_html)

        # Partial case-insensitive match preserves returned DESC, id DESC order and excludes active loans.
        partial_html = self.client.get("/history?tag=cam-").text
        self.assertEqual(history_tags(partial_html), ["CAM-02", "CAM-01"])
        self.assertNotIn("CAM-99", partial_html)

        # SQL wildcard and injection-like input are treated literally.
        for bad in ("%25", "' OR '1'='1"):
            bad_html = self.client.get(f"/history?tag={bad}").text
            self.assertEqual(history_tags(bad_html), [])
            self.assertIn("No returned loans matching tag", bad_html)

        # Useful empty state on no matches.
        empty_html = self.client.get("/history?tag=NOPE").text
        self.assertEqual(history_tags(empty_html), [])
        self.assertIn('No returned loans matching tag "NOPE".', empty_html)

        # Clear Filters link restores complete return history.
        match = re.search(
            r'<a href="([^"]+)" class="clear-filters" '
            r'aria-label="Clear return history filters">Clear Filters</a>',
            exact_html,
        )
        self.assertIsNotNone(match)
        self.assertEqual(match.group(1), "/history")
        self.assertEqual(
            history_tags(self.client.get(match.group(1)).text),
            ["MIC-01", "CAM-02", "CAM-01"],
        )
        # Empty / whitespace-only search returns full history.
        self.assertEqual(
            history_tags(self.client.get("/history?tag=%20%20").text),
            ["MIC-01", "CAM-02", "CAM-01"],
        )

        # Pagination preserves tag parameter and filters older pages.
        with app.app_context(), db():
            for _ in range(20):
                db().execute(
                    "INSERT INTO loans(asset,borrower,issued,due,returned) VALUES(1,1,'2026-01-01','2026-01-08','2026-01-09')"
                )
        page1 = self.client.get("/history?tag=cam-").text
        self.assertEqual(len(history_tags(page1)), 20)
        next_match = re.search(r'<a href="([^"]+)">Older returns', page1)
        self.assertIsNotNone(next_match)
        next_href = next_match.group(1).replace("&amp;", "&")
        self.assertIn("tag=cam-", next_href)
        page2 = self.client.get(next_href).text
        self.assertEqual(history_tags(page2), ["CAM-02", "CAM-01"])

        # Member privacy: sam sees only their own matching returned loans.
        self.post("/login", name="sam", password="test-pass-123")
        sam_html = self.client.get("/history?tag=cam-").text
        self.assertEqual(history_tags(sam_html), ["CAM-02"])
        self.assertNotIn("alex", sam_html)

    def test_history_date_filter(self):
        import re

        def history_tags(html):
            return re.findall(
                r'<article class="panel"><strong>[^<]+ · ([^<]+)</strong>', html
            )

        # Anonymous access remains forbidden with date params.
        self.assertEqual(
            self.client.get("/history?from_date=2026-01-01").status_code, 403
        )

        self.user(staff=True)  # alex (id=1)
        from app import create_user

        with app.app_context():
            create_user("sam", "test-pass-123", False)  # id=2

        self.post("/assets", tag="CAM-01", title="Camera One", category="Media")
        self.post("/assets", tag="CAM-02", title="Camera Two", category="Media")
        self.post("/assets", tag="MIC-01", title="Microphone", category="Audio")
        self.post("/assets", tag="CAM-03", title="Camera Three", category="Media")

        with app.app_context(), db():
            db().executemany(
                "INSERT INTO loans(asset,borrower,issued,due,returned) VALUES(?,?,?,?,?)",
                [
                    (1, 1, "2026-01-01", "2026-01-08", "2026-01-05"),  # CAM-01 alex
                    (2, 2, "2026-01-02", "2026-01-09", "2026-01-10"),  # CAM-02 sam
                    (3, 1, "2026-01-03", "2026-01-10", "2026-01-12"),  # MIC-01 alex
                    (4, 1, "2026-01-04", "2026-01-11", "2026-01-20"),  # CAM-03 alex
                ],
            )

        # From Date only (inclusive).
        from_html = self.client.get("/history?from_date=2026-01-10").text
        self.assertEqual(
            history_tags(from_html), ["CAM-03", "MIC-01", "CAM-02"]
        )
        self.assertIn('name="from_date" value="2026-01-10"', from_html)

        # To Date only (inclusive).
        to_html = self.client.get("/history?to_date=2026-01-10").text
        self.assertEqual(history_tags(to_html), ["CAM-02", "CAM-01"])
        self.assertIn('name="to_date" value="2026-01-10"', to_html)

        # Both dates together (inclusive range).
        range_html = self.client.get(
            "/history?from_date=2026-01-10&to_date=2026-01-12"
        ).text
        self.assertEqual(history_tags(range_html), ["MIC-01", "CAM-02"])

        # Tag + date range combined.
        combo_html = self.client.get(
            "/history?tag=cam-&from_date=2026-01-06&to_date=2026-01-19"
        ).text
        self.assertEqual(history_tags(combo_html), ["CAM-02"])

        # Empty dates return full history without error notice.
        empty_dates_html = self.client.get("/history?from_date=&to_date=%20").text
        self.assertEqual(
            history_tags(empty_dates_html), ["CAM-03", "MIC-01", "CAM-02", "CAM-01"]
        )
        self.assertNotIn("Invalid date ignored", empty_dates_html)

        # Invalid dates show a safe notice without breaking the page; valid partner still applies.
        bad_html = self.client.get(
            "/history?from_date=2026-02-30&to_date=2026-01-10"
        ).text
        self.assertIn("Invalid date ignored", bad_html)
        self.assertEqual(history_tags(bad_html), ["CAM-02", "CAM-01"])
        self.assertIn('name="from_date" value=""', bad_html)
        self.assertIn('name="to_date" value="2026-01-10"', bad_html)

        # Reversed range returns empty state cleanly.
        rev_html = self.client.get(
            "/history?from_date=2026-01-20&to_date=2026-01-05"
        ).text
        self.assertEqual(history_tags(rev_html), [])
        self.assertIn("No returned loans in the selected date range.", rev_html)

        # Clear Filters removes tag and both date filters.
        match = re.search(
            r'<a href="([^"]+)" class="clear-filters" '
            r'aria-label="Clear return history filters">Clear Filters</a>',
            combo_html,
        )
        self.assertIsNotNone(match)
        self.assertEqual(match.group(1), "/history")
        self.assertEqual(
            history_tags(self.client.get(match.group(1)).text),
            ["CAM-03", "MIC-01", "CAM-02", "CAM-01"],
        )

        # Pagination preserves tag, from_date, and to_date across Older returns.
        with app.app_context(), db():
            for _ in range(20):
                db().execute(
                    "INSERT INTO loans(asset,borrower,issued,due,returned) VALUES(1,1,'2026-01-01','2026-01-08','2026-01-15')"
                )
        page1 = self.client.get(
            "/history?tag=cam-&from_date=2026-01-05&to_date=2026-01-20"
        ).text
        self.assertEqual(len(history_tags(page1)), 20)
        next_match = re.search(r'<a href="([^"]+)">Older returns', page1)
        self.assertIsNotNone(next_match)
        next_href = next_match.group(1).replace("&amp;", "&")
        self.assertIn("tag=cam-", next_href)
        self.assertIn("from_date=2026-01-05", next_href)
        self.assertIn("to_date=2026-01-20", next_href)
        page2 = self.client.get(next_href).text
        self.assertEqual(history_tags(page2), ["CAM-01", "CAM-02", "CAM-01"])

        # Member privacy preserved with date filters.
        self.post("/login", name="sam", password="test-pass-123")
        sam_html = self.client.get(
            "/history?from_date=2026-01-01&to_date=2026-01-31"
        ).text
        self.assertEqual(history_tags(sam_html), ["CAM-02"])
        self.assertNotIn("alex", sam_html)

    def test_export(self):
        import csv
        import io

        self.user(staff=True)
        self.asset(title="=test,quoted")
        self.post("/borrow/1")
        response = self.client.get("/loans.csv")
        self.assertIn("no-store", response.headers["Cache-Control"])
        rows = list(csv.reader(io.StringIO(response.text)))
        self.assertEqual(rows[1][:3], ["CAM-01", "'=test,quoted", "alex"])
        self.assertEqual(rows[1][-1], "")
        self.user("nina")
        self.assertEqual(self.client.get("/loans.csv").status_code, 403)

    def test_formula_prefix(self):
        from app import spreadsheet_cell

        for cell in [" +1", "@test", "-5", "=123", "\tname"]:
            self.assertEqual(spreadsheet_cell(cell), "'" + cell)

    def test_shortlist(self):
        self.setup_asset()
        for _ in range(2):
            self.post("/favorites/1", action="save")
        self.assertIn("Unsave", self.client.get("/?saved=1&free=1").text)
        self.post("/favorites/1", action="remove")
        self.assertIn("No equipment", self.client.get("/?saved=1").text)

    def test_saved_privacy(self):
        self.setup_asset()
        self.post("/favorites/1", action="save")
        self.user("anu")
        self.assertNotIn("CAM-01", self.client.get("/?saved=1").text)
        self.assertEqual(404, self.post("/favorites/999", action="save").status_code)

    def test_extension(self):
        self.checkout()
        self.assertIn("Renewed for", self.post("/renew/1").text)
        self.assertIn("unavailable", self.post("/renew/1").text)
        with app.app_context():
            self.assertEqual(
                7,
                db()
                .execute(
                    "SELECT julianday(due)-julianday(original_due) FROM loans JOIN extensions ON id=loan"
                )
                .fetchone()[0],
            )

    def test_renewal_guards(self):
        self.checkout()
        with app.app_context(), db():
            db().execute("UPDATE loans SET issued='2020-01-01', due='2020-01-08'")
        self.assertIn("unavailable", self.post("/renew/1").text)
        self.post("/receive/1")
        self.post("/borrow/1")
        self.user("tara")
        self.assertIn("unavailable", self.post("/renew/2").text)

    def test_capacity(self):
        self.checkout()
        for i in range(2, 5):
            self.asset(str(i))
            result = self.post(f"/borrow/{i}")
        self.assertIn("Three loans", result.text)
        self.post("/receive/1")
        self.assertIn("Checked out", self.post("/borrow/4").text)

    def test_overdue_block(self):
        self.checkout()
        self.asset("NEW")
        with app.app_context(), db():
            db().execute("UPDATE loans SET issued='2001-01-01',due='2001-01-08'")
        self.assertIn("Return overdue", self.post("/borrow/2").text)
        self.user("uma")
        self.assertIn("Checked out", self.post("/borrow/2").text)

    def test_move(self):
        self.setup_asset()
        self.post("/location/1", room="West", shelf="A2")
        self.assertIn("A2", self.client.get("/?room=west").text)
        self.post("/location/1", room="East")
        self.assertIn("No equipment found", self.client.get("/?room=west").text)
        self.assertIn("Check room", self.post("/location/1", room=" ").text)

    def test_move_permissions(self):
        self.setup_asset()
        self.user("mia")
        self.assertEqual(403, self.post("/location/1", room="Hall").status_code)

    def test_repair_archive(self):
        self.setup_asset()
        for note in ["Lens", "Battery"]:
            self.post("/repair/1", reason=note)
            self.post("/restore/1")
        self.assertEqual(
            2, self.client.get("/repairs?tag=cam-01").text.count("Closed ")
        )
        self.assertNotIn("Battery", self.client.get("/repairs?tag=OTHER").text)

    def test_repair_history_tag_filter_trims_whitespace(self):
        self.setup_asset()
        self.post("/repair/1", reason="Loose connector")

        response = self.client.get("/repairs?tag=%20cam-01%20")

        self.assertEqual(200, response.status_code)
        self.assertIn("Loose connector", response.text)
        self.assertIn("CAM-01", response.text)

    def test_repair_visibility(self):
        self.setup_asset()
        self.post("/repair/1", reason="<em>note</em>")
        self.assertIn("&lt;em&gt;", self.client.get("/repairs").text)
        self.user("kim")
        self.assertEqual(403, self.client.get("/repairs").status_code)

    def test_repair_csv_export(self):
        import csv
        import io

        # Anonymous access forbidden.
        self.assertEqual(403, self.client.get("/repairs.csv").status_code)

        # Empty repair history returns headers only with proper CSV response metadata.
        self.user(staff=True)
        empty_resp = self.client.get("/repairs.csv")
        self.assertEqual(200, empty_resp.status_code)
        self.assertIn("text/csv", empty_resp.content_type)
        self.assertIn(
            "attachment; filename=repairs.csv",
            empty_resp.headers["Content-Disposition"],
        )
        self.assertIn("no-store", empty_resp.headers["Cache-Control"])
        empty_rows = list(csv.reader(io.StringIO(empty_resp.text)))
        self.assertEqual(
            empty_rows,
            [["Tag", "Equipment", "Reason", "Status", "Opened UTC", "Closed UTC"]],
        )

        # Create records testing closed/open status, commas, quotes, and formula prefixes.
        self.post("/assets", tag="CAM-01", title="=Cam, A", category="Media")
        self.post("/assets", tag="MIC-01", title="Mic", category="Audio")
        self.post("/repair/1", reason='=bad, "lens"')
        self.post("/restore/1")
        self.post("/repair/2", reason="+buzzing cable")

        # Repairs page links to unfiltered and filtered export URLs.
        self.assertIn('href="/repairs.csv" download', self.client.get("/repairs").text)
        filtered_page = self.client.get("/repairs?tag=cam-01").text
        self.assertIn('href="/repairs.csv?tag=cam-01" download', filtered_page)

        # Full CSV contains both rows newest first with proper escaping and statuses.
        full_resp = self.client.get("/repairs.csv")
        full_rows = list(csv.reader(io.StringIO(full_resp.text)))
        self.assertEqual(len(full_rows), 3)
        self.assertEqual(
            full_rows[0],
            ["Tag", "Equipment", "Reason", "Status", "Opened UTC", "Closed UTC"],
        )
        self.assertEqual(
            full_rows[1][:4],
            ["MIC-01", "Mic", "'+buzzing cable", "In progress"],
        )
        self.assertTrue(full_rows[1][4])  # Opened UTC populated
        self.assertEqual(full_rows[1][5], "")  # Closed UTC empty while open

        self.assertEqual(
            full_rows[2][:4],
            ["CAM-01", "'=Cam, A", '\'=bad, "lens"', "Closed"],
        )
        self.assertTrue(full_rows[2][4])  # Opened UTC populated
        self.assertTrue(full_rows[2][5])  # Closed UTC populated

        # Tag filter (case-insensitive, trimmed) is preserved in export.
        filtered_resp = self.client.get("/repairs.csv?tag=%20cam-01%20")
        filtered_rows = list(csv.reader(io.StringIO(filtered_resp.text)))
        self.assertEqual(len(filtered_rows), 2)
        self.assertEqual(filtered_rows[1][0], "CAM-01")

        # Non-matching filter returns headers only.
        none_rows = list(
            csv.reader(io.StringIO(self.client.get("/repairs.csv?tag=NOPE").text))
        )
        self.assertEqual(len(none_rows), 1)

        # Non-staff member is forbidden.
        self.user("kim")
        self.assertEqual(403, self.client.get("/repairs.csv").status_code)

    def test_repair_reason_search(self):
        import csv
        import io
        import re

        def repair_notes(html):
            return re.findall(r"<p>([^<]+)</p>\s*Opened", html)

        # Anonymous access remains forbidden.
        self.assertEqual(403, self.client.get("/repairs?q=lens").status_code)
        self.assertEqual(403, self.client.get("/repairs.csv?q=lens").status_code)

        self.user(staff=True)
        self.post("/assets", tag="CAM-01", title="Camera", category="Media")
        self.post("/assets", tag="MIC-01", title="Microphone", category="Audio")

        self.post("/repair/1", reason="Broken front lens")
        self.post("/restore/1")
        self.post("/repair/1", reason="Sticky focus ring")
        self.post("/restore/1")
        self.post("/repair/2", reason="Loose lens connector")

        # Exact, trimmed, and case-insensitive match.
        exact_html = self.client.get("/repairs?q=%20STICKY%20FOCUS%20RING%20").text
        self.assertEqual(repair_notes(exact_html), ["Sticky focus ring"])
        self.assertIn('value="STICKY FOCUS RING"', exact_html)

        # Partial case-insensitive match preserves id DESC ordering.
        partial_html = self.client.get("/repairs?q=LENS").text
        self.assertEqual(
            repair_notes(partial_html),
            ["Loose lens connector", "Broken front lens"],
        )
        # Export CSV link preserves q.
        self.assertIn('href="/repairs.csv?q=LENS" download', partial_html)

        # Combined tag + reason filter.
        combo_html = self.client.get("/repairs?tag=cam-01&q=lens").text
        self.assertEqual(repair_notes(combo_html), ["Broken front lens"])
        self.assertIn('href="/repairs.csv?tag=cam-01&amp;q=lens" download', combo_html)

        # Export CSV preserves both tag and reason filters.
        csv_resp = self.client.get("/repairs.csv?tag=cam-01&q=lens")
        rows = list(csv.reader(io.StringIO(csv_resp.text)))
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1][0], "CAM-01")
        self.assertEqual(rows[1][2], "Broken front lens")

        # Export CSV preserves reason filter alone.
        q_csv_rows = list(
            csv.reader(io.StringIO(self.client.get("/repairs.csv?q=lens").text))
        )
        self.assertEqual(len(q_csv_rows), 3)
        self.assertEqual(
            [r[2] for r in q_csv_rows[1:]],
            ["Loose lens connector", "Broken front lens"],
        )

        # Empty / whitespace-only search returns full history.
        self.assertEqual(
            repair_notes(self.client.get("/repairs?q=%20%20").text),
            ["Loose lens connector", "Sticky focus ring", "Broken front lens"],
        )

        # SQL wildcard and injection-like input are treated literally.
        for bad in ("%25", "' OR '1'='1"):
            bad_html = self.client.get(f"/repairs?q={bad}").text
            self.assertEqual(repair_notes(bad_html), [])
            self.assertIn("No repair records matching", bad_html)

        # Useful empty states.
        self.assertIn(
            'No repair records matching "missing".',
            self.client.get("/repairs?q=missing").text,
        )
        self.assertIn(
            'No repair records for "CAM-01" matching "connector".',
            self.client.get("/repairs?tag=CAM-01&q=connector").text,
        )

        # Clear Filters restores complete repair history.
        match = re.search(
            r'<a href="([^"]+)" class="clear-filters" '
            r'aria-label="Clear repair history filters">Clear Filters</a>',
            combo_html,
        )
        self.assertIsNotNone(match)
        self.assertEqual(match.group(1), "/repairs")
        self.assertEqual(
            repair_notes(self.client.get(match.group(1)).text),
            ["Loose lens connector", "Sticky focus ring", "Broken front lens"],
        )

        # Non-staff member remains forbidden.
        self.user("kim")
        self.assertEqual(403, self.client.get("/repairs?q=lens").status_code)
        self.assertEqual(403, self.client.get("/repairs.csv?q=lens").status_code)

    def test_repair_date_filter(self):
        import csv
        import io
        import re

        def repair_notes(html):
            return re.findall(r"<p>([^<]+)</p>\s*Opened", html)

        # Anonymous access remains forbidden.
        self.assertEqual(
            403, self.client.get("/repairs?from_date=2026-01-01").status_code
        )
        self.assertEqual(
            403, self.client.get("/repairs.csv?from_date=2026-01-01").status_code
        )

        self.user(staff=True)
        self.post("/assets", tag="CAM-01", title="Camera", category="Media")
        self.post("/assets", tag="MIC-01", title="Microphone", category="Audio")

        # Insert rows spanning boundary timestamps and a NULL opened legacy row.
        with app.app_context(), db():
            db().executemany(
                "INSERT INTO repair_log(asset,note,opened,closed) VALUES(?,?,?,?)",
                [
                    (1, "Legacy undated", None, "2026-01-02 08:00:00"),
                    (1, "Early lens", "2026-01-05 23:59:59", "2026-01-06 09:00:00"),
                    (1, "Start day lens", "2026-01-10 00:00:00", "2026-01-11 09:00:00"),
                    (2, "End day buzz", "2026-01-10 23:59:59", "2026-01-12 09:00:00"),
                    (2, "Later cable", "2026-01-15 12:30:00", None),
                ],
            )

        # From Date only (inclusive, excludes NULL opened and earlier date).
        from_html = self.client.get("/repairs?from_date=2026-01-10").text
        self.assertEqual(
            repair_notes(from_html),
            ["Later cable", "End day buzz", "Start day lens"],
        )
        self.assertIn('name="from_date" value="2026-01-10"', from_html)

        # To Date only (inclusive through 23:59:59, excludes NULL opened and later date).
        to_html = self.client.get("/repairs?to_date=2026-01-10").text
        self.assertEqual(
            repair_notes(to_html),
            ["End day buzz", "Start day lens", "Early lens"],
        )
        self.assertIn('name="to_date" value="2026-01-10"', to_html)

        # Combined inclusive single-day range catches both 00:00:00 and 23:59:59.
        range_html = self.client.get(
            "/repairs?from_date=2026-01-10&to_date=2026-01-10"
        ).text
        self.assertEqual(repair_notes(range_html), ["End day buzz", "Start day lens"])

        # Combine dates with tag and reason filters, and confirm CSV link & output match.
        combo_html = self.client.get(
            "/repairs?tag=cam-01&q=lens&from_date=2026-01-10&to_date=2026-01-10"
        ).text
        self.assertEqual(repair_notes(combo_html), ["Start day lens"])
        self.assertIn(
            'href="/repairs.csv?tag=cam-01&amp;q=lens&amp;from_date=2026-01-10&amp;to_date=2026-01-10" download',
            combo_html,
        )
        csv_rows = list(
            csv.reader(
                io.StringIO(
                    self.client.get(
                        "/repairs.csv?tag=cam-01&q=lens&from_date=2026-01-10&to_date=2026-01-10"
                    ).text
                )
            )
        )
        self.assertEqual(len(csv_rows), 2)
        self.assertEqual(csv_rows[1][0], "CAM-01")
        self.assertEqual(csv_rows[1][2], "Start day lens")

        # Reason + date combination without tag.
        q_date_html = self.client.get(
            "/repairs?q=buzz&from_date=2026-01-10&to_date=2026-01-15"
        ).text
        self.assertEqual(repair_notes(q_date_html), ["End day buzz"])

        # Invalid dates show notice without crashing; valid partner date still applies.
        bad_html = self.client.get(
            "/repairs?from_date=2026-02-30&to_date=2026-01-10"
        ).text
        self.assertIn("Invalid date ignored", bad_html)
        self.assertEqual(
            repair_notes(bad_html),
            ["End day buzz", "Start day lens", "Early lens"],
        )
        self.assertIn('name="from_date" value=""', bad_html)
        self.assertIn('name="to_date" value="2026-01-10"', bad_html)

        # Useful empty states for no matches.
        self.assertIn(
            "No repair records in the selected date range.",
            self.client.get("/repairs?from_date=2026-02-01&to_date=2026-02-05").text,
        )
        self.assertIn(
            'No repair records for "CAM-01" matching "buzz" in the selected date range.',
            self.client.get(
                "/repairs?tag=CAM-01&q=buzz&from_date=2026-01-10&to_date=2026-01-10"
            ).text,
        )

        # Clear Filters resets all repair filters including dates (restoring legacy row).
        match = re.search(
            r'<a href="([^"]+)" class="clear-filters" '
            r'aria-label="Clear repair history filters">Clear Filters</a>',
            combo_html,
        )
        self.assertIsNotNone(match)
        self.assertEqual(match.group(1), "/repairs")
        self.assertEqual(len(repair_notes(self.client.get(match.group(1)).text)), 5)

        # Non-staff member remains forbidden on both HTML and CSV routes.
        self.user("kim")
        self.assertEqual(
            403, self.client.get("/repairs?from_date=2026-01-01").status_code
        )
        self.assertEqual(
            403, self.client.get("/repairs.csv?from_date=2026-01-01").status_code
        )

    def test_usage_counts(self):
        self.checkout()
        self.post("/receive/1")
        self.post("/borrow/1")
        self.asset("MIC")
        self.post("/repair/2", reason="test")
        page = self.client.get("/usage?days=7").text
        self.assertIn("0 available · 1 on loan · 1 under repair", page)
        self.assertIn("Loans 2 · Borrowers 1", page)

    def test_usage_report_supported_date_ranges(self):
        self.user(staff=True)

        for days in (7, 30, 90):
            with self.subTest(days=days):
                response = self.client.get(f"/usage?days={days}")
                self.assertEqual(200, response.status_code)
                self.assertIn(f"last {days} days", response.text)

    def test_report_access(self):
        self.user(staff=True)
        self.assertEqual(400, self.client.get("/usage?days=8").status_code)
        self.user("neo")
        self.assertEqual(403, self.client.get("/usage").status_code)

    def test_calendar_format(self):
        from reminders import calendar

        text = calendar(
            [dict(id=1, due="2028-02-29", title="ర" * 60 + ",;\nBEGIN:VEVENT", tag="T")]
        )
        self.assertIn("DTEND;VALUE=DATE:20280301", text)
        self.assertIn(r"\,\;\nBEGIN:VEVENT", text.replace("\r\n ", ""))
        self.assertTrue(all(len(line.encode()) <= 75 for line in text.split("\r\n")))

    def test_calendar_backslash_and_carriage_return_escaping(self):
        from reminders import calendar

        text = calendar([
            dict(id=2, due="2028-03-01", title="Mic\\Stand\rTag", tag="CAM-01")
        ])
        self.assertIn(r"SUMMARY:Return Mic\\Stand\nTag (CAM-01)", text)

    def test_personal_calendar_orders_multiple_returns(self):
        self.checkout()
        self.asset("MIC")
        self.post("/borrow/2")

        with app.app_context():
            db().execute(
                "UPDATE loans SET due='2028-03-10' WHERE asset=1"
            )
            db().execute(
                "UPDATE loans SET due='2028-03-05' WHERE asset=2"
            )
            db().commit()

        response = self.client.get("/returns.ics")
        self.assertEqual(200, response.status_code)
        self.assertEqual("text/calendar; charset=utf-8", response.content_type)
        text = response.get_data(as_text=True)
        self.assertLess(text.index("(MIC)"), text.index("(CAM-01)"))
        self.assertEqual(2, text.count("BEGIN:VEVENT"))

    def test_personal_calendar_empty_for_new_user(self):
        self.user()
        response = self.client.get("/returns.ics")

        self.assertEqual(200, response.status_code)
        self.assertEqual("text/calendar; charset=utf-8", response.content_type)
        text = response.get_data(as_text=True)
        self.assertIn("BEGIN:VCALENDAR", text)
        self.assertIn("END:VCALENDAR", text)
        self.assertNotIn("BEGIN:VEVENT", text)
        self.assertNotIn("SUMMARY:", text)

    def test_personal_calendar_download_headers(self):
        self.checkout()
        response = self.client.get("/returns.ics")

        self.assertEqual(200, response.status_code)
        self.assertEqual("text/calendar; charset=utf-8", response.content_type)
        self.assertEqual(
            "attachment; filename=returns.ics",
            response.headers.get("Content-Disposition"),
        )
        self.assertTrue(response.data.startswith(b"BEGIN:VCALENDAR\r\n"))

    def test_personal_calendar(self):
        self.checkout()
        self.assertIn("CAM-01", self.client.get("/returns.ics").text)
        self.user("another", staff=True)
        self.assertNotIn("CAM-01", self.client.get("/returns.ics").text)
        self.post("/receive/1")
        self.post("/login", name="alex", password="test-pass-123")
        self.assertNotIn("VEVENT", self.client.get("/returns.ics").text)

    def test_password_rotation(self):
        self.user()
        other = app.test_client()
        with self.client.session_transaction() as first, other.session_transaction() as second:
            second.update(first)
        self.assertIn("Welcome", other.get("/").text)
        new = "new-pass-123"
        self.assertIn(
            "Password changed",
            self.post("/password", current="test-pass-123", new=new, confirm=new).text,
        )
        self.assertNotIn("Welcome", other.get("/").text)
        self.assertIn(
            "Invalid", self.post("/login", name="alex", password="test-pass-123").text
        )
        self.assertIn("Welcome", self.post("/login", name="alex", password=new).text)

    def test_reject_change(self):
        self.user()
        self.assertIn(
            "incorrect",
            self.post(
                "/password", current="wrong", new="long-value", confirm="long-value"
            ).text,
        )
        self.assertIn(
            "different",
            self.post(
                "/password", current="test-pass-123", new="abc", confirm="abc"
            ).text,
        )

    def test_backup(self):
        import sqlite3
        from contextlib import closing

        self.checkout()
        target = app.config["DATABASE"].with_name("copy.sqlite3")
        runner = app.test_cli_runner()
        result = runner.invoke(args=["backup", str(target)])
        self.assertEqual(0, result.exit_code, result.output)
        self.post("/receive/1")
        self.assertIn(
            "already exists", runner.invoke(args=["backup", str(target)]).output
        )
        with closing(sqlite3.connect(target)) as copy:
            self.assertIsNone(copy.execute("SELECT returned FROM loans").fetchone()[0])

    def test_backup_cli_preserves_existing_destination(self):
        self.checkout()
        target = app.config["DATABASE"].with_name("existing-backup.sqlite3")
        original = b"Keep this existing backup unchanged"
        target.write_bytes(original)

        result = app.test_cli_runner().invoke(
            args=["backup", str(target)]
        )

        self.assertNotEqual(0, result.exit_code)
        self.assertIn("Destination already exists", result.output)
        self.assertEqual(original, target.read_bytes())

    def test_bad_backup(self):
        from snapshots import snapshot

        path = app.config["DATABASE"]
        path.touch()
        target = path.with_name("bad.sqlite3")
        with self.assertRaises(ValueError):
            snapshot(path, target)
        self.assertFalse(target.exists())

    def test_backup_rejects_missing_source_database(self):
        from snapshots import snapshot

        source = app.config["DATABASE"].with_name("missing-source.sqlite3")
        target = app.config["DATABASE"].with_name("missing-source-copy.sqlite3")
        source.unlink(missing_ok=True)
        target.unlink(missing_ok=True)

        with self.assertRaisesRegex(FileNotFoundError, "No desk database found"):
            snapshot(source, target)

        self.assertFalse(target.exists())

    def test_backup_rejects_missing_destination_directory(self):
        from snapshots import snapshot

        self.checkout()
        target = app.config["DATABASE"].with_name("missing-backup-dir") / "copy.sqlite3"

        with self.assertRaises(FileNotFoundError):
            snapshot(app.config["DATABASE"], target)

        self.assertFalse(target.parent.exists())
        self.assertFalse(target.exists())
    def test_backup_removes_copy_when_verification_fails(self):
        from unittest.mock import patch
        from snapshots import snapshot

        self.checkout()
        target = app.config["DATABASE"].with_name("failed-verification.sqlite3")

        with patch("snapshots.verify", side_effect=ValueError("Verification failed")):
            with self.assertRaisesRegex(ValueError, "Verification failed"):
                snapshot(app.config["DATABASE"], target)

        self.assertFalse(target.exists())

    def test_database_upgrade(self):
        import sqlite3
        from contextlib import closing

        path = app.config["DATABASE"]
        with closing(sqlite3.connect(path)) as legacy:
            legacy.executescript("""
                CREATE TABLE assets(id INTEGER PRIMARY KEY,tag TEXT,title TEXT,category TEXT);
                CREATE TABLE repairs(asset INTEGER PRIMARY KEY,reason TEXT);
                INSERT INTO assets VALUES(1,'LAB-1','Scope','Physics');
                INSERT INTO repairs VALUES(1,'Calibration');
            """)
        for _ in range(2):
            result = app.test_cli_runner().invoke(args=["check-db"])
            self.assertEqual(0, result.exit_code, result.output)
        with app.app_context():
            rows = db().execute("SELECT note,opened FROM repair_log").fetchall()
            self.assertEqual([("Calibration", None)], list(map(tuple, rows)))
            self.assertEqual(8, db().execute("PRAGMA user_version").fetchone()[0])

    def test_reject_future_version(self):
        import sqlite3
        from contextlib import closing

        with closing(sqlite3.connect(app.config["DATABASE"])) as future:
            future.execute("PRAGMA user_version=99")
        result = app.test_cli_runner().invoke(args=["check-db"])
        self.assertIn("newer BenchDesk", result.output)
        self.assertNotEqual(0, result.exit_code)

    def issue(self):
        self.setup_asset()
        return self.post("/issues/1", description="Broken <lens>")

    def test_report_scope(self):
        self.assertIn("Report submitted", self.issue().text)
        self.assertIn("&lt;lens&gt;", self.client.get("/issues").text)
        self.user("guest")
        self.assertNotIn("Broken", self.client.get("/issues").text)
        self.assertIn(
            "Report submitted", self.post("/issues/1", description="Other fault").text
        )

    def test_issue_description_search(self):
        import re

        def issue_ids(html):
            return re.findall(r"<small>#(\d+) · ", html)

        # Anonymous access remains forbidden.
        self.assertEqual(403, self.client.get("/issues?q=lens").status_code)

        self.user(staff=True)  # alex (id=1)
        from app import create_user

        with app.app_context():
            create_user("sam", "test-pass-123", False)  # id=2

        self.post("/assets", tag="CAM-01", title="Camera", category="Media")
        self.post("/assets", tag="MIC-01", title="Microphone", category="Audio")
        self.post("/assets", tag="LGT-01", title="Lamp", category="Media")

        # Issue 1 (alex, open, unclaimed): "Broken camera lens cap"
        self.post("/issues/1", description="Broken camera lens cap")
        # Issue 2 (sam, open, claimed by alex -> closed): "Loose lens mount"
        self.post("/login", name="sam", password="test-pass-123")
        self.post("/issues/2", description="Loose lens mount")
        self.post("/login", name="alex", password="test-pass-123")
        self.post("/issues/2/assignment", action="claim")
        self.post("/issues/2/close", resolution="Tightened mount")
        # Issue 3 (alex, open, claimed by alex): "Power cable frayed"
        self.post("/issues/3", description="Power cable frayed")
        self.post("/issues/3/assignment", action="claim")

        # Exact, trimmed, and case-insensitive match.
        exact_html = self.client.get(
            "/issues?q=%20POWER%20CABLE%20FRAYED%20"
        ).text
        self.assertEqual(issue_ids(exact_html), ["3"])
        self.assertIn("LGT-01 · Lamp", exact_html)

        # Partial case-insensitive match preserves id DESC ordering.
        partial_html = self.client.get("/issues?q=LENS").text
        self.assertEqual(issue_ids(partial_html), ["2", "1"])
        # Scope links preserve q.
        self.assertIn('href="/issues?scope=open&amp;q=LENS"', partial_html)
        self.assertIn('href="/issues?scope=closed&amp;q=LENS"', partial_html)
        self.assertIn('href="/issues?scope=mine&amp;q=LENS"', partial_html)
        self.assertIn('href="/issues?scope=unclaimed&amp;q=LENS"', partial_html)

        # Combined with scope filters (and hidden scope input preserved in search form).
        open_lens = self.client.get("/issues?scope=open&q=lens").text
        self.assertEqual(issue_ids(open_lens), ["1"])
        self.assertIn('<input type="hidden" name="scope" value="open">', open_lens)
        closed_lens = self.client.get("/issues?scope=closed&q=lens").text
        self.assertEqual(issue_ids(closed_lens), ["2"])
        unclaimed_lens = self.client.get("/issues?scope=unclaimed&q=lens").text
        self.assertEqual(issue_ids(unclaimed_lens), ["1"])
        self.assertEqual(
            issue_ids(self.client.get("/issues?scope=mine&q=lens").text), ["2"]
        )

        # No results shows useful empty state.
        empty_html = self.client.get("/issues?q=unmatched").text
        self.assertEqual(issue_ids(empty_html), [])
        self.assertIn('No reports matching "unmatched".', empty_html)

        # SQL wildcard and injection-like input are treated literally.
        for bad in ("%25", "' OR '1'='1"):
            bad_html = self.client.get(f"/issues?q={bad}").text
            self.assertEqual(issue_ids(bad_html), [])
            self.assertIn("No reports matching", bad_html)

        # Empty / whitespace-only search restores complete list.
        self.assertEqual(
            issue_ids(self.client.get("/issues?q=%20%20").text), ["3", "2", "1"]
        )

        # Clear Search link restores complete issue list.
        match = re.search(
            r'<a href="([^"]+)" class="clear-filters" '
            r'aria-label="Clear issue search">Clear Search</a>',
            open_lens,
        )
        self.assertIsNotNone(match)
        self.assertEqual(match.group(1), "/issues")
        self.assertEqual(issue_ids(self.client.get(match.group(1)).text), ["3", "2", "1"])

        # Member privacy: sam sees only their own matching issues; staff-only scopes still 400.
        self.post("/login", name="sam", password="test-pass-123")
        sam_html = self.client.get("/issues?q=lens").text
        self.assertEqual(issue_ids(sam_html), ["2"])
        self.assertNotIn("Broken camera lens cap", sam_html)
        self.assertNotIn("alex", sam_html)
        self.assertEqual(400, self.client.get("/issues?scope=mine&q=lens").status_code)

    def test_issue_oldest_first_sorting(self):
        import re

        def issue_ids(html):
            return re.findall(r"<small>#(\d+) · ", html)

        # Anonymous access remains forbidden.
        self.assertEqual(403, self.client.get("/issues?sort=oldest").status_code)

        self.user(staff=True)  # alex (id=1)
        from app import create_user

        with app.app_context():
            create_user("sam", "test-pass-123", False)  # id=2

        for tag in ("A-01", "A-02", "A-03"):
            self.post("/assets", tag=tag, title=f"Asset {tag}", category="Lab")

        # Insert 3 issues with identical created timestamps to confirm deterministic ID ordering.
        with app.app_context(), db():
            db().executemany(
                "INSERT INTO issues(asset,reporter,description,created,owner,closed,resolution) VALUES(?,?,?,?,?,?,?)",
                [
                    (1, 1, "Broken lens cap", "2026-01-10 12:00:00", None, None, None),
                    (2, 2, "Loose lens ring", "2026-01-10 12:00:00", 1, "2026-01-11 09:00:00", "Fixed ring"),
                    (3, 2, "Cracked lens hood", "2026-01-10 12:00:00", 1, None, None),
                ],
            )

        # Default and invalid/malicious sort values fall back to newest first (i.id DESC).
        default_html = self.client.get("/issues").text
        self.assertEqual(issue_ids(default_html), ["3", "2", "1"])
        self.assertNotIn('value="oldest" selected', default_html)

        bad_html = self.client.get("/issues?sort=id;DROP%20TABLE%20issues--").text
        self.assertEqual(issue_ids(bad_html), ["3", "2", "1"])
        self.assertNotIn('value="oldest" selected', bad_html)

        # Oldest First orders deterministically by lowest issue ID first.
        oldest_html = self.client.get("/issues?sort=oldest").text
        self.assertEqual(issue_ids(oldest_html), ["1", "2", "3"])
        self.assertIn('value="oldest" selected', oldest_html)

        # Preserves q and sort across scope links and scope inside the form.
        combo_html = self.client.get("/issues?scope=open&q=lens&sort=oldest").text
        self.assertEqual(issue_ids(combo_html), ["1", "3"])
        self.assertIn('<input type="hidden" name="scope" value="open">', combo_html)
        self.assertIn('value="lens"', combo_html)
        self.assertIn('value="oldest" selected', combo_html)
        self.assertIn('href="/issues?q=lens&amp;sort=oldest"', combo_html)
        self.assertIn('href="/issues?scope=closed&amp;q=lens&amp;sort=oldest"', combo_html)
        self.assertIn('href="/issues?scope=mine&amp;q=lens&amp;sort=oldest"', combo_html)
        self.assertIn('href="/issues?scope=unclaimed&amp;q=lens&amp;sort=oldest"', combo_html)

        # Works with staff-only mine scope.
        self.assertEqual(
            issue_ids(self.client.get("/issues?scope=mine&q=lens&sort=oldest").text),
            ["2", "3"],
        )

        # Member privacy and staff-only scope guards preserved.
        self.post("/login", name="sam", password="test-pass-123")
        sam_html = self.client.get("/issues?q=lens&sort=oldest").text
        self.assertEqual(issue_ids(sam_html), ["2", "3"])
        self.assertNotIn("Broken lens cap", sam_html)
        self.assertNotIn("alex", sam_html)
        self.assertEqual(400, self.client.get("/issues?scope=mine&sort=oldest").status_code)

    def test_issue_validation(self):
        self.issue()
        self.assertIn(
            "existing report", self.post("/issues/1", description="New fault").text
        )
        for text in ["   ", "abc", "x" * 601]:
            self.assertIn("5–600", self.post("/issues/1", description=text).text)

    def claim(self):
        self.issue()
        return self.post("/issues/1/assignment", action="claim")

    def test_assignment(self):
        self.assertIn("Assigned to alex", self.claim().text)
        self.assertIn("No reports", self.client.get("/issues?scope=unclaimed").text)
        self.post("/issues/1/assignment", action="release")
        self.assertIn("No reports", self.client.get("/issues?scope=mine").text)

    def test_assignment_guards(self):
        self.claim()
        self.user("ravi", staff=True)
        for action in ["claim", "release"]:
            self.assertIn(
                "unavailable", self.post("/issues/1/assignment", action=action).text
            )
        self.user("maya")
        self.assertEqual(
            403, self.post("/issues/1/assignment", action="claim").status_code
        )
        self.assertEqual(400, self.client.get("/issues?scope=mine").status_code)

    def resolve(self):
        self.claim()
        return self.post("/issues/1/close", resolution="Lens replaced")

    def test_report_closure(self):
        self.assertIn("Lens replaced", self.resolve().text)
        self.assertIn("No reports", self.client.get("/issues?scope=open").text)
        self.assertIn(
            "Claim an open",
            self.post("/issues/1/close", resolution="Changed result").text,
        )
        self.assertIn(
            "Report submitted", self.post("/issues/1", description="Another issue").text
        )

    def test_unassigned_closure(self):
        self.issue()
        self.assertIn(
            "Claim an open",
            self.post("/issues/1/close", resolution="Not assigned").text,
        )
        self.assertIn("5–500", self.post("/issues/1/close", resolution=" ").text)

    def test_hold_from_issue(self):
        self.claim()
        self.assertIn(
            "Equipment under repair",
            self.post("/issues/1/hold", reason="Staff only").text,
        )
        self.assertIn("Case 1: Staff only", self.client.get("/repairs").text)
        self.assertNotIn("Staff only", self.client.get("/issues").text)
        self.assertIn("unavailable", self.post("/borrow/1").text)

    def test_loan_blocks_hold(self):
        self.claim()
        self.post("/borrow/1")
        self.assertIn(
            "current loan", self.post("/issues/1/hold", reason="inspect").text
        )
        self.assertIn("No repair records", self.client.get("/repairs").text)

    def test_case_aging(self):
        self.claim()
        with app.app_context(), db():
            db().execute("UPDATE issues SET created=datetime('now','-49 hours')")
        self.assertIn("1 open for 48 hours", self.client.get("/usage").text)
        self.post("/issues/1/close", resolution="Repaired")
        self.assertIn("0 open for 48 hours", self.client.get("/usage").text)

    def test_repeat_faults(self):
        self.resolve()
        self.user("jen", staff=True)
        self.post("/issues/1", description="Second fault")
        self.assertIn("2 reports from 2 members", self.client.get("/usage").text)

    def test_watch(self):
        self.setup_asset()
        self.assertIn("currently available", self.post("/watch/1", action="start").text)
        self.post("/borrow/1")
        self.assertIn("Stop watching", self.post("/watch/1", action="start").text)
        self.post("/watch/1", action="stop")
        self.assertIn("No equipment", self.client.get("/?watching=1").text)

    def test_watch_privacy(self):
        self.checkout()
        self.post("/watch/1", action="start")
        self.user("lee")
        self.assertIn("No equipment", self.client.get("/?watching=1").text)
        self.assertEqual(400, self.post("/watch/1", action="other").status_code)

    def test_watch_return(self):
        self.checkout()
        self.post("/watch/1", action="start")
        self.assertIn("Back at the desk", self.post("/receive/1").text)
        self.assertNotIn("Back at the desk", self.post("/borrow/1").text)
        self.post("/watch/clear-ready", shown="1")
        self.assertIn("Back at the desk", self.post("/receive/2").text)

    def test_watch_repair(self):
        self.setup_asset()
        self.post("/repair/1", reason="repair")
        self.post("/watch/1", action="start")
        self.assertIn("Back at the desk", self.post("/restore/1").text)
        self.assertNotIn(
            "Back at the desk", self.post("/watch/clear-ready", shown="1").text
        )

    def inspection(self):
        self.setup_asset()
        self.post("/location/1", room="West")
        return self.post("/inspect/1", room="South")

    def test_inspection_snapshot(self):
        self.assertIn("Last inspected", self.inspection().text)
        self.post("/location/1", room="South")
        with app.app_context():
            row = db().execute("SELECT expected,observed FROM inspections").fetchone()
            self.assertEqual(("West", "South"), tuple(row))

    def test_inspection_policy(self):
        self.checkout()
        self.assertIn("loan status", self.post("/inspect/1", room="E").text)
        self.user("dev")
        self.assertEqual(403, self.post("/inspect/1", room="X").status_code)
    def test_inspection_rejects_invalid_room_length(self):
        self.setup_asset()

        for room in ("", " " * 10, "R" * 51):
            response = self.post("/inspect/1", room=room)
            self.assertIn("Enter the room where you found this item.", response.text)

        with app.app_context():
            count = db().execute("SELECT COUNT(*) FROM inspections").fetchone()[0]
            self.assertEqual(0, count)

        response = self.post("/inspect/1", room="R" * 50)
        self.assertIn("Inspection recorded.", response.text)
    def test_latest_inspection(self):
        self.inspection()
        self.assertIn("Mismatch", self.client.get("/inspections?flagged=1").text)
        self.post("/inspect/1", room="west")
        self.assertIn("No matching", self.client.get("/inspections?flagged=1").text)
        self.assertIn("Matched", self.client.get("/inspections").text)

    def test_flagged_inspections_exclude_active_loans(self):
        self.checkout()

        all_rows = self.client.get("/inspections")
        flagged_rows = self.client.get("/inspections?flagged=1")

        self.assertIn("On loan", all_rows.text)
        self.assertNotIn("CAM-01", flagged_rows.text)
        self.assertIn("No matching", flagged_rows.text)

    def test_inspection_equipment_search(self):
        import re

        def inspection_tags(html):
            return re.findall(
                r'<article class="panel"><strong>([^<]+) · [^<]+</strong>', html
            )

        # Anonymous access remains forbidden.
        self.assertEqual(403, self.client.get("/inspections?q=cam").status_code)

        self.user(staff=True)
        self.post("/assets", tag="CAM-01", title="Cinema Camera", category="Media")
        self.post("/assets", tag="CAM-02", title="Backup Rig", category="Media")
        self.post("/assets", tag="MIC-01", title="Studio Microphone", category="Audio")
        self.post("/location/1", room="West")
        self.post("/location/2", room="West")
        self.post("/location/3", room="East")
        self.post("/inspect/1", room="West")  # Matched
        self.post("/inspect/2", room="North")  # Mismatch (needs review)
        self.post("/inspect/3", room="East")  # Matched

        # Tag match (case-insensitive, trimmed, partial, ordered by a.tag).
        tag_html = self.client.get("/inspections?q=%20cam-%20").text
        self.assertEqual(inspection_tags(tag_html), ["CAM-01", "CAM-02"])
        self.assertIn('value="cam-"', tag_html)
        self.assertIn('href="/inspections?flagged=1&amp;q=cam-"', tag_html)

        # Title match (case-insensitive, partial).
        title_html = self.client.get("/inspections?q=MICRO").text
        self.assertEqual(inspection_tags(title_html), ["MIC-01"])

        # Combined with flagged=1 preserves hidden input and Show all link carries q.
        flagged_html = self.client.get("/inspections?flagged=1&q=cam-").text
        self.assertEqual(inspection_tags(flagged_html), ["CAM-02"])
        self.assertIn('<input type="hidden" name="flagged" value="1">', flagged_html)
        self.assertIn('href="/inspections?q=cam-"', flagged_html)

        # No results shows useful empty state.
        empty_html = self.client.get("/inspections?q=NOPE").text
        self.assertEqual(inspection_tags(empty_html), [])
        self.assertIn('No matching equipment for "NOPE".', empty_html)

        # SQL wildcard and injection-like input are treated literally.
        for bad in ("%25", "' OR '1'='1"):
            bad_html = self.client.get(f"/inspections?q={bad}").text
            self.assertEqual(inspection_tags(bad_html), [])
            self.assertIn("No matching equipment for", bad_html)

        # Empty / whitespace-only search restores all assets.
        self.assertEqual(
            inspection_tags(self.client.get("/inspections?q=%20%20").text),
            ["CAM-01", "CAM-02", "MIC-01"],
        )

        # Clear Filters link restores all inspection records.
        match = re.search(
            r'<a href="([^"]+)" class="clear-filters" '
            r'aria-label="Clear inspection filters">Clear Filters</a>',
            flagged_html,
        )
        self.assertIsNotNone(match)
        self.assertEqual(match.group(1), "/inspections")
        self.assertEqual(
            inspection_tags(self.client.get(match.group(1)).text),
            ["CAM-01", "CAM-02", "MIC-01"],
        )

        # Non-staff member remains forbidden.
        self.user("jaya")
        self.assertEqual(403, self.client.get("/inspections?q=cam").status_code)

    def test_inspection_outcome_filter(self):
        import csv
        import io
        import re
        from urllib.parse import quote

        def inspection_tags(html):
            return re.findall(
                r'<article class="panel"><strong>([^<]+) · [^<]+</strong>', html
            )

        # Anonymous access remains forbidden.
        self.assertEqual(403, self.client.get("/inspections?outcome=Matched").status_code)

        self.user(staff=True)
        # Create one asset for each of the 5 existing inspection outcomes:
        # A-01: Matched, A-02: Mismatch, A-03: On loan, A-04: Unassigned at check, A-05: Unchecked.
        self.post("/assets", tag="A-01", title="Matched Cam", category="Media")
        self.post("/assets", tag="A-02", title="Mismatch Cam", category="Media")
        self.post("/assets", tag="A-03", title="Loaned Mic", category="Audio")
        self.post("/assets", tag="A-04", title="Unassigned Light", category="Media")
        self.post("/assets", tag="A-05", title="Unchecked Tripod", category="Media")
        self.post("/location/1", room="West")
        self.post("/location/2", room="West")
        self.post("/inspect/1", room="West")
        self.post("/inspect/2", room="East")
        self.post("/borrow/3")
        self.post("/inspect/4", room="North")

        expected_all = ["A-01", "A-02", "A-03", "A-04", "A-05"]

        # Default (All Outcomes) and invalid outcome fallback return all 5 ordered by a.tag.
        self.assertEqual(inspection_tags(self.client.get("/inspections").text), expected_all)
        invalid_html = self.client.get(
            "/inspections?outcome=Unknown;DROP%20TABLE%20assets--"
        ).text
        self.assertEqual(inspection_tags(invalid_html), expected_all)
        self.assertNotIn("selected>", invalid_html)

        # Every existing outcome filters accurately and marks the option selected.
        for outcome, expected_tag in (
            ("Matched", "A-01"),
            ("Mismatch", "A-02"),
            ("On loan", "A-03"),
            ("Unassigned at check", "A-04"),
            ("Unchecked", "A-05"),
        ):
            html = self.client.get(f"/inspections?outcome={quote(outcome)}").text
            self.assertEqual(inspection_tags(html), [expected_tag])
            self.assertIn(f'<option value="{outcome}" selected>', html)

        # Combine outcome with q and Needs Review (flagged=1), preserving params on links.
        combo_html = self.client.get(
            "/inspections?outcome=Mismatch&q=cam&flagged=1"
        ).text
        self.assertEqual(inspection_tags(combo_html), ["A-02"])
        self.assertIn('value="cam"', combo_html)
        self.assertIn('<input type="hidden" name="flagged" value="1">', combo_html)
        self.assertIn(
            'href="/inspections?q=cam&amp;outcome=Mismatch"', combo_html
        )
        # Mutually exclusive flagged=1 + Matched returns useful empty state.
        empty_html = self.client.get(
            "/inspections?outcome=Matched&flagged=1"
        ).text
        self.assertEqual(inspection_tags(empty_html), [])
        self.assertIn(
            'No matching equipment with outcome "Matched".', empty_html
        )
        combo_empty = self.client.get(
            "/inspections?outcome=Mismatch&q=tripod"
        ).text
        self.assertIn(
            'No matching equipment for "tripod" with outcome "Mismatch".', combo_empty
        )

        # Clear Filters resets all inspection filters.
        match = re.search(
            r'<a href="([^"]+)" class="clear-filters" '
            r'aria-label="Clear inspection filters">Clear Filters</a>',
            combo_html,
        )
        self.assertIsNotNone(match)
        self.assertEqual(match.group(1), "/inspections")
        self.assertEqual(
            inspection_tags(self.client.get(match.group(1)).text), expected_all
        )

        # /inspections.csv remains unfiltered ("Export all checks").
        csv_rows = list(
            csv.reader(io.StringIO(self.client.get("/inspections.csv?outcome=Matched").text))
        )
        self.assertEqual(len(csv_rows), 6)  # header + all 5 assets

        # Non-staff member remains forbidden.
        self.user("jaya")
        self.assertEqual(403, self.client.get("/inspections?outcome=Matched").status_code)

    def test_inspection_csv_quotes_comma_containing_rooms(self):
        import csv

        self.setup_asset()
        self.post("/location/1", room="West, North")
        self.post("/inspect/1", room="South, East")

        response = self.client.get("/inspections.csv")
        rows = list(csv.reader(response.text.splitlines()))

        self.assertEqual(200, response.status_code)
        self.assertEqual(2, len(rows))
        self.assertEqual(7, len(rows[1]))
        self.assertEqual("West, North", rows[1][2])
        self.assertEqual("South, East", rows[1][3])

    def test_inspection_download(self):
        self.setup_asset()
        self.post("/inspect/1", room="=bad")
        result = self.client.get("/inspections.csv")
        self.assertIn("'=bad", result.text)
        self.assertIn("Unassigned at check", result.text)
        self.user("jaya")
        for path in ["/inspections", "/inspections.csv"]:
            self.assertEqual(403, self.client.get(path).status_code)

    def test_inspection_export_empty_csv_headers(self):
        import csv

        self.user(staff=True)

        response = self.client.get("/inspections.csv")

        self.assertEqual(200, response.status_code)
        self.assertIn("text/csv", response.content_type)
        self.assertIn("attachment; filename=inspections.csv",
                      response.headers["Content-Disposition"])
        self.assertEqual(
            ["Tag", "Equipment", "Expected", "Observed",
             "Inspected UTC", "Inspector", "Outcome"],
            next(csv.reader(response.text.splitlines())),
        )
        self.assertEqual(1, len(response.text.splitlines()))

    def test_readonly_backup(self):
        self.inspection()
        path = app.config["DATABASE"].with_name("verified copy.db")
        runner = app.test_cli_runner()
        self.assertEqual(0, runner.invoke(args=["backup", str(path)]).exit_code)
        before = path.read_bytes()
        result = runner.invoke(args=["verify-backup", str(path)])
        self.assertIn("Schema version 8", result.output)
        self.assertEqual(before, path.read_bytes())

    def test_verify_backup_rejects_missing_file(self):
        path = app.config["DATABASE"].with_name("absent-backup.sqlite3")
        path.unlink(missing_ok=True)

        result = app.test_cli_runner().invoke(
            args=["verify-backup", str(path)]
        )

        self.assertNotEqual(0, result.exit_code)
        self.assertIn("does not exist", result.output.lower())
        self.assertNotIn("Traceback", result.output)

    def test_verify_backup_rejects_non_database_file(self):
        path = app.config["DATABASE"].with_name("invalid-backup.db")
        path.write_bytes(b"This is not a SQLite database")

        runner = app.test_cli_runner()
        result = runner.invoke(args=["verify-backup", str(path)])

        self.assertNotEqual(0, result.exit_code)
        self.assertIn("file is not a database", result.output)

    def test_incomplete_schema(self):
        self.setup_asset()
        with app.app_context(), db():
            db().execute("DROP TABLE inspections")
        runner = app.test_cli_runner()
        result = runner.invoke(args=["verify-backup", str(app.config["DATABASE"])])
        self.assertNotEqual(0, result.exit_code)
        self.assertIn("Missing desk tables", result.output)
