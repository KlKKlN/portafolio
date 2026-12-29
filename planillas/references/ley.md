# Base legal y supuestos (El Salvador)

Última verificación: noviembre 2026. Si una ley o tabla cambió, actualiza `scripts/sv_labor.py` y esta página.

## Dato dado por el usuario (no requiere verificación)
| Concepto | Regla | Dónde vive |
|---|---|---|
| ISSS laboral | 3 %, base máxima $1,000 mensual → $30 | `ISSS_LAB`, `ISSS_TECHO` |
| AFP laboral | 7.25 % sobre todo el ingreso | `AFP_LAB` |
| ISSS / AFP patronal | 7.5 % / 8.75 % (tomados de la planilla de ejemplo del usuario) | `ISSS_PAT`, `AFP_PAT` |

## ISR - tabla de retención (verificada contra el PDF 700-DGII-DC-2025-01)
Decreto Ejecutivo No. 10, 30 de abril de 2025 (reforma al art. 37 LISR, Decreto Legislativo 293). Base exenta mensual $550.00.

| Tramo mensual | Excedente de | % | Cuota fija |
|---|---|---|---|
| hasta $550.00 | - | sin retención | - |
| $550.01 a $895.24 | $550.00 | 10 % | $17.67 |
| $895.25 a $2,038.10 | $895.24 | 20 % | $60.00 |
| $2,038.11 en adelante | $2,038.10 | 30 % | $288.57 |

La tabla quincenal (275.00 / 447.62 / 1,019.05 con cuotas 8.83, 30.00, 144.28) y la semanal están en `TABLA_ISR`. Existen también tablas anuales y de otros períodos en el decreto (no implementadas: se añaden a `TABLA_ISR` si se necesitan).
La retención se calcula sobre el ingreso gravado después de descontar ISSS y AFP laborales.

## Código de Trabajo
| Tema | Artículos | Regla implementada | Estado |
|---|---|---|---|
| Despido justificado | 50 | Sin indemnización | Dado por el usuario |
| Despido injustificado | 58, 59 | 30 días de salario por año, fracción proporcional (/360), mínimo 15 días, tope 4 salarios mínimos | Consultado en fuentes secundarias (toptrabajos.com); confirmar tope en texto oficial |
| Horas extras | 168, 169 | Hora ordinaria + 100 %; nocturna con +25 % adicional | Recargo diurno confirmado; **el criterio nocturno (×2.25) es un supuesto**, validar con el abogado |
| Vacaciones | 177-189 | 15 días + 30 % tras un año continuo | Confirmado (art. 177 y 189) |
| Aguinaldo | 196-202 | 15 días (1-3 años), 19 (3-10), 21 (10+); menos de un año, proporcional | Dado por el usuario |

## Decreto 592 - Renuncia voluntaria (Ley Reguladora de la Prestación Económica por Renuncia Voluntaria)
- Requiere **2 años** o más de servicio continuo con el mismo empleador.
- **15 días de salario básico por año**; fracción proporcional con (½ salario × días) / 360.
- Base máxima: **2 salarios mínimos** (con $408.80 → $817.60).
- Aviso previo escrito: 15 días (30 para gerentes, directores, administradores, jefes o especializados).
- Pago dentro de los 15 días siguientes a que la renuncia surta efecto.
- Fuente: resumen de toptrabajos.com (no el texto oficial); confirmar en el MTPS si hay duda.

## Salario mínimo
$408.80 mensual (comercio, servicios, industria), Decreto Ejecutivo 11 vigente desde el 1 de junio de 2025. **Verificar** si hay un decreto nuevo: afecta los topes de indemnización (`TOPE_INDEMNIZACION`, `TOPE_RENUNCIA`).

## Supuestos que tomé y que el usuario debe conocer
1. **ISSS quincenal:** techo $500 por quincena (la mitad del mensual). La regla legal puede aplicarse distinto; si el usuario lo corrige, cambiar `ISSS_TECHO["quincenal"]`.
2. **Vacaciones en planilla:** por defecto solo el 30 % de prima sobre 15 días; la opción `"completo"` suma los 15 días + 30 %.
3. **Hora extra nocturna:** ×2.25 (+100 % y +25 %).
4. **Vacación proporcional y aguinaldo proporcional:** dividido entre 365, igual que el finiquito modelo ($56.10 y $43.15).
5. **Vacación con 1+ años:** se asume pendiente la del último año cumplido, salvo que se indique `vacaciones_anios_pendientes`.
6. **Aguinaldo con 1+ años:** proporcional desde el último 12 de diciembre (o la fecha de ingreso, lo que sea posterior).
7. **Conteo de días:** inclusivo (ambos extremos), como en el modelo del usuario.
8. **Redondeo:** las planillas no redondean dentro de las celdas, igual que la planilla de ejemplo; el finiquito redondea cada concepto a centavos.
