"""TEMPORAL: deja el árbol en una de las variantes que se miden."""
import pathlib, sys
NEW = ["volume", "audio_output", "network_status", "system_updates", "create_reminder"]
V = {
    "todo": ([], False),
    "sin-salida": (["audio_output"], False),
    "sin-salida-ni-novedades": (["audio_output", "system_updates"], False),
    "sin-salida-prompt": (["audio_output"], True),
    "sin-salida-ni-novedades-prompt": (["audio_output", "system_updates"], True),
    "ninguna": (NEW, False),
    "ninguna-prompt": (NEW, True),
}
raised, prompt = V[sys.argv[1]]
for name in raised:
    p = pathlib.Path("tools", name, "manifest.toml"); s = p.read_text(encoding="utf-8")
    assert "nivel_minimo" not in s
    p.write_text(s.replace('permiso = "', 'nivel_minimo = "medio"\npermiso = "', 1), encoding="utf-8")
if prompt:
    p = pathlib.Path("core/soia_core/agent.py"); s = p.read_text(encoding="utf-8")
    a = "terminal, borrar carpetas del sistema o archivos fuera de Descargas, cambiar"
    assert s.count(a) == 1
    p.write_text(s.replace(a, "terminal, formatear discos, borrar carpetas del sistema o archivos fuera de Descargas, cambiar"), encoding="utf-8")
