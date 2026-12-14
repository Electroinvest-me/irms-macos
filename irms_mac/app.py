"""macOS menu-bar launcher. Credentials and signatures are handled natively."""

from pathlib import Path
import os
import sys
import tempfile

from AppKit import (NSAlert, NSApplication, NSApplicationActivationPolicyAccessory,
                    NSMenu, NSMenuItem, NSObject, NSStatusBar, NSVariableStatusItemLength,
                    NSWorkspace, NSOpenPanel, NSSavePanel, NSModalResponseOK,
                    NSComboBox, NSView, NSMakeRect)
from Foundation import NSURL

from . import __version__
from .keychain import NativeBackend, SigningError
from .server import Companion, MAX_DOCUMENT
from .signing import sign_pdf


class Delegate(NSObject):
    def applicationDidFinishLaunching_(self, _):
        self.companion = Companion()
        try:
            self.companion.start()
        except SigningError as error:
            self.show_message("IRMS Mac nije pokrenut", str(error))
            NSApplication.sharedApplication().terminate_(None)
            return
        self.item = NSStatusBar.systemStatusBar().statusItemWithLength_(NSVariableStatusItemLength)
        self.item.button().setTitle_("IRMS")
        menu = NSMenu.alloc().init()
        for title, action in [("Status i sertifikati…", "status:"),
                              ("Potpiši PDF fajl…", "signFile:"),
                              ("Uputstvo…", "instructions:")]:
            item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(title, action, "")
            item.setTarget_(self)
            menu.addItem_(item)
        menu.addItem_(NSMenuItem.separatorItem())
        quit_item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_("Zaustavi IRMS Mac", "quit:", "q")
        quit_item.setTarget_(self)
        menu.addItem_(quit_item)
        self.item.setMenu_(menu)
        # Opening the app confirms only that the service is ready. Every real
        # signing operation still requires its own native document review.
        self.status_(None)

    def show_message(self, title, text):
        NSApplication.sharedApplication().activateIgnoringOtherApps_(True)
        alert = NSAlert.alloc().init()
        alert.setMessageText_(title)
        alert.setInformativeText_(text)
        alert.addButtonWithTitle_("U redu")
        alert.runModal()

    def status_(self, _):
        try:
            certificates = self.companion.certificates()
            names = "\n".join("• " + c["IssuedTo"] for c in certificates) or "Nema dostupnih važećih sertifikata za IRMS."
        except SigningError as error:
            names = str(error)
        text = (
            f"Lokalni servis je pokrenut na localhost:8984.\n\n{names}\n\n"
            f"{self.companion.last_status}\n\n"
            f"Nezavisna aplikacija {__version__}. Prihvatanje potpisa na IRMS-u treba potvrditi probom.\n"
            "Za svaki potpis prikazuje se dokument i traži vaša potvrda."
        )
        NSApplication.sharedApplication().activateIgnoringOtherApps_(True)
        alert = NSAlert.alloc().init()
        alert.setMessageText_("IRMS Mac — probna verzija")
        alert.setInformativeText_(text)
        alert.addButtonWithTitle_("U redu")
        alert.addButtonWithTitle_("Potpiši PDF fajl…")
        if alert.runModal() == 1001:
            self.signFile_(None)

    def applicationShouldHandleReopen_hasVisibleWindows_(self, app, has_windows):
        self.status_(None)
        return True

    def instructions_(self, _):
        root = Path(sys._MEIPASS) if getattr(sys, "frozen", False) else Path(__file__).resolve().parents[1]
        NSWorkspace.sharedWorkspace().openURL_(NSURL.fileURLWithPath_(str(root / "UPUTSTVO.txt")))

    def signFile_(self, _):
        if not self.companion.signing_lock.acquire(blocking=False):
            self.show_message("Potpisivanje je u toku", "Prvo dovršite potvrdu drugog dokumenta.")
            return
        temporary = None
        try:
            app = NSApplication.sharedApplication()
            app.activateIgnoringOtherApps_(True)
            panel = NSOpenPanel.openPanel()
            panel.setTitle_("Izaberite PDF za potpisivanje")
            panel.setAllowedFileTypes_(["pdf"])
            panel.setAllowsMultipleSelection_(False)
            panel.setCanChooseDirectories_(False)
            if panel.runModal() != NSModalResponseOK:
                return
            source = Path(str(panel.URL().path()))
            if not 0 < source.stat().st_size <= MAX_DOCUMENT:
                raise SigningError("PDF mora imati najviše 10 MB.")
            backend = NativeBackend(source="local-file")
            identities = backend.identities()
            if not identities:
                raise SigningError("Nema dostupnog važećeg sertifikata za potpisivanje.")
            identity = identities[0]
            if len(identities) > 1:
                alert = NSAlert.alloc().init()
                alert.setMessageText_("Izaberite sertifikat")
                combo = NSComboBox.alloc().initWithFrame_(NSMakeRect(0, 0, 430, 28))
                combo.addItemsWithObjectValues_([i.name for i in identities])
                combo.setEditable_(False)
                combo.selectItemAtIndex_(0)
                alert.setAccessoryView_(combo)
                alert.addButtonWithTitle_("Nastavi")
                alert.addButtonWithTitle_("Odustani")
                if alert.runModal() != 1000:
                    return
                identity = identities[combo.indexOfSelectedItem()]
            save = NSSavePanel.savePanel()
            save.setTitle_("Sačuvaj potpisani PDF kao novi fajl")
            save.setNameFieldStringValue_(source.stem + "_potpisano.pdf")
            save.setDirectoryURL_(panel.URL().URLByDeletingLastPathComponent())
            save.setAllowedFileTypes_(["pdf"])
            if save.runModal() != NSModalResponseOK:
                return
            destination = Path(str(save.URL().path()))
            if destination.resolve() == source.resolve():
                raise SigningError("Izaberite drugo ime da biste sačuvali originalni PDF.")
            signed = sign_pdf(source.read_bytes(), identity, backend, {
                "Reason": "Dokument za IRMS", "IsPdfSignatureVisual": False,
            })
            with tempfile.NamedTemporaryFile(dir=destination.parent, prefix=".irms-", delete=False) as out:
                temporary = Path(out.name)
                out.write(signed)
            os.replace(temporary, destination)
            temporary = None
            self.show_message("PDF je potpisan", (
                f"Sačuvan je novi fajl:\n{destination.name}\n\n"
                "Priložite taj fajl IRMS zahtjevu. Prihvatanje i podnošenje provjerite na portalu."
            ))
        except SigningError as error:
            self.show_message("PDF nije potpisan", str(error))
        except (OSError, ValueError):
            self.show_message("PDF nije sačuvan", "Provjerite izabrani fajl i lokaciju za čuvanje.")
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
            self.companion.signing_lock.release()

    def quit_(self, _):
        NSApplication.sharedApplication().terminate_(None)

    def applicationWillTerminate_(self, _):
        self.companion.stop()


def main():
    app = NSApplication.sharedApplication()
    app.setActivationPolicy_(NSApplicationActivationPolicyAccessory)
    delegate = Delegate.alloc().init()
    app.setDelegate_(delegate)
    app.run()

