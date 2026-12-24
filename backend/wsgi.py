"""WSGI entry point for PythonAnywhere.

In the PythonAnywhere Web tab, open the WSGI configuration file and put this
in it (change the user name):

    import sys
    path = "/home/YOURUSERNAME/kestrel/backend"
    if path not in sys.path:
        sys.path.append(path)
    from wsgi import application
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

# SQLite file next to this file unless KESTREL_DB is set.
os.environ.setdefault("KESTREL_DB", os.path.join(HERE, "kestrel_license.sqlite3"))

from app import app as application  # noqa: E402

__all__ = ["application"]
