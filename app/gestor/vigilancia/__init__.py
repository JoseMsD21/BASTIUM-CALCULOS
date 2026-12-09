"""Vigilancia judicial: consulta pública de la Rama Judicial y del enlace del juzgado, carpeta del
expediente virtual e importación manual, con aviso en la bandeja interna.

Detecta novedades sin tokens (fecha de última actuación y huellas), guarda todo en la carpeta
del caso, clasifica con reglas y solo pide ayuda a la IA para lo que las reglas no resuelven.

Hacia afuera solo viaja la consulta pública por expediente que autorizó el despacho (Sprint 123,
P6): el número de radicado a la Rama Judicial y una petición GET a la dirección pública del
juzgado, con pausa entre consultas. El buzón judicial por IMAP (credenciales del correo del
abogado, que el despacho pidió evitar) y los avisos por correo o Telegram no se integran: esperan
el Sprint 131, bloque P (ADR-010).
"""
