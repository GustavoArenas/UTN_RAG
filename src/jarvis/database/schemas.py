"""Esquemas Pydantic de las herramientas SQL: entrada (parámetros del LLM) y salida (filas y sobre de respuesta).

- Los modelos de entrada son estrictos: prohíben parámetros desconocidos, no convierten tipos (un "5" no es un
  entero), acotan longitudes, rechazan caracteres de control y validan combinaciones incompatibles.
- De ellos se genera el JSON Schema que ve el LLM (`tool_parameters_schema`), de modo que la especificación y la
  validación no pueden desalinearse.
- Los modelos de salida validan lo que devuelve la base antes de entregarlo al LLM.
- Los valores permitidos (`Literal`) reflejan las restricciones CHECK de `sql/0001_inicial.sql`.
"""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError, model_validator

# --- Valores permitidos -------------------------------------------------------------------------------------

DeviceState = Literal["activo", "inactivo", "en_laboratorio", "baja"]
TestResult = Literal["aprobada", "reprobada", "pendiente"]
Severity = Literal["baja", "media", "alta", "critica"]
IncidentState = Literal["abierto", "en_analisis", "resuelto", "cerrado"]
DeviceGroup = Literal["fabricante", "modelo", "estado", "tecnologia", "ubicacion", "firmware"]
ThroughputGroup = Literal["modelo", "firmware", "dispositivo"]
IncidentGroup = Literal["tecnologia", "modelo", "severidad", "estado"]

MAX_TEXT_LENGTH = 100
MAX_LIMIT = 200

# --- Tipos base ---------------------------------------------------------------------------------------------

Text = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_TEXT_LENGTH, pattern=r"^[^\x00-\x1f\x7f]+$"),
]
DeviceId = Annotated[int, Field(ge=1, le=2**31 - 1)]
Limit = Annotated[int, Field(ge=1, le=MAX_LIMIT)]
Kbps = Annotated[float, Field(ge=0, le=1_000_000, allow_inf_nan=False)]

# Campos reutilizados (con la descripción que ve el LLM).
_Fabricante = Annotated[Text | None, Field(description="Nombre del fabricante (por ejemplo Quectel). No distingue mayúsculas.")]
_Modelo = Annotated[
    Text | None,
    Field(description="Modelo exacto del dispositivo (por ejemplo BC660K-GL, BC950K-GL o BC660K-GL-TE-B). "
                      "No distingue mayúsculas y no hace búsqueda parcial."),
]
_Firmware = Annotated[Text | None, Field(description="Versión de firmware exacta (por ejemplo BC660KGLAAR01A03).")]
_IdDispositivo = Annotated[DeviceId | None, Field(description="Identificador numérico del dispositivo.")]
_LimitField = Annotated[Limit | None, Field(description=f"Máximo de filas a devolver (1 a {MAX_LIMIT}).")]
_Resultado = Annotated[TestResult | None, Field(description="Resultado de la prueba.")]


# --- Entrada de las herramientas ----------------------------------------------------------------------------

