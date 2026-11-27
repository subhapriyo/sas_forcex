"""Hides Frappe's Flow (the AI chat Frappe added in v16.60) on ForceX sites.

Frappe has no setting to turn Flow off: it shows to anyone who can read "Flow Session",
and System Managers always can. So ForceX closes Flow's four doors itself, unless
"Hide Flow" is unticked in ForceX Theme Settings (it is ticked by default):

  * the Desk sidebar's Flow button  -> the boot says the user cannot read any Flow doctype
  * the launcher (the Ctrl+I panel)  -> its script tag is removed from app pages
  * the /flow page                   -> 404
  * Flow's API and its documents     -> 403

Nothing in Frappe is changed, so a Frappe update cannot undo this.
The decisions are pure functions (is_flow_path, strip_launcher, drop_flow_doctypes),
unit-tested in tests/test_flow_switch.py; the hooks below only wire them to Frappe.
"""

import logging
import re

import frappe
from frappe import _

_log = logging.getLogger(__name__)

DOCTYPE = "ForceX Theme Settings"
FIELD = "hide_flow"

# The tag frappe/flow/launcher.py appends before </body>
_LAUNCHER_TAG = re.compile(r"<script\b[^>]*flow_launcher\.bundle[^>]*>\s*</script>")
_API_PREFIXES = ("/api/method/frappe.flow.", "/api/v2/method/frappe.flow.")
# Flow's doctypes are all named "Flow …", hence the trailing space (so "Flower" passes)
_DOC_PREFIXES = ("/api/resource/Flow ", "/api/v2/document/Flow ", "/api/v2/doctype/Flow ")


# ---------------------------------------------------------------- pure helpers (unit-tested)
def is_flow_path(path: str) -> bool:
	"""The /flow page, or Flow's API / documents. Look-alikes such as /flows pass."""
	return path == "/flow" or path.startswith(("/flow/", *_API_PREFIXES, *_DOC_PREFIXES))


def is_flow_api(path: str) -> bool:
	"""API calls get 403 (a JSON error); the page gets 404."""
	return path.startswith("/api/")


def strip_launcher(html: str) -> str:
	"""The page without Flow's launcher <script> tag; everything else untouched."""
	return _LAUNCHER_TAG.sub("", html)


def drop_flow_doctypes(user: dict) -> None:
	"""Remove "Flow …" doctypes from the boot's can_read / can_write / … lists, in place."""
	for key, value in list(user.items()):
		if key.startswith("can_") and isinstance(value, list):
			user[key] = [dt for dt in value if not (isinstance(dt, str) and dt.startswith("Flow "))]


# ---------------------------------------------------------------- the switch
def flow_hidden() -> bool:
	"""True unless an admin unticked Hide Flow. An unset value or a missing doctype counts as hidden."""
	try:
		value = frappe.get_cached_doc(DOCTYPE).get(FIELD)
	except Exception:
		return True
	return value is None or bool(int(value))


# ---------------------------------------------------------------- Frappe hooks (hooks.py)
def before_request():
	"""before_request: refuse the /flow page and Flow's API."""
	request = getattr(frappe.local, "request", None)
	path = getattr(request, "path", "") or ""
	if not is_flow_path(path) or not flow_hidden():
		return
	if is_flow_api(path):
		raise frappe.PermissionError(_("Flow is turned off on this site."))
	raise frappe.PageDoesNotExistError


def after_request(response, request):
	"""after_request: take Flow's launcher script out of the page. Never raises."""
	try:
		if response is None or response.direct_passthrough or response.mimetype != "text/html":
			return
		html = response.get_data(as_text=True)
		if "flow_launcher" not in html or not flow_hidden():  # cheap check first
			return
		response.set_data(strip_launcher(html))
	except Exception:
		_log.exception("Could not remove Flow's launcher from %s", getattr(request, "path", "?"))


def extend_bootinfo(bootinfo):
	"""extend_bootinfo: so the Desk shows no Flow button and search offers no Flow documents. Never raises."""
	try:
		if flow_hidden():
			drop_flow_doctypes(bootinfo.get("user") or {})
	except Exception:
		_log.exception("Could not hide Flow in the boot")
