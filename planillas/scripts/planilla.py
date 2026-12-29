#!/usr/bin/env python3
"""Genera la planilla de sueldos (mensual o quincenal) en Excel con fórmulas vivas.

Uso:  python planilla.py datos.json salida.xlsx

datos.json
{
  "empresa": "EMPRESA DE EJEMPLO, S.A. DE C.V.",
  "periodo": "mensual" | "quincenal",
  "mes": 9, "anio": 2026,
  "quincena": 1 | 2,                       # solo si es quincenal (1 = del 1 al 15, 2 = del 16 al fin de mes)
  "vacaciones_modo": "prima" | "completo",  # opcional, ver references/ley.md
  "empleados": [
    {"nombre": "...", "dui": "...", "afiliacion": "...", "cargo": "...",
     "salario_mensual": 850.00,
     "vacaciones": true,                     # opcional
     "horas_extras": [{"horas": 10, "tipo": "diurna"}, {"horas": 4, "tipo": "nocturna"}],  # opcional
     "comisiones": 120.00}                   # opcional, monto del período
  ]
}
Los montos de ISSS, AFP e ISR salen de las fórmulas de la hoja "Parametros", así que
si el usuario corrige un salario en Excel todo se recalcula solo.
"""
import calendar
import json
import os
import shutil
import subprocess
import sys
import tempfile

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as L

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sv_labor as sv  # noqa: E402

FONT = "Times New Roman"
AZUL = PatternFill("solid", fgColor="DCE6F1")
FIN = Side(style="thin", color="000000")
BORDE = Border(left=FIN, right=FIN, top=FIN, bottom=FIN)
MONEDA = '_($* #,##0.00_);_($* (#,##0.00);_($* "-"??_);_(@_)'
NUM = "#,##0.00"


def f(bold=False, size=9, color="000000", italic=False):
    return Font(name=FONT, size=size, bold=bold, color=color, italic=italic)


