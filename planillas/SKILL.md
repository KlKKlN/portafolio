---
name: planillas-finiquitos-sv
description: Calcula planillas de sueldos (mensuales o quincenales) de El Salvador con ISSS, AFP e ISR en Excel, y genera finiquitos laborales en PDF (renuncia voluntaria, despido justificado o injustificado) con indemnización, vacaciones, aguinaldo y neto a recibir. Úsala siempre que el usuario pida planilla, planilla quincenal o mensual, retenciones de ISSS/AFP/ISR, horas extras, vacaciones o comisiones en nómina, finiquito, liquidación, cálculo de indemnización o renuncia voluntaria de un trabajador, aunque no mencione la palabra "skill" ni "El Salvador".
---

# Planillas y finiquitos de El Salvador

Dos trabajos, ambos con cálculo determinista en scripts (no se calcula "a mano" en la respuesta: así el resultado es repetible y cuadra al centavo con los formatos que el usuario ya usa).

| Trabajo | Entrada | Salida | Script |
|---|---|---|---|
| **A. Planilla** | empresa, período, empleados y salarios (+ extras) | `.xlsx` con fórmulas vivas | `scripts/planilla.py` |
| **B. Finiquito** | datos del trabajador, fechas, tipo de salida | `.pdf` listo para firma | `scripts/finiquito.py` |

Todas las tasas, topes y la tabla de ISR están en `scripts/sv_labor.py`. La base legal, y cuáles puntos son supuestos a confirmar, está en `references/ley.md` (léelo si el usuario pregunta "por qué" de un cálculo o si cambia una ley).

Si el usuario no aclara algo que cambia el resultado (ver "Qué preguntar"), pregunta una vez, corto. Si el dato es de rutina, usa el valor por defecto y dilo en la respuesta.

---

## A. Planilla (mensual o quincenal)

El usuario dice, por ejemplo: "planilla quincenal de octubre, empresa X" y da los salarios mensuales.

1. **Armar el JSON** (ver el docstring de `scripts/planilla.py`; ejemplo en `ejemplos/planilla.json`). Campos por empleado: nombre, DUI, afiliación, cargo, `salario_mensual`. Opcionales: `vacaciones: true`, `horas_extras: [{horas, tipo: diurna|nocturna}]`, `comisiones` (monto que da el usuario).
   - `periodo`: `mensual` o `quincenal`. Quincenal usa `quincena: 1` (del 1 al 15) o `2` (del 16 al fin de mes).
   - El usuario siempre entrega el **sueldo mensual**; en quincenal el script lo divide entre 2.
2. **Generar:** `python scripts/planilla.py datos.json planilla.xlsx`. El script escribe el Excel con fórmulas y lo recalcula con LibreOffice para que traiga valores guardados.
3. **Qué hace el Excel** (replica el formato de "Planilla de Sueldos" del usuario, ignorando lo de "proyección"):
   - Encabezado: nombre de la empresa, "PLANILLA DE SUELDOS {MES} {AÑO}" o, si es quincenal, "DEL 1 AL 15 DE {MES}".
   - Columnas: N°, empleado, DUI, afiliación, cargo, salario; si hay vacaciones / horas extras / comisiones se insertan **después del salario** y se suman en **SALARIO BASE**; sobre ese total se calculan las retenciones.
   - ISSS 3 % con techo $1,000 mensual (máx. $30); AFP 7.25 %; ISR según el Decreto Ejecutivo No. 10 (tabla del PDF 700-DGII-DC-2025-01) aplicado sobre `base - ISSS - AFP`.
   - Abajo: prestaciones patronales (ISSS 7.5 %, AFP 8.75 %) y mandamientos de pago (laboral + patronal). Hoja `Parametros` con todas las tasas editables.
   - No hay redondeo dentro de las celdas, solo en el formato a 2 decimales, igual que la planilla de ejemplo del usuario. Por eso el total puede diferir un centavo de la suma de los números mostrados.
4. **Verificar antes de entregar:** abre los valores (`load_workbook(data_only=True)`), confirma que no hay errores (`#NAME?`, `#VALUE!`), y haz una comprobación manual de 1 empleado (ISSS, AFP, ISR). Si el usuario te dio una planilla de referencia, compara contra ella y reporta cualquier diferencia en vez de forzar el resultado.
5. **Entregar** el `.xlsx` con SendUserFile y resume en 2-3 líneas: total a pagar, total a remitir (ISSS/AFP) y cualquier supuesto aplicado.