class _Input(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class _DeviceFilters(_Input):
    fabricante: _Fabricante = None
    modelo: _Modelo = None
    estado: Annotated[DeviceState | None, Field(description="Estado del dispositivo.")] = None
    tecnologia: Annotated[Text | None, Field(description="Tecnología de acceso (por ejemplo NB-IoT).")] = None
    ubicacion: Annotated[Text | None, Field(description="Ubicación exacta (por ejemplo 'Laboratorio IoT - Banco A').")] = None


class ListDevicesInput(_DeviceFilters):
    limit: _LimitField = None


class CountDevicesInput(_DeviceFilters):
    group_by: Annotated[DeviceGroup | None, Field(description="Agrupar el conteo por este campo.")] = None


class GetDeviceStatusInput(_Input):
    id_dispositivo: _IdDispositivo = None
    numero_serie: Annotated[Text | None, Field(description="Número de serie (por ejemplo SIM-BC660K-0005).")] = None

    @model_validator(mode="after")
    def _needs_one(self) -> GetDeviceStatusInput:
        if self.id_dispositivo is None and self.numero_serie is None:
            raise ValueError("indicar id_dispositivo o numero_serie")
        return self


class ListFirmwareVersionsInput(_Input):
    fabricante: _Fabricante = None
    modelo: Annotated[Text | None, Field(description="Modelo de módulo compatible (por ejemplo BC660K-GL).")] = None
    version: _Firmware = None


class GetHomologationStatusInput(_Input):
    fabricante: _Fabricante = None
    modelo: _Modelo = None
    resultado: _Resultado = None
    id_dispositivo: _IdDispositivo = None
    firmware_version: _Firmware = None
    limit: _LimitField = None
    resumen: Annotated[bool | None, Field(description="Devolver solo el conteo por modelo y resultado.")] = None

    @model_validator(mode="after")
    def _summary_mode(self) -> GetHomologationStatusInput:
        if self.resumen:
            extra = [k for k in ("resultado", "id_dispositivo", "limit") if getattr(self, k) is not None]
            if extra:
                raise ValueError(f"{', '.join(extra)} no se admite{'n' if len(extra) > 1 else ''} con resumen=true")
        return self


class GetThroughputResultsInput(_Input):
    fabricante: _Fabricante = None
    modelo: _Modelo = None
    resultado: _Resultado = None
    id_dispositivo: _IdDispositivo = None
    firmware_version: _Firmware = None
    min_kbps: Annotated[Kbps | None, Field(description="Rendimiento mínimo en kbps.")] = None
    max_kbps: Annotated[Kbps | None, Field(description="Rendimiento máximo en kbps.")] = None
    limit: _LimitField = None
    group_by: Annotated[ThroughputGroup | None, Field(description="Estadísticas agrupadas por este campo.")] = None

    @model_validator(mode="after")
    def _consistency(self) -> GetThroughputResultsInput:
        if self.min_kbps is not None and self.max_kbps is not None and self.min_kbps > self.max_kbps:
            raise ValueError("min_kbps no puede ser mayor que max_kbps")
        if self.group_by:
            extra = [k for k in ("resultado", "id_dispositivo", "min_kbps", "max_kbps", "limit") if getattr(self, k) is not None]
            if extra:
                raise ValueError(f"{', '.join(extra)} no se admite{'n' if len(extra) > 1 else ''} con group_by")
        return self


class GetIncidentsInput(_Input):
    fabricante: _Fabricante = None
    modelo: _Modelo = None
    id_dispositivo: _IdDispositivo = None
    estado: Annotated[IncidentState | None, Field(description="Estado del incidente.")] = None
    severidad: Annotated[Severity | None, Field(description="Severidad del incidente.")] = None
    limit: _LimitField = None
    group_by: Annotated[IncidentGroup | None, Field(description="Contar incidentes por este campo.")] = None

    @model_validator(mode="after")
    def _consistency(self) -> GetIncidentsInput:
        if self.group_by and self.limit is not None:
            raise ValueError("limit no se admite con group_by")
        return self


# --- Esquema para el LLM y mensajes de error ----------------------------------------------------------------

def _simplify(prop: dict[str, Any]) -> dict[str, Any]:
    """Aplana `anyOf: [X, null]` a `X` y quita metadatos que los proveedores de LLM no necesitan."""
    description = prop.get("description")
    if "anyOf" in prop:
        variants = [v for v in prop["anyOf"] if v.get("type") != "null"]
        prop = dict(variants[0]) if variants else {}
        if description:
            prop["description"] = description
    return {k: v for k, v in prop.items() if k not in {"title", "default", "pattern"}}


def tool_parameters_schema(model: type[BaseModel]) -> dict[str, Any]:
    """JSON Schema de parámetros para function calling, derivado del modelo de entrada."""
    raw = model.model_json_schema()
    return {
        "type": "object",
        "properties": {name: _simplify(prop) for name, prop in raw.get("properties", {}).items()},
        "required": raw.get("required", []),
        "additionalProperties": False,
    }


_TYPE_NAMES = {"int_type": "entero", "string_type": "texto", "float_type": "número", "bool_type": "booleano"}


def format_validation_error(exc: ValidationError) -> str:
    """Mensaje en castellano con campo y motivo. No repite los valores recibidos."""
    parts = []
    for err in exc.errors():
        field = ".".join(str(p) for p in err["loc"]) or "parámetros"
        kind, ctx = err["type"], err.get("ctx", {})
        if kind == "extra_forbidden":
            msg = "parámetro desconocido"
        elif kind == "missing":
            msg = "es obligatorio"
        elif kind == "literal_error":
            msg = f"valor no permitido (admitidos: {str(ctx.get('expected')).replace(' or ', ' o ')})"
        elif kind == "string_too_short":
            msg = "no puede estar vacío"
        elif kind == "string_too_long":
            msg = f"supera {ctx.get('max_length')} caracteres"
        elif kind == "string_pattern_mismatch":
            msg = "contiene caracteres no permitidos"
        elif kind in {"greater_than_equal", "less_than_equal"}:
            msg = f"debe ser {'mayor' if kind.startswith('greater') else 'menor'} o igual a {ctx.get('ge', ctx.get('le'))}"
        elif kind in _TYPE_NAMES:
            msg = f"tipo de dato incorrecto (se esperaba {_TYPE_NAMES[kind]})"
        elif kind == "finite_number":
            msg = "debe ser un número finito"
        elif kind == "value_error":
            msg = str(err["msg"]).removeprefix("Value error, ")
        else:
            msg = "valor inválido"
        parts.append(f"{field}: {msg}")
    return "; ".join(parts)


# --- Salida: filas -----------------------------------------------------------------------------------------

class _Out(BaseModel):
    model_config = ConfigDict(extra="forbid")


class DeviceRow(_Out):
    id_dispositivo: int
    fabricante: str
    modelo: str
    tecnologia: str
    numero_serie: str
    ubicacion: str | None
    estado: DeviceState
    fecha_alta: str
    firmware_version: str | None


class DeviceStatusRow(DeviceRow):
    homologacion_resultado: TestResult | None
    homologacion_fecha: str | None
    ultimo_rendimiento_kbps: float | None
    ultimo_rendimiento_fecha: str | None
    incidentes_activos: int


class TotalRow(_Out):
    cantidad: int


class GroupCountRow(_Out):
    grupo: str
    cantidad: int


class FirmwareRow(_Out):
    id_firmware: int
    fabricante: str
    modelo_compatible: str
    version: str
    fecha_lanzamiento: str | None
    notas: str | None
    dispositivos_instalados: int


class HomologationRow(_Out):
    id_prueba: int
    id_dispositivo: int
    numero_serie: str
    fabricante: str
    modelo: str
    firmware_version: str | None
    resultado: TestResult
    fecha_prueba: str
    observaciones: str | None


class HomologationSummaryRow(_Out):
    modelo: str
    resultado: TestResult
    cantidad: int


class ThroughputRow(_Out):
    id_prueba: int
    id_dispositivo: int
    numero_serie: str
    fabricante: str
    modelo: str
    firmware_version: str | None
    rendimiento_kbps: float
    resultado: TestResult
    fecha_prueba: str
    observaciones: str | None


class ThroughputStatRow(_Out):
    grupo: str
    pruebas: int
    promedio_kbps: float
    minimo_kbps: float
    maximo_kbps: float


class IncidentRow(_Out):
    id_incidente: int
    id_dispositivo: int
    numero_serie: str
    modelo: str
    tecnologia: str
    severidad: Severity
    estado: IncidentState
    descripcion: str
    fecha_apertura: str
    fecha_cierre: str | None


# --- Salida: sobre de respuesta ----------------------------------------------------------------------------

class DataSource(_Out):
    tipo: str = "sqlite"
    base: str = "jarvis.sqlite"
    sintetico: bool = True
    nota: str = "Datos operativos simulados; no provienen de los manuales PDF."


class ToolError(_Out):
    tipo: str
    mensaje: str


class ToolSuccess(_Out):
    ok: Literal[True] = True
    tool: str
    filas: int
    datos: Any
    fuente: DataSource = Field(default_factory=DataSource)
    mensaje: str | None = None


class ToolFailure(_Out):
    ok: Literal[False] = False
    tool: str
    error: ToolError
