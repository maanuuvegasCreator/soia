"""Un agente de mentira con datos en todas las páginas, para comprobar la interfaz al construirla
(compilar.sh). Habla como el de verdad: una petición y una respuesta JSON por línea."""

import json
import socket
import sys
import threading

SUGGESTION = {
    "id": "s1",
    "nombre": "Modo oscuro",
    "cuando": "cada día a las 21:00",
    "texto": "Sueles poner el modo oscuro por la noche. ¿Quieres que lo haga solo?",
}
PAGES: dict[str, dict[str, object]] = {
    "historial": {
        "historial": [
            {
                "id": "h1",
                "herramienta": "color_scheme",
                "resumen": "Poner el escritorio en modo oscuro.",
                "estado": "hecho",
                "fecha": "2026-12-24T10:00:00+00:00",
                "se_puede_deshacer": True,
            }
        ]
    },
    "rutinas": {
        "rutinas": [
            {
                "id": "r1",
                "nombre": "Limpiar Descargas",
                "cuando": "cada viernes a las 18:00",
                "proxima": "2026-12-25T18:00:00",
                "pausada": False,
            }
        ],
        "recordatorios": [
            {
                "id": "a1",
                "nombre": "Llamar al médico",
                "cuando": "mañana a las 18:00",
                "proxima": "2026-12-25T18:00:00",
            }
        ],
    },
    "memoria": {"memoria": [{"id": "m1", "texto": "Es profesora."}], "ofrecer_recordar": True},
    "sugerencias": {"sugerencias": [SUGGESTION], "sugerencias_activadas": True},
}


def attend(connection: socket.socket) -> None:
    with connection, connection.makefile("rw", encoding="utf-8") as stream:
        for line in stream:
            request = json.loads(line)
            page = next((PAGES[key] for key in PAGES if key in request), {"respuesta": "Hola."})
            stream.write(json.dumps({**page, "error": None}) + "\n")
            stream.flush()


with socket.socket(socket.AF_UNIX) as server:
    server.bind(sys.argv[1])
    server.listen()
    while True:
        threading.Thread(target=attend, args=(server.accept()[0],), daemon=True).start()
