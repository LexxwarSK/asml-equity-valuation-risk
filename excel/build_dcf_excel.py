"""Build ASML_DCF_Model.xlsx: a formula-driven DCF that mirrors src/valuation.py.

Usage:  python excel/build_dcf_excel.py
"""
from pathlib import Path

from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.formatting.rule import CellIsRule, ColorScaleRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.datavalidation import DataValidation

OUT = Path(__file__).with_name("ASML_DCF_Model.xlsx")

F = "Arial"
BLUE, GREEN, BLACK = "0000FF", "008000", "000000"
YELLOW = PatternFill("solid", fgColor="FFFF00")
HEAD = PatternFill("solid", fgColor="1F3864")
SUB = PatternFill("solid", fgColor="D9E1F2")
THIN = Side(style="thin", color="BFBFBF")
TOP = Border(top=Side(style="thin", color="000000"))

EUR = '#,##0;(#,##0);"-"'
EUR1 = '"€"#,##0;("€"#,##0);"-"'
PCT = '0.0%;(0.0%);"-"'
PCT2 = '0.00%;(0.00%);"-"'
MULT = '0.0"x"'
NUM2 = "0.00"
NUM4 = "0.0000"


def font(color=BLACK, bold=False, size=10, italic=False, white=False):
    return Font(name=F, size=size, bold=bold, italic=italic, color="FFFFFF" if white else color)


def title(ws, text, sub=None):
    ws["A1"] = text
    ws["A1"].font = font(bold=True, size=14)
    if sub:
        ws["A2"] = sub
        ws["A2"].font = font(italic=True, color="595959")


def header_row(ws, row, values, start_col=1):
    for i, v in enumerate(values):
        c = ws.cell(row=row, column=start_col + i, value=v)
        c.font = font(bold=True, white=True)
        c.fill = HEAD
        c.alignment = Alignment(horizontal="center" if i else "left", vertical="center", wrap_text=True)


def put(ws, ref, value, fmt=None, color=BLACK, bold=False, fill=None, note=None):
    c = ws[ref]
    c.value = value
    c.font = font(color=color, bold=bold)
    if fmt:
        c.number_format = fmt
    if fill:
        c.fill = fill
    if note:
        c.comment = Comment(note, "Viacheslav Kosianchuk")
    return c


def label(ws, ref, text, bold=False, indent=0):
    c = ws[ref]
    c.value = text
    c.font = font(bold=bold)
    c.alignment = Alignment(indent=indent)


wb = Workbook()

# --------------------------------------------------------------------------- Cover
cv = wb.active
cv.title = "Cover"
title(cv, "ASML: DCF Valuation Model", "Equity valuation & risk analysis project · prices as of 18 Dec 2026 · EUR millions unless stated")
rows = [
    ("Result", None),
    ("Selected scenario", "=Inputs!B31"),
    ("DCF value per share (selected scenario)", "=DCF!B27"),
    ("Probability-weighted DCF value", "=Scenarios!B35"),
    ("Peer forward P/E value", "=Comps!B13"),
    ("Target price (50% DCF + 50% comps)", "=Comps!B17"),
    ("Share price", "=Inputs!B4"),
    ("Upside / downside", "=Comps!B18"),
    ("Rating", "=Comps!B19"),
]
r = 4
for name, f in rows:
    if f is None:
        cv.cell(row=r, column=1, value=name).font = font(bold=True, size=11)
    else:
        label(cv, f"A{r}", name)
        fmt = EUR1 if "value" in name.lower() or "price" in name.lower() else (PCT if "Upside" in name else None)
        put(cv, f"B{r}", f, fmt, color=GREEN, bold=name in ("Target price (50% DCF + 50% comps)", "Rating"))
        cv[f"B{r}"].alignment = Alignment(horizontal="left")
    r += 1

