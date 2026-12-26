"""Deskmarshal for Windows and Linux."""

import sys

if "--pretend-brain" in sys.argv:
    from deskmarshal_app.selftest import pretend_brain

    pretend_brain(sys.argv[-1])
elif "--pretend-vault" in sys.argv:
    from deskmarshal_app.selftest import pretend_vault

    pretend_vault(*sys.argv[-2:])
elif "--voice-test" in sys.argv:
    from deskmarshal_app.voicetest import run

    sys.exit(run(sys.argv[sys.argv.index("--voice-test") + 1]))
else:
    from deskmarshal_app.app import main

    main()
