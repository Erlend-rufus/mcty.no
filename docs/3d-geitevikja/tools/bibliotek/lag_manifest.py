#!/usr/bin/env python3
"""Skriver assets/3d/bibliotek/bibliotek.json: én inngang til alt i biblioteket, med størrelser."""
import json
import os

ROT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
BIB = os.path.join(ROT, "assets/3d/bibliotek")


def main():
    grupper, total = {}, 0
    for g in sorted(os.listdir(BIB)):
        d = os.path.join(BIB, g)
        if not os.path.isdir(d):
            continue
        filer = {f: os.path.getsize(os.path.join(d, f)) for f in sorted(os.listdir(d))}
        grupper[g] = {"bytes": sum(filer.values()), "filer": filer}
        total += sum(filer.values())
    ut = {
        "_merknad": "Ressursbibliotek for 3D-scenene. Laget av docs/3d-geitevikja/tools/bibliotek/bygg_bibliotek.sh. "
                    "Kilder og lisenser står i docs/3d-geitevikja/RESSURSER.md. Alt her er CC0 fra Poly Haven eller egenprodusert.",
        "oversikter": {"traer": "traer/traer.json", "materialer": "materialer/materialer.json",
                       "himmel": "himmel/himmel.json", "terreng": "terreng/terreng.json"},
        "terrengoppskrift": "terreng/terrengoppskrift.js",
        "bytes_totalt": total, "grupper": grupper,
    }
    json.dump(ut, open(os.path.join(BIB, "bibliotek.json"), "w"), indent=1, ensure_ascii=False)
    print(f"bibliotek: {total / 1e6:.2f} MB")
    for g, v in grupper.items():
        print(f"  {g}: {v['bytes'] / 1e3:.0f} kB")


if __name__ == "__main__":
    main()