### Cómo se calculan los extras (solo si el usuario los pide)
- **Horas extras** (arts. 168-169): valor hora = salario mensual / 30 / 8. Diurna = hora × 2 (hora + 100 %); nocturna = hora × 2.25 (+25 % de nocturnidad). Pide al usuario si son diurnas o nocturnas si no lo dijo.
- **Vacaciones** (arts. 177-189): 15 días de salario + 30 %. En planilla ordinaria el salario del mes ya se paga, así que por defecto se suma solo la **prima del 30 %** sobre los 15 días (`vacaciones_modo: "prima"`). Si el usuario quiere sumar los 15 días + 30 % completos, usa `"completo"`.
- **Comisiones:** el usuario da el monto; se suma tal cual.

---

## B. Finiquito (PDF)

El usuario dice "quiero el finiquito de ..." y da: nombre, DUI, tiempo laborado (fecha de ingreso), último día de trabajo, último salario, días pendientes de pago, tipo de salida (renuncia voluntaria / despido justificado / despido injustificado). Además de la empresa, el logo (encabezado), la dirección y datos de contacto (pie de página) y la fecha del finiquito.

1. **Armar el JSON** (ver docstring de `scripts/finiquito.py`; ejemplo en `ejemplos/finiquito.json`). Si el usuario manda el logo como imagen adjunta, guárdalo en una ruta y pásala en `logo`.
2. **Revisar el cálculo primero:** `python scripts/finiquito.py datos.json --solo-calculo` imprime el desglose y las notas de supuestos. Léelo; si algo no cuadra con lo que el usuario espera, pregunta.
3. **Generar el PDF:** `python scripts/finiquito.py datos.json finiquito.pdf`. Replica el finiquito modelo: "POR $ X", texto "Recibí de la Sociedad...", cuadro de conceptos, cláusula de finiquito, firma y DUI, y pie de página.
4. **Revisa el PDF visualmente** (`pdftoppm -r 70 -png`): que quepa en una página, que el logo y el pie salgan, que el monto en letras coincida con el número.
5. **Entregar** el PDF con SendUserFile y menciona en una línea los supuestos aplicados (las `notas` del cálculo).

### Fórmulas del finiquito (validadas contra el modelo: $618.50 exacto)
1. **Salario pendiente** = salario mensual / 30 × días pendientes.
2. **Indemnización** según tipo:
   - *Despido injustificado* (arts. 58-59): 30 días de salario por año + fracción proporcional (días/360), **mínimo 15 días**; base topada a 4 salarios mínimos.
   - *Renuncia voluntaria* (Decreto 592): solo con **2 años o más**; 15 días de salario por año + fracción; base topada a 2 salarios mínimos. Menos de 2 años: no hay prestación.
   - *Despido justificado* (art. 50): $0; la fila no aparece en el PDF.
3. **Vacaciones**: 15 días + 30 % = quincena × 1.30, **proporcional** a los días del año en curso / 365 si no cumplió el año. Con año cumplido, se paga además la vacación completa no gozada (supuesto, ver abajo).
4. **Aguinaldo**: menos de 1 año → 15 días proporcional (días/365); 1 a 3 años → 15 días; 3 a 10 → 19; 10 o más → 21 (proporcional al tiempo desde el último 12 de diciembre).
5. **ISSS y AFP** (3 % y 7.25 %) **solo sobre el salario pendiente**, no sobre la indemnización, vacaciones ni aguinaldo.
6. **Neto** = salario + indemnización + vacaciones + aguinaldo − ISSS − AFP.

El tiempo laborado se cuenta **incluyendo ambos extremos** (17-may a 18-jul = 63 días), igual que el modelo del usuario.

---

## Qué preguntar (solo lo que cambia el resultado)
- **Quincenal:** el techo ISSS por quincena es un supuesto ($500 → $15). Confirmar una vez con el usuario si es la primera planilla quincenal con salarios altos.
- **Vacaciones en planilla:** ¿solo la prima del 30 % o los 15 días completos?
- **Finiquito con 1+ año:** ¿la vacación del último año ya la gozó? (si ya la gozó, pasar `vacaciones_anios_pendientes: 0`).
- **Renuncia:** confirmar que el trabajador tiene 2 años o más y que cumplió el aviso previo (15 días; 30 para gerentes o cargos de confianza).
- **Datos que no se inventan:** DUI, NIT, direcciones, logo y pie de página los da el usuario. Si faltan, déjalos en blanco o pregúntalos.

## Cosas que NO debes hacer
- No calcular montos "de memoria" en la respuesta: siempre pasa por los scripts.
- No ocultar una diferencia con el ejemplo del usuario. Si el resultado difiere de una planilla de referencia, díselo con el número concreto y la causa probable.
- No cambiar tasas en los scripts sin que el usuario lo pida o haya un decreto nuevo; si hay uno, actualiza `scripts/sv_labor.py` y `references/ley.md` juntos.
- Esto es apoyo contable, no asesoría legal: para casos dudosos (despidos controvertidos, contratos a plazo, trabajadores de confianza) recomienda revisión del abogado.
