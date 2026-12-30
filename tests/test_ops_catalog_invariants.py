"""Cross-report contracts that apply uniformly to every catalog definition."""
import unittest
from copy import deepcopy
from operations.analytics import calculate_report, report_list, validate
from operations.reports.catalog import CATALOG
from ops_report_fixtures import FIXTURES

class CatalogInvariants(unittest.TestCase):
    def test_unique_catalog_keys_and_role_visibility(self):
        self.assertEqual(len(CATALOG),74)
        self.assertEqual(len({report.key for report in CATALOG}),len(CATALOG))
        for report in CATALOG:
            with self.subTest(report=report.key):
                self.assertIs(validate(report),report)
                for role in report.roles:
                    self.assertIn(report,report_list(role))

    def test_empty_snapshots_return_zero_counts(self):
        for report in CATALOG:
            with self.subTest(report=report.key):
                result=calculate_report(report,[],{"role":report.roles[0],"id":1})
                self.assertEqual(result["rows"],[])
                self.assertEqual(result["bars"],[])
                self.assertEqual(result["matched"],0)
                self.assertEqual(result["totals"]["records"],0)

    def test_unknown_group_clears_matching_totals(self):
        for report in CATALOG:
            with self.subTest(report=report.key):
                rows=FIXTURES[report.source]
                result=calculate_report(report,rows,{"role":report.roles[0],"id":1},
                    {"as_of":"2026-06-15","query":"no-group-zz"})
                self.assertEqual(result["rows"],[])
                self.assertEqual(result["totals"]["records"],0)
                self.assertEqual(result["visible"],len(rows))

    def test_sorting_and_chart_are_bounded_and_do_not_mutate_inputs(self):
        for report in CATALOG:
            with self.subTest(report=report.key):
                rows=deepcopy(FIXTURES[report.source])
                original=deepcopy(rows)
                result=calculate_report(report,rows,{"role":report.roles[0],"id":1},
                    {"as_of":"2026-06-15","sort":"records","direction":"desc"})
                counts=[row["records"] for row in result["rows"]]
                self.assertEqual(counts,sorted(counts,reverse=True))
                self.assertEqual(rows,original)
                self.assertLessEqual(len(result["bars"]),12)
                for bar in result["bars"]:
                    self.assertGreaterEqual(bar["width"],0)
                    self.assertLessEqual(bar["width"],100)
