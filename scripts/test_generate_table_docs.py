"""Regression checks for timestamp selection in live schema documentation."""

import unittest
from datetime import datetime, timezone

from refresh_hyperliquid_tables import HyperliquidPageError, refresh_text
from generate_table_docs import _is_temporal_type, find_time_column, get_date_range


class TimestampSelectionTests(unittest.TestCase):
    def test_scalar_dates_and_wrappers(self):
        for column_type in (
            "Date", "Date32", "DateTime('UTC')", "DateTime64(6, 'UTC')",
            "Nullable(DateTime64(3))", "LowCardinality(Nullable(Date))",
            "SimpleAggregateFunction(min, DateTime('UTC'))",
        ):
            with self.subTest(column_type=column_type):
                self.assertTrue(_is_temporal_type(column_type))

    def test_dates_inside_containers_are_not_timestamps(self):
        for column_type in (
            "Tuple(price_usd Float64, hour DateTime('UTC'))",
            "SimpleAggregateFunction(max, Tuple(price_usd Float64, hour DateTime('UTC')))",
            "Array(DateTime)", "Map(String, Date)", "AggregateFunction(min, DateTime)",
        ):
            with self.subTest(column_type=column_type):
                self.assertFalse(_is_temporal_type(column_type))

    def test_token_stats_uses_scalar_hour_instead_of_ath_tuple(self):
        self.assertEqual(find_time_column([
            {"name": "ath", "type": "SimpleAggregateFunction(max, Tuple(price_usd Float64, mcap_usd Float64, hour DateTime('UTC')))"},
            {"name": "first_hour", "type": "SimpleAggregateFunction(min, DateTime('UTC'))"},
            {"name": "last_hour", "type": "SimpleAggregateFunction(max, DateTime('UTC'))"},
        ]), ("first_hour", False))

    def test_container_only_schema_has_no_timestamp(self):
        self.assertIsNone(find_time_column([
            {"name": "observations", "type": "Array(DateTime)"},
        ]))

    def test_aggregate_coverage_uses_both_hour_bounds(self):
        class Accessor:
            def query(self, sql, settings=None):
                self.sql = sql
                return [{"first_record": "2026-10-01", "last_record": "2026-10-26"}]

        accessor = Accessor()
        result = get_date_range(accessor, "solana_token_stats", [
            {"name": "first_hour", "type": "SimpleAggregateFunction(min, DateTime('UTC'))"},
            {"name": "last_hour", "type": "SimpleAggregateFunction(max, DateTime('UTC'))"},
        ])
        self.assertIn("MIN(first_hour)", accessor.sql)
        self.assertIn("MAX(last_hour)", accessor.sql)
        self.assertEqual(result["last_record"], "2026-10-26")


HL_PAGE = """# Hyperliquid Tables

## Tables and views (9)

| Table | Purpose | Size |
|---|---|---:|
| `hl.blocks` | Block metadata | 1.00 MiB |

*Storage sizes reflect the December 24, 2026 metadata snapshot and change over time.*

---

### hl.blocks

Text.

| Statistic | Value |
|---|---|
| Engine | MergeTree |
| Rows | 1 |
| Size | 1.00 MiB |

| Column | Type | Description |
|---|---|---|
| `block_number` | `UInt32` | Block number. |
"""


class HyperliquidPageRefreshTests(unittest.TestCase):
    now = datetime(2026, 12, 25, 12, 0, tzinfo=timezone.utc)
    tables = {
        "hl.blocks": {"engine": "ReplacingMergeTree", "total_rows": 1234567, "total_bytes": 3 * 1024 ** 3},
        "hl.ingest_coverage": {"engine": "MergeTree", "total_rows": 1, "total_bytes": 1},
    }

    def test_numbers_types_and_count_follow_the_database(self):
        text = refresh_text(HL_PAGE, self.tables, {"hl.blocks": [("block_number", "UInt64")]}, self.now)
        self.assertIn("## Tables and views (1)", text)
        self.assertIn("| `hl.blocks` | Block metadata | 3.00 GiB |", text)
        self.assertIn("| Engine | ReplacingMergeTree |", text)
        self.assertIn("| Rows | 1,234,567 |", text)
        self.assertIn("| `block_number` | `UInt64` | Block number. |", text)
        self.assertIn("last updated 2026-12-25 12:00 UTC", text)

    def test_new_table_or_column_fails(self):
        with self.assertRaisesRegex(HyperliquidPageError, "live column not described: block_time"):
            refresh_text(HL_PAGE, self.tables, {"hl.blocks": [("block_number", "UInt64"), ("block_time", "DateTime")]}, self.now)
        tables = {**self.tables, "hl.new_feed": {"engine": "MergeTree", "total_rows": 1, "total_bytes": 1}}
        with self.assertRaisesRegex(HyperliquidPageError, "live table not on the page: hl.new_feed"):
            refresh_text(HL_PAGE, tables, {"hl.blocks": [("block_number", "UInt64")]}, self.now)


if __name__ == "__main__":
    unittest.main()