r += 1
cv.cell(row=r, column=1, value="How to use").font = font(bold=True, size=11)
for line in [
    "1. Change any blue number on the Inputs or Scenarios sheet; every other number recalculates.",
    "2. Pick the scenario in Inputs!B30 (1 = Base, 2 = AI boom, 3 = China ban). The DCF and Sensitivity sheets follow it.",
    "3. Reverse DCF: Data > What-If Analysis > Goal Seek. Set DCF!B27 to the share price by changing Inputs!B28 (WACC override)",
    "   or Scenarios!B6 (2027 growth) to see what the market price implies.",
    "4. Clear Inputs!B28 to go back to the CAPM WACC.",
]:
    r += 1
    cv.cell(row=r, column=1, value=line).font = font()

r += 2
cv.cell(row=r, column=1, value="Colour code").font = font(bold=True, size=11)
legend = [
    ("1,000", BLUE, None, "Blue: hard-coded input (source in the comment or next column)"),
    ("1,000", BLACK, None, "Black: formula"),
    ("1,000", GREEN, None, "Green: link to another sheet"),
    ("1,000", BLUE, YELLOW, "Yellow fill: key assumption to change"),
]
for txt, col, fill, desc in legend:
    r += 1
    put(cv, f"A{r}", txt, color=col, fill=fill)
    cv[f"B{r}"] = desc
    cv[f"B{r}"].font = font()

r += 2
cv.cell(row=r, column=1, value="Sources").font = font(bold=True, size=11)
for line in [
    "Share price, peers' forward P/E: Yahoo Finance, 18 Dec 2026.",
    "Revenue guidance, cash, EPS: ASML Q3 2026 results release (SEC EDGAR, CIK 937966).",
    "Tax rate, D&A, capex history: ASML 20-F 2023-2025 (SEC EDGAR XBRL).",
    "Beta: OLS regression of daily ASML.AS returns on STOXX Europe 600, 2019-2026 (Python project, src/risk.py).",
    "Scenario growth, margins and probabilities: analyst assumptions (see Scenarios sheet).",
    "Code and dashboard: github.com/LexxwarSK/asml-equity-valuation-risk",
    "Educational project. Not investment advice.",
]:
    r += 1
    cv.cell(row=r, column=1, value=line).font = font()
cv.column_dimensions["A"].width = 44
cv.column_dimensions["B"].width = 70

