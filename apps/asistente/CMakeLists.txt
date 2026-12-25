# Asistente SOIA: la ventana de chat con la IA local (f2-app-chat, decisión 36).
# Aplicación KDE nativa (Qt 6 + Kirigami). Habla SOLO con el agente, por un socket Unix
# ($XDG_RUNTIME_DIR/soia/agente.sock); no tiene red ni ejecuta nada (ver README.md).
cmake_minimum_required(VERSION 3.22)
project(soia-asistente VERSION 0.1.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
include(GNUInstallDirs)

find_package(Qt6 6.6 REQUIRED COMPONENTS Core Gui Widgets Qml Quick QuickControls2 Network DBus Test)
find_package(KF6CoreAddons 6.8 REQUIRED)
find_package(KF6I18n 6.8 REQUIRED)
find_package(KF6DBusAddons 6.8 REQUIRED)
find_package(KF6WindowSystem 6.19 REQUIRED)

qt_standard_project_setup(REQUIRES 6.6)

qt_add_executable(soia-asistente src/main.cpp)
qt_add_qml_module(soia-asistente
    URI org.soia.asistente
    VERSION 1.0
    QML_FILES src/qml/Main.qml src/qml/Barra.qml src/qml/TextoSeleccionado.qml src/qml/Conversacion.qml src/qml/Mensaje.qml src/qml/Historial.qml src/qml/Memoria.qml src/qml/Rutinas.qml src/qml/Voz.qml src/qml/Busqueda.qml src/qml/Actualizaciones.qml src/qml/Ajustes.qml src/qml/Ejemplos.qml src/qml/Preparacion.qml src/qml/Bienvenida.qml
    SOURCES src/agentclient.h src/agentclient.cpp src/voicecontrol.h src/voicecontrol.cpp src/searchcontrol.h src/searchcontrol.cpp src/updatecontrol.h src/updatecontrol.cpp src/preparationcontrol.h src/preparationcontrol.cpp src/richtext.h src/richtext.cpp src/assistantopener.h src/assistantopener.cpp src/selectedtext.h src/selectedtext.cpp
)

# El registro de tipos QML generado incluye las cabeceras por su nombre.
target_include_directories(soia-asistente PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/src)

target_compile_definitions(soia-asistente PRIVATE
    SOIA_ASISTENTE_VERSION="${PROJECT_VERSION}"
    TRANSLATION_DOMAIN="soia-asistente"
    QT_NO_CAST_FROM_ASCII
)
# La interfaz no habla con la red: QtNetwork se usa solo para QLocalSocket (socket Unix).
# tests/sin-red.sh comprueba que el código no usa sockets TCP/UDP ni peticiones HTTP.
target_link_libraries(soia-asistente PRIVATE
    Qt6::Core Qt6::Gui Qt6::Widgets Qt6::Qml Qt6::Quick Qt6::QuickControls2 Qt6::Network Qt6::DBus
    KF6::CoreAddons KF6::I18n KF6::I18nQml KF6::DBusAddons KF6::WindowSystem
)

install(TARGETS soia-asistente RUNTIME DESTINATION ${CMAKE_INSTALL_BINDIR})
set(DESKTOP_FILES org.soia.Asistente.desktop org.soia.Barra.desktop)
install(FILES ${DESKTOP_FILES} DESTINATION ${CMAKE_INSTALL_DATADIR}/applications)
# Atajos de teclado globales (Meta+I y Meta+Espacio): kglobalacceld lee X-KDE-Shortcuts de aquí.
install(FILES ${DESKTOP_FILES} DESTINATION ${CMAKE_INSTALL_DATADIR}/kglobalaccel)

# El formato de las respuestas no deja pasar enlaces ni imágenes (lo pasa compilar.sh).
enable_testing()
qt_add_executable(richtext-test tests/richtext_test.cpp src/richtext.h src/richtext.cpp)
target_include_directories(richtext-test PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/src)
target_compile_definitions(richtext-test PRIVATE QT_NO_CAST_FROM_ASCII)
target_link_libraries(richtext-test PRIVATE Qt6::Core Qt6::Gui Qt6::Qml Qt6::Test)
add_test(NAME richtext COMMAND richtext-test -platform offscreen)

# Qué texto seleccionado se ofrece: nunca una contraseña.
qt_add_executable(selectedtext-test tests/selectedtext_test.cpp src/selectedtext.h src/selectedtext.cpp)
target_include_directories(selectedtext-test PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/src)
target_compile_definitions(selectedtext-test PRIVATE QT_NO_CAST_FROM_ASCII)
target_link_libraries(selectedtext-test PRIVATE Qt6::Core Qt6::Gui Qt6::Qml Qt6::Test)
add_test(NAME selectedtext COMMAND selectedtext-test -platform offscreen)
