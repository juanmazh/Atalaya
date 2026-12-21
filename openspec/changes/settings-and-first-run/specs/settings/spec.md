# Spec Delta

## Purpose

Configuración de Atalaya desde la interfaz, sin editar archivos: qué módulos se ven, en qué
pantalla, con qué clave de YouTube y si arranca con el sistema.

## ADDED Requirements

### Requirement: Ventana de Ajustes con secciones
La aplicación SHALL ofrecer una ventana de Ajustes con las secciones General, Pantalla, Música,
Noticias y AoE2, que se abre con `Ctrl+,` y con el engranaje de la cabecera de cada tarjeta (este
último en la sección de su módulo). Cancelar MUST NOT cambiar ninguna preferencia, y Guardar SHALL
aplicarlas sin reiniciar y persistirlas.

#### Scenario: Cancelar no cambia nada
- **WHEN** el usuario cambia un ajuste y pulsa Cancelar
- **THEN** las preferencias y la ventana quedan como estaban

#### Scenario: El engranaje abre su sección
- **WHEN** el usuario pulsa el engranaje de la tarjeta de AoE2
- **THEN** se abre Ajustes con la sección AoE2 seleccionada

### Requirement: Módulos activables
El usuario SHALL poder activar o desactivar Música, Noticias y AoE2. Un módulo desactivado MUST NOT
construir su tarjeta ni sus clientes, temporizadores o sockets. Las columnas visibles SHALL
conservar sus proporciones relativas (3, 3 y 4). Al menos un módulo MUST quedar activo.

#### Scenario: Apagar AoE2
- **WHEN** el usuario desactiva AoE2 y guarda
- **THEN** la ventana muestra dos tarjetas con proporciones 3:3 y ningún socket de AoE2 está abierto

#### Scenario: No se pueden apagar todos
- **WHEN** quedan activos un solo módulo
- **THEN** su interruptor está deshabilitado

### Requirement: Clave de YouTube del usuario
La clave SHALL guardarse en el llavero del sistema y MUST NOT escribirse en `prefs.json`. La clave
efectiva SHALL ser la del entorno o el `.env` si existe y, si no, la del llavero. El botón
Comprobar SHALL validar la clave con una sola llamada a `videos.list` fuera del hilo de interfaz.
Sin clave, Música SHALL mostrar el motivo con un botón que abra Ajustes > Música, y la
reproducción y la radio SHALL seguir funcionando.

#### Scenario: Guardar una clave
- **WHEN** el usuario pega una clave y guarda
- **THEN** el llavero la contiene, `prefs.json` no, y la búsqueda de Música queda disponible sin reiniciar

### Requirement: Selección de pantalla identificable
La sección Pantalla SHALL listar las pantallas con nombre y resolución y SHALL poder mostrar en
cada una, durante 3 s, su número en la lista. Al guardar otra pantalla, la ventana SHALL moverse a
ella.

### Requirement: Primer arranque
Cuando `prefs.json` no existía, la aplicación SHALL mostrar un asistente con los pasos Módulos,
Pantalla (solo con más de una pantalla) y Clave de YouTube (opcional, solo con Música activa)
antes de la ventana principal. Un `prefs.json` sin `ui.first_run_done` MUST NOT mostrarlo.

### Requirement: Arranque con Windows
En Windows, General SHALL ofrecer "Arrancar con Windows", desactivado por defecto, que escribe o
borra el valor `Atalaya` en la clave `Run` del usuario. Su estado SHALL leerse del registro.
