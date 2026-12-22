<p align="center">
  <img src="docs/readme/banner.svg" alt="S.O.I.A.: sistema operativo libre con IA local y privada" width="100%">
</p>

<p align="center">
  <a href="https://maanuuvegascreator.github.io/soia/progreso/"><img alt="Progreso del proyecto" src="https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fmaanuuvegascreator.github.io%2Fsoia%2Festado.json&query=%24.progreso.publicado&suffix=%25&label=progreso&color=0f766e&style=for-the-badge"></a>
  <img alt="Fedora 45 KDE" src="https://img.shields.io/badge/Fedora%2045-KDE%20Plasma-1d99f3?style=for-the-badge&logo=fedora&logoColor=white">
  <img alt="IA 100 % local" src="https://img.shields.io/badge/IA-100%25%20local-5eead4?style=for-the-badge">
  <a href="LICENSE"><img alt="Licencia Apache-2.0" src="https://img.shields.io/badge/licencia-Apache--2.0-0b1e3a?style=for-the-badge"></a>
</p>

<h3 align="center">Tu ordenador, con un asistente de IA que nunca saca tus datos de casa.</h3>

<p align="center">
  Un escritorio libre, bonito y en español, con un asistente que entiende lo que le pides,<br>
  consulta tu equipo y hace cambios solo cuando tú lo confirmas. Y se puede deshacer todo.
</p>

<p align="center">
  <a href="#el-asistente-en-acción"><b>Ver la demo</b></a> ·
  <a href="#de-la-iso-al-escritorio"><b>Recorrido</b></a> ·
  <a href="#cómo-funciona"><b>Cómo funciona</b></a> ·
  <a href="#pruébalo"><b>Pruébalo</b></a> ·
  <a href="docs/usuarios/README.md"><b>Guía de uso</b></a> ·
  <a href="https://maanuuvegascreator.github.io/soia/"><b>Web</b></a> ·
  <a href="https://maanuuvegascreator.github.io/soia/progreso/"><b>Progreso en directo</b></a>
</p>

---

## El asistente, en acción

<p align="center">
  <img src="docs/readme/asistente.svg" alt="Demo animada: el asistente consulta el procesador y la gráfica del equipo y propone pasar el escritorio a modo oscuro, que solo se aplica al confirmar" width="760">
</p>

<p align="center"><sub>
  Recreación de conversaciones reales de la
  <a href="docs/pruebas/2026-12-17-ia-local-en-vm.md">prueba en VM del 17/12/2026</a>
  con Qwen3-4B y sin conexión a internet. La app de chat está en desarrollo.
</sub></p>

Fíjate en tres cosas:

1. **Consulta antes de hablar.** Para responder sobre tu equipo usa una herramienta de
   **solo lectura** (`hardware_info`), no se lo inventa.
2. **Propone, no impone.** Un cambio en el sistema se queda en propuesta hasta que pulsas
   *Hacerlo*.
3. **Todo tiene vuelta atrás.** Antes de actuar guarda cómo deshacerlo.

## Por qué S.O.I.A.

<table>
  <tr>
    <td width="33%" valign="top">
      <h3>🔒 Privacidad comprobable</h3>
      Sin telemetría ni analíticas. Cada conexión del sistema está
      <a href="docs/conexiones.md">documentada</a> y <code>soia-privacy-check</code> te deja
      comprobarlo en tu propio equipo.
    </td>
    <td width="33%" valign="top">
      <h3>🧠 IA que vive en tu equipo</h3>
      El modelo (Qwen3, con llama.cpp) se ejecuta en tu ordenador y el sistema
      <b>le impide usar la red</b>. Se elige solo según tu memoria y tu gráfica.
    </td>
    <td width="33%" valign="top">
      <h3>🛟 No se rompe</h3>
      Sistema atómico: cada actualización es una imagen completa y <b>firmada</b>. Si algo
      falla, vuelves a la versión anterior en un reinicio.
    </td>
  </tr>
  <tr>
    <td valign="top">
      <h3>🪟 Familiar desde el primer día</h3>
      KDE Plasma con la barra abajo y el menú a la izquierda, como en Windows. Firefox,
      LibreOffice y VLC ya instalados.
    </td>
    <td valign="top">
      <h3>💬 En español de verdad</h3>
      Instalador, escritorio, corrector, teclado y documentación en español desde el
      primer minuto.
    </td>
    <td valign="top">
      <h3>🔌 Tú mandas</h3>
      La IA se carga solo cuando la usas y se puede apagar del todo. Sin ella, tienes un
      Fedora KDE completo.
    </td>
  </tr>
