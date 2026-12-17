from __future__ import annotations

import contextlib
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk
from typing import TYPE_CHECKING

from registerdoc.domain.documento import MOTIVO_MINIMO, Documento
from registerdoc.domain.permisos import Permiso, rol_tiene_permiso
from registerdoc.repositories.documento_repositorio import FiltroDocumentos, PaginaDocumentos
from registerdoc.ui.flujo import volver_al_inicio
from registerdoc.ui.pantalla import Pantalla
from registerdoc.ui.pantallas.detalle_documento import VentanaDetalleDocumento
from registerdoc.ui.pantallas.edicion_documento import PantallaEdicionDocumento
from registerdoc.ui.pantallas.registro_documento import PantallaRegistroDocumento
from registerdoc.ui.presentacion_documentos import (
    ETIQUETA_TODOS,
    construir_filtro,
    fila_documento,
    lineas_detalle,
    numero_de_fila,
    puede_anular_documento,
    puede_avanzar,
    puede_des_anular_documento,
    puede_editar_documento,
    puede_retroceder,
    resumen_pagina,
)

if TYPE_CHECKING:
    from registerdoc.ui.aplicacion import Aplicacion

# (clave, titulo, ancho en pixeles). El asunto se estira cuando la ventana crece.
COLUMNAS = (
    ("numero", "N°", 45),
    ("fecha", "Fecha", 90),
    ("tipo", "Tipo", 110),
    ("indicativo", "Indicativo", 140),
    ("asunto", "Asunto", 340),
    ("folio", "Folio", 60),
    ("estado", "Estado", 80),
)


