"""Behavioral contract for the Reservation lifecycle report."""
import unittest
from copy import deepcopy
from io import StringIO
import csv
from operations.analytics import calculate_report, report_csv, ReportError
from operations.common import AccessDenied
from operations.reports.reservation_status import REPORT
from ops_report_fixtures import FIXTURES

class ReportTests(unittest.TestCase):
    def setUp(self):
        self.actor = {"id": 1, "role": 'member'}
        self.rows = deepcopy(FIXTURES['reservations'])
        self.reference = {"as_of": "2026-06-15"}

    def run_report(self, **options):
        return calculate_report(
            REPORT,
            self.rows,
            self.actor,
            dict(self.reference, **options),
        )

    def test_fixture_group_counts_and_totals(self):
        result = self.run_report()
        actual = {
            row["group"]: row["records"]
            for row in result["rows"]
        }
        self.assertEqual(
            actual,
            {'Requested': 1, 'Approved': 1, 'Fulfilled': 1, 'Cancelled': 1},
        )
        self.assertEqual(result["visible"], 4)
        self.assertEqual(result["matched"], 4)
        self.assertEqual(result["totals"]["records"], 4)
        self.assertEqual(
            sum(row["records"] for row in result["rows"]),
            result["matched"],
        )


    def test_status_filter_preserves_matching_cohort(self):
        result = self.run_report(status='Requested')
        self.assertEqual(result["matched"], 1)
        self.assertEqual(result["totals"]["records"], 1)
        self.assertEqual(result["visible"], 4)

    def test_group_search_is_case_insensitive(self):
        result = self.run_report(query='REQUESTED')
        self.assertTrue(result["rows"])
        self.assertTrue(
            all('requested' in row["group"].casefold()
                for row in result["rows"])
        )
        self.assertEqual(
            result["matched"],
            sum(row["records"] for row in result["rows"]),
        )


    def test_expected_metrics_and_aggregate_only_csv(self):
        result = self.run_report()
        columns = [key for key, _ in result["columns"]]
        self.assertEqual(
            columns,
            [
                "group",
                'records',
                'requested',
                'approved',
                'fulfilled',
                'cancelled',
            ],
        )
        csv_rows = list(csv.reader(StringIO(report_csv(result, str))))
        self.assertEqual(len(csv_rows), len(result["rows"]) + 2)
        self.assertEqual(csv_rows[-1][0], "All matching records")
        self.assertEqual(csv_rows[-1][1], str(4))


    def test_unauthorized_role_cannot_calculate_report(self):
        with self.assertRaises(AccessDenied):
            calculate_report(
                REPORT, self.rows,
                {"id": 1, "role": 'stock'},
                self.reference,
            )

    def test_date_range_is_inclusive(self):
        result = self.run_report(start='2026-06-20', end='2026-06-20')
        self.assertEqual(result["matched"], 1)
        self.assertEqual(result["totals"]["records"], 1)

    def test_invalid_date_and_reversed_period_are_rejected(self):
        with self.assertRaises(ReportError):
            self.run_report(start="2026-02-30")
        with self.assertRaises(ReportError):
            self.run_report(start="2026-06-30", end="2026-06-01")
