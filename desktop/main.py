"""Actwell for Windows and Linux."""

import sys

if "--pretend-brain" in sys.argv:
    from actwell_app.selftest import pretend_brain

    pretend_brain(sys.argv[-1])
elif "--pretend-vault" in sys.argv:
    from actwell_app.selftest import pretend_vault

    pretend_vault(*sys.argv[-2:])
else:
    from actwell_app.app import main

    main()
