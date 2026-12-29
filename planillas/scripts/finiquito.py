#!/usr/bin/env python3
"""Calcula y genera el finiquito en PDF (formato del finiquito modelo).

Uso:  python finiquito.py datos.json salida.pdf          -> PDF
      python finiquito.py datos.json --solo-calculo      -> imprime el desglose (para revisarlo antes)

datos.json
{
  "empresa": "EMPRESA DE EJEMPLO, S.A. DE C.V.",
  "nit_empresa": "0000-000000-000-0",          # opcional
  "nombre": "ANA EJEMPLO",
  "dui": "00000000-0",
  "tipo": "despido_injustificado" | "renuncia" | "despido_justificado",
  "fecha_ingreso": "2026-05-17",
  "fecha_salida": "2026-07-18",               # último día laborado
  "salario_mensual": 500.00,                  # último salario devengado
  "dias_pendientes": 18,                      # días trabajados y no pagados
  "fecha_finiquito": "2026-07-18",            # opcional (por defecto = fecha_salida)
  "lugar": "en el distrito de San Salvador",
  "logo": "ruta/logo.png",                    # opcional, encabezado
  "pie": ["Calle Ejemplo #1, San Salvador", "correo@ejemplo.com"],   # opcional
  "vacaciones_anios_pendientes": 1            # opcional, ver references/ley.md
}
"""
import json
import os
import sys
from datetime import date
from decimal import Decimal as D

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sv_labor as sv  # noqa: E402

MOTIVO = {
    "despido_injustificado": "despido",
    "despido_justificado": "despido con causa justificada",
    "renuncia": "renuncia voluntaria",
}


def calcular(d):
    tipo = d["tipo"]
    ingreso = sv.parse_fecha(d["fecha_ingreso"])
    salida = sv.parse_fecha(d["fecha_salida"])
    sal = D(str(d["salario_mensual"]))
    dias_pend = int(d.get("dias_pendientes", 0))
    anios, resto, total = sv.antiguedad(ingreso, salida)
    notas = []

    # 1) Salario pendiente
    diario = sal / 30
    salario_pend = sv.money(diario * dias_pend)

    # 2) Indemnización
    indem, etiqueta_ind = D("0"), None
    if tipo == "despido_injustificado":
        base = min(sal, sv.TOPE_INDEMNIZACION)
        if sal > base:
            notas.append(f"Salario topado a ${base} (4 salarios mínimos) para la indemnización.")
        calc = base * anios + base * resto / sv.BASE_FRACCION_INDEMNIZ
        minimo = base / 2  # 15 días de salario (art. 58)
        if calc < minimo:
            calc = minimo
            notas.append("Se aplicó el mínimo legal de 15 días de salario (art. 58 C.T.).")
        indem = sv.money(calc)
        etiqueta_ind = "Indemnización Proporcional" if anios == 0 else "Indemnización"
    elif tipo == "renuncia":
        if anios >= 2:
            base = min(sal, sv.TOPE_RENUNCIA)
            if sal > base:
                notas.append(f"Salario topado a ${base} (2 salarios mínimos) - Decreto 592.")
            indem = sv.money(base / 2 * anios + base / 2 * resto / sv.BASE_FRACCION_INDEMNIZ)
            etiqueta_ind = "Prestación económica por renuncia voluntaria"
        else:
            notas.append("Renuncia con menos de 2 años de servicio: no aplica la prestación económica (Decreto 592).")
    else:
        notas.append("Despido justificado (art. 50 C.T.): no se paga indemnización.")

    # 3) Vacaciones: 30 % sobre la quincena (15 días + 30 %), proporcional
    quincena = sal / 2
    vac_anual = quincena * (1 + sv.VACACIONES_RECARGO)
    pend = d.get("vacaciones_anios_pendientes")
    if pend is None:
        pend = 1 if anios >= 1 else 0
        if anios >= 1:
            notas.append("Supuesto: la vacación del último año cumplido está pendiente de gozar "
                         "(indicar 'vacaciones_anios_pendientes' si ya se gozó).")
    vac_prop = vac_anual * D(resto) / sv.BASE_ANUAL_PROPORCIONAL
    vacaciones = sv.money(vac_anual * int(pend) + vac_prop)

    # 4) Aguinaldo
    dias_ag = next(dd for (a, dd) in sv.AGUINALDO_DIAS if anios >= a) if anios >= 1 else 15
    if anios >= 1:
        # Proporcional al tiempo transcurrido desde el último 12 de diciembre
        corte = date(salida.year - 1, 12, 12) if (salida.month, salida.day) < (12, 12) else date(salida.year, 12, 12)
        desde = max(corte, ingreso)
        dias_base = (salida - desde).days + (1 if desde == ingreso else 0)
        notas.append(f"Aguinaldo: {dias_ag} días de salario proporcional a {dias_base} días desde el "
                     f"{sv.fecha_larga(desde)} (corte del 12 de diciembre).")
    else:
        dias_base = total
    aguinaldo = sv.money(sal / 30 * dias_ag * D(dias_base) / sv.BASE_ANUAL_PROPORCIONAL)

    # 5) ISSS y AFP sobre el salario pendiente
    isss = sv.isss_lab(salario_pend)
    afp = sv.afp_lab(salario_pend)

    # 6) Neto
    bruto = salario_pend + indem + vacaciones + aguinaldo
    neto = bruto - isss - afp
    return dict(anios=anios, resto=resto, total=total, salario_pend=salario_pend, indem=indem,
                etiqueta_ind=etiqueta_ind, vacaciones=vacaciones, aguinaldo=aguinaldo,
                isss=isss, afp=afp, neto=sv.money(neto), notas=notas, dias_pend=dias_pend,
                salida=salida, ingreso=ingreso)


