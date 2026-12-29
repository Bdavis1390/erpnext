from unittest.mock import patch

import frappe
from erpnext.tests.utils import ERPNextTestSuite

from erpnext.stock.doctype.stock_entry.services.manufacturing import ManufactureStockEntry


class TestMaterialBatchSplit(ERPNextTestSuite):
	def split(self, qty, batches):
		doc = frappe.new_doc("Stock Entry")
		doc.set("items", [])
		row = frappe._dict(stock_uom="Kg", batches=batches)
		with patch.object(frappe, "get_precision", return_value=6):
			ManufactureStockEntry(doc).split_items_based_on_batches(qty, {}, row)
		return [(item.batch_no, item.qty) for item in doc.items]

	def test_partial_draw_keeps_remaining_quantity(self):
		batches = {"A": 2, "B": 5}
		self.assertEqual(self.split(3, batches), [("A", 2), ("B", 1)])
		self.assertEqual(batches, {"A": 0, "B": 4})

	def test_roundoff_does_not_draw_from_another_batch(self):
		batches = {"A": 0.7, "B": 0.1, "C": 5}
		self.assertEqual(self.split(0.8, batches), [("A", 0.7), ("B", 0.1)])
		self.assertEqual(batches["C"], 5)

	def test_one_unit_of_precision_still_draws_from_next_batch(self):
		rows = self.split(1.000001, {"A": 1, "B": 2})
		self.assertEqual(len(rows), 2)
		self.assertEqual(rows[1][0], "B")
		self.assertAlmostEqual(rows[1][1], 0.000001, places=9)

	def test_repeated_partial_draw_skips_depleted_lot(self):
		batches = {"A": 0.8, "B": 2}
		self.split(0.7, batches)
		self.split(0.1, batches)
		self.assertEqual(self.split(1, batches), [("B", 1)])
		self.assertAlmostEqual(batches["A"], 0)
		self.assertEqual(batches["B"], 1)

	def test_consumption_keeps_next_source_untouched(self):
		service = ManufactureStockEntry(frappe.new_doc("Stock Entry"))
		for tracked in (False, True):
			with self.subTest(tracked=tracked), patch.object(frappe, "get_precision", return_value=6):
				buckets = [frappe._dict(qty=q, batches={"A": q}) for q in (0.7, 0.1, 0.25)]
				if tracked:
					service._deduct_consumed_batch_qty(buckets, "A", 0.8)
					self.assertEqual(buckets[-1].batches["A"], 0.25)
				else:
					service._deduct_consumed_qty(buckets, 0.8)
				self.assertEqual(buckets[-1].qty, 0.25)
