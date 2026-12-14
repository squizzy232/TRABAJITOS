#!/usr/bin/env python3
"""TRABAJITOS: seguimiento de solicitudes de trabajo.

Guarda cada trabajo que solicitas junto a su estado y sus fechas en una base
de datos SQLite, de modo que la información persiste entre ejecuciones.
"""

import sqlite3
import sys
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

from gi.repository import Adw, Gdk, Gtk, GLib  # noqa: E402

APP_ID = "org.squizzy.Trabajitos"
NOMBRE = "TRABAJITOS"
CARPETA_ICONOS = Path(__file__).resolve().parent / "iconos"

# (clave guardada en la base de datos, etiqueta mostrada, clase de color)
ESTADOS = [
    ("sin_contestar", "Sin contestar", "dim-label"),
    ("pendiente", "Pendiente de confirmar", "warning"),
    ("rechazado", "Rechazado", "error"),
]
CLAVES = [clave for clave, _, _ in ESTADOS]
ETIQUETAS = [etiqueta for _, etiqueta, _ in ESTADOS]
CLASES = [clase for _, _, clase in ESTADOS]

CAMPOS_FECHA = ("fecha_solicitud", "fecha_respuesta")


def ruta_base_datos() -> Path:
    """Devuelve la ruta del fichero SQLite, creando la carpeta si hace falta."""
    carpeta = Path(GLib.get_user_data_dir()) / "seguimiento-solicitudes"
    carpeta.mkdir(parents=True, exist_ok=True)
    return carpeta / "solicitudes.db"


def hoy() -> str:
    return GLib.DateTime.new_now_local().format("%Y-%m-%d")


def mostrar_fecha(valor, vacio="Sin fecha") -> str:
    """Convierte '2026-08-07' en '07/08/2026'."""
    if not valor:
        return vacio
    try:
        ano, mes, dia = valor.split("-")
        return f"{dia}/{mes}/{ano}"
    except ValueError:
        return valor


class BaseDatos:
    """Acceso a la tabla de solicitudes. Cada cambio se confirma al momento."""

    def __init__(self, ruta: Path):
        self.conexion = sqlite3.connect(ruta)
        self.conexion.row_factory = sqlite3.Row
        self.conexion.execute(
            """
            CREATE TABLE IF NOT EXISTS solicitudes (
                id      INTEGER PRIMARY KEY AUTOINCREMENT,
                trabajo TEXT NOT NULL,
                estado  TEXT NOT NULL DEFAULT 'sin_contestar',
                creado  TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
            )
            """
        )
        self._migrar()
        self.conexion.commit()

    def _migrar(self):
        """Añade las columnas de fechas a bases de datos ya existentes."""
        columnas = {
            fila["name"]
            for fila in self.conexion.execute("PRAGMA table_info(solicitudes)")
        }
        if "fecha_solicitud" not in columnas:
            self.conexion.execute(
                "ALTER TABLE solicitudes ADD COLUMN fecha_solicitud TEXT"
            )
            # Las solicitudes antiguas heredan el día en que se registraron.
            self.conexion.execute(
                "UPDATE solicitudes SET fecha_solicitud = date(creado)"
                " WHERE fecha_solicitud IS NULL"
            )
        if "fecha_respuesta" not in columnas:
            self.conexion.execute(
                "ALTER TABLE solicitudes ADD COLUMN fecha_respuesta TEXT"
            )

    def listar(self):
        return self.conexion.execute(
            "SELECT * FROM solicitudes ORDER BY"
            " COALESCE(fecha_solicitud, date(creado)) DESC, id DESC"
        ).fetchall()

    def anadir(self, trabajo: str):
        self.conexion.execute(
            "INSERT INTO solicitudes (trabajo, estado, fecha_solicitud)"
            " VALUES (?, ?, ?)",
            (trabajo, CLAVES[0], hoy()),
        )
        self.conexion.commit()

    def actualizar_estado(self, id_solicitud: int, estado: str):
        self.conexion.execute(
            "UPDATE solicitudes SET estado = ? WHERE id = ?", (estado, id_solicitud)
        )
        self.conexion.commit()

    def actualizar_fecha(self, id_solicitud: int, campo: str, valor):
        if campo not in CAMPOS_FECHA:
            raise ValueError(f"campo de fecha desconocido: {campo}")
        self.conexion.execute(
            f"UPDATE solicitudes SET {campo} = ? WHERE id = ?", (valor, id_solicitud)
        )
        self.conexion.commit()

    def borrar(self, id_solicitud: int):
        self.conexion.execute("DELETE FROM solicitudes WHERE id = ?", (id_solicitud,))
        self.conexion.commit()

    def cerrar(self):
        self.conexion.close()


