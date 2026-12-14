# Rebuild SubWink.exe

The Windows x64 GUI launcher is built from launch.c and app.rc. It starts the setup script only on first use, then launches the app using its local virtual environment. The Python modules remain readable and editable.

From the launcher directory with Python 3.12 in a clean development environment, run

    python -m pip install ziglang==0.13.0
    python build.py

The included icon was rendered from ../app/mascot.svg. To regenerate it before building, install PySide6-Essentials and Pillow, then run python icon.py from this directory. Remove any stale app.res before a rebuild. The compiler produces ../SubWink.exe. Do not distribute your .venv or local settings. Target Windows x86-64. Tested build host Linux x86-64. No external signing key is required to rebuild.

From the app directory after installing requirements, run

    python -m unittest discover -s tests
    python main.py --license
