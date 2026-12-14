"""Tests for scripts/shape.py. Run from the skill folder: python3 -m unittest discover -s tests"""
import io
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import shape  # noqa: E402

CODEOWNERS = """
# comment
* @org/tech-leads
libs/platform/ @org/team-platform
libs/vault @org/team-vault
apps/web/src/app/billing/** @org/team-billing
*.rs @org/team-sdk
libs/platform/unowned/
libs/shared/thing.ts @org/team-platform @org/team-vault  # two owners
"""


class Matcher(unittest.TestCase):
    def setUp(self):
        self.rules = shape.parse_codeowners(CODEOWNERS)

    def own(self, path, ignore=("tech-leads",)):
        return shape.owners_of(self.rules, path, ignore)

    def test_directory_rule(self):
        self.assertEqual(self.own("libs/platform/src/a.ts"), ("@org/team-platform",))

    def test_rule_without_trailing_slash_matches_directory_contents(self):
        self.assertEqual(self.own("libs/vault/src/b.ts"), ("@org/team-vault",))

    def test_last_match_wins(self):
        self.assertEqual(self.own("libs/platform/src/native.rs"), ("@org/team-sdk",))

    def test_pattern_without_owner_removes_owner(self):
        self.assertEqual(self.own("libs/platform/unowned/x.ts"), ())

    def test_catch_all_is_left_out_by_default(self):
        self.assertEqual(self.own("README.md"), ())
        self.assertEqual(self.own("README.md", ignore=()), ("@org/tech-leads",))

    def test_two_owners_and_inline_comment(self):
        self.assertEqual(self.own("libs/shared/thing.ts"), ("@org/team-platform", "@org/team-vault"))

    def test_double_star(self):
        self.assertEqual(self.own("apps/web/src/app/billing/a/b/c.ts"), ("@org/team-billing",))

    def test_anchored_pattern_does_not_match_deeper(self):
        self.assertEqual(self.own("other/libs/vault/b.ts"), ())


class Numstat(unittest.TestCase):
    def test_plain_binary_and_renames(self):
        rows = shape.parse_numstat(
            "10\t2\tlibs/a.ts\n-\t-\timg/x.png\n3\t1\tlibs/{old => new}/b.ts\n0\t0\tc.ts => d.ts\n4\t0\tlibs/{ => sub}/e.ts\n"
        )
        self.assertEqual(rows, [
            ("libs/a.ts", 10, 2), ("img/x.png", 0, 0), ("libs/new/b.ts", 3, 1), ("d.ts", 0, 0), ("libs/sub/e.ts", 4, 0),
        ])


class Classify(unittest.TestCase):
    def test_kinds(self):
        self.assertEqual(shape.classify("package-lock.json"), "lock")
        self.assertEqual(shape.classify("apps/browser/src/_locales/de/messages.json"), "locale")
        self.assertEqual(shape.classify("apps/browser/src/_locales/en/messages.json"), "other")
        self.assertEqual(shape.classify("libs/a/__snapshots__/a.spec.ts.snap"), "generated")
        self.assertEqual(shape.classify("libs/a/a.spec.ts"), "test")
        self.assertEqual(shape.classify("libs/a/a.ts"), "code")
        self.assertEqual(shape.classify("docs/a.md"), "other")


class Bands(unittest.TestCase):
    def test_edges(self):
        self.assertEqual(shape.band_for(0)["band"], "1 to 10")
        self.assertEqual(shape.band_for(200)["band"], "51 to 200")
        self.assertEqual(shape.band_for(201)["band"], "201 to 500")
        self.assertEqual(shape.band_for(99999)["band"], "over 2,000")


class Signals(unittest.TestCase):
    DIFF = """diff --git a/libs/a/a.component.ts b/libs/a/a.component.ts
--- a/libs/a/a.component.ts
+++ b/libs/a/a.component.ts
@@ -0,0 +1,4 @@
+// @ts-strict-ignore
+export enum Kind { A, B }
+const ok = 1;
+console.log(ok);
diff --git a/libs/a/a.component.html b/libs/a/a.component.html
--- a/libs/a/a.component.html
+++ b/libs/a/a.component.html
@@ -4,1 +10,2 @@
-<div *ngIf="old"></div>
+<div *ngIf="x"></div>
+<div class="tw-flex"></div>
diff --git a/docs/a.md b/docs/a.md
--- a/docs/a.md
+++ b/docs/a.md
@@ -0,0 +1 @@
+enum Example { A }
"""

    def test_hits_have_paths_lines_and_skip_removed_lines_and_non_code(self):
        hits = shape.scan_added(self.DIFF)
        found = {(p, n) for p, n, _ in hits}
        self.assertEqual(found, {
            ("libs/a/a.component.ts", 1), ("libs/a/a.component.ts", 2), ("libs/a/a.component.ts", 4),
            ("libs/a/a.component.html", 10),
        })


class Report(unittest.TestCase):
    def setUp(self):
        self.rules = shape.parse_codeowners(CODEOWNERS)

    def test_sizes_owners_and_warnings(self):
        rows = [
            ("libs/platform/src/a.ts", 300, 20),
            ("libs/vault/src/b.ts", 200, 5),
            ("apps/web/src/app/billing/c.ts", 40, 0),
            ("package-lock.json", 900, 900),
            ("apps/web/src/locales/fr/messages.json", 3, 0),
        ]
        r = shape.build_report(rows, self.rules, ("tech-leads",))
        self.assertEqual(r["effective_lines"], 565)
        self.assertEqual(r["history_for_band"]["band"], "501 to 1,000")
        self.assertEqual(list(r["teams"]), ["@org/team-billing", "@org/team-platform", "@org/team-vault"])
        text = " ".join(r["warnings"])
        for needle in ("Over 500", "3 owning teams", "locale", "lock file", "no test file"):
            self.assertIn(needle, text)

    def test_small_single_owner_change_is_quiet(self):
        r = shape.build_report([("libs/platform/src/a.ts", 30, 5), ("libs/platform/src/a.spec.ts", 40, 0)],
                               self.rules, ("tech-leads",))
        self.assertEqual(r["warnings"], [])
        self.assertEqual(r["effective_lines"], 75)

    def test_plan_without_sizes(self):
        r = shape.build_report([("libs/platform/src/a.ts", 0, 0), ("libs/vault/x.ts", 0, 0), ("x.rs", 0, 0)],
                               self.rules, ("tech-leads",))
        self.assertIsNone(r["effective_lines"])
        self.assertIn("3 owning teams", " ".join(r["warnings"]))
        buf = io.StringIO()
        shape.print_report(r, buf)
        self.assertIn("not known yet", buf.getvalue())

    def test_two_teams_under_200_lines_is_not_a_warning(self):
        r = shape.build_report([("libs/platform/src/a.ts", 60, 0), ("libs/vault/src/b.spec.ts", 60, 0)],
                               self.rules, ("tech-leads",))
        self.assertEqual(r["warnings"], [])


if __name__ == "__main__":
    unittest.main()
