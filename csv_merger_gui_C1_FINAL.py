# csv_merger_gui_C1_FINAL.py
# -*- coding: utf-8 -*-

import sys
import traceback
import csv
from pathlib import Path

import pandas as pd
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from typing import List, Dict

# Wymagane moduły dla logiki
from zamienniki_logic import (
    load_substitutions_file,
    collapse_rows,
    generate_keep_flags,
)
# POPRAWNY IMPORT: Usunięto błąd ukrytej spacji
from cross_logic import generate_crosses, save_crosses, expand_crosses_from_single_file, _read_master_expzamie, generate_inverted_crosses
from prefixes_mp import transform_symbol 


# --- Zmienne globalne ---
APP_TITLE = "CSV Merger v5.7.7 – C1 FINAL (z modułem mapowania)"


# =========================================================
# GLOBALNE FUNKCJE POMOCNICZE
# =========================================================

def safe_read_csv(path):
    # ... (kod safe_read_csv pozostaje bez zmian)
    try:
        try: return pd.read_csv(path, sep=';', encoding='utf-8', dtype=str, keep_default_na=False)
        except Exception: return pd.read_csv(path, sep=',', encoding='utf-8', dtype=str, keep_default_na=False)
    except UnicodeDecodeError:
        try: return pd.read_csv(path, sep=';', encoding='latin1', dtype=str, keep_default_na=False)
        except Exception: return pd.read_csv(path, sep=',', encoding='latin1', dtype=str, keep_default_na=False)
    except Exception as e: raise ValueError(f"Błąd odczytu pliku CSV/TXT: {e}")


def _is_prefix_like_value(value: str) -> bool:
    # ... (kod _is_prefix_like_value pozostaje bez zmian)
    s = (value or "").strip()
    if not s: return False
    if s.lower() in {"nan", "none", "null", "brak"}: return False
    if len(s) > 20: return False
    if not s[0].isalpha(): return False
    has_alpha = any(ch.isalpha() for ch in s);
    if not has_alpha: return False
    if len(s) <= 3: return True
    if any(ch.isdigit() for ch in s): return False
    if "  " in s: return False # Upewnienie się, że jest to normalna spacja
    return True


def _prefix_column_score(values) -> float:
    # ... (kod _prefix_column_score pozostaje bez zmian)
    sample = []
    for v in values:
        if v is None: continue
        s = str(v).strip()
        if not s: continue
        sample.append(s)
        if len(sample) >= 1000: break
    if not sample: return 0.0
    good = sum(1 for s in sample if _is_prefix_like_value(s))
    return float(good) / float(len(sample))


def guess_producer_column(df):
    # ... (kod guess_producer_column pozostaje bez zmian)
    producer_col = None
    candidates = ["Prefiks", "PREFIKS", "Prefix", "PREFIX", "producer", "PRODUCENT", "PRODUCER", "Grupa", "GRUPA", "TOW_KOD"]
    lower_map = {c.lower(): c for c in df.columns}
    for cand in candidates:
        col_name = None
        if cand in df.columns: col_name = cand
        elif cand.lower() in lower_map: col_name = lower_map[cand.lower()]
        if not col_name: continue
        score = _prefix_column_score(df[col_name].astype(str))
        if score >= 0.3: return col_name
    best_col = None; best_score = 0.0
    for col in df.columns:
        score = _prefix_column_score(df[col].astype(str))
        if score > best_score: best_score = score; best_col = col
    if best_score >= 0.4: return best_col
    return None