class SelectorFecha(Gtk.MenuButton):
    """Botón que abre un calendario para elegir una fecha ('YYYY-MM-DD')."""

    def __init__(self, valor, al_cambiar, permite_vacio=True):
        super().__init__(valign=Gtk.Align.CENTER)
        self.add_css_class("flat")
        self.valor = valor
        self._al_cambiar = al_cambiar
        self._cargando = False

        self.calendario = Gtk.Calendar()
        self.calendario.connect("day-selected", self._al_seleccionar_dia)

        botones = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        botones.set_homogeneous(True)
        if permite_vacio:
            quitar = Gtk.Button(label="Quitar fecha")
            quitar.add_css_class("flat")
            quitar.connect("clicked", self._al_quitar)
            botones.append(quitar)
        listo = Gtk.Button(label="Listo")
        listo.add_css_class("suggested-action")
        listo.connect("clicked", lambda _b: self.popdown())
        botones.append(listo)

        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        caja.append(self.calendario)
        caja.append(botones)
        self.set_popover(Gtk.Popover(child=caja))

        self._refrescar()

    def _refrescar(self):
        """Pone el calendario y la etiqueta acordes al valor actual."""
        self._cargando = True
        referencia = self.valor or hoy()
        try:
            ano, mes, dia = (int(parte) for parte in referencia.split("-"))
            self.calendario.select_day(GLib.DateTime.new_local(ano, mes, dia, 0, 0, 0))
        except (ValueError, TypeError):
            pass
        self._cargando = False
        self.set_label(mostrar_fecha(self.valor))

    def _al_seleccionar_dia(self, calendario):
        # Al fijar la fecha inicial también se emite la señal: se ignora.
        if self._cargando:
            return
        self.valor = calendario.get_date().format("%Y-%m-%d")
        self.set_label(mostrar_fecha(self.valor))
        self._al_cambiar(self.valor)

    def _al_quitar(self, _boton):
        self.valor = None
        self._refrescar()
        self.popdown()
        self._al_cambiar(None)


