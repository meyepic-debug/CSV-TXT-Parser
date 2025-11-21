# cross_logic.py
# -*- coding: utf-8 -*-
"""
CROSS-generator:
- master EXPZAMIE (rodziny) + plik par nowy;istniejący
- wynik: pełny EXPZAMIE z dopisanymi crossami status=2 dla nowych indeksów.
"""

from collections import defaultdict, deque
from typing import List, Dict, Set, Tuple

from prefixes_mp import transform_symbol


Row = Dict[str, str]


def _read_master_expzamie(path: str, start_line: int = 1):
    """
    Czyta plik EXPZAMIE (rodziny) i zwraca:
      - listę istniejących wierszy: {"status","code1","code2","keep"}
      - set istniejących krawędzi (status, code1, code2)
      - graf sąsiedztwa dla rodzin (status != '2')
    """
    rows: List[Row] = []
    existing_edges: Set[Tuple[str, str, str]] = set()
    adj: Dict[str, Set[str]] = defaultdict(set)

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
        if len(parts) < 3:
            continue

        status_raw = parts[0].strip()
        if status_raw.lower() == "status":
            continue

        code1_raw = parts[1].strip()
        code2_raw = parts[2].strip()
        keep_raw = parts[3].strip() if len(parts) >= 4 else ""

        if not code1_raw or not code2_raw:
            continue

        # normalizacja statusu
        if status_raw not in ("", "1", "2"):
            status = ""
        else:
            status = status_raw

        code1 = transform_symbol(code1_raw)
        code2 = transform_symbol(code2_raw)

        rows.append(
            {
                "status": status,
                "code1": code1,
                "code2": code2,
                "keep": keep_raw,
            }
        )
        existing_edges.add((status, code1, code2))

        # status "" / "1" traktujemy jako relację rodzinną (nieskierowaną)
        if status != "2":
            adj[code1].add(code2)
            adj[code2].add(code1)

    return rows, existing_edges, adj


def _build_components(adj: Dict[str, Set[str]]):
    """
    Z grafu sąsiedztwa robi komponenty spójne (rodziny).
    """
    comp_of: Dict[str, int] = {}
    comp_members: Dict[int, Set[str]] = {}
    comp_id = 0

    for node in adj.keys():
        if node in comp_of:
            continue
        comp_id += 1
        q: deque[str] = deque([node])
        comp_of[node] = comp_id
        members: Set[str] = {node}
        while q:
            u = q.popleft()
            for v in adj[u]:
                if v not in comp_of:
                    comp_of[v] = comp_id
                    members.add(v)
                    q.append(v)
        comp_members[comp_id] = members

    return comp_of, comp_members


def _read_pairs(path: str):
    """
    Czyta plik z parami 'nowy;istniejący'.
    Zwraca listę (new_code, existing_code) po transform_symbol().
    """
    pairs = []

    with open(path, "r", encoding="utf-8") as f:
        for raw in f:
            line = raw.strip()
            if not line:
                continue
            if line.startswith("#"):
                continue

            parts = line.split(";")
            if len(parts) < 2:
                continue

            new_raw = parts[0].strip()
            old_raw = parts[1].strip()

            # prymitywne odfiltrowanie nagłówków
            lower0 = new_raw.lower()
            lower1 = old_raw.lower()
            if lower0 in ("nowy", "new", "towar1", "code1"):
                continue
            if lower1.startswith("istnieją") or lower1 in ("old", "towar2", "code2"):
                continue

            if not new_raw or not old_raw:
                continue

            new_code = transform_symbol(new_raw)
            old_code = transform_symbol(old_raw)

            if not new_code or not old_code:
                continue

            pairs.append((new_code, old_code))

    return pairs


