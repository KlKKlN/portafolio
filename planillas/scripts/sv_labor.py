"""Parámetros y utilidades compartidas: planillas y finiquitos de El Salvador.

Todo valor legal que pueda cambiar vive AQUÍ (y en references/ley.md).
Si cambia una tasa, un techo o una tabla de ISR, se edita este archivo y
las demás partes de la skill se actualizan solas.
"""
from datetime import date, timedelta
from decimal import Decimal as D, ROUND_HALF_UP

# --------------------------------------------------------------------------
# Tasas de seguridad social (dato dado por el usuario)
# --------------------------------------------------------------------------
ISSS_LAB = D("0.03")          # ISSS laboral 3 %
ISSS_PAT = D("0.075")         # ISSS patronal 7.5 %
AFP_LAB = D("0.0725")         # AFP laboral 7.25 %
AFP_PAT = D("0.0875")         # AFP patronal 8.75 %
ISSS_TECHO_MENSUAL = D("1000")  # base máxima mensual del ISSS -> $30 laboral
# Quincenal: SUPUESTO = la mitad del techo mensual por quincena ($500 -> $15).
ISSS_TECHO = {"mensual": D("1000"), "quincenal": D("500")}

# --------------------------------------------------------------------------
# Salario mínimo (comercio, servicios e industria; Decreto Ejecutivo 11/2025).
# Se usa SOLO para los topes de indemnización. VERIFICAR si hay nuevo decreto.
# --------------------------------------------------------------------------
SALARIO_MINIMO_MENSUAL = D("408.80")
TOPE_RENUNCIA = 2 * SALARIO_MINIMO_MENSUAL        # Decreto 592: 2 salarios mínimos
TOPE_INDEMNIZACION = 4 * SALARIO_MINIMO_MENSUAL   # Art. 58 C.T.: 4 salarios mínimos

# --------------------------------------------------------------------------
# Tablas de retención ISR - Decreto Ejecutivo No. 10 (30-abr-2025), 700-DGII-DC-2025-01
# (hasta, porcentaje, sobre el exceso de, más cuota fija)
# La retención se aplica sobre: ingreso - ISSS laboral - AFP laboral
# --------------------------------------------------------------------------
INF = D("999999999")
TABLA_ISR = {
    "mensual": [
        (D("550.00"), D("0"), D("0"), D("0")),
        (D("895.24"), D("0.10"), D("550.00"), D("17.67")),
        (D("2038.10"), D("0.20"), D("895.24"), D("60.00")),
        (INF, D("0.30"), D("2038.10"), D("288.57")),
    ],
    "quincenal": [
        (D("275.00"), D("0"), D("0"), D("0")),
        (D("447.62"), D("0.10"), D("275.00"), D("8.83")),
        (D("1019.05"), D("0.20"), D("447.62"), D("30.00")),
        (INF, D("0.30"), D("1019.05"), D("144.28")),
    ],
    "semanal": [
        (D("137.50"), D("0"), D("0"), D("0")),
        (D("223.81"), D("0.10"), D("137.50"), D("4.42")),
        (D("509.52"), D("0.20"), D("223.81"), D("15.00")),
        (INF, D("0.30"), D("509.52"), D("72.14")),
    ],
}

# --------------------------------------------------------------------------
# Horas extras (Código de Trabajo arts. 168-169) y vacaciones (arts. 177-189)
# --------------------------------------------------------------------------
HORAS_JORNADA = D("8")             # divisor del valor hora (salario / 30 / 8)
RECARGO_EXTRA = D("1.00")          # +100 % sobre la hora ordinaria
RECARGO_NOCTURNO = D("0.25")       # +25 % adicional si es nocturna
VACACIONES_DIAS = D("15")          # 15 días
VACACIONES_RECARGO = D("0.30")     # + 30 %
AGUINALDO_DIAS = [(10, 21), (3, 19), (0, 15)]  # (años mínimos, días de salario)
BASE_ANUAL_PROPORCIONAL = D("365")  # vacación y aguinaldo proporcional (igual que el finiquito modelo)
BASE_FRACCION_INDEMNIZ = D("360")   # fracción de año en indemnización / renuncia


def money(x) -> D:
    """Redondea a centavos (mitad hacia arriba, como se espera en contabilidad)."""
    return D(x).quantize(D("0.01"), rounding=ROUND_HALF_UP)


def isr(base_gravada, periodo="mensual") -> D:
    """ISR a retener sobre la base ya descontados ISSS y AFP laborales."""
    base = D(base_gravada)
    for hasta, pct, exceso, cuota in TABLA_ISR[periodo]:
        if base <= hasta:
            return money((base - exceso) * pct + cuota) if pct else D("0.00")
    return D("0.00")


