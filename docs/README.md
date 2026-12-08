# Documentación de BASTIUM

Punto de entrada único: dónde está cada documento y para qué sirve. La documentación se organiza por
carpeta según **quién la usa**. Si buscas algo y no está aquí, probablemente no existe todavía: créalo en la
carpeta que corresponda, con el patrón conciso + enlaces de los demás, y agrégalo a esta tabla. No dupliques
lo que ya está en otro documento: enlázalo.

## Estructura

```
docs/
├── README.md        ← este índice
├── producto/        qué es BASTIUM, qué calcula y qué debe cumplir
├── usuario/         cómo se instala y se usa
├── equipo/          cómo trabajamos: flujo, etiquetas, calidad, mantenimiento, riesgos
├── arquitectura/    por qué está hecho así y qué hace cada motor
├── despacho/        preguntas al despacho y sus respuestas
├── plan/            qué falta (Pendientes) y qué ya se hizo (Sprints-Terminados)
├── identidad/       marca, estilo, mockups y mapa de flujo
├── plataforma/      suite de gestión `bastium/`: arquitectura, especificación y guías
├── datos/           series públicas de referencia (IPC, DTF, tasas certificadas)
├── historico/       documentos que ya cumplieron su función (no se editan)
└── SECURITY.md      aviso legal y reporte de vulnerabilidades
```

## Por carpeta

| Carpeta | Documento | Para qué sirve |
|---|---|---|
| `producto/` | [Visión y alcance](producto/VISION_Y_ALCANCE.md) | Objetivo, público, beneficios, qué entra y qué no, mapa de flujo y visión de plataforma |
| `producto/` | [Funcionalidades](producto/FUNCIONALIDADES.md) | Lo que calcula hoy cada área, con las novedades de cada mes |
| `producto/` | [Requisitos no funcionales](producto/REQUISITOS_NO_FUNCIONALES.md) | Plataforma, disponibilidad, integridad, seguridad |
| `producto/` | [Requerimientos de cálculo y reglas lógicas (PDF)](producto/REQUERIMIENTOS_CALCULO_Y_REGLAS_LOGICAS.pdf) | Documento maestro de requisitos funcionales: todas las áreas y reglas |
| `usuario/` | [Guía de usuario](usuario/GUIA_USUARIO.md) | Instalación (sección 2, el único lugar con el paso a paso), uso de cada pantalla, preguntas frecuentes |
| `equipo/` | [Flujo de trabajo](equipo/FLUJO_DE_TRABAJO.md) | Estados del tablero y de Pendientes, asignación, revisión, bloqueos, qué pasa al terminar |
| `equipo/` | [Etiquetas](equipo/ETIQUETAS.md) | Qué significa cada etiqueta, cuándo se pone, quién la pone y quién la quita |
| `equipo/` | [Plan de calidad y pruebas](equipo/PLAN_CALIDAD_PRUEBAS.md) | Estrategia de pruebas, entornos, trazabilidad, criterios de aceptación |
| `equipo/` | [Plan de mantenimiento y soporte](equipo/PLAN_MANTENIMIENTO_SOPORTE.md) | Actualización, copia de seguridad y restauración, soporte, métricas |
| `equipo/` | [Gestión de riesgos](equipo/GESTION_RIESGOS.md) | Riesgos vigentes, mitigación y estado |
| `arquitectura/` | [Decisiones de arquitectura (ADR)](arquitectura/ARQUITECTURA_ADR.md) | Por qué se tomó cada decisión vigente |
| `arquitectura/` | [Diseño UI/UX](arquitectura/DISENO_UI_UX.md) | Sistema de diseño, navegación y patrones de interacción |
| `arquitectura/` | [Especificaciones de los motores](arquitectura/specifications/) | Qué hace hoy cada motor: [01 temporal](arquitectura/specifications/01_motor_temporal.md), [02 financiero](arquitectura/specifications/02_motor_financiero.md), [03 indexación](arquitectura/specifications/03_motor_indexacion.md), [04 pagos](arquitectura/specifications/04_motor_pagos.md), [05 auditoría](arquitectura/specifications/05_motor_auditoria.md), [06 reportes](arquitectura/specifications/06_motor_reportes.md), [07 jurídico familia](arquitectura/specifications/07_motor_juridico_familia.md), [08 fruto civil](arquitectura/specifications/08_motor_civil_fruto_civil.md), [09 horas extra](arquitectura/specifications/09_motor_laboral_horas_extra.md), [10 catálogo de tipos de proceso](arquitectura/specifications/10_catalogo_tipos_proceso.md) |
| `despacho/` | [Preguntas abiertas](despacho/Preguntas-Para-Abogado-Abiertas.md) | Lo que falta preguntar o responder al despacho |
| `despacho/` | [Preguntas respondidas](despacho/Preguntas-Para-Abogado-Respondidas.md) | Archivo de respuestas del despacho ya aplicadas, con su fecha |
| `despacho/` | [capturas/](despacho/capturas/guia-commit-abogado/) | Capturas de la guía para que el despacho responda desde GitHub |
| `plan/` | [Pendientes](plan/Pendientes.md) | Sprints activos (Backlog, Listo, En progreso, En revisión, Bloqueado), uno por sección |
| `plan/` | [Sprints terminados](plan/Sprints-Terminados.md) | Histórico completo de los sprints integrados, con el mismo título y ancla |
| `plataforma/` | [Arquitectura de la suite](plataforma/ARQUITECTURA_SUITE.md) | Módulos de `bastium/`, cómo se conectan con el motor y qué falta |
| `plataforma/` | [Especificación de la suite conectada](plataforma/ESPECIFICACION_SUITE_CONECTADA.md) | Decisiones del Sprint 133: formatos, gestor reactivo, vigilancia, borrador blindado, calidad |
| `plataforma/` | [Guía rápida](plataforma/GUIA_RAPIDA.md) y [guía de formatos](plataforma/GUIA_FORMATOS.md) | Uso de la suite y cómo preparar los formatos .docx del despacho |
| `identidad/` | [Guía de identidad](identidad/GUIA_DE_IDENTIDAD.md) | Colores, tipografía, logos, redacción, layout del PDF; resume el [PDF maestro](identidad/ESTILO_Y_LOGICA_DE_BASTIUM.pdf) |
| `identidad/` | [Mockups](identidad/mockups/) y [mapa de flujo](identidad/mapa-flujo-bastium.jpeg) | Pantallas de la plataforma y flujo del producto |
| `datos/` | [Datos públicos de fuente](datos/README.md) | IPC (DANE), DTF (Banco de la República) y tasas certificadas (Superfinanciera) en CSV |
| `historico/` | [Revisión de plataforma (17/11/2026)](historico/REVISION_PLATAFORMA_2026-11-17.md), [plan de integración de noviembre](historico/PLAN_INTEGRACION_NOVIEMBRE.md), [superpowers/](historico/superpowers/) | Revisiones puntuales ya resueltas y el registro de diseño y planes TDD de julio y agosto de 2026 |
| — | [SECURITY.md](SECURITY.md) | Aviso legal y reporte de vulnerabilidades |

