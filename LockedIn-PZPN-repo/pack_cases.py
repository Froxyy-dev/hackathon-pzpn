"""Eksport dokładnie N zweryfikowanych testów etapu 2 wraz z osobną tabelą wyników."""
import argparse
import csv
from collections import Counter
from hashlib import sha256
import io
import json
from pathlib import Path
import tempfile
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from pzpn2026.validator import validate, PASS

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "out/challenge"
SIZES = {"K3": (16,20,24), "K4": (9,17,25), "K23": (16,25)}
PREFIX = "pzpn2026/tests/"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def verify(data, answer, expected=None):
    report = validate(data, answer, expected)
    require(report["verdict"] == PASS and not report["warnings"], str(report["summary"]))
    if expected:
        require(report["conditions"][expected["condition"]]["score"] == 1, "ocena poniżej 1")
    return report


def scope(data, cat):
    n = len(data["teams"])
    require(n in SIZES[cat] and data["scored"] == [cat] and data["legs"] in (1,2), "zakres")
    require(n%2 == 0 or data.get("allow_byes") is True, "pauzy")
    require(data.get("schema_version","1.0") == "1.0", "wersja")
    if cat != "K23":
        require("previous_schedule" not in data and "new_tv_picks" not in data, "tryb")
        return
    require(data["mode"] == "in_season" and data["legs"] == 1 and data["played_rounds"] == 6,
            "parametry naprawy")
    require(data["new_tv_picks"] and all(p["round"]>6 for p in data["new_tv_picks"]), "TV")
    require(data["home_forbidden"] and all(t>6 for rule in data["home_forbidden"]
                                            for t in rule["rounds"]), "stadion")
    require(any(p["team"] == g["home"] and g["round"] in p["rounds"]
                for p in data["home_forbidden"] for g in data["previous_schedule"]),
            "zamknięcie bez kolizji z poprzednim planem")
    old = {k:v for k,v in data.items() if k not in
           ("mode","previous_schedule","played_rounds","new_tv_picks","home_forbidden")}
    verify(dict(old, scored=[]), dict(status="FEASIBLE",matches=data["previous_schedule"]))


def reference(data, exp):
    if exp["status"] == "FEASIBLE":
        return dict(status="FEASIBLE", matches=exp["reference_solution"])
    return dict(status="INFEASIBLE_PROVEN", conflict=[p["id"] for p in data["tv_picks"]])


def prepare(row, conflicts=False):
    folder = OUT / "candidates" / row["source"] / row["id"]
    raw = (folder/"input.json").read_bytes()
    require(sha256(raw).hexdigest() == row["input_sha256"], "nieaktualny ranking")
    data = json.loads(raw)
    cat = row["category"]
    scope(data, cat)
    data["schema_version"] = "1.0"
    meta = json.loads((folder/"meta.json").read_text())
    require(meta["id"] == row["id"] and meta["expected_status"] == row["expected_status"], "metadane")
    if row["expected_status"] == "INFEASIBLE_PROVEN":
        require(conflicts and cat == "K4", "sprzeczny K4, opcja --conflicts")
        from hard_cases import check_proof
        check_proof(data,meta["proof_type"],meta["rounds"],meta["teams"],meta["proof"])
        exp = dict(condition=cat,status=row["expected_status"],description=meta["proof"])
        verify(data, reference(data, exp), exp)
        return data, exp
    require(row["expected_status"] == "FEASIBLE", "status")
    exp = dict(condition=cat,status="FEASIBLE",description=meta["description"])
    answers = {}
    paths = [folder/"witness.json"]
    for run in ("runs","runs-full"):
        paths.extend(sorted((OUT/run/row["id"]).glob("*.json")))
    for path in paths:
        ans = json.loads(path.read_text())
        report = verify(data, ans)
        cost = report["changed_matches" if cat == "K23" else "breaks"]
        answers[cost] = ans["matches"]
    if cat != "K4":
        require(len(answers)>1, "brak dwóch różnych wyników")
        exp["changes" if cat=="K23" else "breaks"] = dict(
            baseline=max(answers),target=min(answers),target_proven=False)
    exp["reference_solution"] = answers[min(answers)]
    verify(data, dict(status="FEASIBLE",matches=exp["reference_solution"]), exp)
    return data, exp


def current_rows(rows, digest):
    """Przepuść wyłącznie ukończone pomiary tego wariantu solvera i walidatora."""
    return [row for row in rows if not row.get("refresh_pending")
            and row.get("current", {}).get("code_sha256") == digest]


