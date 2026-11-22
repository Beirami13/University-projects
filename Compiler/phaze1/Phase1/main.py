#!/usr/bin/env python3
import argparse
import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
from lexer import Lexer, TableError, format_tokens


def cli(files):
    try:
        lex = Lexer.from_dir(os.path.join(BASE, "data"))
    except TableError as exc:
        print(f"بارگذاری جدول‌ها ناموفق بود: {exc}", file=sys.stderr)
        return 2
    for path in files:
        with open(path, encoding="utf-8") as f:
            res = lex.scan(f.read())
        print(f"=== فایل: {path}")
        print(format_tokens(res))
        for e in res.errors:
            print(e)
        print(f"--- تعداد توکن‌ها: {len(res.tokens)}، تعداد خطاها: {len(res.errors)}\n")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cli", nargs="+", metavar="FILE", help="تحلیل فایل‌های ورودی در خط فرمان")
    args = ap.parse_args()
    if args.cli:
        return cli(args.cli)
    try:
        import gui
    except ImportError as exc:
        print(f"رابط گرافیکی به Tkinter نیاز دارد ({exc}).\n"
              "در لینوکس بسته python3-tk را نصب کنید یا از حالت خط فرمان استفاده کنید.")
        return 1
    gui.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