# --------------------------------------------------------------------------- Inputs
ip = wb.create_sheet("Inputs")
title(ip, "Inputs", "Blue = input, yellow = key assumption. EUR millions unless stated.")
header_row(ip, 3, ["Item", "Value", "Unit", "Source / comment"])
inputs = [
    # row, label, value, fmt, unit, source, key
    (4, "Share price", 1322.6, '"€"#,##0.0', "EUR", "Euronext Amsterdam close, 18 Dec 2026 (Yahoo Finance)", False),
    (5, "Shares outstanding", 383.0, "#,##0", "m", "Q3 2026 net income 4,960 / basic EPS 12.95", False),
    (6, "Cash and short-term investments", 12735, EUR, "EURm", "Q3 2026 balance sheet", False),
    (7, "Total debt", 1963, EUR, "EURm", "Latest quarter, Yahoo Finance", False),
    (8, "Net cash", "=B6-B7", EUR, "EURm", "Cash minus debt", False),
    (9, "Market capitalisation", "=B4*B5", EUR, "EURm", "Price x shares", False),
    (11, "Revenue 2026E (base year)", 44500, EUR, "EURm", "Midpoint of FY2026 guidance EUR 44-45bn", True),
    (12, "Tax rate", 0.17, PCT, "%", "2025 effective rate: 2,013 / 11,623", False),
    (13, "D&A, % of revenue", 0.025, PCT, "%", "2025: 3.1%, falling with scale", False),
    (14, "Capex, % of revenue", 0.045, PCT, "%", "Incl. intangibles; 2023-25 average ~5.6%", False),
    (15, "Working capital, % of revenue increase", 0.10, PCT, "%", "Inventory and receivables tied up per extra EUR of sales", False),
    (17, "Risk-free rate", 0.034, PCT, "%", "German 10-year Bund, Oct-Dec 2026", True),
    (18, "Equity risk premium", 0.055, PCT, "%", "Typical 5-6% range for Europe", True),
    (19, "Raw beta vs STOXX 600", 1.4630, NUM2, "x", "OLS of daily returns 2019-2026", False),
    (20, "Blume weight on raw beta", 0.67, NUM2, "", "Adjusted = 0.67 x raw + 0.33 (Bloomberg convention)", False),
    (21, "Adjusted beta", "=B20*B19+(1-B20)*1", NUM2, "x", "Pulls beta towards 1", False),
    (22, "Cost of equity (CAPM)", "=B17+B21*B18", PCT2, "%", "Ke = Rf + beta x ERP", False),
    (23, "Pre-tax cost of debt", 0.035, PCT, "%", "Assumption; debt is only ~0.4% of capital", False),
    (24, "Equity weight E/(D+E)", "=B9/(B9+B7)", PCT2, "%", "Market values", False),
    (25, "WACC, full formula", "=B24*B22+(1-B24)*B23*(1-B12)", PCT2, "%", "E/V x Ke + D/V x Kd x (1 - t); memo only", False),
    (26, "WACC (CAPM)", "=B22", PCT2, "%", "Debt is negligible, so WACC = Ke (difference vs full formula ~0.03pp)", False),
    (27, "WACC used in the model", '=IF(ISNUMBER(B28),B28,B26)', PCT2, "%", "Override if B28 is filled", False),
    (28, "WACC override (optional)", None, PCT2, "%", "Leave empty for CAPM. Used by Goal Seek for reverse DCF", True),
    (29, "Terminal growth rate g", 0.03, PCT, "%", "About nominal world GDP growth", True),
    (30, "Selected scenario (1 / 2 / 3)", 1, "0", "", "1 = Base, 2 = AI boom, 3 = China ban", True),
    (31, "Selected scenario name", "=INDEX(Scenarios!B4:D4,1,B30)", None, "", "", False),
]
for row, lab, val, fmt, unit, src, key in inputs:
    label(ip, f"A{row}", lab)
    is_formula = isinstance(val, str) and val.startswith("=")
    color = GREEN if is_formula and "!" in val else (BLACK if is_formula else BLUE)
    put(ip, f"B{row}", val, fmt, color=color, fill=YELLOW if key else None)
    ip[f"C{row}"] = unit
    ip[f"D{row}"] = src
    for col in "CD":
        ip[f"{col}{row}"].font = font(color="595959")
for row, text in [(10, "Operating assumptions"), (16, "Cost of capital")]:
    ip[f"A{row}"] = text
    ip[f"A{row}"].font = font(bold=True)
    ip[f"A{row}"].fill = SUB
    for col in "BCD":
        ip[f"{col}{row}"].fill = SUB
for row in (22, 27):
    ip[f"A{row}"].font = font(bold=True)
    ip[f"B{row}"].font = font(bold=True, color=ip[f"B{row}"].font.color.rgb[-6:])
dv = DataValidation(type="whole", operator="between", formula1="1", formula2="3", showErrorMessage=True,
                    errorTitle="Scenario", error="Enter 1 (Base), 2 (AI boom) or 3 (China ban)")
ip.add_data_validation(dv)
dv.add("B30")
ip.column_dimensions["A"].width = 38
ip.column_dimensions["B"].width = 14
ip.column_dimensions["C"].width = 7
ip.column_dimensions["D"].width = 70

# --------------------------------------------------------------------------- Scenarios
sc = wb.create_sheet("Scenarios")
title(sc, "Scenarios", "Growth and margin assumptions, and a full DCF for each scenario")
header_row(sc, 4, ["", "Base", "AI boom", "China ban", "Story"])
label(sc, "A5", "Probability")
for col, v in zip("BCD", [0.5, 0.25, 0.25]):
    put(sc, f"{col}5", v, PCT, BLUE, fill=YELLOW)
