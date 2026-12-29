from unittest.mock import patch

import frappe

from erpnext.stock.doctype.stock_entry.services import manufacturing
from erpnext.tests.utils import ERPNextTestSuite


class TestPreviousOperationAllocation(ERPNextTestSuite):
	def allocate(self, pool, qty, conversion_factor=1):
		doc = frappe._dict(work_order="WO-1", posting_date="2026-01-01", posting_time="12:00:00")
		row = frappe._dict(item_code="SFG", s_warehouse="WIP", qty=qty, conversion_factor=conversion_factor)
		with (
			patch.object(manufacturing, "get_previous_operation_output_sn_batch", return_value=pool),
			patch.object(frappe, "get_precision", return_value=6),
			patch.object(manufacturing, "SerialBatchCreation") as create,
		):
			create.return_value.make_serial_and_batch_bundle.return_value = frappe._dict(name="Bundle")
			manufacturing.set_previous_operation_serial_batch(doc, row)
			create.assert_called_once()
			return create.call_args.args[0]

	def test_converted_qty_does_not_drop_last_serial(self):
		serials = [f"SN-{i}" for i in range(70)]
		args = self.allocate(frappe._dict(serial_nos=serials, batches={}), 0.7, 90)
		self.assertEqual(args["qty"], 63)
		self.assertEqual(args["serial_nos"], serials[:63])

	def test_batch_remainder_at_stock_precision(self):
		pool = frappe._dict(serial_nos=[], batches={"A": 0.7, "B": 0.1, "C": 2})
		self.assertEqual(self.allocate(pool, 0.8)["batches"], {"A": 0.7, "B": 0.1})
		self.assertEqual(self.allocate(pool, 0.800001)["batches"]["C"], 0.000001)