def eligible(rows, conflicts=False):
    seen = set()
    for row in rows:
        try:
            data, exp = prepare(row, conflicts)
            key = json.dumps(data,sort_keys=True)
            require(key not in seen, "duplikat")
            seen.add(key)
            yield row, data, exp
        except (ValueError, KeyError, TypeError, OSError) as exc:
            print("Pominięto",row["id"],exc)


def diversify(cases):
    """Najpierw po jednym z każdej kategorii, potem po jednym z każdej rodziny."""
    selected = []
    categories = set()
    counts = Counter()
    remaining = []
    for case in cases:
        row = case[0]
        cat = row["category"]
        family = (cat, row["family"].rstrip("0123456789"))
        counts[family] += 1
        if cat not in categories:
            categories.add(cat)
            selected.append(case)
        else:
            remaining.append((counts[family], case))
    selected.extend(case for _, case in sorted(remaining, key=lambda x: x[0]))
    return selected


def audit(path, count):
    with ZipFile(path) as z:
        index = json.loads(z.read(PREFIX+"index.json"))
        require(len(index) == count and len(z.namelist()) == 2*count+1
                and len(set(z.namelist())) == 2*count+1, "liczba plików")
        for entry in index:
            data = json.loads(z.read(PREFIX+entry["input"]))
            exp = json.loads(z.read(PREFIX+entry["expected"]))
            scope(data,entry["condition"])
            verify(data,reference(data,exp),exp)


def export(cases, name, start=3):
    index, files, numbers = [], {}, Counter()
    table = io.StringIO()
    writer = csv.writer(table)
    writer.writerow(["test","id","trudność","rodzina","B","T","opis","pomiar","kod solvera","oczekuje na odświeżenie"])
    for row,data,exp in cases:
        cat = row["category"]
        test = f"{cat}_{start+numbers[cat]:02}"
        numbers[cat] += 1
        stem = f"{cat}/{test}"
        breaks = exp.get("breaks",{})
        scale = exp.get("changes",breaks)
        entry = dict(test=test,condition=cat,input=stem+".input.json",expected=stem+".expected.json",
                     teams=len(data["teams"]),legs=data["legs"],scored=[cat],status=exp["status"],
                     breaks_baseline=breaks.get("baseline"),breaks_target=breaks.get("target"),
                     target_proven=breaks.get("target_proven"),minimal_conflicts=None,
                     description=exp["description"])
        index.append(entry)
        files[entry["input"]] = data
        files[entry["expected"]] = dict(test=test,**exp)
        writer.writerow([test,row["id"],row["score"],row["family"],scale.get("baseline"),
                         scale.get("target"),exp["description"],row["reason"],row.get("current",{}).get("code_sha256"),
                         "tak" if row.get("refresh_pending") else "nie"])
    files["index.json"] = index
    with tempfile.TemporaryDirectory(dir=OUT) as tmp:
        path = Path(tmp)/"cases.zip"
        with ZipFile(path,"w") as z:
            for filename,obj in files.items():
                z.writestr(ZipInfo(PREFIX+filename),json.dumps(obj,ensure_ascii=False,indent=2)+"\n",
                           compress_type=ZIP_DEFLATED)
        audit(path,len(index))
        path.replace(OUT/(name+".zip"))
        csvfile = Path(tmp)/"summary.csv"
        csvfile.write_text(table.getvalue(),encoding="utf-8-sig")
        csvfile.replace(OUT/(name+".csv"))
    print(name,len(index),dict(numbers))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int)
    parser.add_argument("--start",type=int,default=3)
    parser.add_argument("--diverse", action="store_true")
    parser.add_argument("--full",action="store_true")
    parser.add_argument("--conflicts", action="store_true",help="dopuść dowiedzione sprzeczności K4")
    parser.add_argument("--current", action="store_true",
                        help="tylko wyniki bieżącego pakietu solver, solver.py i check.py")
    args = parser.parse_args()
    rows = json.loads((OUT/("ranking.full.json" if args.full else "ranking.json")).read_text())
    if args.current:
        from rank_cases import sources
        digest = sources(False)[0]
        rows = current_rows(rows, digest)
    cases = list(eligible(rows,args.conflicts))
    if args.diverse:
        cases = diversify(cases)
    count = len(cases) if args.count is None else args.count
    if not 1 <= count <= len(cases) or args.start < 1:
        parser.error(f"dostępne {len(cases)}, liczba i numer początkowy muszą być dodatnie")
    name = ("full-" if args.full else "") + ("mix" if args.diverse else "top")
    if args.current:
        name += "-" + digest[:12]
    if args.conflicts:
        name += "-conflicts"
    export(cases[:count],name+("-all" if args.count is None else f"-{count}"),args.start)


if __name__ == "__main__":
    main()
