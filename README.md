# Portafolio de Oscar Rodríguez

Soy estudiante de Contaduría Pública en la UCA, El Salvador. Uso inteligencia artificial para automatizar tareas repetitivas de mi día a día y de mi trabajo.

**[Ver el portafolio en línea](https://klkkln.github.io/portafolio/)** · [Probar la app de finanzas](https://klkkln.github.io/portafolio/finanzas/) · [Probar la app de gimnasio](https://klkkln.github.io/portafolio/gimnasio/) · [Probar el lector de facturas](https://klkkln.github.io/portafolio/#facturas)

![App de finanzas](img/k_dashboard_d.webp)

## Proyectos

| Proyecto | Qué hace | Carpeta |
|---|---|---|
| **KIKE, finanzas personales** | Presupuesto contra gasto real, tarjetas con fecha de corte, ahorro, viajes, dictado de gastos e informes en PDF | [`finanzas/`](finanzas/) |
| **BODY PRIME, gimnasio** | Rutina diaria con figuras animadas, series y pesos, comidas y progreso por músculo | [`gimnasio/`](gimnasio/) |
| **Lector de facturas electrónicas** | Lee los JSON de facturas de El Salvador, revisa que cuadren, detecta repetidas y arma la tabla para Excel | [`index.html`](index.html), con archivos de prueba en [`facturas-ejemplo/`](facturas-ejemplo/) |
| **Planillas y finiquitos** | Skill para Claude que calcula ISSS, AFP y renta, y genera Excel y PDF | [`planillas/`](planillas/) |

<p>
<img src="img/b_hoy.webp" width="200" alt="Resumen de BODY PRIME">
<img src="img/b_rutina.webp" width="200" alt="Rutina de BODY PRIME">
<img src="img/k_movimientos_m.webp" width="200" alt="Movimientos de KIKE">
</p>

## Cómo los hice

Los programé con Claude y Claude Code. Yo defino el problema y las reglas, pruebo cada herramienta con mis propios casos y pido correcciones hasta que funciona.

## Sobre los datos

Estas son copias de demostración: todos los nombres, montos, facturas y registros son ficticios. Lo que escribas en las demos se guarda solo en tu navegador. La estimación de comidas por foto y la lectura de tickets funcionan dentro de Claude, no en estas copias.

## Probar la skill de planillas

```bash
cd planillas
pip install openpyxl reportlab
python scripts/planilla.py ejemplos/planilla.json planilla.xlsx
python scripts/finiquito.py ejemplos/finiquito.json finiquito.pdf
```

La planilla usa LibreOffice para recalcular las fórmulas. Los cálculos son un apoyo y deben revisarse antes de usarse en un caso real.
