"""Shared by the page modules (music, numbers, itineraries, road trip, skate): a handle on the running build."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def build_module():
    """The build module that is running (build.py as a script, or imported by the tests)."""
    m = sys.modules.get('__main__')
    if m is not None and hasattr(m, 'filter_bar') and hasattr(m, 'ROUTES'):
        return m
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    import build
    return build