growth = {"B": [0.28, 0.15, 0.08, 0.06, 0.05], "C": [0.35, 0.22, 0.12, 0.08, 0.06], "D": [0.075, 0.12, 0.08, 0.06, 0.05]}
for i, yr in enumerate(range(2027, 2032)):
    label(sc, f"A{6 + i}", f"Revenue growth {yr}")
    for col in "BCD":
        put(sc, f"{col}{6 + i}", growth[col][i], PCT, BLUE, fill=YELLOW if i == 0 else None)
label(sc, "A11", "EBIT margin")
for col, v in zip("BCD", [0.42, 0.45, 0.38]):
    put(sc, f"{col}11", v, PCT, BLUE, fill=YELLOW)
stories = {
    5: "Probabilities must add up to 100% (check in row 36)",
    6: "2027 base: Q4 2026 guidance EUR 14.7bn x 4 = ~EUR 59bn run-rate",
    7: "AI boom: AI capex cycle lasts longer; China ban: lose ~16% of sales",
    11: "ASML targets a 56-60% gross margin; operating margin rises with scale",
}
for row, txt in stories.items():
    sc[f"E{row}"] = txt
    sc[f"E{row}"].font = font(color="595959")

sc["A13"] = "DCF by scenario (EUR m)"
sc["A13"].font = font(bold=True)
for col in "ABCDE":
    sc[f"{col}13"].fill = SUB
W, G, BASE = "Inputs!$B$27", "Inputs!$B$29", "Inputs!$B$11"
for i, yr in enumerate(range(2027, 2032)):
    rr = 14 + i
    label(sc, f"A{rr}", f"Revenue {yr}", indent=1)
    for col in "BCD":
        prev = BASE if i == 0 else f"{col}{rr - 1}"
        put(sc, f"{col}{rr}", f"={prev}*(1+{col}{6 + i})", EUR)
for i, yr in enumerate(range(2027, 2032)):
    rr = 20 + i
    label(sc, f"A{rr}", f"FCFF {yr}", indent=1)
    for col in "BCD":
        rev = f"{col}{14 + i}"
        prev = BASE if i == 0 else f"{col}{13 + i}"
        put(sc, f"{col}{rr}",
            f"={rev}*{col}$11*(1-Inputs!$B$12)+{rev}*Inputs!$B$13-{rev}*Inputs!$B$14-({rev}-{prev})*Inputs!$B$15", EUR)
sc_rows = [
    (26, "PV of FCFF 2027-2031", "={c}20/(1+{W})^1+{c}21/(1+{W})^2+{c}22/(1+{W})^3+{c}23/(1+{W})^4+{c}24/(1+{W})^5", EUR),
    (27, "Terminal value (end 2031)", "={c}24*(1+{G})/({W}-{G})", EUR),
    (28, "PV of terminal value", "={c}27/(1+{W})^5", EUR),
    (29, "Enterprise value", "={c}26+{c}28", EUR),
    (30, "Plus net cash", "=Inputs!$B$8", EUR),
    (31, "Equity value", "={c}29+{c}30", EUR),
    (32, "Value per share (EUR)", "={c}31/Inputs!$B$5", EUR1),
    (33, "Upside vs share price", "={c}32/Inputs!$B$4-1", PCT),
    (34, "Terminal value share of EV", "={c}28/{c}29", PCT),
]
for row, lab, f, fmt in sc_rows:
    label(sc, f"A{row}", lab, bold=row == 32)
    for col in "BCD":
        formula = f.format(c=col, W=W, G=G)
        put(sc, f"{col}{row}", formula, fmt, color=GREEN if formula.startswith("=Inputs") else BLACK, bold=row == 32)
for col in "BCD":
    sc[f"{col}32"].border = TOP
label(sc, "A35", "Probability-weighted DCF value per share", bold=True)
put(sc, "B35", "=SUMPRODUCT(B5:D5,B32:D32)", EUR1, bold=True)
sc["B35"].fill = SUB
label(sc, "A36", "Check: probabilities sum to 100%")
put(sc, "B36", '=IF(ABS(SUM(B5:D5)-1)<0.0001,"OK","Probabilities do not add to 100%")')
label(sc, "A37", "China ban vs Base, value per share")
put(sc, "B37", "=D32/B32-1", PCT)
sc.column_dimensions["A"].width = 40
for col in "BCD":
    sc.column_dimensions[col].width = 13
