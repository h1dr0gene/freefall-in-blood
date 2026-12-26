"""Freefall in Blood for Windows and Linux."""

import sys

if "--pretend-brain" in sys.argv:
    from freefall_app.selftest import pretend_brain

    pretend_brain(sys.argv[-1])
else:
    from freefall_app.app import main

    main()