def isss_lab(base, periodo="mensual") -> D:
    return money(min(D(base), ISSS_TECHO[periodo]) * ISSS_LAB)


def isss_pat(base, periodo="mensual") -> D:
    return money(min(D(base), ISSS_TECHO[periodo]) * ISSS_PAT)


def afp_lab(base) -> D:
    return money(D(base) * AFP_LAB)


def afp_pat(base) -> D:
    return money(D(base) * AFP_PAT)


# --------------------------------------------------------------------------
# Fechas
# --------------------------------------------------------------------------
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
         "agosto", "septiembre", "octubre", "noviembre", "diciembre"]


def parse_fecha(s) -> date:
    if isinstance(s, date):
        return s
    return date.fromisoformat(s)  # AAAA-MM-DD


def _aniversario(ingreso: date, n: int) -> date:
    try:
        return ingreso.replace(year=ingreso.year + n)
    except ValueError:  # 29 de febrero
        return ingreso.replace(year=ingreso.year + n, day=28)


def antiguedad(ingreso: date, salida: date):
    """(años completos, días del tramo restante, días totales), contando ambos extremos.

    El finiquito modelo cuenta inclusive: 17-may a 18-jul = 63 días.
    Un año se cumple el día anterior al aniversario (inclusive).
    """
    total = (salida - ingreso).days + 1
    n = 0
    while _aniversario(ingreso, n + 1) - timedelta(days=1) <= salida:
        n += 1
    resto = (salida - _aniversario(ingreso, n)).days + 1
    return n, resto, total


def fecha_larga(d: date, con_anio_palabra=True) -> str:
    return f"{d.day} de {MESES[d.month - 1]} del {d.year}"


# --------------------------------------------------------------------------
# Números en letras (para "La cantidad de ... dólares con ... centavos")
# --------------------------------------------------------------------------
_U = ["cero", "uno", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho", "nueve",
      "diez", "once", "doce", "trece", "catorce", "quince", "dieciséis", "diecisiete",
      "dieciocho", "diecinueve", "veinte", "veintiuno", "veintidós", "veintitrés",
      "veinticuatro", "veinticinco", "veintiséis", "veintisiete", "veintiocho", "veintinueve"]
_D = {3: "treinta", 4: "cuarenta", 5: "cincuenta", 6: "sesenta", 7: "setenta",
      8: "ochenta", 9: "noventa"}
_C = {1: "ciento", 2: "doscientos", 3: "trescientos", 4: "cuatrocientos", 5: "quinientos",
      6: "seiscientos", 7: "setecientos", 8: "ochocientos", 9: "novecientos"}


def _menos_mil(n: int) -> str:
    if n == 100:
        return "cien"
    c, r = divmod(n, 100)
    partes = []
    if c:
        partes.append(_C[c])
    if r:
        if r < 30:
            partes.append(_U[r])
        else:
            d, u = divmod(r, 10)
            partes.append(_D[d] + (f" y {_U[u]}" if u else ""))
    return " ".join(partes)


def _apocope(txt: str) -> str:
    if txt.endswith("veintiuno"):
        return txt[:-3] + "ún"
    if txt.endswith("uno"):
        return txt[:-1]
    return txt


def numero_a_letras(n: int) -> str:
    if n == 0:
        return "cero"
    millones, resto = divmod(n, 1_000_000)
    miles, cientos = divmod(resto, 1000)
    partes = []
    if millones:
        partes.append("un millón" if millones == 1 else f"{_menos_mil(millones)} millones")
    if miles:
        partes.append("mil" if miles == 1 else f"{_apocope(_menos_mil(miles))} mil")
    if cientos:
        partes.append(_menos_mil(cientos))
    return " ".join(partes)


def monto_en_letras(monto) -> str:
    """618.50 -> 'seiscientos dieciocho dólares con cincuenta centavos'"""
    m = money(monto)
    enteros = int(m)
    cent = int((m - enteros) * 100)
    if enteros == 1:
        dolares = "un dólar"
    else:
        de = "de " if enteros and enteros % 1_000_000 == 0 else ""
        dolares = f"{_apocope(numero_a_letras(enteros))} {de}dólares"
    if cent == 1:
        centavos = "un centavo"
    else:
        centavos = f"{_apocope(numero_a_letras(cent))} centavos"
    return f"{dolares} con {centavos}"


def dia_en_letras(d: int) -> str:
    return "primer" if d == 1 else _apocope(numero_a_letras(d))


def fecha_en_letras(d: date) -> str:
    """18-jul-2026 -> 'dieciocho días del mes de julio del dos mil veintiséis'"""
    dia = dia_en_letras(d.day)
    dias = "día" if d.day == 1 else "días"
    return f"{dia} {dias} del mes de {MESES[d.month - 1]} del {numero_a_letras(d.year)}"