# =========================================================
# GŁÓWNA APLIKACJA
# =========================================================

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_TITLE)
        self.geometry("1400x900")

        self.df = None  
        self.df_mapped = None
        
        self.csv_selected_cols = {}
        self.csv_col_vars = {}
        self.csv_rename_entries = {}
        self.producer_col_var = tk.StringVar(value="")

        self.master_path = tk.StringVar()
        self.pairs_path = tk.StringVar()
        self.expzamie_path_expand = tk.StringVar()
        self.cross_mode = tk.StringVar(value="normal") 
        
        self.mapping_rules: List[Dict] = []
        self.mapping_vars: List[tk.StringVar] = []
        self.current_transform_col = tk.StringVar(value="")
        self.mapping_rules_frame = None
        self.mapping_rules_file = tk.StringVar(value="")

        self._build_notebook()

    # ---------------------------------------------------------
    # NOTEBOOK / TABS
    # ---------------------------------------------------------

    def _build_notebook(self):
        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True)

        self.tab_csv = ttk.Frame(self.notebook)
        self.tab_zam = ttk.Frame(self.notebook)
        self.tab_cross = ttk.Frame(self.notebook)
        self.tab_adv_tools = ttk.Frame(self.notebook)

        self.notebook.add(self.tab_csv, text="CSV")
        self.notebook.add(self.tab_zam, text="Zamienniki (Keep=1)")
        self.notebook.add(self.tab_cross, text="Cross-Generator (Pairs)")
        self.notebook.add(self.tab_adv_tools, text="Narzędzia Zaawansowane")

        self._build_tab_csv()
        self._build_tab_zam()
        self._build_tab_cross()
        self._build_tab_adv_tools()

    # =========================================================
    # TAB 1: CSV (I. Wczytanie & Filtracja)
    # =========================================================

    def _build_tab_csv(self):
        # Ta funkcja została usunięta z klasy App w poprzednim wklejaniu.
        # Wklejam ją z powrotem do klasy App:
        frm = self.tab_csv
        pad = 10

        ttk.Label(frm, text="Moduł CSV – I. Wczytanie & Filtracja Kolumn", font=("Segoe UI", 13, "bold")).pack(pady=pad, anchor="w", padx=pad)
        
        mode_frame = ttk.LabelFrame(frm, text="Tryb pracy"); mode_frame.pack(fill="x", padx=pad, pady=pad)
        self.csv_mode = tk.StringVar(value="single")
        for label, val in [("Pojedynczy CSV/TXT", "single"), ("Scal 3 pliki (inner join na TOW_KOD)", "triple")]:
            ttk.Radiobutton(mode_frame, text=label, variable=self.csv_mode, value=val).pack(side="left", padx=pad)
            
        files_frame = ttk.LabelFrame(frm, text="Pliki wejściowe"); files_frame.pack(fill="x", padx=pad, pady=pad)
        self.csv_entries = []
        for i in range(3):
            row = ttk.Frame(files_frame); row.pack(fill="x", pady=3, padx=pad)
            ttk.Label(row, text=f"Plik {i+1}:").pack(side="left")
            e = ttk.Entry(row, width=100); e.pack(side="left", padx=6, expand=True, fill="x")
            ttk.Button(row, text="Wybierz...", command=lambda ent=e: self._pick_file(ent)).pack(side="left", padx=4)
            self.csv_entries.append(e)

        ttk.Button(frm, text="Start → Wczytaj i Konfiguruj Kolumny", command=self._csv_start).pack(pady=pad, padx=pad, anchor="w")

        self.csv_columns_frame = ttk.LabelFrame(frm, text="Wybór kolumn do przetwarzania / zmiana nazw (Etap I)")
        self.csv_columns_frame.pack(fill="both", expand=True, padx=pad, pady=pad)

        ttk.Label(self.csv_columns_frame, text="Wczytaj plik(i) CSV, aby zobaczyć i skonfigurować kolumny.", foreground="#666").pack(pady=10)

        self.btn_next_to_mapping = ttk.Button(frm, text="Zastosuj Kolumny i Przejdź do Mapowania Symboli (Etap II)", command=self._apply_column_selection_and_open_mapping, state=tk.DISABLED)
        self.btn_next_to_mapping.pack(pady=(0, pad), padx=pad, anchor="e")
        
        self.btn_csv_export = ttk.Button(frm, text="Zapisz CSV (Gotowy plik)", command=self._csv_export, state=tk.DISABLED)
        self.btn_csv_export.pack(pady=(0, pad), padx=pad, anchor="e")

    def _pick_file(self, ent: ttk.Entry):
        path = filedialog.askopenfilename(title="Wybierz plik CSV/TXT", filetypes=[("CSV/TXT", "*.csv *.txt"), ("Wszystkie pliki", "*.*")])
        if path: ent.delete(0, tk.END); ent.insert(0, path)

    def _csv_start(self):
        try:
            mode = self.csv_mode.get(); paths = [e.get().strip() for e in self.csv_entries]; paths = [p for p in paths if p]
            if not paths: messagebox.showerror(APP_TITLE, "Nie podano żadnego pliku wejściowego."); return
            if mode == "triple":
                if len(paths) < 3: messagebox.showerror(APP_TITLE, "Tryb 'Scal 3 pliki' wymaga 3 plików."); return
                df1 = safe_read_csv(paths[0]); df2 = safe_read_csv(paths[1]); df3 = safe_read_csv(paths[2])
                if ("TOW_KOD" not in df1.columns or "TOW_KOD" not in df2.columns or "TOW_KOD" not in df3.columns):
                    messagebox.showerror(APP_TITLE, "W każdym z 3 plików musi być kolumna TOW_KOD do łączenia (join)."); return
                merged = pd.merge(df1, df2, on="TOW_KOD", how="inner", suffixes=("_1", "_2"))
                merged = pd.merge(merged, df3, on="TOW_KOD", how="inner", suffixes=("", "_3")); self.df = merged
            else: # Single mode
                self.df = safe_read_csv(paths[0])
            if self.df is None or self.df.empty: messagebox.showwarning(APP_TITLE, "Brak danych po wczytaniu."); return
            self._build_columns_ui()
            self.btn_next_to_mapping.config(state=tk.NORMAL); self.btn_csv_export.config(state=tk.DISABLED)
        except Exception as e:
            traceback.print_exc(); messagebox.showerror(APP_TITLE, f"Błąd podczas wczytywania CSV:\n{e}")
            
    def _build_columns_ui(self):
        for w in self.csv_columns_frame.winfo_children(): w.destroy()
        pad = 6; cols = list(self.df.columns)
        
        top_frame = ttk.Frame(self.csv_columns_frame); top_frame.pack(fill="x", pady=(pad, pad), padx=pad)
        ttk.Label(top_frame, text="Kolumna 'producer' / grupa towarowa (do transformacji prefiksów):").pack(side="left")

        self.producer_col_var.set(""); producer_combo = ttk.Combobox(top_frame, values=cols, textvariable=self.producer_col_var, width=30, state="readonly"); producer_combo.pack(side="left", padx=6)
        guessed_col = guess_producer_column(self.df);
        if guessed_col: self.producer_col_var.set(guessed_col)

        ttk.Button(top_frame, text="Zaznacz wszystko", command=lambda: self._set_all_checkboxes(True)).pack(side="right", padx=(pad, 0))
        ttk.Button(top_frame, text="Odznacz wszystko", command=lambda: self._set_all_checkboxes(False)).pack(side="right", padx=6)

        ttk.Label(self.csv_columns_frame, text="Zaznacz kolumny, które chcesz zachować po wczytaniu, i ewentualnie nadaj im nowe nazwy.", foreground="#444").pack(anchor="w", padx=pad, pady=(0, pad))

        canvas = tk.Canvas(self.csv_columns_frame, borderwidth=0, highlightthickness=0)
        vsb = ttk.Scrollbar(self.csv_columns_frame, orient="vertical", command=canvas.yview)
        inner = ttk.Frame(canvas)

        canvas.configure(yscrollcommand=vsb.set); canvas.pack(side="left", fill="both", expand=True); vsb.pack(side="right", fill="y")
        canvas.create_window((0, 0), window=inner, anchor="nw")

        def _on_config(event): canvas.update_idletasks(); canvas.configure(scrollregion=canvas.bbox("all"))
        inner.bind("<Configure>", _on_config)

        self.csv_selected_cols.clear(); self.csv_col_vars.clear(); self.csv_rename_entries.clear()

        header_row = ttk.Frame(inner); header_row.grid(row=0, column=0, sticky="we", padx=pad, pady=2)
        ttk.Label(header_row, text="ZACHOWAJ", font=("Segoe UI", 8, "bold")).pack(side="left", padx=18)
        ttk.Label(header_row, text="ORYGINALNA NAZWA", font=("Segoe UI", 8, "bold")).pack(side="left", padx=40)
        ttk.Label(header_row, text="NOWA NAZWA (do eksportu ERP)", font=("Segoe UI", 8, "bold")).pack(side="left", padx=30)
        
        for i, col in enumerate(cols):
            row = ttk.Frame(inner); row.grid(row=i+1, column=0, sticky="we", padx=pad, pady=2)
            var = tk.BooleanVar(value=True); chk = ttk.Checkbutton(row, text="", variable=var); chk.pack(side="left"); self.csv_col_vars[col] = var; self.csv_selected_cols[col] = True
            ttk.Label(row, text=col, width=40, anchor="w").pack(side="left", padx=4)
            ttk.Label(row, text="→").pack(side="left", padx=4)
            e = ttk.Entry(row, width=30); e.insert(0, col); e.pack(side="left", padx=4); self.csv_rename_entries[col] = e
            
        inner.update_idletasks(); canvas.configure(scrollregion=canvas.bbox("all"))

    def _set_all_checkboxes(self, state: bool):
        for var in self.csv_col_vars.values(): var.set(state)


    def _apply_column_selection_and_open_mapping(self):
        try:
            if self.df is None: messagebox.showerror(APP_TITLE, "Brak wczytanych danych."); return
            producer_col_name = self.producer_col_var.get().strip()
            if not producer_col_name: messagebox.showerror(APP_TITLE, "Musisz wybrać kolumnę 'producer' / grupę towarową."); return
            
            export_cols = []; rename_map = {}
            for col, var in self.csv_col_vars.items():
                if var.get():
                    export_cols.append(col)
                    new_name = self.csv_rename_entries[col].get().strip() or col
                    rename_map[col] = new_name

            if not export_cols: messagebox.showerror(APP_TITLE, "Nie wybrano żadnej kolumny do dalszego przetwarzania."); return
            
            self.df_mapped = self.df[export_cols].copy()
            final_rename_map = {old: new for old, new in rename_map.items() if old in export_cols}
            self.df_mapped.rename(columns=final_rename_map, inplace=True)
            
            original_producer_name = self.producer_col_var.get()
            final_producer_name = final_rename_map.get(original_producer_name, original_producer_name)
            self.producer_col_var.set(final_producer_name)
            
            self._build_mapping_ui()
            
        except Exception as e:
            traceback.print_exc(); messagebox.showerror(APP_TITLE, f"Błąd podczas filtracji kolumn:\n{e}")

    # =========================================================
    # TAB 1: CSV (II. Mapowanie i Transformacja Symboli)
    # =========================================================

    def _build_mapping_ui(self):
        frm = self.tab_csv; pad = 10
        self.csv_columns_frame.config(text="Mapowanie i Transformacja Symboli (Etap II)")
        for w in self.csv_columns_frame.winfo_children(): w.destroy()
        self.btn_next_to_mapping.config(state=tk.DISABLED); self.btn_csv_export.config(state=tk.NORMAL)
        
        # --- 1. Ręczne Reguły Mapowania ---
        ttk.Label(self.csv_columns_frame, text="1. Ręczne Reguły Mapowania Grupy Towarowej", font=("Segoe UI", 11, "bold"), foreground="#2e8b57").pack(pady=(pad, 5), padx=pad, anchor="w")
        ttk.Label(self.csv_columns_frame, text=f"Kolumna PRODUCER/Grupa (do mapowania): {self.producer_col_var.get()}").pack(padx=pad, anchor="w")
        
        self.mapping_rules_frame = ttk.LabelFrame(self.csv_columns_frame, text="Reguły (Wzorzec Wej. → Wartość Docelowa)"); self.mapping_rules_frame.pack(fill="x", padx=pad, pady=pad)
        self.mapping_rules.clear(); self.mapping_vars.clear()
        for _ in range(3): self._add_mapping_row()
        ttk.Button(self.mapping_rules_frame, text="+ Dodaj regułę", command=self._add_mapping_row).pack(padx=6, pady=(0, 6), anchor="w")

        # --- 2. Automatyczne Czyszczenie z Pliku Źródłowego ---
        ttk.Label(self.csv_columns_frame, text="2. Import Reguł Czyszczących z Pliku EXPZAMIE/Cross", font=("Segoe UI", 11, "bold"), foreground="#1e90ff").pack(pady=(pad, 5), padx=pad, anchor="w")
        file_clean_frame = ttk.Frame(self.csv_columns_frame); file_clean_frame.pack(fill="x", padx=pad, pady=4)
        ttk.Label(file_clean_frame, text="Plik źródłowy (EXPZAMIE/Cross):").pack(side="left")
        e_path = ttk.Entry(file_clean_frame, textvariable=self.mapping_rules_file, width=60); e_path.pack(side="left", padx=6, expand=True, fill="x")
        ttk.Button(file_clean_frame, text="Wybierz i Importuj Reguły", command=self._import_rules_from_file).pack(side="left")
        ttk.Label(self.csv_columns_frame, text="Wczytane reguły zostaną zaimportowane do edycji ręcznej i użyte do mapowania. Zastępują one poprzednie reguły.", wraplength=800, foreground="#444").pack(padx=pad, anchor="w")

        # --- 3. Transformacja Symbolu ---
        ttk.Label(self.csv_columns_frame, text="3. Automatyczna Transformacja (Prefiks → Sufiks)", font=("Segoe UI", 11, "bold"), foreground="#2e8b57").pack(pady=(pad, 5), padx=pad, anchor="w")
        transform_frame = ttk.Frame(self.csv_columns_frame); transform_frame.pack(fill="x", padx=pad, pady=pad)
        ttk.Label(transform_frame, text="Wybierz kolumnę do transformacji (np. TOW_KOD):").pack(side="left", padx=4)
        cols_after_rename = list(self.df_mapped.columns)
        self.current_transform_col.set("TOW_KOD" if "TOW_KOD" in cols_after_rename else cols_after_rename[0])
        transform_combo = ttk.Combobox(transform_frame, values=cols_after_rename, textvariable=self.current_transform_col, width=30, state="readonly"); transform_combo.pack(side="left", padx=6)
        
        ttk.Button(self.csv_columns_frame, text="Zastosuj Wszystkie Reguły i Transformacje Symboli", command=self._run_mapping_and_prepare_export).pack(pady=(pad, 0), padx=pad, anchor="e")


    def _add_mapping_row(self):
        if self.mapping_rules_frame is None: return
        row = ttk.Frame(self.mapping_rules_frame); row.pack(fill="x", padx=6, pady=2)
        var_in = tk.StringVar(value=""); var_out = tk.StringVar(value="")
        e_in = ttk.Entry(row, textvariable=var_in, width=20); e_in.pack(side="left")
        ttk.Label(row, text=" → ").pack(side="left", padx=4)
        e_out = ttk.Entry(row, textvariable=var_out, width=20); e_out.pack(side="left")
        self.mapping_vars.append(var_in); self.mapping_vars.append(var_out)
        self.mapping_rules.append({"in": var_in, "out": var_out, "frame": row})


    def _import_rules_from_file(self):
        path = self.mapping_rules_file.get().strip()
        if not path: messagebox.showerror(APP_TITLE, "Wskaż plik źródłowy do importu reguł."); return

        try:
            df_source = safe_read_csv(path)
            if 'towar1' not in df_source.columns or 'towar2' not in df_source.columns:
                 messagebox.showwarning(APP_TITLE, "Plik źródłowy nie wygląda jak EXPZAMIE (brak kolumn 'towar1'/'towar2')."); return
            
            unique_groups = set()
            for col in ['towar1', 'towar2']:
                 if col in df_source.columns:
                     df_source[col].dropna().astype(str).str.split(expand=True)[0].apply(
                         lambda x: unique_groups.add(str(x).upper())
                     )

            if not unique_groups: messagebox.showwarning(APP_TITLE, "Nie znaleziono żadnych unikalnych prefiksów/grup w pliku źródłowym."); return

            cleaning_map = {}
            for group in unique_groups:
                 cleaned_group = group.replace('K-','').replace('.','').replace('-','').strip()
                 if len(cleaned_group) >= 3:
                     cleaning_map[group] = cleaned_group 

            for w in self.mapping_rules_frame.winfo_children(): w.destroy()
            self.mapping_rules.clear(); self.mapping_vars.clear()
            
            idx = 0
            for k, v in cleaning_map.items():
                if idx > 20: break 
                self._add_mapping_row()
                self.mapping_rules[-1]["in"].set(k); self.mapping_rules[-1]["out"].set(v)
                idx += 1
            
            ttk.Button(self.mapping_rules_frame, text="+ Dodaj regułę", command=self._add_mapping_row).pack(padx=6, pady=(0, 6), anchor="w")

            messagebox.showinfo(APP_TITLE, f"Zaimportowano {len(cleaning_map)} reguł (unikalnych prefiksów) do edycji ręcznej.")

        except Exception as e:
            traceback.print_exc(); messagebox.showerror(APP_TITLE, f"Błąd podczas importu reguł z pliku:\n{e}")


    def _run_mapping_and_prepare_export(self):
        try:
            if self.df_mapped is None: messagebox.showerror(APP_TITLE, "Brak danych do mapowania. Ukończ Etap I."); return

            producer_col = self.producer_col_var.get(); custom_maps = {}
            for rule in self.mapping_rules:
                key = rule["in"].get().strip().upper(); value = rule["out"].get().strip()
                if key and value: custom_maps[key] = value.upper()

            if producer_col and producer_col in self.df_mapped.columns:
                self.df_mapped[producer_col] = self.df_mapped[producer_col].apply(
                    lambda x: custom_maps.get(str(x).strip().upper(), str(x)) if pd.notna(x) else x
                )
                messagebox.showinfo(APP_TITLE, f"Zastosowano {len(custom_maps)} niestandardowych reguł mapowania na kolumnie {producer_col}.")

            transform_col = self.current_transform_col.get()
            if transform_col and transform_col in self.df_mapped.columns:
                self.df_mapped[transform_col] = self.df_mapped[transform_col].apply(
                    lambda x: transform_symbol(str(x)) if pd.notna(x) else x
                )
                messagebox.showinfo(APP_TITLE, f"Zastosowano automatyczną transformację symbolu (prefiks -> sufiks) na kolumnie {transform_col}.")
            
            self.csv_columns_frame.config(text="Gotowy do Eksportu (Etap III)")
            messagebox.showinfo(APP_TITLE, "Mapowanie i transformacja symboli zakończona. Możesz eksportować plik.")

        except Exception as e:
            traceback.print_exc(); messagebox.showerror(APP_TITLE, f"Błąd podczas Mapowania i Transformacji:\n{e}")

    # =========================================================
    # TAB 1: CSV (III. Eksport)
    # =========================================================
    
    def _csv_export(self):
        if self.df_mapped is None:
            messagebox.showerror(APP_TITLE, "Brak danych do eksportu. Przejdź najpierw przez Etapy I i II.")
            return

        df_out = self.df_mapped.copy()

        save_path = filedialog.asksaveasfilename(
            title="Zapisz wynikowy CSV",
            defaultextension=".csv",
            filetypes=[("CSV", "*.csv"), ("TXT", "*.txt"), ("Wszystkie pliki", "*.*")],
        )
        if not save_path:
            return

        try:
            df_out.to_csv(
                save_path,
                sep=";",
                index=False,
                encoding="utf-8",
                lineterminator="\n",
                quoting=csv.QUOTE_MINIMAL,
            )
            messagebox.showinfo(APP_TITLE, f"Zapisano CSV do:\n{save_path}")
        except Exception as e:
            traceback.print_exc()
            messagebox.showerror(APP_TITLE, f"Nie udało się zapisać CSV:\n{e}")
            
    # =========================================================
    # TAB 2: ZAMIENNIKI (KEPP=1)
    # =========================================================

    def _build_tab_zam(self):
        frm = self.tab_zam
        pad = 10
        ttk.Label(frm, text="Moduł zamienników (MP / transformacje / pętle / keep=1)", font=("Segoe UI", 13, "bold")).pack(pady=pad, padx=pad, anchor="w")
        ttk.Button(frm, text="Wczytaj i przetwórz plik zamienników (TXT/CSV)", command=self._zamienniki_process).pack(pady=pad, padx=pad, anchor="w")
        self.zam_info = ttk.Label(frm, text="Brak danych.", foreground="#666")
        self.zam_info.pack(pady=(0, pad), padx=pad, anchor="w")

    def _zamienniki_process(self):
        path = filedialog.askopenfilename(title="Wybierz plik zamienników (TXT/CSV)", filetypes=[("TXT/CSV", "*.txt *.csv"), ("Wszystkie pliki", "*.*")])
        if not path: return
        start_line = 1
        try:
            rows = load_substitutions_file(path, supplier="MP", start_line=start_line)
            if not rows: messagebox.showerror(APP_TITLE, "Brak danych w pliku zamienników."); return
            rows = collapse_rows(rows)
            processed = generate_keep_flags(rows)
            self._preview_zamienniki(path, processed)
            self._save_zamienniki_output(path, processed)
            self.zam_info.config(text=f"Przetworzono {len(processed)} wierszy z pliku: {Path(path).name}")
        except Exception as e:
            traceback.print_exc()
            messagebox.showerror(APP_TITLE, f"Błąd przetwarzania zamienników:\n{e}")
            
    def _preview_zamienniki(self, original_path, rows):
        top = tk.Toplevel(self); top.title(f"Podgląd zamienników — {Path(original_path).name}"); top.geometry("900x650")
        txt = tk.Text(top, wrap="none"); txt.pack(fill="both", expand=True)
        xs = ttk.Scrollbar(top, orient="horizontal", command=txt.xview); ys = ttk.Scrollbar(top, orient="vertical", command=txt.yview)
        txt.configure(xscrollcommand=xs.set, yscrollcommand=ys.set); ys.pack(side="right", fill="y"); xs.pack(side="bottom", fill="x")
        txt.insert("end", f"Plik: {original_path}\nWiersze (po dedupe): {len(rows)}\n\nstatus;towar1;towar2;keep\n")
        preview = rows[:200]
        for r in preview: txt.insert("end", f"{r['status']};{r['code1']};{r['code2']};{r['keep']}\n")
        if len(rows) > 200: txt.insert("end", "\n... (podgląd skrócony)\n")

    def _save_zamienniki_output(self, original_path, rows):
        if messagebox.askyesno(APP_TITLE, "Zapisać pełny plik zamienników (status;1;2;keep)?"):
            save_full = filedialog.asksaveasfilename(title="Zapisz pełny plik zamienników", defaultextension=".txt", filetypes=[("TXT", "*.txt"), ("CSV", "*.csv"), ("Wszystkie pliki", "*.*")])
            if save_full:
                try:
                    with open(save_full, "w", encoding="utf-8") as f:
                        f.write("#EXPZAMIE;;\n"); f.write("status;towar1;towar2;keep\n")
                        for r in rows: f.write(f"{r['status']};{r['code1']};{r['code2']};{r['keep']}\n")
                    messagebox.showinfo(APP_TITLE, f"Zapisano pełny plik do:\n{save_full}")
                except Exception as e: traceback.print_exc(); messagebox.showerror(APP_TITLE, f"Błąd zapisu pełnego pliku:\n{e}")

        if messagebox.askyesno(APP_TITLE, "Zapisać tylko wiersze keep=1?"):
            save_keep = filedialog.asksaveasfilename(title="Zapisz plik keep=1", defaultextension=".txt", filetypes=[("TXT", "*.txt"), ("CSV", "*.csv"), ("Wszystkie pliki", "*.*")])
            if save_keep:
                try:
                    with open(save_keep, "w", encoding="utf-8") as f:
                        f.write("#EXPZAMIE;;\n"); f.write("status;towar1;towar2;keep\n")
                        for r in rows:
                            if r["keep"] == "1": f.write(f"{r['status']};{r['code1']};{r['code2']};1\n")
                    messagebox.showinfo(APP_TITLE, f"Zapisano plik keep=1 do:\n{save_keep}")
                except Exception as e: traceback.print_exc(); messagebox.showerror(APP_TITLE, f"Błąd zapisu pliku keep=1:\n{e}")

    # =========================================================
    # TAB 3: CROSS-GENERATOR (PAIRS)
    # =========================================================

    def _build_tab_cross(self):
        frm = self.tab_cross; pad = 10
        ttk.Label(frm, text="Cross-Generator (Rodziny EXPZAMIE ↔ Pary X;Y)", font=("Segoe UI", 13, "bold")).pack(pady=pad, padx=pad, anchor="w")
        
        # Wybór Trybu
        mode_frame = ttk.LabelFrame(frm, text="Kierunek Generowania Crossów (Status '2')"); mode_frame.pack(fill="x", padx=pad, pady=pad)
        ttk.Radiobutton(mode_frame, text="Normalny (X → Rodzina Y): Generuje 2;X;M (nowy towar do wszystkich członków rodziny)", variable=self.cross_mode, value="normal").pack(anchor="w", padx=pad)
        ttk.Radiobutton(mode_frame, text="ODWRÓCONY (Rodzina Y → X): Generuje 2;M;X (wszystkie członki rodziny do nowego towaru) - Tryb Wymagany przez Użytkownika", variable=self.cross_mode, value="inverted").pack(anchor="w", padx=pad)
        
        # Pola wyboru plików
        frame_top = ttk.Frame(frm); frame_top.pack(fill="x", padx=pad, pady=pad)
        ttk.Label(frame_top, text="Plik 1 – EXPZAMIE (rodziny):").grid(row=0, column=0, sticky="e", padx=pad, pady=4)
        e1 = ttk.Entry(frame_top, textvariable=self.master_path, width=80); e1.grid(row=0, column=1, sticky="we", padx=(0, pad), pady=4)
        ttk.Button(frame_top, text="Wybierz...", command=self._choose_master).grid(row=0, column=2, padx=(0, pad), pady=4)
        ttk.Label(frame_top, text="Plik 2 – pary X;Y (Nowy;Istniejący):").grid(row=1, column=0, sticky="e", padx=pad, pady=4)
        e2 = ttk.Entry(frame_top, textvariable=self.pairs_path, width=80); e2.grid(row=1, column=1, sticky="we", padx=(0, pad), pady=4)
        ttk.Button(frame_top, text="Wybierz...", command=self._choose_pairs).grid(row=1, column=2, padx=(0, pad), pady=4)
        frame_top.grid_columnconfigure(1, weight=1)
        self.cross_info = ttk.Label(frm, text="Gotowy.", foreground="#666"); self.cross_info.pack(pady=(0, pad), padx=pad, anchor="w")
        ttk.Button(frm, text="Generuj crossy → Zapisz plik EXPZAMIE", command=self._run_cross).pack(pady=(0, pad), padx=pad, anchor="e")

    def _choose_master(self):
        path = filedialog.askopenfilename(title="Wybierz główny EXPZAMIE (zawiera rodziny)", filetypes=[("CSV/TXT", "*.csv *.txt"), ("Wszystkie pliki", "*.*")])
        if path: self.master_path.set(path)

    def _choose_pairs(self):
        path = filedialog.askopenfilename(title="Wybierz plik z parami (X;Y)", filetypes=[("CSV/TXT", "*.csv *.txt"), ("Wszystkie pliki", "*.*")])
        if path: self.pairs_path.set(path)

    def _run_cross(self):
        master = self.master_path.get().strip(); pairs = self.pairs_path.get().strip()
        if not master or not pairs: messagebox.showerror(APP_TITLE, "Wskaż oba pliki."); return
        try:
            self.cross_info.config(text="Liczenie crossów..."); self.update_idletasks()
            mode = self.cross_mode.get()
            
            if mode == "normal":
                rows = generate_crosses(master, pairs, start_line_master=1)
            elif mode == "inverted":
                rows = generate_inverted_crosses(master, pairs, start_line_master=1)
            else:
                messagebox.showerror(APP_TITLE, "Nie wybrano trybu generowania crossów."); return

            if not rows: messagebox.showinfo(APP_TITLE, "Nie wygenerowano żadnych nowych powiązań."); self.cross_info.config(text="Brak nowych powiązań."); return
            save_path = filedialog.asksaveasfilename(title="Zapisz wynikowy EXPZAMIE z crossami", defaultextension=".csv", filetypes=[("CSV", "*.csv"), ("TXT", "*.txt"), ("Wszystkie pliki", "*.*")])
            if not save_path: self.cross_info.config(text="Przerwano."); return
            save_crosses(save_path, rows)
            self.cross_info.config(text=f"Zapisano {len(rows)} wierszy do: {save_path}")
            messagebox.showinfo(APP_TITLE, f"Gotowe.\nZapisano {len(rows)} wierszy do:\n{save_path}")
        except Exception as e:
            traceback.print_exc(); messagebox.showerror(APP_TITLE, f"Błąd generowania crossów:\n{e}"); self.cross_info.config(text="Błąd.")

    # =========================================================
    # TAB 4: NARZĘDZIA ZAAWANSOWANE
    # =========================================================

    def _build_tab_adv_tools(self):
        frm = self.tab_adv_tools; pad = 10
        ttk.Label(frm, text="Narzędzia Zaawansowane (Cross Expander, Narzędzia OE/EAN)", font=("Segoe UI", 13, "bold")).pack(pady=pad, padx=pad, anchor="w")
        
        # --- Cross Expander ---
        frame_expand = ttk.LabelFrame(frm, text="Cross Expander (Rozszerzanie crossów '2' na całe rodziny)"); frame_expand.pack(fill="x", padx=pad, pady=pad)
        row1 = ttk.Frame(frame_expand); row1.pack(fill="x", padx=pad, pady=pad)
        ttk.Label(row1, text="Wskaż plik EXPZAMIE (zawiera crossy '2' i rodziny '1'):").pack(side="left")
        e_path = ttk.Entry(row1, textvariable=self.expzamie_path_expand, width=80); e_path.pack(side="left", padx=6, expand=True, fill="x")
        ttk.Button(row1, text="Wybierz...", command=lambda: self._pick_file(e_path)).pack(side="left")
        self.expand_info = ttk.Label(frame_expand, text="Gotowy.", foreground="#666"); self.expand_info.pack(pady=4, padx=pad, anchor="w")
        ttk.Button(frame_expand, text="Start → Rozszerz crossy", command=self._run_cross_expander).pack(pady=(0, pad), padx=pad, anchor="e")

    def _run_cross_expander(self):
        path = self.expzamie_path_expand.get().strip()
        if not path: messagebox.showerror(APP_TITLE, "Wskaż plik EXPZAMIE do rozszerzenia crossów."); return
        try:
            self.expand_info.config(text="Rozszerzanie crossów (status=2) na całe rodziny..."); self.update_idletasks()
            initial_rows, _, _ = _read_master_expzamie(path, start_line=1) 
            initial_count = len(initial_rows)
            rows = expand_crosses_from_single_file(path, start_line=1)
            new_cross_count = len(rows) - initial_count
            if not rows: messagebox.showinfo(APP_TITLE, "Nie przetworzono żadnych wierszy lub plik był pusty."); self.expand_info.config(text="Brak wierszy do przetworzenia."); return
            save_path = filedialog.asksaveasfilename(title="Zapisz wynikowy EXPZAMIE (po rozszerzeniu crossów)", defaultextension=".csv", filetypes=[("CSV", "*.csv"), ("TXT", "*.txt"), ("Wszystkie pliki", "*.*")])
            if not save_path: self.expand_info.config(text="Przerwano."); return
            save_crosses(save_path, rows)
            self.expand_info.config(text=f"Zapisano {len(rows)} wierszy. (Dodano {new_cross_count} nowych crossów).") 
            messagebox.showinfo(APP_TITLE, f"Gotowe.\nZapisano {len(rows)} wierszy do:\n{save_path}")
        except Exception as e: traceback.print_exc(); messagebox.showerror(APP_TITLE, f"Błąd rozszerzania crossów:\n{e}"); self.expand_info.config(text="Błąd.")


if __name__ == "__main__":
    try:
        app = App()
        app.mainloop()
    except Exception as e:
        traceback.print_exc()
        try:
            root = tk.Tk()
            root.withdraw()
            messagebox.showerror(APP_TITLE, f"Krytyczny błąd startu aplikacji:\n{e}")
        except Exception:
            pass
        sys.exit(1)