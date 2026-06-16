#!/usr/bin/env python3
"""
sf.py — shim תאימות לאחור. ה-CLI עבר ל-`sftools/cli.py` (אריזה כחבילה עם
console-script `sf`). הריצה הישנה `python sf.py <command>` עדיין עובדת בדיוק
כמו קודם וקוראת לאותו `main()`.
"""
from sftools.cli import main

if __name__ == "__main__":
    main()