class PantallaDocumentos(Pantalla):
    """Lista de documentos: busqueda por asunto, filtros de anio y tipo, y paginacion."""

    def __init__(self, padre: ttk.Frame, app: Aplicacion) -> None:
        super().__init__(padre, app)
        self._filtro = FiltroDocumentos()
        self._pagina: PaginaDocumentos | None = None
        self._documentos_por_id: dict[int, Documento] = {}
        self._boton_editar: ttk.Button | None = None
        self._boton_anular: ttk.Button | None = None
        self._boton_des_anular: ttk.Button | None = None
        self._nombres_por_tipo: dict[int, str] = {}
        self._ids_por_tipo: dict[str, int] = {}
        self._texto = tk.StringVar()
        self._anio = tk.StringVar(value=ETIQUETA_TODOS)
        self._tipo = tk.StringVar(value=ETIQUETA_TODOS)
        self._resumen = tk.StringVar()

        self._construir_cabecera()
        self._construir_filtros()
        self._construir_tabla()
        self._construir_paginacion()

        self._cargar_catalogos()
        self._cargar(1)

    # --- construccion ---

    def _construir_cabecera(self) -> None:
        cabecera = ttk.Frame(self)
        cabecera.pack(fill="x")

        ttk.Label(cabecera, text="Documentos", font=("Segoe UI", 18, "bold")).pack(side="left")

        ttk.Button(
            cabecera, text="Volver al inicio", command=lambda: volver_al_inicio(self.app)
        ).pack(side="right")

        ttk.Button(
            cabecera,
            text="Registrar documento",
            command=lambda: self.app.mostrar(PantallaRegistroDocumento),
        ).pack(side="right", padx=(0, 8))

        # El boton solo se muestra a quien puede editar. Es una comodidad: el servicio vuelve a
        # comprobar el permiso al guardar.
        sesion = self.app.contexto.exigir_sesion()
        if rol_tiene_permiso(sesion.rol, Permiso.DOCUMENTO_EDITAR):
            self._boton_editar = ttk.Button(
                cabecera, text="Editar documento", command=self._al_editar, state="disabled"
            )
            self._boton_editar.pack(side="right", padx=(0, 8))
        if rol_tiene_permiso(sesion.rol, Permiso.DOCUMENTO_ANULAR):
            self._boton_des_anular = ttk.Button(
                cabecera, text="Des-anular", command=self._al_des_anular, state="disabled"
            )
            self._boton_des_anular.pack(side="right", padx=(0, 8))
            self._boton_anular = ttk.Button(
                cabecera, text="Anular", command=self._al_anular, state="disabled"
            )
            self._boton_anular.pack(side="right", padx=(0, 8))

    def _construir_filtros(self) -> None:
        filtros = ttk.Frame(self)
        filtros.pack(fill="x", pady=(16, 8))

        ttk.Label(filtros, text="Asunto").pack(side="left")
        entrada = ttk.Entry(filtros, textvariable=self._texto, width=30)
        entrada.pack(side="left", padx=(6, 16))
        entrada.bind("<Return>", lambda _evento: self._al_buscar())

        ttk.Label(filtros, text="Año").pack(side="left")
        self._combo_anio = ttk.Combobox(
            filtros, textvariable=self._anio, values=[ETIQUETA_TODOS], state="readonly", width=8
        )
        self._combo_anio.pack(side="left", padx=(6, 16))

        ttk.Label(filtros, text="Tipo").pack(side="left")
        self._combo_tipo = ttk.Combobox(
            filtros, textvariable=self._tipo, values=[ETIQUETA_TODOS], state="readonly", width=16
        )
        self._combo_tipo.pack(side="left", padx=(6, 16))

        ttk.Button(filtros, text="Buscar", command=self._al_buscar).pack(side="left")
        ttk.Button(filtros, text="Limpiar", command=self._al_limpiar).pack(side="left", padx=(8, 0))
        entrada.focus_set()

    def _construir_tabla(self) -> None:
        contenedor = ttk.Frame(self)
        contenedor.pack(fill="both", expand=True)
        self._tabla = ttk.Treeview(
            contenedor,
            columns=[clave for clave, _, _ in COLUMNAS],
            show="headings",
            selectmode="browse",
            height=18,
        )
        for clave, titulo, ancho in COLUMNAS:
            self._tabla.heading(clave, text=titulo)
            self._tabla.column(
                clave,
                width=ancho,
                anchor="e" if clave == "numero" else "w",
                stretch=clave == "asunto",
            )
        self._tabla.tag_configure("anulado", foreground="gray50")
        self._tabla.bind("<<TreeviewSelect>>", lambda _evento: self._actualizar_botones_de_fila())
        self._tabla.bind("<Double-1>", self._al_doble_clic)
        self._tabla.bind("<Return>", lambda _evento: self._al_ver())
        barra = ttk.Scrollbar(contenedor, orient="vertical", command=self._tabla.yview)
        self._tabla.configure(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        self._tabla.pack(side="left", fill="both", expand=True)

    def _construir_paginacion(self) -> None:
        paginacion = ttk.Frame(self)
        paginacion.pack(fill="x", pady=(8, 0))
        self._anterior = ttk.Button(
            paginacion, text="‹ Anterior", command=lambda: self._ir_a(-1), state="disabled"
        )
        self._anterior.pack(side="left")
        ttk.Label(paginacion, textvariable=self._resumen).pack(side="left", padx=16)
        self._siguiente = ttk.Button(
            paginacion, text="Siguiente ›", command=lambda: self._ir_a(1), state="disabled"
        )
        self._siguiente.pack(side="left")
        # Ver lo usan los tres roles: solo lee, asi que no depende de permisos de edicion.
        self._boton_ver = ttk.Button(paginacion, text="Ver", command=self._al_ver, state="disabled")
        self._boton_ver.pack(side="right")

    # --- datos ---

    def _cargar_catalogos(self) -> None:
        contexto = self.app.contexto
        sesion = contexto.exigir_sesion()
        tipos = self.intentar(lambda: contexto.tipos_doc.listar(sesion)).valor or []
        anios = self.intentar(lambda: contexto.documentos.anios(sesion)).valor or []
        self._nombres_por_tipo = {tipo.id: tipo.nombre for tipo in tipos if tipo.id is not None}
        self._ids_por_tipo = {tipo.nombre: tipo.id for tipo in tipos if tipo.id is not None}
        self._combo_anio.configure(values=[ETIQUETA_TODOS, *map(str, anios)])
        self._combo_tipo.configure(values=[ETIQUETA_TODOS, *self._ids_por_tipo])

    def _cargar(self, numero_pagina: int) -> None:
        contexto = self.app.contexto
        sesion = contexto.exigir_sesion()
        resultado = self.intentar(
            lambda: contexto.documentos.buscar(sesion, self._filtro, numero_pagina)
        )
        if resultado.ok and resultado.valor is not None:
            self._mostrar(resultado.valor)

    def _mostrar(self, pagina: PaginaDocumentos) -> None:
        self._pagina = pagina
        self._documentos_por_id = {d.id: d for d in pagina.documentos if d.id is not None}
        self._tabla.delete(*self._tabla.get_children())
        for posicion, documento in enumerate(pagina.documentos):
            self._tabla.insert(
                "",
                "end",
                iid=str(documento.id),
                values=(
                    numero_de_fila(pagina, posicion),
                    *fila_documento(documento, self._nombres_por_tipo),
                ),
                tags=("anulado",) if documento.anulado else (),
            )
        self._resumen.set(resumen_pagina(pagina))
        self._anterior.configure(state="normal" if puede_retroceder(pagina) else "disabled")
        self._siguiente.configure(state="normal" if puede_avanzar(pagina) else "disabled")
        self._actualizar_botones_de_fila()

    # --- edicion ---

    def _documento_elegido(self) -> Documento | None:
        elegidos = self._tabla.selection()
        if not elegidos:
            return None
        return self._documentos_por_id.get(int(elegidos[0]))

    def _actualizar_botones_de_fila(self) -> None:
        """Activa o desactiva Ver, Editar, Anular y Des-anular segun la fila elegida."""
        elegido = self._documento_elegido()
        botones = (
            (self._boton_ver, elegido is not None),
            (self._boton_editar, puede_editar_documento(elegido)),
            (self._boton_anular, puede_anular_documento(elegido)),
            (self._boton_des_anular, puede_des_anular_documento(elegido)),
        )
        for boton, activo in botones:
            if boton is not None:
                boton.configure(state="normal" if activo else "disabled")

    def _al_editar(self) -> None:
        elegido = self._documento_elegido()
        if elegido is None or elegido.id is None:
            return
        documento_id = elegido.id
        contexto = self.app.contexto
        sesion = contexto.exigir_sesion()
        # Se vuelve a leer: asi se edita lo que hay ahora en la base y no lo que se vio al cargar.
        resultado = self.intentar(lambda: contexto.documentos.obtener(sesion, documento_id))
        if resultado.ok and resultado.valor is not None:
            self.app.mostrar(PantallaEdicionDocumento, documento=resultado.valor)

    # --- ver ---

    def _al_doble_clic(self, evento: tk.Event) -> None:
        # Solo sobre una fila: el doble clic en un titulo de columna no abre nada.
        if self._tabla.identify_region(evento.x, evento.y) == "cell":
            self._al_ver()

    def _al_ver(self) -> None:
        elegido = self._documento_elegido()
        if elegido is None or elegido.id is None:
            return
        documento_id = elegido.id
        contexto = self.app.contexto
        sesion = contexto.exigir_sesion()
        # Se vuelve a leer: asi se ve lo que hay ahora en la base y no lo que se vio al cargar.
        resultado = self.intentar(lambda: contexto.documentos.detalle(sesion, documento_id))
        if not resultado.ok or resultado.valor is None:
            return
        ventana = VentanaDetalleDocumento(self.app, lineas_detalle(resultado.valor))
        self.wait_window(ventana)  # espera a que se cierre la ventana modal
        # La tabla no se recargo, asi que la fila sigue elegida; se le devuelve el foco.
        # Si la aplicacion se cerro con el detalle abierto, ya no hay tabla: no se hace nada.
        with contextlib.suppress(tk.TclError):
            self._tabla.focus_set()

    # --- anulacion ---

    def _al_anular(self) -> None:
        elegido = self._documento_elegido()
        if elegido is None or elegido.id is None:
            return
        documento_id = elegido.id
        motivo = simpledialog.askstring(
            "Anular documento",
            f"Motivo para anular {elegido.indicativo}\n(minimo {MOTIVO_MINIMO} caracteres):",
            parent=self,
        )
        if motivo is None:  # la persona cancelo
            return
        contexto = self.app.contexto
        sesion = contexto.exigir_sesion()
        resultado = self.intentar(lambda: contexto.documentos.anular(sesion, documento_id, motivo))
        if resultado.ok:
            self._recargar()

    def _al_des_anular(self) -> None:
        elegido = self._documento_elegido()
        if elegido is None or elegido.id is None:
            return
        documento_id = elegido.id
        confirmado = messagebox.askyesno(
            "Des-anular documento",
            f"¿Des-anular {elegido.indicativo}?\nVolvera a quedar vigente.",
            parent=self,
        )
        if not confirmado:
            return
        contexto = self.app.contexto
        sesion = contexto.exigir_sesion()
        resultado = self.intentar(lambda: contexto.documentos.des_anular(sesion, documento_id))
        if resultado.ok:
            self._recargar()

    def _recargar(self) -> None:
        """Vuelve a leer la pagina que se esta viendo, para mostrar el cambio."""
        self._cargar(self._pagina.pagina if self._pagina is not None else 1)

    # --- acciones ---

    def _al_buscar(self) -> None:
        # El filtro se toma de los controles solo al buscar: cambiar de pagina no lo altera.
        resultado = self.intentar(
            lambda: construir_filtro(
                self._texto.get(), self._anio.get(), self._tipo.get(), self._ids_por_tipo
            )
        )
        if resultado.ok and resultado.valor is not None:
            self._filtro = resultado.valor
            self._cargar(1)

    def _al_limpiar(self) -> None:
        self._texto.set("")
        self._anio.set(ETIQUETA_TODOS)
        self._tipo.set(ETIQUETA_TODOS)
        self._filtro = FiltroDocumentos()
        self._cargar(1)

    def _ir_a(self, desplazamiento: int) -> None:
        if self._pagina is not None:
            self._cargar(self._pagina.pagina + desplazamiento)
