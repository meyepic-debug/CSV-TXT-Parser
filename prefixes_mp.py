# prefixes_mp.py
# -*- coding: utf-8 -*-
"""
Prefiksy MP + transformacja symboli zamienników.
Wyciąga prefiks z początku symbolu (KAM1234 -> 1234 KAM itd.),
czyści niektóre sufiksy (JPN/OYO podwójne, MM->MMG, LUC->TRW itd.).
"""

PREFIXES_ZAMIENNIKI = {
    "KAM","FEB","HEL","FAE","JAN","NGK","DEL","BLP","CZE","BER","KST","NEO","MIL","BRT","AST","ENG","HZT","LUN","TSM",
    "WWA","VIG","SAT","JBM","HEN","MAN","BOS","FTR","CNR","HUF","SKF","MBT","VAL","PPH","LUC","TOM","CIF","BUD","TEX",
    "VDO","MMW","SWF","PPW","OXM","FOR","DEN","GSP","TED","VAI","LIZ","VEM","NRF","KYB","VNW","NIS","BHS","JPN","MMA",
    "SKV","TYC","ABS","OYO","BRE","ZIM","ATE","RTS","TRW","ATA","PIE","ELC","CX","SNR","IJS","FAG","KNE","PUR","ALF",
    "CHA","CFE","SAC","LUK","VKA","FIS","PSA","XXX","YSP","LIN","MOZ","HUT","LMI","DRI","GRI","COR","WBH","HIT","HUC",
    "GKN","PPF","PPZ","MOT","OSR","PHI","NAR","NEX","PHO","RAV","CAS","VAG","ZFA","ZF","TOP","CNT","GAT","INA","TRU",
    "LCE","EXE","BMW","FTE","QB","FRE","DOL","HPU","GRF","TOT","MTU","SHE","ELF","MAZ","MOB","SPC","K2","PPX","ENI",
    "VLV","SEL","LQM","FAS","ELR","CFR","ASP","AJS","QAP","CRG","SAS","DRM","RNZ","MTR","EPS","FAI","GMO","POP","WAL",
    "IZA","REN","MON","AIS","MTM","DAC","RAN","ALK","JMJ","SEN","CD","RUV","AMP","FRC","MAH","AE","MOS","KLN","EIB",
    "WP","BAN","EXD","YUS","MOP","AFN","DND","LCD","MMG","NSN","DEX","BGS","GRP","BOR","MIS","HPS","LCA","HYU","CEN",
    "FIA","REV","MB","MMB","ROL","DLO","HOR","BRI","ENR","PER","PPA","KS","GLY","RAP","AMT","PRO","PEV","LOC","BRM",
    "BRA","F1","TEC","GOE","DUN","HPR","KNI","ARP","ARN","LEN","SCG","ENE","RNG","BOL","WER","HAT","SUZ","GUD","TVC",
    "OES","ELE","OE1","OE2","TUR","PTR","FAW","FA","HPH","HP","ATW","PLA","MMN","WAE","NRM","AWT","ATH","WRT","IMS",
    "M7","FRO","TDX","ERL","NOR","BAT","CON","LTR","COM","TCH","CFX","TE2","DPA","NUR","FTL","POR","RMX","IDL","TLW",
    "GYS","VIT","HUB","AXS","LCH","KGL","KIA","BRG","DWT","FCH","WLT","TOY","ROW","AMC","FGM","LIT","LIH","VOL","AGE",
    "OSK","FEC","WZM","LPG","AKO","CAR","NAA","TRK","ODS","RNS","RNC","RAF","JGM","INV","RLF","AIE","LPN","WTR","VEN",
    "WKO","KUF","TRI","WEL","KM","UNT","NOC","ACA","AQA","STM","FOM","MGM","KRN","ISK","AUT","SAB","HGS","CER","TWB",
    "MAR","NFI","ANK","PRM","AKU","BEI","WES","IBS","RAS","XTN","SPI","PRC","ADB","DLH","TFS"
}
# wyczyść białe znaki itp.
PREFIXES_ZAMIENNIKI = {p.strip() for p in PREFIXES_ZAMIENNIKI if p and p.strip()}

