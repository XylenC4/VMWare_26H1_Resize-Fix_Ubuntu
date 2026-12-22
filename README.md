# VMware display resize fix

Makes an Ubuntu (XFCE, X11) guest resize its display automatically to fit the VMware window.

## The problem

Xorg picks the legacy `vmware` display driver (`xserver-xorg-video-vmware`). On recent Ubuntu that driver is built without KMS, so it turns off RandR 1.2. VMware Tools can't change the resolution without RandR 1.2, so the screen stays at 800x600 even with open-vm-tools installed.

Check whether a machine has the problem:

```
xrandr | head -2
```

- Output named `default` at 800x600: the machine has the problem.
- Output named `Virtual-1`: resizing already works.

## The fix

`setup_vmware_resize.py` makes Xorg use the `modesetting` driver, which works with the `vmwgfx` kernel driver.

## Usage

On the new VM, with the shared folder mounted:

```
sudo python3 /mnt/hgfs/Share/vmware-resize-fix/setup_vmware_resize.py
```

Run it with `sudo` from your normal user account, not from a root shell. That way it can also reset your XFCE display settings.

When it's done, reboot or log out and back in. Then make sure **View → Autosize → Autofit Guest** is turned on in VMware.

### Options

| Option | Effect |
|---|---|
| `--no-reboot` | Don't ask to reboot at the end |
| `--undo` | Revert the changes |
| `--force` | Run even if the machine isn't detected as a VMware guest |

Running the script more than once is safe: steps that are already done get skipped.

## What it changes

1. Installs `open-vm-tools` and `open-vm-tools-desktop` if they're missing, and enables the `open-vm-tools` service.
2. Creates `/etc/X11/xorg.conf.d/20-vmware-modesetting.conf`:
   ```
   Section "Device"
       Identifier "VMware SVGA"
       Driver "modesetting"
   EndSection
   ```
3. Moves `~/.config/xfce4/xfconf/xfce-perchannel-xml/displays.xml` to `displays.xml.bak`, so XFCE doesn't restore the old 800x600 layout.

## Undo

```
sudo python3 /mnt/hgfs/Share/vmware-resize-fix/setup_vmware_resize.py --undo
```

This removes the Xorg config file and restores `displays.xml`. Log out or reboot afterwards.

## Troubleshooting

- **`/mnt/hgfs/Share` is missing.** Turn on Shared Folders in the VM settings. If it's still missing, mount it by hand:
  ```
  sudo mkdir -p /mnt/hgfs
  sudo vmhgfs-fuse .host:/ /mnt/hgfs -o allow_other
  ```
- **The screen still doesn't resize.** Confirm you're in an X11 session (`echo $XDG_SESSION_TYPE`) and that `vmtoolsd -n vmusr` is running (`ps aux | grep vmusr`).

Tested on Ubuntu 26.10 (Xubuntu) with open-vm-tools 13.0.10.

## License

MIT, see [LICENSE](LICENSE).