def generate_crosses(master_path: str, pairs_path: str, start_line_master: int = 1) -> List[Row]:
    """
    Normalny Tryb: Generuje crossy status=2 w kierunku OD nowego towaru (X) DO rodziny istniejącego towaru (Y).
    Para wejściowa (Pairs) to X;Y. Generowany cross to 2;X;M, gdzie M jest członkiem rodziny Y.
    """
    base_rows, existing_edges, adj = _read_master_expzamie(
        master_path, start_line=start_line_master
    )
    comp_of, comp_members = _build_components(adj)
    pairs = _read_pairs(pairs_path)
    new_rows: List[Row] = []
    seen_new_edges: Set[Tuple[str, str, str]] = set()

    for new_code_X, old_code_Y in pairs:
        
        if old_code_Y in comp_of:
            family = comp_members.get(comp_of[old_code_Y], {old_code_Y})
        else:
            family = {old_code_Y}

        # Generujemy crossy OD Nowego DO członków rodziny M (X -> M)
        for member_M in family:
            if member_M == new_code_X:
                continue

            # Krawędź: 2;X;M
            key = ("2", new_code_X, member_M)

            if key in existing_edges or key in seen_new_edges:
                continue

            seen_new_edges.add(key)
            new_rows.append(
                {
                    "status": "2",
                    "code1": new_code_X,
                    "code2": member_M,
                    "keep": "",
                }
            )

    all_rows: List[Row] = list(base_rows) + new_rows
    return all_rows


def generate_inverted_crosses(master_path: str, pairs_path: str, start_line_master: int = 1) -> List[Row]:
    """
    Tryb Odwrócony: Generuje crossy status=2 w kierunku OD rodziny istniejącego towaru (Y) DO nowego towaru (X).
    Para wejściowa (Pairs) to X;Y (Nowy;Istniejący). Generowany cross to 2;M;X.
    """
    base_rows, existing_edges, adj = _read_master_expzamie(
        master_path, start_line=start_line_master
    )
    comp_of, comp_members = _build_components(adj)
    pairs = _read_pairs(pairs_path)
    new_rows: List[Row] = []
    seen_new_edges: Set[Tuple[str, str, str]] = set()

    for new_code_X, old_code_Y in pairs:
        
        if old_code_Y in comp_of:
            family = comp_members.get(comp_of[old_code_Y], {old_code_Y})
        else:
            family = {old_code_Y}

        # Generujemy crossy OD członków rodziny M DO nowego towaru X (M -> X)
        for member_M in family:
            if member_M == new_code_X:
                continue

            # Krawędź: 2;M;X (member_M to towar1, new_code_X to towar2)
            key = ("2", member_M, new_code_X)

            if key in existing_edges or key in seen_new_edges:
                continue

            seen_new_edges.add(key)
            new_rows.append(
                {
                    "status": "2",
                    "code1": member_M,
                    "code2": new_code_X,  # KRYTYCZNE: to jest kod docelowy (Nowy/SAM)
                    "keep": "",
                }
            )

    all_rows: List[Row] = list(base_rows) + new_rows
    return all_rows


def expand_crosses_from_single_file(path: str, start_line: int = 1) -> List[Row]:
    """
    Rozszerza istniejące crossy '2;X;Y' na całą rodzinę Y.
    """
    base_rows, existing_edges, adj = _read_master_expzamie(
        path, start_line=start_line
    )
    comp_of, comp_members = _build_components(adj)
    expanded_rows: List[Row] = list(base_rows) 
    seen_new_edges: Set[Tuple[str, str, str]] = set(existing_edges)
    crosses_to_expand = [r for r in base_rows if r["status"] == "2"]

    for cross in crosses_to_expand:
        X = cross["code1"]
        Y = cross["code2"]
        
        if Y in comp_of:
            family = comp_members.get(comp_of[Y], {Y})
        else:
            family = {Y}

        for member_M in family:
            if member_M == X or member_M == Y:
                continue
                
            key = ("2", X, member_M) 
            
            if key not in seen_new_edges:
                seen_new_edges.add(key)
                expanded_rows.append(
                    {
                        "status": "2",
                        "code1": X,
                        "code2": member_M,
                        "keep": "", 
                    }
                )

    return expanded_rows


def save_crosses(path: str, rows: List[Row]):
    """
    Zapisuje wynikowy EXPZAMIE.
    """
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write("#EXPZAMIE;;\n")
        f.write("status;towar1;towar2;keep\n")
        for r in rows:
            status = (r.get("status") or "").strip()
            code1 = (r.get("code1") or "").strip()
            code2 = (r.get("code2") or "").strip()
            keep = (r.get("keep") or "").strip()
            f.write(f"{status};{code1};{code2};{keep}\n")