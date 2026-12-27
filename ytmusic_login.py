"""Launcher used by PyInstaller (relative imports do not work in a script entry point)."""

from ytlogin.gui import main

if __name__ == "__main__":
    main()