# Słownik dla wyjątków, które nie mają być przerzucane na sufiks.
# Format: {PREFIX_KOD: nowa_nazwa}
PREFIX_EXCEPTIONS = {
    "K2": "K2",      # K2AA1042 -> K2 AA1042
    "BOL": "BOLL",   # BOL0010011 -> BOLL 0010011
    "WES": "WESCO",  # WES010207E -> WESCO 010207E
    "LQM": "LQM",    # LQM... -> LQM ...
}
# Usuwamy prefiksy z głównej listy, aby nie były przetwarzane przez standardową logikę
PREFIXES_ZAMIENNIKI -= set(PREFIX_EXCEPTIONS.keys())


MAX_PREF_LEN = max((len(p) for p in PREFIXES_ZAMIENNIKI), default=0)
DUPLICATE_SUFFIX_CODES = {"JPN", "OYO"}


def _detect_prefix_and_rest(symbol: str):
    s = (symbol or "").strip()
    if not s or not PREFIXES_ZAMIENNIKI:
        return None, s
    up = s.upper()
    best = None
    best_len = 0
    for l in range(1, min(len(up), MAX_PREF_LEN) + 1):
        cand = up[:l]
        if cand in PREFIXES_ZAMIENNIKI and l > best_len:
            best = cand
            best_len = l
    if not best:
        return None, s
    rest = s[best_len:].lstrip()
    return best, rest


def _cleanup_suffix(symbol: str) -> str:
    if not symbol:
        return symbol
    s = symbol

    # usuń końcowe podwójne JPN/OYO
    for manu in DUPLICATE_SUFFIX_CODES:
        up = s.upper()
        pattern = f" {manu}"
        if up.count(manu) >= 2 and up.endswith(pattern):
            cut = up.rfind(pattern)
            if cut != -1:
                s = s[:cut]

    up = s.upper()
    
    # TEXTAR wariacja
    if up.endswith(" TX"):
        s = s[:-3] + " TEX"
        up = s.upper()
        
    # LUC -> TRW
    if up.endswith(" LUC"):
        s = s[:-4] + " TRW"
        up = s.upper()
        
    # MMA/MMB/MMW -> MM
    for suf in (" MMA", " MMB", " MMW"):
        if up.endswith(suf):
            s = s[:-len(suf)] + " MM"
            up = s.upper()
            break
            
    # MM -> MMG (po zamianie MMA/MMB/MMW na MM, jeśli wystąpi)
    if up.endswith(" MM"):
        s = s[:-3] + " MMG"
        up = s.upper()
        
    return s


def transform_symbol(symbol: str) -> str:
    """
    Główna funkcja eksportowana na zewnątrz.
    1. Obsługuje wyjątki (K2, BOL, WES, LQM) – prefiks zostaje na początku.
    2. Przerzuca standardowy prefiks na koniec i czyści sufiksy.
    """
    s = (symbol or "").strip()
    if not s:
        return s
        
    up = s.upper()
    
    # 1. Obsługa wyjątków (K2, BOL, WES, LQM)
    for pref_code, target_name in PREFIX_EXCEPTIONS.items():
        if up.startswith(pref_code):
            # Musimy się upewnić, że po prefiksie jest dalsza część symbolu
            if len(s) > len(pref_code):
                rest = s[len(pref_code):].lstrip()
                # Wstawiamy spację i ewentualnie zmieniamy prefiks
                return f"{target_name} {rest}".strip()
            else:
                # To jest sam prefiks, zwracamy bez zmian (tylko nazwę docelową)
                return target_name

    # 2. Logika standardowa (przerzucenie prefiksu na sufiks)
    pref, rest = _detect_prefix_and_rest(s)
    if not pref:
        return s
    base = (rest or "").strip()
    if not base:
        # Pusty symbol bazowy (np. "KAM ") - zwracamy prefiks bez zmian
        return s 
    out = f"{base} {pref}".strip()
    out = _cleanup_suffix(out)
    return out