sc.column_dimensions["E"].width = 62

# --------------------------------------------------------------------------- DCF (selected scenario)
dc = wb.create_sheet("DCF")
title(dc, "DCF: selected scenario", None)
dc["A2"] = '="Scenario: "&Inputs!B31&"   ·   WACC "&TEXT(Inputs!B27,"0.00%")&"   ·   terminal growth "&TEXT(Inputs!B29,"0.0%")'
dc["A2"].font = font(italic=True, color=GREEN)
header_row(dc, 4, ["EUR m", "2026E", "2027E", "2028E", "2029E", "2030E", "2031E"])
cols = "BCDEFG"
label(dc, "A5", "Period t")
for i, col in enumerate(cols):
    put(dc, f"{col}5", i, "0", BLUE)
label(dc, "A6", "Revenue growth")
label(dc, "A7", "Revenue", bold=True)
put(dc, "B7", "=Inputs!B11", EUR, GREEN, bold=True)
label(dc, "A8", "EBIT margin")
label(dc, "A9", "EBIT")
label(dc, "A10", "Taxes", indent=1)
label(dc, "A11", "NOPAT = EBIT x (1 - tax)")
label(dc, "A12", "+ Depreciation & amortisation", indent=1)
label(dc, "A13", "- Capital expenditure", indent=1)
label(dc, "A14", "- Increase in working capital", indent=1)
label(dc, "A15", "Free cash flow to firm (FCFF)", bold=True)
label(dc, "A16", "Discount factor 1/(1+WACC)^t")
label(dc, "A17", "PV of FCFF", bold=True)
for i, col in enumerate(cols[1:], start=1):
    prev = cols[i - 1]
    put(dc, f"{col}6", f"=INDEX(Scenarios!$B$6:$D$10,{col}$5,Inputs!$B$30)", PCT, GREEN)
    put(dc, f"{col}7", f"={prev}7*(1+{col}6)", EUR, bold=True)
    put(dc, f"{col}8", "=INDEX(Scenarios!$B$11:$D$11,1,Inputs!$B$30)", PCT, GREEN)
    put(dc, f"{col}9", f"={col}7*{col}8", EUR)
    put(dc, f"{col}10", f"=-{col}9*Inputs!$B$12", EUR)
    put(dc, f"{col}11", f"={col}9+{col}10", EUR)
    put(dc, f"{col}12", f"={col}7*Inputs!$B$13", EUR)
    put(dc, f"{col}13", f"=-{col}7*Inputs!$B$14", EUR)
    put(dc, f"{col}14", f"=-({col}7-{prev}7)*Inputs!$B$15", EUR)
    put(dc, f"{col}15", f"=SUM({col}11:{col}14)", EUR, bold=True)
    dc[f"{col}15"].border = TOP
    put(dc, f"{col}16", f"=1/(1+Inputs!$B$27)^{col}5", NUM4)
    put(dc, f"{col}17", f"={col}15*{col}16", EUR, bold=True)
dc["A15"].border = TOP

dc["A19"] = "Valuation"
dc["A19"].font = font(bold=True)
for col in "ABCDEFG":
    dc[f"{col}19"].fill = SUB
