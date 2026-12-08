# Mapa de documentación — BASTIUM

Punto de entrada único: qué documento cubre cada aspecto del proyecto, organizado por fase del ciclo de
vida del software. Si buscas "dónde está el documento de X" y no está aquí, probablemente no existe
todavía — créalo siguiendo el patrón conciso + enlaces de los documentos ya listados, no lo dupliques en
otro lugar.

| Fase | Documento | Propósito |
|---|---|---|
| Inicio | [Visión y alcance](producto/VISION_Y_ALCANCE.md) | Objetivo del producto, público, beneficios, qué entra y qué queda fuera, mapa de flujo del producto y visión de plataforma |
| Análisis | `REQUERIMIENTOS_CALCULO_Y_REGLAS_LOGICAS.pdf` | Requisitos funcionales: alcance jurídico completo, todas las áreas y reglas |
| Análisis | [Requisitos no funcionales](producto/REQUISITOS_NO_FUNCIONALES.md) | Cómo debe comportarse el sistema: plataforma, disponibilidad, integridad, seguridad |
| Diseño | [docs/arquitectura/specifications/](arquitectura/specifications/) | Qué hace cada motor interno hoy (uno por motor: temporal, financiero, indexación, pagos, auditoría, reportes, jurídico-familia) |
| Diseño | [Registro de Decisiones de Arquitectura (ADR)](arquitectura/ARQUITECTURA_ADR.md) | Por qué se tomó cada decisión de arquitectura relevante |
| Diseño | [Guía de identidad](identidad/GUIA_DE_IDENTIDAD.md) | Identidad oficial del equipo: colores, tipografía, logos, UX, redacción, layout del PDF, mockups de la plataforma; resume `identidad/ESTILO_Y_LOGICA_DE_BASTIUM.pdf` |
| Diseño | [Diseño UI/UX](arquitectura/DISENO_UI_UX.md) | Sistema de diseño visual, navegación, patrones de interacción, con enlaces a los specs de diseño puntuales |
| Planificación | [Pendientes.md](plan/Pendientes.md) | Plan de proyecto / backlog / cronograma: todo el trabajo organizado en sprints autocontenidos, con su propio estado |
| Planificación | [Flujo de trabajo](equipo/FLUJO_DE_TRABAJO.md) | Estados (iguales en tablero y Pendientes), etiquetas, asignación, ciclo de una tarea, revisión, bloqueos y sincronización |
| Planificación | [Etiquetas](equipo/ETIQUETAS.md) | Qué significa cada etiqueta de issues y PR, cuándo se pone, quién la pone y quién la quita |
| Planificación | [Tablero Kanban](https://github.com/users/JoseMsD21/projects/1) (público) | Vista viva del trabajo en curso (GitHub Projects): una tarjeta por issue/PR, con columna Bloqueado para lo que espera al despacho |
| Planificación | Google Drive del equipo: [actas](https://drive.google.com/drive/project/1Vf9_sVuHZXNbO3Z8IKPsw2zZyB8jVodV) y [propuestas/mockups/auditorías](https://drive.google.com/drive/folders/1ZYauFW9pEKFfjMCC1RIHtDJ2pwrut78f) | Actas de reunión y material de trabajo (acceso solo para el equipo); lo decidido se pasa al repo |
| Planificación | [Revisión del parche de plataforma](historico/REVISION_PLATAFORMA_2026-11-17.md) | Qué trae el parche del 17-nov (API forense, gestor de casos), qué se puede tomar y qué necesita decisión |
| Planificación | [Plan de integración de noviembre](historico/PLAN_INTEGRACION_NOVIEMBRE.md) | Qué traía el paquete de cambios de noviembre, qué se integró y por qué, estimaciones, reglas Kanban y uso de Drive |
| Planificación | [Gestión de riesgos](equipo/GESTION_RIESGOS.md) | Riesgos vigentes agrupados por tipo, con mitigación y estado |
| Implementación | [Plan de calidad y pruebas (QA)](equipo/PLAN_CALIDAD_PRUEBAS.md) | Estrategia de pruebas, entornos, trazabilidad requisito→sprint→test, criterios de aceptación |
| Implementación | [CONTRIBUTING.md](../CONTRIBUTING.md) | Documentación técnica de desarrollo: entorno, comandos de prueba/lint, flujo de trabajo en equipo con ramas y Pull Requests (paso a paso), **permisos y reglas de `main`** (roles, checks obligatorios, excepción "opción B", acceso al tablero), convención de commits, cómo proponer un sprint |
| Implementación | `docs/historico/superpowers/plans/` y `docs/historico/superpowers/specs/` | Histórico de ejecución: plan TDD tarea por tarea y diseño de cada sprint (no se edita, es un log) |
| Entrega | [README.md](../README.md) | Instalación, actualización, estructura del proyecto, estado actual funcional |
| Entrega | [Funcionalidades](producto/FUNCIONALIDADES.md) | Detalle completo de lo que calcula cada área hoy (lo que antes estaba en el README) |
| Entrega | [Guía de Usuario](usuario/GUIA_USUARIO.md) | Manual paso a paso para cualquier persona, incluye FAQ y solución de problemas |
| Transversal | [Plan de mantenimiento y soporte](equipo/PLAN_MANTENIMIENTO_SOPORTE.md) | Versiones soportadas, proceso de actualización, backup/restauración, soporte, métricas y monitoreo |
| Transversal | [SECURITY.md](SECURITY.md) | Aviso legal y reporte de vulnerabilidades |
| Transversal | [Preguntas para el abogado — Abiertas](despacho/Preguntas-Para-Abogado-Abiertas.md) / [Respondidas](despacho/Preguntas-Para-Abogado-Respondidas.md) | Preguntas legales sin resolver / archivo de respuestas del despacho ya aplicadas |
| Transversal | [CHANGELOG.md](../CHANGELOG.md) | Registro de cambios y versiones (Keep a Changelog + SemVer) |
| Transversal | `LICENSE` | Apache License 2.0 |
| Operación | [Plan de mantenimiento y soporte](equipo/PLAN_MANTENIMIENTO_SOPORTE.md#métricas-y-monitoreo) | Métricas y monitoreo (documenta explícitamente por qué no existe telemetría) |

## Documentación privada (no se sube a GitHub)

- `docs/local/GUIA_PRESENTACION.md` — guion de presentación/demo comercial, en `.gitignore` deliberadamente.

## Regla de mantenimiento

Cada documento de la tabla de arriba se actualiza en el mismo sprint que cambia lo que describe — no
existe un "sprint de documentación" separado y periódico salvo auditorías puntuales ya documentadas en
[Pendientes.md](plan/Pendientes.md) (Sprints 23-30). Si un documento nuevo no encaja en ninguna fila de esta
tabla, es una señal de que puede ser redundante con uno existente — revisar antes de crearlo.
