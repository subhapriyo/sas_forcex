"""Hides Frappe's Flow (the AI chat Frappe added in v16.60) on ForceX sites.

Frappe has no setting to turn Flow off: it shows to anyone who can read "Flow Session",
and System Managers always can. So ForceX closes Flow's four doors itself, unless
"Hide Flow" is unticked in ForceX Theme Settings (it is ticked by default):

  * the Desk sidebar's Flow button  -> the boot says the user cannot read any Flow doctype
  * the launcher (the Ctrl+I panel)  -> its script tag is removed from app pages
  * the /flow page                   -> 404
  * Flow's API and its documents     -> 403

Nothing in Frappe is changed, so a Frappe update cannot undo this.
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
_DOC_PREFIXES = ("/api/resource/Flow ", "/api/v2/document/Flow ", "/api/v2/doctype/Flow ")


def flow_hidden() -> bool:
	"""True unless an admin unticked Hide Flow. An unset value counts as hidden."""
	try:
		value = frappe.get_cached_doc(DOCTYPE).get(FIELD)
	except Exception:
		return True
	return value is None or bool(int(value))


def before_request():
	"""hooks.py -> before_request: refuse the /flow page and Flow's API."""
	request = getattr(frappe.local, "request", None)
	path = getattr(request, "path", "") or ""
	if not (path == "/flow" or path.startswith(("/flow/", *_API_PREFIXES, *_DOC_PREFIXES))):
		return
	if not flow_hidden():
		return
	if path.startswith("/api/"):
		raise frappe.PermissionError(_("Flow is turned off on this site."))
	raise frappe.PageDoesNotExistError


def after_request(response, request):
	"""hooks.py -> after_request: take Flow's launcher script out of the page. Never raises."""
	try:
		if response is None or response.direct_passthrough or response.mimetype != "text/html":
			return
		html = response.get_data(as_text=True)
		if "flow_launcher" not in html or not flow_hidden():
			return
		response.set_data(_LAUNCHER_TAG.sub("", html))
	except Exception:
		_log.exception("Could not remove Flow's launcher from %s", getattr(request, "path", "?"))


def extend_bootinfo(bootinfo):
	"""hooks.py -> extend_bootinfo: drop Flow doctypes from the user's permission lists,
	so the Desk shows no Flow button and search offers no Flow documents. Never raises."""
	try:
		if not flow_hidden():
			return
		user = bootinfo.get("user") or {}
		for key, value in list(user.items()):
			if key.startswith("can_") and isinstance(value, list):
				user[key] = [dt for dt in value if not (isinstance(dt, str) and dt.startswith("Flow "))]
	except Exception:
		_log.exception("Could not hide Flow in the boot")
