# Changelog

Todos los cambios notables de este proyecto se documentan en este archivo.

El formato esta basado en [Keep a Changelog](https://keepachangelog.com/).

## [Unreleased]

### Documentacion

- Se corrigio la afirmacion de que las reglas de categorizacion vienen pre-configuradas, incluida la entrada 0.1.0: una base nueva tiene 23 categorias y ninguna regla. Crea reglas desde el prompt interactivo de `bankparse parse` o con `bankparse rules add`.

### Agregado

- `InstallmentPlan` y `ParseResult.installment_plans` (vacía por defecto) exponen fechas, descripciones, montos originales, saldos pendientes, pagos requeridos, números de mensualidad, tasas anuales e intereses/IVA del periodo cuando existen en los planes BBVA. Los planes no se exportan a CSV.
- Conciliación de cargos y abonos regulares de BBVA (sin tablas MSI), cargos y abonos de HSBC (sumando totales OCR repetidos) y totales por bloque de tarjetahabiente de Amex. Las diferencias generan advertencias sin modificar movimientos; sin totales no se agregan verificaciones.
- `ParseResult.checks` expone totales esperados y extraídos, diferencias en centavos y resultado. El CLI confirma cuando pasan todas las verificaciones de un archivo.
- Los totales de Amex usan el neto absoluto de cada bloque según el generador de fixtures; aún falta validar este supuesto con un estado real.

### Cambiado

- **Cambio en la salida BBVA:** las tablas de compras diferidas sin/con intereses dejan de generar movimientos por el monto original. Las mensualidades registradas permanecen en los movimientos regulares. Los CSV tendrán menos filas y menores totales de cargos al eliminar los montos duplicados de planes.
- **Cambio de comportamiento:** los CSV de `sure` y `monarch` ahora invierten el signo del monto interno: cargos negativos y pagos y reembolsos/creditos positivos. La configuracion predeterminada `inflows_positive` de Sure funciona tal cual. La convencion de signos de `generic` no cambia.
- Los montos cero se exportan como `0.00`, nunca `-0.00`, en todos los formatos. Los montos originales en moneda extranjera dentro de las notas conservan su valor sin signo.
- Los generadores de PDFs de BBVA y HSBC calculan los totales impresos a partir de sus movimientos.

### Corregido

- Los tests PDF generan fixtures temporales nuevos por banco y sesión, validan totales exactos en centavos y conciliación, y omiten HSBC sólo si faltan paquetes Python de OCR o Tesseract. CI instala OCR y prueba Python 3.14. Los tests del CLI aíslan la base predeterminada y verifican categorías y filtros del CSV; se eliminaron los tests Amex que dependían de un archivo privado.
- La limpieza de descripciones HSBC conserva la A final de los comercios y elimina sólo una A separada como ruido OCR, tanto en movimientos regulares como con monto separado.
- Las compras BBVA y HSBC con SIN INTERESES o S/INTERESES conservan el tipo cargo; `--no-fees` mantiene las promociones sin intereses.
- Los reembolsos BBVA se clasifican como créditos; sólo los pagos a la tarjeta reciben la categoría Payment y se excluyen con `--charges-only`. Los ajustes MSI conservan su tipo.
- BBVA y HSBC reconocen IVA e INTERES/INTERESES como palabras completas, sin confundir nombres de comercios. Los movimientos positivos no se clasifican como pagos.
- HSBC usa la misma detección de pagos al clasificar y al unir montos separados por OCR, conservando positivos los cargos MERPAGO. Los reembolsos extranjeros son créditos negativos; si el monto extranjero esperado es cero, se omite la comprobación del tipo de cambio que dividía entre cero.

## [0.1.0] - 2026-03-01

### Agregado

- **Parsers:** Amex Mexico, BBVA Mexico TDC, HSBC Mexico TDC (basado en OCR)
- **Formatos de exportacion:** Generico (todos los campos), Sure/Maybe Finance, Monarch Money
- **Categorizacion:** Respaldada por SQLite con 23 categorias iniciales y ninguna regla pre-configurada; crea reglas desde el prompt interactivo de `bankparse parse` o con `bankparse rules add`
- **CLI:** Comandos `bankparse parse`, `categories`, `rules`, `info`
- **Soporte OCR:** PDFs de HSBC con fuentes CID-encoded via pytesseract + pdf2image
- **Multi-tarjetahabiente:** Estados de Amex distinguen titular vs adicionales
- **Moneda extranjera:** Monto original, codigo de divisa y tipo de cambio preservados
- **Seguimiento de MSI:** Info de mensualidades tanto "sin intereses" como "con intereses"
- **Filtros:** Por tarjetahabiente, tipo de transaccion, comisiones, MSI, solo cargos
