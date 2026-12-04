# Changelog

Todos los cambios notables de este proyecto se documentan en este archivo.

El formato esta basado en [Keep a Changelog](https://keepachangelog.com/).

## [Unreleased]

### Agregado

- Conciliación de cargos y abonos regulares de BBVA (sin tablas MSI), cargos y abonos de HSBC (sumando totales OCR repetidos) y totales por bloque de tarjetahabiente de Amex. Las diferencias generan advertencias sin modificar movimientos; sin totales no se agregan verificaciones.
- `ParseResult.checks` expone totales esperados y extraídos, diferencias en centavos y resultado. El CLI confirma cuando pasan todas las verificaciones de un archivo.
- Los totales de Amex usan el neto absoluto de cada bloque según el generador de fixtures; aún falta validar este supuesto con un estado real.

### Cambiado

- **Cambio de comportamiento:** los CSV de `sure` y `monarch` ahora invierten el signo del monto interno: cargos negativos y pagos y reembolsos/creditos positivos. La configuracion predeterminada `inflows_positive` de Sure funciona tal cual. La convencion de signos de `generic` no cambia.
- Los montos cero se exportan como `0.00`, nunca `-0.00`, en todos los formatos. Los montos originales en moneda extranjera dentro de las notas conservan su valor sin signo.
- Los generadores de PDFs de BBVA y HSBC calculan los totales impresos a partir de sus movimientos.

## [0.1.0] - 2026-03-01

### Agregado

- **Parsers:** Amex Mexico, BBVA Mexico TDC, HSBC Mexico TDC (basado en OCR)
- **Formatos de exportacion:** Generico (todos los campos), Sure/Maybe Finance, Monarch Money
- **Categorizacion:** Respaldada por SQLite con 22 categorias y 80+ reglas pre-configuradas
- **CLI:** Comandos `bankparse parse`, `categories`, `rules`, `info`
- **Soporte OCR:** PDFs de HSBC con fuentes CID-encoded via pytesseract + pdf2image
- **Multi-tarjetahabiente:** Estados de Amex distinguen titular vs adicionales
- **Moneda extranjera:** Monto original, codigo de divisa y tipo de cambio preservados
- **Seguimiento de MSI:** Info de mensualidades tanto "sin intereses" como "con intereses"
- **Filtros:** Por tarjetahabiente, tipo de transaccion, comisiones, MSI, solo cargos
