"""Create or remove Taskling's Windows shortcuts. Called by install.bat / uninstall.bat.

    python shortcuts.py [--startup]   create Desktop + Start menu shortcuts (and start-with-Windows if --startup)
    python shortcuts.py --remove      remove all three shortcuts
"""
import argparse
import os
import sys

import win32com.client

from icon import save_ico

HERE = os.path.dirname(os.path.abspath(__file__))
SHORTCUT_NAME = "Taskling.lnk"
ICON_PATH = os.path.join(HERE, "taskling.ico")
FOLDERS = {"desktop": "Desktop", "start_menu": "Programs", "startup": "Startup"}


def special_folder(name):
    """Resolve a Windows special folder (Desktop, Programs, Startup) for the current user."""
    return win32com.client.Dispatch("WScript.Shell").SpecialFolders(name)


def pythonw():
    """pythonw.exe next to the running interpreter (the .venv one), so the widget starts without a console."""
    candidate = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    return candidate if os.path.exists(candidate) else sys.executable


def create_shortcut(folder):
    """Write Taskling.lnk into folder, pointing at taskling.py run by pythonw."""
    path = os.path.join(folder, SHORTCUT_NAME)
    link = win32com.client.Dispatch("WScript.Shell").CreateShortcut(path)
    link.TargetPath = pythonw()
    link.Arguments = f'"{os.path.join(HERE, "taskling.py")}"'
    link.WorkingDirectory = HERE
    link.IconLocation = ICON_PATH
    link.Description = "Taskling to-do widget"
    link.Save()
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--startup", action="store_true", help="also start Taskling when Windows starts")
    parser.add_argument("--remove", action="store_true", help="remove the shortcuts instead")
    args = parser.parse_args()

    if args.remove:
        for name in FOLDERS.values():
            path = os.path.join(special_folder(name), SHORTCUT_NAME)
            if os.path.exists(path):
                os.remove(path)
                print("removed", path)
        return

    save_ico(ICON_PATH)
    wanted = ["desktop", "start_menu"] + (["startup"] if args.startup else [])
    for key in wanted:
        print("created", create_shortcut(special_folder(FOLDERS[key])))
    if not args.startup:
        # Re-running the installer and answering "no" should turn start-with-Windows off.
        old = os.path.join(special_folder(FOLDERS["startup"]), SHORTCUT_NAME)
        if os.path.exists(old):
            os.remove(old)
            print("removed", old)


if __name__ == "__main__":
    main()