class FilaSolicitud(Adw.ExpanderRow):
    """Una solicitud: estado, fechas editables y botón de borrado."""

    def __init__(self, registro, ventana):
        super().__init__(title=registro["trabajo"], use_markup=False)
        self.registro = registro
        self.ventana = ventana
        self.id_solicitud = registro["id"]

        indice = CLAVES.index(registro["estado"]) if registro["estado"] in CLAVES else 0

        self.punto = Gtk.Image(
            icon_name="media-record-symbolic", valign=Gtk.Align.CENTER
        )
        self.punto.add_css_class(CLASES[indice])
        self.add_prefix(self.punto)

        # Adw.ExpanderRow coloca los sufijos en orden inverso: se añade primero
        # la papelera para que acabe dibujada a la derecha del desplegable.
        borrar = Gtk.Button(
            icon_name="user-trash-symbolic",
            valign=Gtk.Align.CENTER,
            tooltip_text="Eliminar solicitud",
        )
        borrar.add_css_class("flat")
        borrar.connect("clicked", self._al_borrar)
        self.add_suffix(borrar)

        self.desplegable = Gtk.DropDown.new_from_strings(ETIQUETAS)
        self.desplegable.set_valign(Gtk.Align.CENTER)
        self.desplegable.set_selected(indice)
        # Se conecta después de fijar el valor inicial para no reescribir la BD.
        self.desplegable.connect("notify::selected", self._al_cambiar_estado)
        self.add_suffix(self.desplegable)

        self.estado = CLAVES[indice]
        self.fecha_solicitud = registro["fecha_solicitud"]
        self.fecha_respuesta = registro["fecha_respuesta"]

        self.add_row(
            self._fila_fecha(
                "Día en que la solicité",
                self.fecha_solicitud,
                "fecha_solicitud",
                permite_vacio=False,
            )
        )
        self.fila_respuesta = self._fila_fecha(
            "Día en que me contestaron",
            self.fecha_respuesta,
            "fecha_respuesta",
            permite_vacio=True,
        )
        self.add_row(self.fila_respuesta)

        self._aplicar_visibilidad_respuesta()
        self._refrescar_subtitulo()

    def _fila_fecha(self, titulo, valor, campo, permite_vacio):
        fila = Adw.ActionRow(title=titulo)
        selector = SelectorFecha(
            valor,
            lambda nuevo, campo=campo: self._al_cambiar_fecha(campo, nuevo),
            permite_vacio=permite_vacio,
        )
        fila.add_suffix(selector)
        fila.set_activatable_widget(selector)
        return fila

    def _aplicar_visibilidad_respuesta(self):
        """La fecha de respuesta solo aparece si ya te han contestado.

        Si vuelves a 'Sin contestar' la fecha guardada no se borra: se oculta y
        reaparece tal cual al elegir otro estado.
        """
        self.fila_respuesta.set_visible(self.estado != CLAVES[0])

    def _refrescar_subtitulo(self):
        partes = [f"Solicitado el {mostrar_fecha(self.fecha_solicitud)}"]
        if self.fecha_respuesta and self.estado != CLAVES[0]:
            partes.append(f"contestado el {mostrar_fecha(self.fecha_respuesta)}")
        self.set_subtitle(" · ".join(partes))

    def _al_cambiar_estado(self, desplegable, _parametro):
        indice = desplegable.get_selected()
        self.estado = CLAVES[indice]
        self.ventana.base_datos.actualizar_estado(self.id_solicitud, self.estado)
        for clase in CLASES:
            self.punto.remove_css_class(clase)
        self.punto.add_css_class(CLASES[indice])
        self._aplicar_visibilidad_respuesta()
        self._refrescar_subtitulo()
        self.ventana.actualizar_resumen()

    def _al_cambiar_fecha(self, campo, valor):
        self.ventana.base_datos.actualizar_fecha(self.id_solicitud, campo, valor)
        setattr(self, campo, valor)
        self._refrescar_subtitulo()

    def _al_borrar(self, _boton):
        dialogo = Adw.AlertDialog(
            heading="¿Eliminar la solicitud?",
            body=f"Se borrará «{self.registro['trabajo']}» de forma permanente.",
        )
        dialogo.add_response("cancelar", "Cancelar")
        dialogo.add_response("eliminar", "Eliminar")
        dialogo.set_response_appearance("eliminar", Adw.ResponseAppearance.DESTRUCTIVE)
        dialogo.set_default_response("cancelar")
        dialogo.set_close_response("cancelar")
        dialogo.connect("response", self._al_confirmar_borrado)
        dialogo.present(self.ventana)

    def _al_confirmar_borrado(self, _dialogo, respuesta):
        if respuesta == "eliminar":
            self.ventana.base_datos.borrar(self.id_solicitud)
            self.ventana.recargar()


