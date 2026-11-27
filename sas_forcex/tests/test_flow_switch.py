"""Unit tests for flow_switch's pure helpers (no site data needed)."""

import unittest

from sas_forcex import flow_switch as fs

LAUNCHER = '<script type="module" src="/assets/frappe/dist/js/flow_launcher.bundle.ABC.js"></script>'


class TestFlowPaths(unittest.TestCase):
	def test_flow_page_and_api_are_blocked(self):
		for p in ("/flow", "/flow/chat/1", "/api/method/frappe.flow.chat.send",
				  "/api/v2/method/frappe.flow.x", "/api/resource/Flow Session/abc"):
			self.assertTrue(fs.is_flow_path(p), p)

	def test_other_paths_pass(self):
		for p in ("", "/app", "/flows", "/flowchart", "/api/method/frappe.client.get", "/api/resource/Flower"):
			self.assertFalse(fs.is_flow_path(p), p)

	def test_api_versus_page(self):
		self.assertTrue(fs.is_flow_api("/api/method/frappe.flow.x"))
		self.assertFalse(fs.is_flow_api("/flow"))


class TestLauncherStrip(unittest.TestCase):
	def test_tag_removed_rest_kept(self):
		html = f"<html><body><p>hi</p>{LAUNCHER}</body></html>"
		self.assertEqual(fs.strip_launcher(html), "<html><body><p>hi</p></body></html>")

	def test_page_without_launcher_unchanged(self):
		html = '<body><script src="/assets/app.js"></script></body>'
		self.assertEqual(fs.strip_launcher(html), html)


class TestBootFilter(unittest.TestCase):
	def test_flow_doctypes_dropped_from_can_lists_only(self):
		user = {"can_read": ["ToDo", "Flow Session", "Flow Message"], "can_write": ["Flow Session"],
				"roles": ["Flow Session"], "name": "a@b.c"}
		fs.drop_flow_doctypes(user)
		self.assertEqual(user["can_read"], ["ToDo"])
		self.assertEqual(user["can_write"], [])
		self.assertEqual(user["roles"], ["Flow Session"])  # not a can_ list: untouched
