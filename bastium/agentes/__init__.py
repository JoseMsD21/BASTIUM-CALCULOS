"""Orquestador de IA: varios proveedores (Gemini, Claude, Qwen, OpenAI, Ollama local) detrás de
una sola interfaz, elegidos por la complejidad de la tarea y con presupuesto de tokens.

La IA solo extrae, clasifica, resume, redacta borradores y revisa argumentos. Nunca calcula
ni decide: lo determinista se resuelve antes, sin tokens, y todo lo que la IA devuelve se
valida contra un esquema y contra el texto fuente.
"""