class Ventana(Adw.ApplicationWindow):
    def __init__(self, aplicacion, base_datos: BaseDatos):
        super().__init__(application=aplicacion, title=NOMBRE)
        self.base_datos = base_datos
        self.set_default_size(620, 700)

        self.titulo = Adw.WindowTitle(title=NOMBRE)
        cabecera = Adw.HeaderBar(title_widget=self.titulo)

        # Casilla para escribir el trabajo solicitado.
        self.entrada = Adw.EntryRow(title="Trabajo que has solicitado")
        self.entrada.set_show_apply_button(True)
        self.entrada.connect("apply", self.al_anadir)
        self.entrada.connect("entry-activated", self.al_anadir)

        grupo_entrada = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        grupo_entrada.add_css_class("boxed-list")
        grupo_entrada.append(self.entrada)

        # Lista de solicitudes guardadas.
        self.lista = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        self.lista.add_css_class("boxed-list")

        self.vacio = Adw.StatusPage(
            icon_name="folder-documents-symbolic",
            title="Todavía no hay solicitudes",
        )
        self.vacio.set_vexpand(True)

        self.pila = Gtk.Stack()
        self.pila.add_named(self.lista, "lista")
        self.pila.add_named(self.vacio, "vacio")

        contenido = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        contenido.set_margin_top(18)
        contenido.set_margin_bottom(18)
        contenido.set_margin_start(12)
        contenido.set_margin_end(12)
        contenido.append(grupo_entrada)
        contenido.append(self.pila)

        desplazable = Gtk.ScrolledWindow(vexpand=True)
        desplazable.set_child(Adw.Clamp(child=contenido, maximum_size=620))

        vista = Adw.ToolbarView()
        vista.add_top_bar(cabecera)
        vista.set_content(desplazable)
        self.set_content(vista)

        self.recargar()

    def recargar(self):
        """Vuelve a pintar la lista a partir de lo que hay en la base de datos."""
        while (fila := self.lista.get_row_at_index(0)) is not None:
            self.lista.remove(fila)

        registros = self.base_datos.listar()
        for registro in registros:
            self.lista.append(FilaSolicitud(registro, self))

        self.pila.set_visible_child_name("lista" if registros else "vacio")
        self.actualizar_resumen(registros)

    def actualizar_resumen(self, registros=None):
        if registros is None:
            registros = self.base_datos.listar()
        if not registros:
            self.titulo.set_subtitle("")
            return
        partes = []
        for clave, etiqueta, _ in ESTADOS:
            total = sum(1 for r in registros if r["estado"] == clave)
            if total:
                partes.append(f"{total} {etiqueta.lower()}")
        self.titulo.set_subtitle(" · ".join(partes))

    def al_anadir(self, entrada):
        trabajo = entrada.get_text().strip()
        # Se vacía enseguida: si "apply" y "entry-activated" se disparan a la
        # vez, la segunda llamada ya no encuentra texto y no duplica la fila.
        if not trabajo:
            return
        entrada.set_text("")
        self.base_datos.anadir(trabajo)
        self.recargar()


class Aplicacion(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID)
        self.base_datos = None

    def do_startup(self):
        Adw.Application.do_startup(self)
        # El escritorio pinta el icono de la ventana arriba a la izquierda y lo
        # busca por APP_ID. Así lo encuentra aunque la app no esté instalada.
        Gtk.IconTheme.get_for_display(Gdk.Display.get_default()).add_search_path(
            str(CARPETA_ICONOS)
        )

    def do_activate(self):
        if self.base_datos is None:
            self.base_datos = BaseDatos(ruta_base_datos())
        ventana = self.props.active_window or Ventana(self, self.base_datos)
        ventana.present()

    def do_shutdown(self):
        if self.base_datos is not None:
            self.base_datos.cerrar()
        Adw.Application.do_shutdown(self)


if __name__ == "__main__":
    GLib.set_application_name(NOMBRE)
    # El icono se busca en el tema con el mismo nombre que el ID de aplicación.
    Gtk.Window.set_default_icon_name(APP_ID)
    sys.exit(Aplicacion().run(sys.argv))
