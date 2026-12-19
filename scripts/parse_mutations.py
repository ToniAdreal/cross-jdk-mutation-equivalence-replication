#!/usr/bin/env python3
"""Parse PIT mutations.xml files into mutants.csv + per-run counts.

Usage: parse_mutations.py <data_dir> <out_csv>
Scans <data_dir>/<project>__<Class>__jdk<21|25>[_rerun]/mutations.xml
Numbers come only from PIT raw XML output. Stdlib only.
"""
import csv
import glob
import os
import sys
import xml.etree.ElementTree as ET

FIELDS = [
    "project", "class_short", "jdk", "rerun",
    "mutatedClass", "mutatedMethod", "methodDescription",
    "lineNumber", "mutator", "index", "description",
    "status", "detected", "numberOfTestsRun", "killingTest",
    "sourceFile",
]


def parse_one(path):
    tree = ET.parse(path)
    rows = []
    for m in tree.getroot().iter("mutation"):
        def txt(tag):
            el = m.find(tag)
            return el.text.strip() if el is not None and el.text else ""
        rows.append({
            "mutatedClass": txt("mutatedClass"),
            "mutatedMethod": txt("mutatedMethod"),
            "methodDescription": txt("methodDescription"),
            "lineNumber": txt("lineNumber"),
            "mutator": txt("mutator"),
            "index": txt("index"),
            "description": txt("description"),
            "status": m.get("status", ""),
            "detected": m.get("detected", ""),
            "numberOfTestsRun": m.get("numberOfTestsRun", ""),
            "killingTest": txt("killingTest"),
            "sourceFile": txt("sourceFile"),
        })
    return rows


def main():
    data_dir, out_csv = sys.argv[1], sys.argv[2]
    all_rows = []
    for xml_path in sorted(glob.glob(os.path.join(data_dir, "*", "mutations.xml"))):
        tag = os.path.basename(os.path.dirname(xml_path))
        parts = tag.split("__")
        if len(parts) != 3:
            print(f"WARN skip unparseable dir {tag}", file=sys.stderr)
            continue
        project, short, jdkpart = parts
        rerun = "rerun" if jdkpart.endswith("_rerun") else ""
        jdk = jdkpart.replace("jdk", "").replace("_rerun", "")
        rows = parse_one(xml_path)
        for r in rows:
            r.update({"project": project, "class_short": short, "jdk": jdk, "rerun": rerun})
        all_rows.extend(rows)
        print(f"{tag}: {len(rows)} mutants")
    with open(out_csv, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        for r in all_rows:
            w.writerow({k: r.get(k, "") for k in FIELDS})
    print(f"TOTAL {len(all_rows)} -> {out_csv}")


if __name__ == "__main__":
    main()