def build(datos, salida):
    periodo = datos.get("periodo", "mensual")
    quinc = periodo == "quincenal"
    mes, anio = int(datos["mes"]), int(datos["anio"])
    mes_txt = sv.MESES[mes - 1].upper()
    emps = datos["empleados"]
    modo_vac = datos.get("vacaciones_modo", "prima")

    wb = Workbook()
    ws = wb.active
    ws.title = "Planilla"
    pr = wb.create_sheet("Parametros")

    # ---------------- Hoja de parámetros (todas las tasas visibles y editables) ----
    pr["A1"] = "PARÁMETROS LEGALES (editables) - celdas en azul"
    pr["A1"].font = f(True, 11)
    rows = [
        ("ISSS laboral", float(sv.ISSS_LAB), "0.00%", "Dado por el usuario: 3 %"),
        ("ISSS patronal", float(sv.ISSS_PAT), "0.00%", "7.5 % (formato de planilla de ejemplo)"),
        ("AFP laboral", float(sv.AFP_LAB), "0.00%", "Dado por el usuario: 7.25 %"),
        ("AFP patronal", float(sv.AFP_PAT), "0.00%", "8.75 % (formato de planilla de ejemplo)"),
        ("Techo ISSS del período ($)", float(sv.ISSS_TECHO[periodo]), NUM,
         "Mensual $1,000 -> $30. Quincenal: supuesto $500 por quincena -> $15"),
        ("Días del mes para salario diario", 30, "0", "Salario diario = salario mensual / 30"),
        ("Horas de la jornada diaria", float(sv.HORAS_JORNADA), "0", "Valor hora = salario diario / 8"),
        ("Factor hora extra diurna", float(1 + sv.RECARGO_EXTRA), "0.00", "Art. 168 C.T.: hora ordinaria + 100 %"),
        ("Factor hora extra nocturna", float(1 + sv.RECARGO_EXTRA + sv.RECARGO_NOCTURNO * 1), "0.00",
         "Art. 168-169 C.T.: +100 % y +25 % por nocturnidad (VERIFICAR criterio con el abogado)"),
        ("Días de vacación", float(sv.VACACIONES_DIAS), "0", "Art. 177 C.T.: 15 días"),
        ("Recargo de vacación", float(sv.VACACIONES_RECARGO), "0%", "Art. 177 C.T.: 30 %"),
    ]
    for i, (lab, val, fmt, nota) in enumerate(rows, start=3):
        pr.cell(i, 1, lab).font = f()
        c = pr.cell(i, 2, val)
        c.font = f(color="0000FF")
        c.number_format = fmt
        pr.cell(i, 3, nota).font = f(italic=True, size=8)
    P = {k: f"Parametros!$B${3 + i}" for i, k in enumerate(
        ["isss", "isss_p", "afp", "afp_p", "techo", "dias", "horas", "x_dia", "x_noc", "vac_dias", "vac_rec"])}

    r0 = 3 + len(rows) + 2
    pr.cell(r0, 1, f"Tabla de retención ISR {periodo} (Decreto 10/2025, 700-DGII-DC-2025-01)").font = f(True, 10)
    for j, h in enumerate(["Hasta", "% sobre exceso", "Exceso de", "Cuota fija"], start=1):
        c = pr.cell(r0 + 1, j, h)
        c.font = f(True)
        c.fill = AZUL
    for k, (hasta, pct, exc, cuota) in enumerate(sv.TABLA_ISR[periodo]):
        for j, v in enumerate([hasta if hasta != sv.INF else 9999999, pct, exc, cuota], start=1):
            c = pr.cell(r0 + 2 + k, j, float(v))
            c.font = f(color="0000FF")
            c.number_format = "0%" if j == 2 else NUM
    T = [r0 + 2 + k for k in range(4)]  # filas de la tabla
    pr.cell(r0 + 7, 1, "ISR se calcula sobre: ingreso base - ISSS laboral - AFP laboral.").font = f(italic=True, size=8)
    pr.column_dimensions["A"].width = 38
    pr.column_dimensions["B"].width = 14
    pr.column_dimensions["C"].width = 70
    pr.column_dimensions["D"].width = 14

    # ---------------- Columnas dinámicas de la planilla ---------------------------
    hay_vac = any(e.get("vacaciones") for e in emps)
    hay_he = any(e.get("horas_extras") for e in emps)
    hay_com = any(e.get("comisiones") for e in emps)
    hay_extras = hay_vac or hay_he or hay_com

    cols = ["N°", "EMPLEADOS", "DUI", "AFILIACION", "CARGO"]
    if quinc:
        cols.append("SALARIO MENSUAL")
    cols.append("SALARIO QUINCENAL" if quinc else "SALARIO")
    if hay_vac:
        cols.append("VACACIONES")
    if hay_he:
        cols.append("HORAS EXTRAS")
    if hay_com:
        cols.append("COMISIONES")
    if hay_extras:
        cols.append("SALARIO BASE")
    cols += ["ISSS", "AFP", "ISR", "TOTAL A PAGAR"]
    ix = {c: i + 1 for i, c in enumerate(cols)}
    n = len(cols)

    # Encabezado
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=n)
    ws.merge_cells(start_row=3, start_column=1, end_row=3, end_column=n)
    ws["A2"] = datos["empresa"].upper()
    ws["A2"].font = f(True, 14)
    if quinc:
        if int(datos.get("quincena", 1)) == 1:
            ult = 15
            ini = 1
        else:
            ini, ult = 16, calendar.monthrange(anio, mes)[1]
        ws["A3"] = f"PLANILLA DE SUELDOS QUINCENAL - DEL {ini} AL {ult} DE {mes_txt} DE {anio}"
    else:
        ws["A3"] = f"PLANILLA DE SUELDOS {mes_txt} {anio}"
    ws["A3"].font = f(True, 10)
    for a in ("A2", "A3"):
        ws[a].alignment = Alignment(horizontal="center")

    # Grupo "PRESTACIONES LABORALES"
    g = 6
    ws.merge_cells(start_row=g, start_column=ix["ISSS"], end_row=g, end_column=ix["ISR"])
    c = ws.cell(g, ix["ISSS"], "PRESTACIONES LABORALES")
    c.font = f(True)
    c.fill = AZUL
    c.alignment = Alignment(horizontal="center")
    for j in range(ix["ISSS"], ix["ISR"] + 1):
        ws.cell(g, j).border = BORDE
        ws.cell(g, j).fill = AZUL

    h = 7
    for j, name in enumerate(cols, start=1):
        c = ws.cell(h, j, name)
        c.font = f(True)
        c.fill = AZUL
        c.border = BORDE
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[h].height = 26

    first = h + 1
    last = first + len(emps) - 1
    base_col = L(ix["SALARIO BASE"]) if hay_extras else L(ix["SALARIO QUINCENAL" if quinc else "SALARIO"])
    sal_mens_col = L(ix["SALARIO MENSUAL"]) if quinc else L(ix["SALARIO"])
    sal_col = L(ix["SALARIO QUINCENAL" if quinc else "SALARIO"])

    for k, e in enumerate(emps):
        r = first + k
        ws.cell(r, 1, k + 1)
        ws.cell(r, ix["EMPLEADOS"], e["nombre"].upper())
        ws.cell(r, ix["DUI"], e.get("dui", ""))
        ws.cell(r, ix["AFILIACION"], e.get("afiliacion", ""))
        ws.cell(r, ix["CARGO"], e.get("cargo", ""))
        sm = ws.cell(r, ix["SALARIO MENSUAL"] if quinc else ix["SALARIO"], float(e["salario_mensual"]))
        sm.font = f(color="0000FF")  # entrada del usuario = azul
        if quinc:
            ws.cell(r, ix["SALARIO QUINCENAL"], f"=ROUND({sal_mens_col}{r}/2,2)")
        mens = f"{sal_mens_col}{r}"
        if hay_vac:
            if e.get("vacaciones"):
                # prima: solo el 30 % de 15 días (el salario ya se paga normal); completo: 15 días + 30 %
                mult = f"{P['vac_rec']}" if modo_vac == "prima" else f"(1+{P['vac_rec']})"
                ws.cell(r, ix["VACACIONES"], f"=ROUND({mens}/{P['dias']}*{P['vac_dias']}*{mult},2)")
            else:
                ws.cell(r, ix["VACACIONES"], 0)
        if hay_he:
            hd = sum(x["horas"] for x in e.get("horas_extras", []) if x["tipo"].lower().startswith("d"))
            hn = sum(x["horas"] for x in e.get("horas_extras", []) if x["tipo"].lower().startswith("n"))
            if hd or hn:
                ws.cell(r, ix["HORAS EXTRAS"],
                        f"=ROUND({mens}/{P['dias']}/{P['horas']}*({P['x_dia']}*{hd}+{P['x_noc']}*{hn}),2)")
            else:
                ws.cell(r, ix["HORAS EXTRAS"], 0)
        if hay_com:
            cm = ws.cell(r, ix["COMISIONES"], float(e.get("comisiones", 0)))
            cm.font = f(color="0000FF")
        if hay_extras:
            parts = [f"{sal_col}{r}"]
            for nm in ("VACACIONES", "HORAS EXTRAS", "COMISIONES"):
                if nm in ix:
                    parts.append(f"{L(ix[nm])}{r}")
            ws.cell(r, ix["SALARIO BASE"], "=" + "+".join(parts))
        b = f"{base_col}{r}"
        ci, ca, cr = L(ix["ISSS"]), L(ix["AFP"]), L(ix["ISR"])
        ws.cell(r, ix["ISSS"], f"=MIN({b},{P['techo']})*{P['isss']}")
        ws.cell(r, ix["AFP"], f"={b}*{P['afp']}")
        gx = f"({b}-{ci}{r}-{ca}{r})"
        t = [[f"Parametros!${c}${row}" for c in "ABCD"] for row in T]
        ws.cell(r, ix["ISR"],
                f"=IF({gx}<={t[0][0]},0,IF({gx}<={t[1][0]},(({gx}-{t[1][2]})*{t[1][1]}+{t[1][3]}),"
                f"IF({gx}<={t[2][0]},(({gx}-{t[2][2]})*{t[2][1]}+{t[2][3]}),"
                f"(({gx}-{t[3][2]})*{t[3][1]}+{t[3][3]}))))")
        ws.cell(r, ix["TOTAL A PAGAR"], f"={b}-{ci}{r}-{ca}{r}-{cr}{r}")
        for j in range(1, n + 1):
            c = ws.cell(r, j)
            c.border = BORDE
            if c.font.color is None or c.font.color.rgb != "000000FF":
                c.font = f(color="0000FF") if j in (ix.get("SALARIO MENSUAL", -1), ix["SALARIO"] if not quinc else -1,
                                                    ix.get("COMISIONES", -1)) else f()
            if j >= ix["SALARIO MENSUAL" if quinc else "SALARIO"]:
                c.number_format = MONEDA

    # Totales
    tr = last + 1
    ws.merge_cells(start_row=tr, start_column=1, end_row=tr, end_column=ix["CARGO"])
    ws.cell(tr, 1, "TOTAL").font = f(True)
    ws.cell(tr, 1).alignment = Alignment(horizontal="center")
    for j in range(1, n + 1):
        ws.cell(tr, j).fill = AZUL
        ws.cell(tr, j).border = BORDE
    for j in range(ix["SALARIO MENSUAL" if quinc else "SALARIO"], n + 1):
        c = ws.cell(tr, j, f"=SUM({L(j)}{first}:{L(j)}{last})")
        c.font = f(True)
        c.number_format = MONEDA

    # Prestaciones patronales
    pr0 = tr + 3
    ws.cell(pr0 - 1, 1, f"PRESTACIONES PATRONALES POR PAGAR - {mes_txt} {anio}").font = f(True, 9)
    for j, hd in enumerate(["N°", "Nombre del empleado", "Salario base", "ISSS 7.50%", "AFP 8.75%"], start=1):
        c = ws.cell(pr0, [1, 2, 3, 4, 5][j - 1], hd)
        c.font = f(True)
        c.fill = AZUL
        c.border = BORDE
        c.alignment = Alignment(horizontal="center")
    for k, e in enumerate(emps):
        r = pr0 + 1 + k
        src = first + k
        ws.cell(r, 1, k + 1)
        ws.cell(r, 2, f"={L(ix['EMPLEADOS'])}{src}")
        ws.cell(r, 3, f"={base_col}{src}")
        ws.cell(r, 4, f"=MIN(C{r},{P['techo']})*{P['isss_p']}")
        ws.cell(r, 5, f"=C{r}*{P['afp_p']}")
        for j in range(1, 6):
            ws.cell(r, j).border = BORDE
            ws.cell(r, j).font = f()
            if j >= 3:
                ws.cell(r, j).number_format = MONEDA
    pt = pr0 + 1 + len(emps)
    ws.cell(pt, 2, "TOTAL GASTO PATRONAL").font = f(True)
    for j in range(1, 6):
        ws.cell(pt, j).fill = AZUL
        ws.cell(pt, j).border = BORDE
    for j in (3, 4, 5):
        c = ws.cell(pt, j, f"=SUM({L(j)}{pr0 + 1}:{L(j)}{pt - 1})")
        c.font = f(True)
        c.number_format = MONEDA

    # Mandamientos de pago (laboral + patronal): etiqueta en 2 columnas, monto en la 3.ª
    mc = 7
    ws.merge_cells(start_row=pr0, start_column=mc, end_row=pr0, end_column=mc + 2)
    ws.cell(pr0, mc, "MANDAMIENTOS DE PAGO").font = f(True)
    ws.cell(pr0, mc).alignment = Alignment(horizontal="center")
    for j in (mc, mc + 1, mc + 2):
        ws.cell(pr0, j).fill = AZUL
        ws.cell(pr0, j).border = BORDE
    isss_t, afp_t = L(ix["ISSS"]), L(ix["AFP"])
    lines = [("TOTAL A PAGAR ISSS", f"={isss_t}{tr}+D{pt}"),
             ("TOTAL A PAGAR AFP", f"={afp_t}{tr}+E{pt}")]
    for k, (lab, fm) in enumerate(lines):
        rr = pr0 + 1 + k
        ws.merge_cells(start_row=rr, start_column=mc, end_row=rr, end_column=mc + 1)
        ws.cell(rr, mc, lab).font = f()
        c = ws.cell(rr, mc + 2, fm)
        c.number_format = MONEDA
        c.font = f()
        for j in (mc, mc + 1, mc + 2):
            ws.cell(rr, j).border = BORDE
    rr = pr0 + 3
    ws.merge_cells(start_row=rr, start_column=mc, end_row=rr, end_column=mc + 1)
    ws.cell(rr, mc, "TOTAL").font = f(True)
    c = ws.cell(rr, mc + 2, f"=SUM({L(mc + 2)}{pr0 + 1}:{L(mc + 2)}{pr0 + 2})")
    c.font = f(True)
    c.number_format = MONEDA
    for j in (mc, mc + 1, mc + 2):
        ws.cell(rr, j).border = BORDE
        ws.cell(rr, j).fill = AZUL

    # Notas
    nr = pt + 3
    ws.cell(nr, 1, "Notas: azul = dato digitado; negro = fórmula. Retenciones calculadas sobre el salario base "
                   "(salario + vacaciones + horas extras + comisiones). Tasas y tabla ISR en la hoja 'Parametros'.").font = f(italic=True, size=8)

    # Anchos y página
    anchos = {"N°": 4, "EMPLEADOS": 30, "DUI": 13, "AFILIACION": 12, "CARGO": 17}
    for name, j in ix.items():
        ws.column_dimensions[L(j)].width = anchos.get(name, 14)
    ws.column_dimensions["G"].width = max(ws.column_dimensions["G"].width or 0, 14)
    ws.sheet_view.showGridLines = False
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True

    wb.save(salida)
    return salida


def recalcular(path):
    """Recalcula con LibreOffice para que el archivo traiga valores guardados (y se vean al previsualizar)."""
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if not soffice:
        return False
    tmp = tempfile.mkdtemp()
    try:
        subprocess.run([soffice, "--headless", "--calc", "--convert-to", "xlsx", "--outdir", tmp, path],
                       check=True, capture_output=True, timeout=120)
        shutil.move(os.path.join(tmp, os.path.basename(path)), path)
        return True
    except Exception as exc:  # noqa: BLE001
        print("No se pudo recalcular con LibreOffice:", exc)
        return False
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    with open(sys.argv[1], encoding="utf-8") as fh:
        datos = json.load(fh)
    out = build(datos, sys.argv[2])
    ok = recalcular(out)
    print(("Planilla generada y recalculada: " if ok else "Planilla generada (sin recalcular): ") + out)