val_rows = [
    (20, "Sum of PV of FCFF 2027-2031", "=SUM(C17:G17)", EUR, BLACK, "Value of the five forecast years"),
    (21, "Terminal value at end-2031", "=G15*(1+Inputs!B29)/(Inputs!B27-Inputs!B29)", EUR, BLACK,
     "Gordon growth: FCFF 2031 x (1 + g) / (WACC - g)"),
    (22, "PV of terminal value", "=B21*G16", EUR, BLACK, "Discounted with the 2031 factor"),
    (23, "Enterprise value (EV)", "=B20+B22", EUR, BLACK, "Value of the operating business"),
    (24, "Plus net cash", "=Inputs!B8", EUR, GREEN, "Cash belongs to shareholders; debt to lenders"),
    (25, "Equity value", "=B23+B24", EUR, BLACK, ""),
    (26, "Shares outstanding (m)", "=Inputs!B5", "#,##0", GREEN, ""),
    (27, "Value per share (EUR)", "=B25/B26", EUR1, BLACK, ""),
    (28, "Share price (EUR)", "=Inputs!B4", EUR1, GREEN, ""),
    (29, "Upside / downside", "=B27/B28-1", PCT, BLACK, ""),
    (30, "Terminal value share of EV", "=B22/B23", PCT, BLACK, "Above ~70% means the result depends mostly on WACC and g"),
    (31, "Implied EV / EBIT 2027", "=B23/C9", MULT, BLACK, ""),
    (32, "Implied P/E 2027", "=B25/C11", MULT, BLACK, "Uses NOPAT as a proxy for net income"),
]
for row, lab, f, fmt, col, note in val_rows:
    label(dc, f"A{row}", lab, bold=row in (23, 27))
    put(dc, f"B{row}", f, fmt, col, bold=row in (23, 27))
    dc[f"C{row}"] = note
    dc[f"C{row}"].font = font(color="595959", italic=True)
dc["B27"].fill = SUB
dc["B27"].border = TOP
dc.column_dimensions["A"].width = 36
for col in cols:
    dc.column_dimensions[col].width = 12
dc.freeze_panes = "B5"

# --------------------------------------------------------------------------- Sensitivity
se = wb.create_sheet("Sensitivity")
title(se, "Sensitivity: value per share (EUR) by WACC and terminal growth")
se["A2"] = '="Scenario: "&Inputs!B31&"   ·   green = above the share price of €"&TEXT(Inputs!B4,"#,##0")'
se["A2"].font = font(italic=True, color=GREEN)
se["A4"] = "WACC \\ g"
se["A4"].font = font(bold=True, white=True)
se["A4"].fill = HEAD
g_vals = [0.020, 0.025, 0.030, 0.035, 0.040]
w_vals = [0.075 + 0.005 * i for i in range(12)]
for j, g in enumerate(g_vals):
    c = se.cell(row=4, column=2 + j, value=g)
    c.number_format = PCT
    c.font = font(bold=True, white=True)
    c.fill = HEAD
    c.alignment = Alignment(horizontal="center")
last = 5 + len(w_vals) - 1
for i, w in enumerate(w_vals):
    rr = 5 + i
    c = se.cell(row=rr, column=1, value=w)
    c.number_format = PCT
    c.font = font(bold=True, color=BLUE)
    for j in range(len(g_vals)):
        col = "BCDEF"[j]
        se[f"{col}{rr}"] = (
            f"=(SUMPRODUCT(DCF!$C$15:$G$15,1/(1+$A{rr})^DCF!$C$5:$G$5)"
            f"+DCF!$G$15*(1+{col}$4)/($A{rr}-{col}$4)/(1+$A{rr})^5+Inputs!$B$8)/Inputs!$B$5"
        )
        se[f"{col}{rr}"].number_format = EUR1
        se[f"{col}{rr}"].font = font()
        se[f"{col}{rr}"].alignment = Alignment(horizontal="center")
for j in range(len(g_vals)):
    se.cell(row=4, column=2 + j).font = font(bold=True, white=True)
rng = f"B5:F{last}"
se.conditional_formatting.add(rng, CellIsRule(operator="greaterThanOrEqual", formula=["Inputs!$B$4"],
                                              fill=PatternFill("solid", fgColor="C6EFCE"), font=Font(name=F, color="006100", bold=True)))
se.conditional_formatting.add(rng, ColorScaleRule(start_type="min", start_color="F8CBAD", mid_type="percentile", mid_value=50,
                                                  mid_color="FFFFFF", end_type="max", end_color="BDD7EE"))
