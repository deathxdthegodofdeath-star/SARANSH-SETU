import subprocess
import platform
from typing import Optional, List
from config import AUTHORIZED_USB_SERIAL, USB_CHECK_ENABLED


def get_connected_usb_serials() -> List[str]:
    serials = []
    try:
        if platform.system() == "Windows":
            result = subprocess.run(
                ["wmic", "diskdrive", "where", "MediaType='Removable Media'", "get", "SerialNumber"],
                capture_output=True, text=True, timeout=5
            )
            lines = result.stdout.strip().split("\n")
            for line in lines[1:]:
                serial = line.strip()
                if serial:
                    serials.append(serial)

        elif platform.system() == "Linux":
            result = subprocess.run(
                ["lsblk", "-o", "SERIAL", "-d", "-n"],
                capture_output=True, text=True, timeout=5
            )
            for line in result.stdout.strip().split("\n"):
                serial = line.strip()
                if serial:
                    serials.append(serial)

    except Exception as e:
        print(f"[USB Guard] Error reading USB serials: {e}")

    return serials


def is_authorized_usb_present() -> bool:
    if not USB_CHECK_ENABLED:
        return True

    if AUTHORIZED_USB_SERIAL == "YOUR_USB_SERIAL_HERE":
        print("[USB Guard] WARNING: No USB serial configured in config.py")
        return False

    connected = get_connected_usb_serials()
    return AUTHORIZED_USB_SERIAL in connected


def get_current_usb_serial() -> Optional[str]:
    if not USB_CHECK_ENABLED:
        return "DEV_MODE"
    connected = get_connected_usb_serials()
    if AUTHORIZED_USB_SERIAL in connected:
        return AUTHORIZED_USB_SERIAL
    return None


def list_all_usb_drives():
    print("\n========================================")
    print("     SARANSH SETU - USB Scanner         ")
    print("========================================")
    serials = get_connected_usb_serials()
    if not serials:
        print("No removable USB drives found.")
        print("Please insert your USB drive and try again.")
    else:
        print("Found the following USB drives:")
        for i, s in enumerate(serials, 1):
            print(f"  [{i}] Serial: {s}")
        print("\nCopy the serial number above and paste")
        print("into AUTHORIZED_USB_SERIAL in config.py")
        print("Then set USB_CHECK_ENABLED = True")
    print("========================================\n")


if __name__ == "__main__":
    list_all_usb_drives()
