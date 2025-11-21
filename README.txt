CSV Merger v5.7.7 – C1 FINAL
================================

Pliki w paczce:
- csv_merger_gui_C1_FINAL.py  -> główna aplikacja (GUI, zakładki CSV / Zamienniki / Cross / Prefiksy)
- prefixes_mp.py              -> lista prefiksów MP + transformacja symboli (prefiks -> sufiks)
- zamienniki_logic.py         -> wczytywanie TXT/CSV zamienników, deduplikacja, generacja keep=1
- cross_logic.py              -> CROSS-generator: EXPZAMIE (rodziny) + pary nowy;istniejący -> crossy 2;

Uruchom:
    python csv_merger_gui_C1_FINAL.py

Wymagania:
- Python 3.x
- pandas
- standardowy tkinter (Windows ma go z reguły wbudowanego)
