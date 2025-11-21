# zamienniki_logic.py
# -*- coding: utf-8 -*-
"""
Logika wczytywania / deduplikacji / wyliczania keep=1 dla zamienników.
Wejście: pliki typu EXPZAMIE (status;towar1;towar2;keep) lub podobne TXT/CSV.
Wyjście: lista słowników: {"status","code1","code2","keep"}.
"""

from collections import defaultdict
from typing import List, Dict, Tuple

from prefixes_mp import transform_symbol


Row = Dict[str, str]


def load_substitutions_file(path: str, supplier: str = "MP", start_line: int = 1) -> List[Row]:
    """
    Wczytuje plik TXT/CSV z zamiennikami.
    - pomija linie puste oraz zaczynające się od '#'
    - pomija nagłówki typu 'status;towar1;towar2;keep'
    - normalizuje symbole przez prefixes_mp.transform_symbol()
    - usuwa duplikaty (status, code1, code2)
    """
    rows: List[Row] = []
    seen = set()

    with open(path, "r", encoding="utf-8") as f:
        lines = f.readlines()

    data = lines[start_line - 1 :]

    for raw in data:
        line = raw.strip()
        if not line:
            continue
        if line.startswith("#"):
            continue

        parts = line.split(";")
        # ogarniamy też krótsze/uboższe formaty
        while len(parts) < 3:
            parts.append("")
        status_raw, code1_raw, code2_raw = (p.strip() for p in parts[:3])

        # nagłówek?
        if status_raw.lower() == "status" and code1_raw.lower().startswith("towar"):
            continue

        # normalizacja statusu
        if status_raw not in ("", "1", "2"):
            status = ""
        else:
            status = status_raw

        if not code1_raw or not code2_raw:
            continue

        # transformacja symboli (prefiks na koniec) – głównie dla MP,
        # ale w praktyce nie zaszkodzi też innym listom
        code1 = transform_symbol(code1_raw)
        code2 = transform_symbol(code2_raw)

        key = (status, code1, code2)
        if key in seen:
            continue
        seen.add(key)

        rows.append(
            {
                "status": status,
                "code1": code1,
                "code2": code2,
                "keep": "",
            }
        )

    return rows


def collapse_rows(rows: List[Row]) -> List[Row]:
    """
    Deduplikacja i uproszczenie listy:
    - jeżeli dla pary (A,B) występuje zarówno A->B jak i B->A ze statusem '2',
      zamieniamy to na jedną relację (status '1') w kolejności alfabetycznej.
    - dla tej samej pary (A,B) jeżeli występują różne statusy, kolejność priorytetów:
      '' > '1' > '2'
    """
    # grupujemy po nieuporządkowanej parze (A,B)
    grouped = defaultdict(list)
    for r in rows:
        a = r["code1"]
        b = r["code2"]
        if not a or not b:
            continue
        key = tuple(sorted((a, b)))
        grouped[key].append(r)

    result: List[Row] = []

    for (a_sorted, b_sorted), group in grouped.items():
        # sprawdzamy, czy mamy obie strony statusu '2'
        has_ab_2 = any(r["status"] == "2" and r["code1"] == a_sorted and r["code2"] == b_sorted for r in group)
        has_ba_2 = any(r["status"] == "2" and r["code1"] == b_sorted and r["code2"] == a_sorted for r in group)

        if has_ab_2 and has_ba_2:
            # przykład pętli jednokierunkowej w obie strony -> robimy jedną '1'
            result.append(
                {
                    "status": "1",
                    "code1": a_sorted,
                    "code2": b_sorted,
                    "keep": "",
                }
            )
            continue

        # w przeciwnym razie wybieramy najlepszy wiersz wg priorytetu statusów
        best_status_order = {"": 3, "1": 2, "2": 1}
        best_row = None
        best_score = -1
        for r in group:
            score = best_status_order.get(r["status"], 0)
            if score > best_score:
                best_row = r
                best_score = score

        if best_row is None:
            continue

        # unifikujemy kolejność code1/code2 tylko w przypadku statusu "" lub "1"
        if best_row["status"] in ("", "1"):
            c1, c2 = sorted((best_row["code1"], best_row["code2"]))
        else:
            c1, c2 = best_row["code1"], best_row["code2"]

        result.append(
            {
                "status": best_row["status"],
                "code1": c1,
                "code2": c2,
                "keep": "",
            }
        )

    # zachowujemy jakąś deterministyczną kolejność
    result.sort(key=lambda r: (r["code1"], r["code2"], r["status"]))
    return result


# ---- keep=1: minimalny zestaw krawędzi łączący rodziny (spanning forest) ----


class DSU:
    def __init__(self):
        self.parent = {}

    def find(self, x):
        p = self.parent.get(x, x)
        if p != x:
            p = self.find(p)
            self.parent[x] = p
        else:
            self.parent.setdefault(x, x)
        return p

    def union(self, a, b):
        ra = self.find(a)
        rb = self.find(b)
        if ra == rb:
            return False
        self.parent[rb] = ra
        return True


def generate_keep_flags(rows: List[Row]) -> List[Row]:
    """
    Na podstawie listy wierszy nadaje pole keep:
    - keep=1 oznacza, że krawędź jest częścią minimalnego drzewa spinającego
      w danej rodzinie (brak cykli).
    - pozostałe relacje zostają z keep="" (pętle / nadmiar).
    """
    dsu = DSU()

    out: List[Row] = []
    for r in rows:
        a = r["code1"]
        b = r["code2"]
        if not a or not b:
            # nic nie łączymy
            nr = dict(r)
            nr["keep"] = ""
            out.append(nr)
            continue

        # jeżeli edge łączy dwa różne komponenty -> keep=1
        if dsu.union(a, b):
            keep = "1"
        else:
            keep = ""

        nr = dict(r)
        nr["keep"] = keep
        out.append(nr)

    return out