se[f"A{last + 2}"] = "Each cell is a full DCF: PV of FCFF 2027-2031 + PV of terminal value + net cash, divided by shares."
se[f"A{last + 3}"] = "Reading: the current price needs a WACC near 8% (base scenario), versus 10.6% from CAPM."
for rr in (last + 2, last + 3):
    se[f"A{rr}"].font = font(italic=True, color="595959")
se.column_dimensions["A"].width = 12
for col in "BCDEF":
    se.column_dimensions[col].width = 12

# --------------------------------------------------------------------------- Comps & target
cp = wb.create_sheet("Comps")
title(cp, "Peer multiples and target price", "Forward P/E = price / next-12-month consensus EPS (Yahoo Finance, 18 Dec 2026)")
header_row(cp, 4, ["Company", "Forward P/E", "EV / Sales", "EV / EBITDA", "Comment"])
peers = [
    ("Applied Materials", 13.239, 7.442, 21.508, ""),
    ("Lam Research", 16.095, 9.285, 23.982, ""),
    ("KLA", 21.493, 13.813, 30.453, ""),
    ("Tokyo Electron", None, 6.448, 20.533, "Forward P/E excluded: Yahoo value below 8x is a data error"),
]
for i, (n, pe, evs, eve, com) in enumerate(peers):
    rr = 5 + i
    label(cp, f"A{rr}", n)
    put(cp, f"B{rr}", pe if pe is not None else "n/a", MULT, BLUE)
    put(cp, f"C{rr}", evs, MULT, BLUE)
    put(cp, f"D{rr}", eve, MULT, BLUE)
    cp[f"E{rr}"] = com
    cp[f"E{rr}"].font = font(color="595959", italic=True)
label(cp, "A9", "Peer median", bold=True)
for col in "BCD":
    put(cp, f"{col}9", f"=MEDIAN({col}5:{col}8)", MULT, bold=True)
    cp[f"{col}9"].border = TOP
label(cp, "A10", "ASML")
put(cp, "B10", 23.211, MULT, BLUE)
put(cp, "C10", 12.563, MULT, BLUE)
put(cp, "D10", 30.648, MULT, BLUE)
label(cp, "A11", "ASML premium to peer median (forward P/E)")
put(cp, "B11", "=B10/B9-1", PCT)

label(cp, "A12", "ASML forward EPS (EUR) = price / forward P/E")
put(cp, "B12", "=Inputs!B4/B10", '"€"#,##0.00')
label(cp, "A13", "Value at peer median P/E (EUR)", bold=True)
put(cp, "B13", "=B9*B12", EUR1, bold=True)

cp["A15"] = "Target price"
cp["A15"].font = font(bold=True)
for col in "ABCDE":
    cp[f"{col}15"].fill = SUB
label(cp, "A16", "Weight on DCF (rest on comps)")
put(cp, "B16", 0.5, PCT, BLUE, fill=YELLOW)
label(cp, "A17", "Target price (EUR)", bold=True)
put(cp, "B17", "=B16*Scenarios!B35+(1-B16)*B13", EUR1, bold=True)
cp["B17"].fill = SUB
label(cp, "A18", "Upside / downside vs price")
put(cp, "B18", "=B17/Inputs!B4-1", PCT, bold=True)
label(cp, "A19", "Rating (Buy > +10%, Sell < -10%)", bold=True)
put(cp, "B19", '=IF(B18>B20,"Buy",IF(B18<-B20,"Sell","Hold"))', bold=True)
label(cp, "A20", "Rating threshold")
put(cp, "B20", 0.10, PCT, BLUE)
cp["C17"] = "Target = weight x probability-weighted DCF (Scenarios!B35) + (1 - weight) x comps value"
cp["C17"].font = font(color="595959", italic=True)
cp.column_dimensions["A"].width = 44
for col in "BCD":
    cp.column_dimensions[col].width = 13
cp.column_dimensions["E"].width = 58

for ws in wb.worksheets:
    ws.sheet_view.showGridLines = False
wb.save(OUT)
print(OUT)