</table>

## De la ISO al escritorio

<p align="center">
  <img src="docs/readme/recorrido.gif" alt="Recorrido animado: instalador de SOIA en español, resumen de la instalación, inicio de sesión, escritorio KDE, LibreOffice con corrector en español y Firefox sin telemetría" width="760">
</p>

<p align="center"><sub>Capturas reales de las pruebas en VirtualBox (<a href="docs/pruebas/">informes</a>).</sub></p>

<table>
  <tr>
    <td width="50%"><a href="docs/readme/capturas/escritorio.png"><img src="docs/readme/capturas/escritorio.png" alt="Escritorio KDE Plasma de SOIA con el centro de bienvenida"></a></td>
    <td width="50%"><a href="docs/readme/capturas/inicio-sesion.png"><img src="docs/readme/capturas/inicio-sesion.png" alt="Pantalla de inicio de sesión de SOIA"></a></td>
  </tr>
  <tr>
    <td><a href="docs/readme/capturas/writer.png"><img src="docs/readme/capturas/writer.png" alt="LibreOffice Writer con el corrector en español"></a></td>
    <td><a href="docs/readme/capturas/firefox.png"><img src="docs/readme/capturas/firefox.png" alt="Firefox con las políticas que desactivan la telemetría"></a></td>
  </tr>
</table>

## S.O.I.A. frente a un asistente en la nube

| | **S.O.I.A.** | Asistente típico en la nube |
|---|:---:|:---:|
| Dónde se procesan tus preguntas | ✅ En tu ordenador | ☁️ En servidores de terceros |
| Funciona sin internet | ✅ Sí | ❌ No |
| Solo actúa con herramientas de un catálogo cerrado | ✅ Sí, nunca ejecuta órdenes que escriba el modelo | Depende del producto |
| Cambios con confirmación y deshacer | ✅ Siempre | Depende del producto |
| Telemetría | ✅ Ninguna, y se puede comprobar | Habitual |
| Coste | ✅ Libre y gratuito (Apache-2.0) | Suscripción o datos |

## Cómo funciona

```mermaid
flowchart LR
    U(["Tú"]) --> APP["App Asistente<br/>(KDE)"]
    APP -- "socket local" --> AG["Agente SOIA<br/>sin red"]
    AG -- "socket local" --> LLM["llama.cpp + Qwen3<br/>sin red"]
    AG -- "llamada validada" --> EX["Ejecutor<br/>confirma · guarda para deshacer"]
    EX --> T["Catálogo cerrado<br/>de herramientas"]
    T --> SO[("Tu sistema")]
```

El modelo **no escribe comandos**: su salida está restringida por gramática y solo puede
ser una llamada válida a una herramienta del catálogo. El agente valida los argumentos,
el ejecutor pide confirmación si el cambio lo requiere, guarda lo necesario para
deshacerlo y lo anota en un historial local.

<details>
<summary><b>Cómo se garantiza que la IA no usa la red</b></summary>

<br>

- El motor (`llama-server`) y el agente corren como servicios de systemd con
  `PrivateNetwork=yes`, `IPAddressDeny=any` y solo sockets Unix (`RestrictAddressFamilies=AF_UNIX`).
  No es una promesa del código: **el sistema no les da interfaz de red**.
- Los modelos se descargan aparte, **firmados** y con su SHA256 comprobado, como cualquier
  otro paquete. El agente nunca descarga nada.
- Todo lo que el sistema conecta a internet está en [docs/conexiones.md](docs/conexiones.md),
  y el CI comprueba que esa lista coincide con la que usa `soia-privacy-check`.

</details>

<details>
<summary><b>Cómo se actualiza (y por qué no se rompe)</b></summary>

