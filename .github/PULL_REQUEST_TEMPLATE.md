## Descripción

Describe qué cambia este PR y por qué.

`Closes #N` si termina todo lo que pide la tarjeta; `Parte de #N` si es solo una parte.

## Tipo de cambio

- [ ] `feat` — funcionalidad nueva
- [ ] `fix` — corrección de un bug
- [ ] `refactor` — reorganización sin cambiar el comportamiento
- [ ] `docs` — documentación
- [ ] `test` — pruebas
- [ ] `chore` — mantenimiento / housekeeping

## Cómo se probó

Describe cómo verificaste el cambio (comandos de `pytest` corridos, pasos manuales, etc).

## Checklist

- [ ] Mi rama sale de un `main` actualizado y este PR tiene un solo propósito.
- [ ] No incluí datos reales de clientes, `bastium.db`, respaldos ni secretos.
- [ ] `python -m pytest` pasa localmente (incluye `tests/proyecto/`, que vigila el orden del repositorio).
- [ ] Cada prueba nueva está en la carpeta espejo de lo que prueba (CONTRIBUTING.md, "Dónde va cada prueba").
- [ ] `python -m ruff check .` no agrega errores nuevos en los archivos que toqué.
- [ ] Si el cambio afecta un cálculo legal, cité la norma/artículo relevante en la descripción o en
      comentarios del código.
- [ ] Si cambia resultados, el PR lleva la etiqueta `cambia-cifras` y una tabla antes/después.
- [ ] Actualicé `docs/plan/Pendientes.md`/`CHANGELOG.md` si aplica.
