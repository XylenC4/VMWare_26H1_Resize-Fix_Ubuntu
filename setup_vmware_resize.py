#!/usr/bin/env python3
"""Set up automatic display resizing for an Ubuntu/XFCE (X11) guest on VMware.

What it does (all steps are idempotent):
  1. Installs open-vm-tools and open-vm-tools-desktop if missing.
  2. Writes /etc/X11/xorg.conf.d/20-vmware-modesetting.conf so Xorg uses the
     'modesetting' driver (with vmwgfx KMS) instead of the legacy 'vmware'
     driver, which on recent Ubuntu is built without KMS/RandR 1.2 and gets
     stuck at 800x600.
  3. Backs up the user's saved XFCE display profile (displays.xml) so it can't
     force the old resolution.
  4. Enables the open-vm-tools service and optionally reboots.

Usage:  sudo python3 setup_vmware_resize.py [--no-reboot] [--undo]
Undo:   sudo python3 setup_vmware_resize.py --undo
"""
import argparse
import os
import pwd
import shutil
import subprocess
import sys
from pathlib import Path

CONF = Path("/etc/X11/xorg.conf.d/20-vmware-modesetting.conf")
CONF_TEXT = """Section "Device"
    Identifier "VMware SVGA"
    Driver "modesetting"
EndSection
"""
PACKAGES = ["open-vm-tools", "open-vm-tools-desktop"]
DISPLAYS_REL = ".config/xfce4/xfconf/xfce-perchannel-xml/displays.xml"


def run(cmd, check=True):
    print("+", " ".join(cmd))
    return subprocess.run(cmd, check=check)


def is_vmware():
    try:
        out = subprocess.run(["systemd-detect-virt"], capture_output=True, text=True).stdout.strip()
        if out:
            return out == "vmware"
    except FileNotFoundError:
        pass
    try:
        return "VMware" in Path("/sys/class/dmi/id/sys_vendor").read_text()
    except OSError:
        return False


def target_home():
    user = os.environ.get("SUDO_USER")
    if not user or user == "root":
        return None
    return Path(pwd.getpwnam(user).pw_dir)


def pkg_installed(pkg):
    r = subprocess.run(["dpkg-query", "-W", "-f=${Status}", pkg], capture_output=True, text=True)
    return "install ok installed" in r.stdout


def install_packages():
    missing = [p for p in PACKAGES if not pkg_installed(p)]
    if not missing:
        print("open-vm-tools already installed.")
        return
    run(["apt-get", "update"])
    run(["apt-get", "install", "-y", *missing])


def write_conf():
    if CONF.exists() and CONF.read_text() == CONF_TEXT:
        print(f"{CONF} already in place.")
        return
    CONF.parent.mkdir(parents=True, exist_ok=True)
    CONF.write_text(CONF_TEXT)
    print(f"Wrote {CONF}")


def backup_displays(home):
    if home is None:
        print("Run via sudo from your normal user to also reset the XFCE display profile; skipping.")
        return
    f = home / DISPLAYS_REL
    if f.exists():
        bak = f.with_name(f.name + ".bak")
        shutil.move(str(f), str(bak))
        print(f"Moved {f} -> {bak}")
    else:
        print("No saved XFCE display profile to reset.")


def undo(home):
    if CONF.exists():
        CONF.unlink()
        print(f"Removed {CONF}")
    if home:
        bak = home / (DISPLAYS_REL + ".bak")
        if bak.exists():
            shutil.move(str(bak), str(home / DISPLAYS_REL))
            print(f"Restored {home / DISPLAYS_REL}")
    print("Log out or reboot to apply.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-reboot", action="store_true", help="don't offer to reboot at the end")
    ap.add_argument("--undo", action="store_true", help="revert the changes")
    ap.add_argument("--force", action="store_true", help="run even if not detected as a VMware guest")
    args = ap.parse_args()

    if os.geteuid() != 0:
        sys.exit("Please run with sudo: sudo python3 " + sys.argv[0])

    home = target_home()
    if args.undo:
        undo(home)
        return

    if not is_vmware() and not args.force:
        sys.exit("This does not look like a VMware guest (use --force to override).")

    install_packages()
    run(["systemctl", "enable", "--now", "open-vm-tools"], check=False)
    write_conf()
    backup_displays(home)

    print("\nDone. After reboot/re-login, enable View > Autosize > Autofit Guest in VMware.")
    print("Check with: xrandr   (output should be 'Virtual-1', not 'default')")
    if not args.no_reboot and sys.stdin.isatty():
        if input("Reboot now? [y/N] ").strip().lower() == "y":
            run(["systemctl", "reboot"])


if __name__ == "__main__":
    main()
