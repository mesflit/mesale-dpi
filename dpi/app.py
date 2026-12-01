#!/usr/bin/env python3
"""Mesale Unblock: encrypted DNS and DPI bypass for sites the ISP blocks.

A front for the mesale-dpi command. Reading needs no rights; every change goes
through pkexec (polkit action org.mesale.dpi).
"""
import json
import os
import subprocess
import sys
import threading

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk  # noqa: E402

APP_ID = "org.mesale.Dpi"
CLI = os.environ.get("MESALE_DPI_CLI", "/usr/bin/mesale-dpi")


def run(args, root=False):
    """Run mesale-dpi; returns (exit code, output)."""
    argv = (["pkexec", CLI] if root else [CLI]) + args
    try:
        done = subprocess.run(argv, capture_output=True, text=True)
    except OSError as error:
        return 127, str(error)
    return done.returncode, (done.stdout + done.stderr).strip()


def site_row(domain, on_remove):
    row = Adw.ActionRow(title=domain)
    button = Gtk.Button(icon_name="user-trash-symbolic", valign=Gtk.Align.CENTER,
                        tooltip_text="Remove", css_classes=["flat"])
    button.connect("clicked", lambda _b: on_remove(domain))
    row.add_suffix(button)
    return row


class Window(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Unblock", default_width=560, default_height=720)
        self.state, self.busy, self.syncing = None, False, False
        self.user_rows, self.auto_rows = [], []

        header = Adw.HeaderBar()
        self.spinner = Gtk.Spinner()
        header.pack_end(self.spinner)
        refresh = Gtk.Button(icon_name="view-refresh-symbolic", tooltip_text="Refresh")
        refresh.connect("clicked", lambda _b: self.refresh())
        header.pack_start(refresh)

        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)
        self.stack.add_named(self.setup_page(), "setup")
        self.stack.add_named(self.main_page(), "main")
        view = Adw.ToolbarView(content=self.stack)
        view.add_top_bar(header)
        self.toasts = Adw.ToastOverlay(child=view)
        self.set_content(self.toasts)
        self.refresh()

    # ---------------------------------------------------------------- pages
    def setup_page(self):
        page = Adw.StatusPage(
            icon_name="security-high-symbolic", title="Unblock",
            description="Encrypted DNS and a DPI bypass (zapret) for sites your ISP blocks.\n"
                        "Only blocked sites are touched; the rest of your traffic is left alone.")
        button = Gtk.Button(label="Set up", halign=Gtk.Align.CENTER, css_classes=["suggested-action", "pill"])
        button.connect("clicked", lambda _b: self.change(["install"], "Set up"))
        page.set_child(button)
        return page

    def main_page(self):
        page = Adw.PreferencesPage()

        group = Adw.PreferencesGroup()
        self.bypass = Adw.SwitchRow(title="DPI bypass",
                                    subtitle="zapret, only for the sites below and those it finds blocked")
        self.bypass.connect("notify::active", self.bypass_toggled)
        group.add(self.bypass)
        self.dns = Adw.SwitchRow(title="Encrypted DNS",
                                 subtitle="DNS over TLS to Cloudflare and Quad9, past the ISP's DNS block")
        self.dns.connect("notify::active", self.dns_toggled)
        group.add(self.dns)
        page.add(group)

        self.user_group = Adw.PreferencesGroup(title="Blocked sites",
                                               description="Subdomains are included: discord.com covers cdn.discord.com")
        entry = Adw.EntryRow(title="Add a site, such as example.com", show_apply_button=True)
        entry.connect("apply", self.add)
        entry.connect("entry-activated", self.add)
        self.user_group.add(entry)
        page.add(self.user_group)

        self.auto_group = Adw.PreferencesGroup(title="Found automatically",
                                               description="Sites whose connections were cut by DPI join this list by themselves")
        self.auto_empty = Adw.ActionRow(title="None yet", css_classes=["dim-label"])
        self.auto_group.add(self.auto_empty)
        page.add(self.auto_group)

        group = Adw.PreferencesGroup()
        self.about = Adw.ActionRow(title="Version", css_classes=["property"])
        group.add(self.about)
        remove = Adw.ButtonRow(title="Remove", css_classes=["destructive-action"])
        remove.connect("activated", self.uninstall)
        group.add(remove)
        page.add(group)
        return page

    # ---------------------------------------------------------------- state
    def refresh(self):
        def work():
            code, out = run(["status", "--json"])
            try:
                state = json.loads(out) if code == 0 else None
            except json.JSONDecodeError:
                state = None
            GLib.idle_add(self.show, state, out)

        threading.Thread(target=work, daemon=True).start()

    def show(self, state, out):
        if state is None:
            self.toast("Could not read the state: " + out[:160])
            return
        self.state = state
        self.stack.set_visible_child_name("main" if state["installed"] else "setup")
        self.syncing = True
        self.bypass.set_active(state["active"])
        self.dns.set_active(state["dns"])
        self.syncing = False
        self.about.set_subtitle(f"mesale-dpi {state['version']}  ·  zapret {state['zapret']}  ·  DNS over TLS: {state['dot']}")

        for row in self.user_rows:
            self.user_group.remove(row)
        self.user_rows = [site_row(d, self.remove) for d in state["user"]]
        for row in self.user_rows:
            self.user_group.add(row)

        for row in self.auto_rows:
            self.auto_group.remove(row)
        self.auto_rows = [site_row(d, self.remove) for d in state["auto"]]
        for row in self.auto_rows:
            self.auto_group.add(row)
        self.auto_empty.set_visible(not state["auto"])

    # ---------------------------------------------------------------- changes
    def change(self, args, done):
        if self.busy:
            return
        self.busy = True
        self.spinner.set_spinning(True)
        self.stack.set_sensitive(False)

        def work():
            code, out = run(args, root=True)
            GLib.idle_add(self.changed, code, out, done)

        threading.Thread(target=work, daemon=True).start()

    def changed(self, code, out, done):
        self.busy = False
        self.spinner.set_spinning(False)
        self.stack.set_sensitive(True)
        if code == 0:
            self.toast(done)
        elif code in (126, 127):
            self.toast("Not allowed")
        else:
            self.toast((out.splitlines() or [f"Failed ({code})"])[-1].removeprefix("error: "))
        self.refresh()

    def bypass_toggled(self, row, _param):
        if not self.syncing and self.state and row.get_active() != self.state["active"]:
            on = row.get_active()
            self.change(["on" if on else "off"], "DPI bypass on" if on else "DPI bypass off")

    def dns_toggled(self, row, _param):
        if not self.syncing and self.state and row.get_active() != self.state["dns"]:
            on = row.get_active()
            self.change(["dns", "on" if on else "off"], "Encrypted DNS on" if on else "Encrypted DNS off")

    def add(self, entry):
        site = entry.get_text().strip()
        if site:
            entry.set_text("")
            self.change(["add", site], f"{site} added")

    def remove(self, site):
        self.change(["remove", site], f"{site} removed")

    def uninstall(self, _row):
        dialog = Adw.AlertDialog(
            heading="Remove Unblock?",
            body="zapret, the site lists and encrypted DNS are removed. Blocked sites stop opening.")
        dialog.add_response("cancel", "Cancel")
        dialog.add_response("remove", "Remove")
        dialog.set_response_appearance("remove", Adw.ResponseAppearance.DESTRUCTIVE)
        dialog.connect("response", lambda _d, answer: answer == "remove" and self.change(["uninstall"], "Removed"))
        dialog.present(self)

    def toast(self, text):
        self.toasts.add_toast(Adw.Toast(title=GLib.markup_escape_text(text), timeout=4))


class Application(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID)

    def do_activate(self):
        (self.get_active_window() or Window(self)).present()


if __name__ == "__main__":
    sys.exit(Application().run(sys.argv))