## Fuera de `docs/`

| Documento | Para qué sirve |
|---|---|
| [README.md](../README.md) | Presentación, instalación en tres pasos y estado actual |
| [CONTRIBUTING.md](../CONTRIBUTING.md) | Entorno de desarrollo, comandos, ramas y PR, permisos de `main`, commits y versiones |
| [CHANGELOG.md](../CHANGELOG.md) | Registro de cambios por versión |
| `LICENSE` | Apache License 2.0 |
| [Tablero Kanban](https://github.com/users/JoseMsD21/projects/1) | Trabajo vivo; lo terminado está archivado ("Archived items") |
| Google Drive del equipo: [actas](https://drive.google.com/drive/project/1Vf9_sVuHZXNbO3Z8IKPsw2zZyB8jVodV) y [propuestas](https://drive.google.com/drive/folders/1ZYauFW9pEKFfjMCC1RIHtDJ2pwrut78f) | Material de trabajo del equipo; lo decidido se pasa al repositorio |

## Carpetas privadas (no se suben a GitHub)

- `docs/local/`: material de trabajo personal (por ejemplo, el guion de presentación).
- `docs/Archivos de referencia abogado/`: plantillas y casos del despacho con derechos de terceros o datos de
  clientes. Los datos públicos que se necesitan están extraídos en [datos/](datos/README.md).

## Reglas de mantenimiento

- Cada documento se actualiza en el mismo PR que cambia lo que describe.
- Al terminar un sprint, se mueve completo de [Pendientes](plan/Pendientes.md) a
  [Sprints-Terminados](plan/Sprints-Terminados.md) (ver [flujo de trabajo](equipo/FLUJO_DE_TRABAJO.md)).
- `historico/` no se edita: si algo de ahí vuelve a estar vigente, se lleva a la carpeta que corresponda.
- Un documento nuevo que no encaja en ninguna carpeta puede ser redundante con uno existente: revisar antes de
  crearlo.
