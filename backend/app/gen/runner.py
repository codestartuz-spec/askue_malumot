# -*- coding: utf-8 -*-
"""
Generatsiyani alohida jarayonda ishga tushirish (worker shuni subprocess sifatida chaqiradi):

    python -m app.gen.runner --in <papka> --out <papka> --date 2026-12-02 [--only details|area] [--no-excel]

Jurnal stdout ga yoziladi, jarayon foizi `@@PROGRESS <foiz>|<bosqich>` qatorlari bilan (GEN_PROGRESS=1 bo'lganda).
Natija xulosasi <out>/summary.json ga yoziladi. Chiqish kodi: 0 — muvaffaqiyatli.
"""
import argparse
import json
import os
import sys
import time
import traceback
import zipfile
from datetime import datetime
from pathlib import Path

os.environ.setdefault("GEN_PROGRESS", "1")

from . import area, config, progress, result            # noqa: E402
from .main import log, parse_date, precheck, reference_time, run_details   # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="inp", required=True, help="kiruvchi hisobotlar papkasi")
    ap.add_argument("--out", required=True, help="natija papkasi")
    ap.add_argument("--date", required=True, help="sana (YYYY-MM-DD yoki KK.OO.YYYY)")
    ap.add_argument("--only", choices=["details", "area"], help="faqat bitta hisobot")
    ap.add_argument("--no-excel", action="store_true", help="Excel yozilmasin (faqat CSV)")
    args = ap.parse_args(argv)
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass
    day = parse_date(args.date)
    if day.date() > datetime.now().date():
        log("XATO: kelajak sanasi bo'lmaydi")
        return 1
    args.limit = 0
    args.excel = not args.no_excel
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    config.configure(args.inp, out_dir)
    today = reference_time(day)
    progress.emit(0.5, "Fayllar tekshirilmoqda")
    problems = precheck(args.only)
    if problems:
        log("XATO: quyidagi fayl/papkalar topilmadi:")
        for m in problems:
            log("   " + m)
        return 1
    t0 = time.time()
    both = args.only is None
    jobs = []
    if args.only in (None, "area"):
        jobs.append(lambda: area.run(today, out_dir, log=log, span=progress.Span(3, 20) if both else progress.Span(3, 100),
                                     excel=args.excel))
    if args.only in (None, "details"):
        jobs.append(lambda: run_details(args, today, out_dir,
                                        span=progress.Span(20, 100) if both else progress.Span(3, 100)))
    rc = 0
    for job in jobs:
        try:
            rc |= job()
        except (ValueError, zipfile.BadZipFile) as e:
            log("XATO: %s" % e)
            rc |= 1
        except MemoryError:
            log("XATO: xotira yetmadi")
            rc |= 1
        except Exception as e:  # noqa: BLE001
            log("XATO: kutilmagan xato: %s: %s" % (type(e).__name__, e))
            traceback.print_exc()
            rc |= 1
    if rc == 0:
        result.DATA["seconds"] = round(time.time() - t0, 1)
        result.DATA["date"] = day.strftime("%Y-%m-%d")
        result.DATA["excel"] = args.excel
        (out_dir / "summary.json").write_text(json.dumps(result.DATA, ensure_ascii=False, indent=1), encoding="utf-8")
        progress.emit(100, "Tayyor")
        progress.done()
    return rc


if __name__ == "__main__":
    sys.exit(main())
