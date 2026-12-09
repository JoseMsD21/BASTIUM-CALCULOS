# Gestor de casos · guía para diseñar y subir los formatos del despacho

Para quien redacta los formatos en Word. No hace falta programar: basta escribir las variables entre
llaves dobles. La guía completa con todas las variables y ejemplos se descarga desde
**Plantillas → Guía de variables (.docx)** del gestor o con
`python -m app.gestor guia-formatos --datos <carpeta de demostración>`; siempre está al día con el
catálogo de procesos.

> **Hoy el gestor solo funciona en modo demostración**, con datos ficticios
> ([Guía de usuario, sección 8](GUIA_USUARIO.md#8-funciones-pendientes-o-en-desarrollo)). Los formatos
> se pueden diseñar, subir y probar ahí; el uso con casos reales llega con el cifrado y los roles
> (Sprint 131, bloque P).

## 1. El ciclo de un formato

```
Word (.docx con {{ variables }}) ─► Subir en Plantillas (o dejar en la carpeta y «Leer carpeta»)
   ─► Inspector: variables conocidas en verde, desconocidas en rojo, errores de sintaxis
   ─► Corregir en Word y subir otra vez con la misma clave (queda como nueva versión)
   ─► Aprobar para casos reales (solo con 0 variables desconocidas)
   ─► Se ofrece en cada caso según área, proceso y etapa
   ─► Antes de generar: requisitos legales del tipo de escrito (CGP 82/84/422, Ley 2213,
      Decreto 2591, Ley 1755, Ley 1098) ─► generar ─► verificar ─► blindar ─► entregar
   ─► El abogado sube la versión final firmada: el gestor mide qué corrigió y lo usa para mejorar
```

Un formato cambiado vuelve a quedar **por aprobar**. Las versiones anteriores se conservan con su huella
SHA-256 (`<clave>-v<n>.docx`), de modo que siempre se sabe con qué versión salió cada escrito.

## 2. Convención de variables (resumen)

| Qué | Cómo se escribe en Word | Resultado |
|---|---|---|
| Texto del caso | `{{ caso.ciudad_juzgado }}`, `{{ caso.radicado_formateado }}` | Neiva · 41001-31-10-002-2025-00123-00 |
| Personas | `{{ demandante.art }} {{ demandante.tratamiento }} {{ demandante.nombre }}, {{ demandante.mayor }}{{ demandante.identificado }} con {{ demandante.documento }}` | la señora María Gómez, mayor de edad, identificada con cédula de ciudadanía 52.123.456 |
| Cliente y contraparte (sin importar quién demanda) | `{{ cliente.nombre }}`, `{{ contraparte.nombre }}` | se resuelven por el rol del cliente en el caso |
| Apoderado | `{{ abogado.nombre }}`, `{{ abogado.tarjeta }}`, `{{ abogado.identificado }}` | desde la sección `[despacho]` de `bastium.toml` (carpeta de datos) |
| Montos (tres formas) | `{{ m.cuota_mensual.cifra }}` · `.letras` · `.legal` | $350.000,00 · TRESCIENTOS CINCUENTA MIL PESOS · … M/CTE ($350.000,00) |
| Fechas (tres formas) | `{{ f.fecha_titulo.corta }}` · `.larga` · `.letras` | 10/05/2024 · 10 de mayo de 2024 · diez (10) de mayo de dos mil veinticuatro (2024) |
| Dato tal cual | `{{ datos.autoridad_titulo }}` | Comisaría Segunda de Familia |
| Liquidación | `{{ liquidacion.saldo.legal }}`, `{{ liquidacion.corte }}`, `{{ liquidacion.huella }}` | cifras exactas del motor, nunca de la IA |
| Fecha del escrito | `{{ fecha_documento }}` | 30 de noviembre de 2026 |

Las mayúsculas se piden con filtros: `{{ caso.ciudad_juzgado|upper }}`.

## 3. Listas, párrafos condicionales y tablas

Las etiquetas de control se escriben **solas en su propio párrafo** (o fila, en tablas):

```
{%p for h in hechos %}
{{ loop.index }}. {{ h }}
{%p endfor %}

{%p for a in anexos %}
Anexo {{ a.numero }}. {{ a.titulo }} ({{ a.fecha }}).
{%p endfor %}

{%p if liquidacion %}
El saldo a la fecha de corte asciende a {{ liquidacion.saldo.legal }}.
{%p endif %}
```

Tabla de liquidación: en la fila modelo, primera celda `{%tr for fila in liquidacion.filas %}`,
las celdas siguientes `{{ fila.fecha }}`, `{{ fila.concepto }}`, `{{ fila.interes }}`, `{{ fila.abono }}`,
`{{ fila.saldo }}`, y una fila final con `{%tr endfor %}`.

Otras listas: `alimentarios` (niños, niñas y adolescentes), `abonos` (`ab.fecha`, `ab.monto.legal`),
`terminos` (`t.descripcion`, `t.vence`, `t.norma`), `normas`, `conocimiento` (respuestas verificadas).

## 4. Secciones redactadas con IA (opcionales)

> Hoy el gestor no tiene ningún proveedor de IA conectado (llega después del bloque P): estas secciones
> quedan marcadas como pendientes en el borrador y el verificador lo advierte. Se pueden dejar escritas
> en el formato desde ya.

Si el formato necesita argumentación que cambia de caso a caso (fundamentos de derecho, argumentos de
una tutela), escriba `{{ ia.fundamentos }}` o `{{ ia.<nombre> }}`. En el **borrador blindado**:

1. El gestor resuelve antes las preguntas jurídicas del caso con el corpus local o NotebookLM.
2. Un modelo redacta solo esas secciones, con citas `[F#]` a fragmentos reales del corpus; una cita
   que no corresponde a un fragmento recuperado descarta la sección completa.
3. En el escrito la cita aparece legible: «(Código Civil, art. 1617)».
4. Sin IA, la sección queda marcada como pendiente y el verificador lo advierte.

La IA **nunca** escribe cifras, fechas, nombres ni números de documento: esos vienen del caso.

## 5. Metadatos al dejar el formato en la carpeta

En la subcarpeta `plantillas/despacho/` de la carpeta de datos del gestor (en la demostración,
`Bastium-demo/plantillas/despacho/`) cada archivo `<clave>.docx` puede llevar un `<clave>.json` al lado:

```json
{
  "titulo": "Demanda ejecutiva de alimentos",
  "tipo": "demanda",
  "area": "FAMILIA",
  "procesos": ["FAM_EJECUTIVO_ALIMENTOS"],
  "etapas": ["preparacion"],
  "checklist": ["art82_cgp", "art422_cgp", "alimentos_nna"],
  "requiere_liquidacion": true
}
```

Tipos: `demanda`, `contestacion`, `liquidacion`, `tutela`, `peticion`, `memorial`, `recurso`, `poder`,
`incidente`, `informe`, `escrito`. Reglas de requisitos: `art82_cgp`, `art422_cgp`, `alimentos_nna`,
`tutela_d2591`, `peticion_l1755`, `poder`, `radicado`, `liquidacion`, `notificaciones`. Sin `checklist`,
se aplican las del tipo. Luego: **Plantillas → Leer carpeta** o
`python -m app.gestor formatos --datos <carpeta de demostración>`.

## 6. Formatos que conviene tener primero (por volumen del despacho)

| Clave sugerida | Tipo | Reglas | Etapa |
|---|---|---|---|
| `poder_especial` | poder | poder | preparacion |
| `demanda_ejecutiva_alimentos` | demanda | art82_cgp, art422_cgp, alimentos_nna | preparacion |
| `demanda_fijacion_alimentos` | demanda | art82_cgp, alimentos_nna | preparacion |
| `demanda_ejecutiva_singular` | demanda | art82_cgp, art422_cgp | preparacion |
| `liquidacion_credito` | liquidacion | liquidacion, radicado | liquidacion |
| `accion_tutela` | tutela | tutela_d2591 | preparacion |
| `derecho_peticion` | peticion | peticion_l1755 | preparacion |
| `memorial_impulso` | memorial | radicado | radicada |

Si la clave coincide con una plantilla base del gestor, el formato del despacho la reemplaza.

## 7. Errores comunes que el inspector detecta

- `{{ demandante.nombres }}` (con s): variable desconocida → use `demandante.nombre`.
- Una etiqueta partida por Word en varios fragmentos con distinto formato: el gestor la une sin perder la
  negrita, la cursiva ni el subrayado del resto del párrafo.
- `{%p for … %}` sin su `{%p endfor %}`: error de sintaxis que muestra el texto donde ocurre.
- Un dato vacío que se imprimiría como «None»: el verificador lo marca.