<br>

- S.O.I.A. es una imagen [bootc](https://bootc-dev.github.io/bootc/) basada en Fedora Kinoite
  (vía [Universal Blue](https://universal-blue.org/)). El CI la construye, la prueba y la
  **firma con cosign**.
- El equipo descarga la versión nueva en segundo plano, **verifica la firma** (rechaza
  cualquier imagen que no sea la nuestra) y la aplica al reiniciar.
- Si algo va mal: `sudo bootc rollback` y estás en la versión anterior.

Más detalle: [docs/firma.md](docs/firma.md) y [docs/arquitectura.md](docs/arquitectura.md).

</details>

<details>
<summary><b>Qué modelo usa en mi ordenador</b></summary>

<br>

El selector elige el modelo más grande que cabe en la mitad de tu RAM, o en la memoria
de tu tarjeta gráfica si tienes una dedicada:

| Nivel | Modelo | Tamaño |
|---|---|---|
| Básico | Qwen3 1.7B | 1,8 GB |
| Medio | Qwen3 4B | 2,5 GB |
| Alto | Qwen3 8B | 5,0 GB |
| Máximo (solo con GPU) | Qwen3 14B | 9,0 GB |

Todos con licencia Apache-2.0. Funciona sin gráfica dedicada, aunque más despacio.

</details>

## Estado

S.O.I.A. está en **desarrollo activo** y todavía no hay versión para el público.

| Fase | | Estado |
|---|---|:---:|
| 0 · Cimientos | Repositorio, CI, imagen firmada | ✅ |
| 1 · ISO base | Sistema instalable, privado, en español | ✅ <sub>falta la prueba en hardware real</sub> |
| 2 · IA local | llama.cpp sin red, modelo según el hardware | ✅ <sub>en pruebas</sub> |
| 3 · Agente de solo lectura | «¿Por qué va lento?», disco, hardware | ✅ <sub>en pruebas</sub> |
| 4 · Agente con acciones | Permisos, confirmación, deshacer, historial | ✅ <sub>en pruebas</sub> |
| 5 · Optimización de hardware | Perfiles, zram, drivers, modo batería | 🛠️ |
| 6 · Extras | Voz, búsqueda semántica, automatizaciones | 🛠️ |
| 7 · Beta pública | Web, documentación, primeros 100 usuarios | 🛠️ |

📈 Al día y por fases en la **[web](https://maanuuvegascreator.github.io/soia/#estado)**; tarea a
tarea en la **[página de progreso](https://maanuuvegascreator.github.io/soia/progreso/)**.

## Pruébalo

📘 **¿Primera vez?** La [guía de uso](docs/usuarios/README.md) explica, sin tecnicismos,
cómo instalarlo, usar el asistente, deshacer cambios, las actualizaciones y qué hacer si
algo falla.

<details>
<summary><b>💿 Instalar la ISO en una máquina virtual</b> (recomendado para curiosos)</summary>

<br>

1. Descarga la última ISO: *Actions →
   [Construir imagen](https://github.com/maanuuvegasCreator/soia/actions/workflows/build.yml?query=branch%3Aproduccion+is%3Asuccess)
   → última ejecución en verde → Artifacts → `soia-iso-…`* (necesitas haber iniciado
   sesión en GitHub).
2. Comprueba la suma `SHA256SUMS` que viene en el `.zip`.
3. Sigue la guía paso a paso: [instalar S.O.I.A.](docs/usuarios/instalar.md) (para
   probarlo a fondo: [docs/pruebas-virtualbox.md](docs/pruebas-virtualbox.md)).

> ⚠️ Es una versión de desarrollo. Instálala en una máquina virtual o en un equipo de
> pruebas: la instalación borra el disco que elijas.

</details>

<details>
<summary><b>🔁 Cambiar un Fedora Kinoite que ya tienes</b></summary>

<br>

```bash
sudo bootc switch --enforce-container-sigpolicy ghcr.io/maanuuvegascreator/soia:latest
systemctl reboot
# y para volver atrás:
sudo bootc rollback && systemctl reboot
```

</details>

<details>
<summary><b>🛠️ Construir desde el código</b> (desarrolladores)</summary>

<br>

Necesitas Linux con `podman` y [`just`](https://github.com/casey/just) (en Fedora:
`sudo dnf install podman just qemu-kvm shellcheck`).

```bash
git clone https://github.com/maanuuvegasCreator/soia.git && cd soia

just check        # comprobaciones rápidas, sin construir
just build        # construye la imagen localhost/soia:latest
just test         # prueba de humo
just shell        # explora la imagen como contenedor
just build-iso    # ISO de instalación
```

Más opciones (QEMU, GNOME Boxes, Windows) en [CLAUDE.md](CLAUDE.md#construir-y-probar).

</details>

## Preguntas frecuentes

<details>
<summary><b>¿Necesito internet para usar el asistente?</b></summary>
<br>
No. El asistente funciona sin conexión. Internet solo hace falta para instalar
actualizaciones, aplicaciones y la primera vez para descargar el modelo.
</details>

<details>
<summary><b>¿Qué ordenador necesito?</b></summary>
<br>
Uno de 64 bits que pueda con Fedora KDE. El asistente se adapta a tu memoria: en equipos
modestos usa un modelo pequeño. En nuestras pruebas, en una máquina virtual de 4 núcleos y
8 GB sin gráfica dedicada, empieza a contestar en unos 2 segundos, enseña los datos que
consulta en 2 a 8 y termina de explicarlos en 3 a 22; con una gráfica o un procesador más
moderno va varias veces más rápido.
</details>

<details>
<summary><b>¿Y si no quiero IA?</b></summary>
<br>
No pasa nada: la IA se carga solo cuando la usas, se descarga sola cuando dejas de
usarla y se puede apagar por completo. Sin ella, S.O.I.A. es un Fedora KDE normal.
</details>

<details>
<summary><b>¿El asistente puede estropear mi ordenador?</b></summary>
<br>
Está diseñado para que no: solo usa herramientas de un catálogo cerrado, cada cambio
necesita tu confirmación y guarda antes cómo deshacerlo. Las herramientas para cambiar de
dónde se actualiza el sistema o en qué firmas confía están prohibidas por diseño.
</details>

<details>
<summary><b>¿Cuánto cuesta?</b></summary>
<br>
Nada. Es software libre (Apache-2.0), sin suscripciones ni anuncios.
</details>

## Principios

Todo el proyecto se rige por seis reglas que no se negocian
([detalle](CLAUDE.md#principios-no-negociables)): **privacidad verificable**, **IA sin
red**, **el modelo decide y las herramientas ejecutan**, **todo cambio es reversible**,
**IA desactivable** y **español por defecto**.

## Comunidad

- 💬 **[Conversaciones](https://github.com/maanuuvegasCreator/soia/discussions)**: preguntas, ideas y lo que quieras contar.
- 🐞 **[Avisar de un fallo](https://github.com/maanuuvegasCreator/soia/issues/new/choose)**:
  con una plantilla que te guía. S.O.I.A. no envía informes automáticos.
- 🔒 **Fallos de seguridad**: en privado, según la [política de seguridad](SECURITY.md).
- 🤝 **[Normas de la comunidad](CODE_OF_CONDUCT.md)**: respeto, paciencia y cuidado con los
  datos personales.

## Contribuir

Somos un equipo pequeño y cada persona trabaja en su rama. ¿Te quieres sumar?

- [ONBOARDING.md](ONBOARDING.md): qué es el proyecto, en qué punto está y cómo empezar.
- [CONTRIBUTING.md](CONTRIBUTING.md) y [docs/ramas.md](docs/ramas.md): cómo trabajamos.
- [docs/arquitectura.md](docs/arquitectura.md): diseño y decisiones.

## Licencia

Código bajo [Apache-2.0](LICENSE). Fondo de pantalla e imágenes del README bajo
CC-BY-SA-4.0 ([detalle](image/art/LICENCIA-ARTE.md)). Basado en la plantilla
[ublue-os/image-template](https://github.com/ublue-os/image-template) (Apache-2.0).
Fedora, KDE y Qwen son marcas de sus respectivos propietarios; S.O.I.A. no está afiliado
a ellos.
