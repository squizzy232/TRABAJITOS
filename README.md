<p align="center">
  <img src="seguimiento-solicitudes/iconos/org.squizzy.Trabajitos.png" alt="Logo de TRABAJITOS" width="160">
</p>

# TRABAJITOS

Programa de escritorio para llevar el seguimiento de las solicitudes de trabajo que envías.

![Lista de solicitudes](MENU.png)

![Solicitudes desplegadas con sus fechas](MENU_EXTENDIDO.png)

## Instalación

```sh
git clone https://github.com/squizzy232/TRABAJITOS.git
cd TRABAJITOS/seguimiento-solicitudes
./instalar.sh
```

`instalar.sh` añade TRABAJITOS y su icono al menú de aplicaciones de tu usuario.
Si mueves la carpeta a otro sitio, vuelve a ejecutarlo.

## Cómo abrirlo

- Desde el menú de aplicaciones, buscando **TRABAJITOS**.
- O desde la terminal, dentro de `seguimiento-solicitudes`:

  ```
  ./solicitudes.py
  ```

## Cómo se usa

1. Escribe en la casilla de arriba el trabajo que has solicitado y pulsa **Intro**.
2. Cada solicitud aparece en la lista con un desplegable para elegir su estado:
   - **Sin contestar** (estado inicial)
   - **Pendiente de confirmar**
   - **Rechazado**
3. Pulsa la flecha del final de la fila para desplegar sus dos fechas:
   - **Día en que la solicité**: se rellena solo con la fecha de hoy, pero puedes
     cambiarla a mano en el calendario (útil si apuntas la solicitud días después).
   - **Día en que me contestaron**: la fecha en que te confirmaron o rechazaron.
     Empieza vacía y puedes volver a dejarla vacía con **Quitar fecha**. Solo
     aparece si el estado *no* es «Sin contestar»; si vuelves a ese estado la
     fecha se oculta pero no se borra, y reaparece al cambiar de estado otra vez.
4. El botón de la papelera elimina una solicitud (pide confirmación).

La lista se ordena por fecha de solicitud, de la más reciente a la más antigua, y
la barra de título resume cuántas solicitudes tienes en cada estado.

## Dónde se guardan los datos

Todo se guarda al instante en una base de datos SQLite:

```
~/.local/share/seguimiento-solicitudes/solicitudes.db
```

No hay que guardar nada a mano: puedes cerrar el programa cuando quieras y al
volver a abrirlo estarán los trabajos con el estado y las fechas que dejaste.
Para hacer una copia de seguridad basta con copiar ese fichero `.db`.

## Requisitos

- Python 3 con PyGObject (`python-gobject`)
- GTK 4
- libadwaita 1.5 o superior

SQLite viene incluido en Python.

Para instalarlos:

- **Arch / CachyOS:**

  ```sh
  sudo pacman -S python-gobject gtk4 libadwaita
  ```

- **Debian / Ubuntu / Mint:**

  ```sh
  sudo apt install python3-gi gir1.2-gtk-4.0 gir1.2-adw-1
  ```

- **Fedora:**

  ```sh
  sudo dnf install python3-gobject gtk4 libadwaita
  ```