def generar_pdf(d, c, salida_pdf):
    from reportlab.lib.enums import TA_JUSTIFY, TA_CENTER
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import inch
    from reportlab.lib import colors
    from reportlab.platypus import (BaseDocTemplate, Frame, Image, PageTemplate, Paragraph, Spacer, Table,
                                    TableStyle)

    W, H = letter
    body = ParagraphStyle("body", fontName="Helvetica", fontSize=10.5, leading=14, alignment=TA_JUSTIFY)
    center = ParagraphStyle("c", parent=body, alignment=TA_CENTER)
    por = ParagraphStyle("por", fontName="Times-Bold", fontSize=17, alignment=TA_CENTER, leading=22)
    cell = ParagraphStyle("cell", fontName="Times-Bold", fontSize=10.5, leading=13)

    empresa = d["empresa"]
    fecha_fin = sv.parse_fecha(d.get("fecha_finiquito", d["fecha_salida"]))
    nit = f", con NIT número {d['nit_empresa']}" if d.get("nit_empresa") else ""
    motivo = MOTIVO[d["tipo"]]
    letras = sv.monto_en_letras(c["neto"])
    ing_txt = sv.fecha_larga(c["ingreso"])
    sal_txt = sv.fecha_larga(c["salida"])
    fecha_txt = sv.fecha_larga(c["salida"]) if False else sv.fecha_larga(fecha_fin)
    # El texto pide "a partir de la fecha 18 de julio del año 2026"
    fecha_ano = f"{c['salida'].day} de {sv.MESES[c['salida'].month - 1]} del año {c['salida'].year}"

    story = []
    logo = d.get("logo")
    top_margin = 1.0 * inch
    if logo and os.path.exists(logo):
        img = Image(logo)
        ratio = img.imageHeight / float(img.imageWidth)
        img.drawWidth = 6.9 * inch
        img.drawHeight = 6.9 * inch * ratio
        img.hAlign = "CENTER"
        story += [img, Spacer(1, 14)]
    story += [Paragraph(f'<u>POR $ {c["neto"]:,.2f}</u>', por), Spacer(1, 16)]

    story.append(Paragraph(
        f"Recibí de la Sociedad <b>{empresa}</b>{nit}. La cantidad de {letras} de los Estados Unidos de "
        f"América, en concepto de cancelación de todas mis prestaciones laborales por terminación de relación "
        f"laboral por {motivo} a partir de la fecha {fecha_ano}, de acuerdo con el presente detalle:", body))
    story.append(Spacer(1, 14))
    story.append(Paragraph(
        f"Fecha de ingreso a la empresa: {ing_txt}, Fecha de terminación de relación laboral {sal_txt}, "
        f"último salario devengado $ {d['salario_mensual']:,.2f} dólares mensuales.", body))
    story.append(Spacer(1, 14))

    from datetime import timedelta
    ini_pend = c["salida"] - timedelta(days=c["dias_pend"] - 1)
    filas = [[Paragraph(f"Salario por {c['dias_pend']} días trabajados "
                        f"({ini_pend:%d/%m/%Y} al {c['salida']:%d/%m/%Y})", cell), "$", f"{c['salario_pend']:,.2f}"]]
    if c["indem"] > 0:
        filas.append([Paragraph(c["etiqueta_ind"], cell), "", f"{c['indem']:,.2f}"])
    for lab, val in (("Vacación proporcional" if c["anios"] == 0 else "Vacación", c["vacaciones"]),
                     ("Aguinaldo proporcional", c["aguinaldo"])):
        if val > 0:
            filas.append([Paragraph(lab, cell), "", f"{val:,.2f}"])
    filas.append([Paragraph("(-) ISSS", cell), "", f"{c['isss']:,.2f}"])
    filas.append([Paragraph("(-) AFP", cell), "", f"{c['afp']:,.2f}"])
    filas.append([Paragraph("&nbsp;", cell), "", ""])
    filas.append([Paragraph("NETO A RECIBIR", cell), "$", f"{c['neto']:,.2f}"])
    t = Table(filas, colWidths=[4.9 * inch, 0.35 * inch, 1.1 * inch])
    est = [("FONT", (1, 0), (-1, -1), "Times-Bold", 10.5),
           ("ALIGN", (2, 0), (2, -1), "RIGHT"),
           ("BOX", (0, 0), (-1, -1), 0.8, colors.black),
           ("LINEAFTER", (0, 0), (0, -1), 0.8, colors.black),
           ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
           ("TOPPADDING", (0, 0), (-1, -1), 1.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5)]
    t.setStyle(TableStyle(est))
    story += [t, Spacer(1, 16)]

    story.append(Paragraph(
        f"Habiendo percibido la cuantía arriba indicada, doy por saldado y finiquitado, mis prestaciones "
        f"laborales con la empresa, y para hacer constar manifiesto que he leído y comprendido los conceptos "
        f"en el presente documento, y que no queda nada pendiente por ambas partes, por tanto, extiendo el más "
        f"amplio finiquito a la sociedad <b>{empresa},</b> {d.get('lugar', '')}, a los "
        f"{sv.fecha_en_letras(fecha_fin).replace(' días del mes', ' días del mes', 1)}.", body))
    story.append(Spacer(1, 80))
    story.append(Paragraph("F.________________________________", center))
    story.append(Paragraph(d["nombre"].upper(), center))
    story.append(Paragraph("Nombre y Firma de recibido", center))
    story.append(Paragraph(f"DUI  {d['dui']}", center))

    pie = d.get("pie") or []

    def decorar(canvas, doc):
        canvas.saveState()
        canvas.setFont("Times-Roman", 9)
        canvas.setFillColor(colors.HexColor("#1F6FB5"))
        y = 0.75 * inch
        for linea in reversed(pie):
            canvas.drawCentredString(W / 2, y, linea)
            y += 11
        canvas.restoreState()

    doc = BaseDocTemplate(salida_pdf, pagesize=letter, leftMargin=0.8 * inch, rightMargin=0.8 * inch,
                          topMargin=0.55 * inch, bottomMargin=1.2 * inch,
                          title=f"Finiquito {d['nombre']}", author=empresa)
    doc.addPageTemplates([PageTemplate(id="p", frames=[Frame(doc.leftMargin, doc.bottomMargin,
                                                            doc.width, doc.height, id="f")], onPage=decorar)])
    doc.build(story)
    return salida_pdf


def imprimir(c, d):
    print(f"Antigüedad: {c['anios']} años + {c['resto']} días (total {c['total']} días contando ambos extremos)")
    for k, lab in (("salario_pend", "Salario pendiente"), ("indem", "Indemnización"), ("vacaciones", "Vacaciones"),
                   ("aguinaldo", "Aguinaldo"), ("isss", "(-) ISSS"), ("afp", "(-) AFP"), ("neto", "NETO")):
        print(f"{lab:<20} {c[k]:>10,.2f}")
    for n in c["notas"]:
        print("Nota:", n)


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    with open(sys.argv[1], encoding="utf-8") as fh:
        datos = json.load(fh)
    res = calcular(datos)
    imprimir(res, datos)
    if sys.argv[2] != "--solo-calculo":
        generar_pdf(datos, res, sys.argv[2])
        print("PDF generado:", sys.argv[2])
