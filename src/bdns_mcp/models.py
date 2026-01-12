"""Modelos de datos para las respuestas de la API BDNS."""

from datetime import date
from typing import Optional
from pydantic import BaseModel, Field


class ResultadoBusqueda(BaseModel):
    """Modelo para un resultado de búsqueda de convocatoria."""
    codigo_bdns: str
    titulo: str
    organo: str
    comunidad: Optional[str] = None
    fecha_publicacion: Optional[str] = None
    url_detalle: str


class RespuestaBusqueda(BaseModel):
    """Modelo para la respuesta de búsqueda de ayudas."""
    total: int
    resultados: list[ResultadoBusqueda]


class OrganoConvocante(BaseModel):
    """Modelo para el órgano convocante."""
    nivel1: Optional[str] = None
    nivel2: Optional[str] = None
    nivel3: Optional[str] = None


class PlazoConvocatoria(BaseModel):
    """Modelo para el plazo de presentación."""
    abierto: bool
    fecha_inicio: Optional[str] = None
    fecha_fin: Optional[str] = None
    texto_inicio: Optional[str] = None
    texto_fin: Optional[str] = None


class BasesReguladoras(BaseModel):
    """Modelo para bases reguladoras."""
    titulo: Optional[str] = None
    url: Optional[str] = None


class DocumentoConvocatoria(BaseModel):
    """Modelo para un documento adjunto."""
    id: int
    nombre: str
    descripcion: Optional[str] = None
    fecha: Optional[str] = None


class DetalleConvocatoria(BaseModel):
    """Modelo para el detalle completo de una convocatoria."""
    codigo_bdns: str
    titulo: str
    titulo_cooficial: Optional[str] = None
    organo: OrganoConvocante
    presupuesto_total: Optional[float] = None
    tipos_beneficiario: list[str] = Field(default_factory=list)
    regiones: list[str] = Field(default_factory=list)
    finalidad: Optional[str] = None
    plazo: Optional[PlazoConvocatoria] = None
    bases_reguladoras: Optional[BasesReguladoras] = None
    documentos: list[DocumentoConvocatoria] = Field(default_factory=list)
    url_sede_electronica: Optional[str] = None
    url_portal: str


class Region(BaseModel):
    """Modelo para una región."""
    id: int
    descripcion: str
    children: list['Region'] = Field(default_factory=list)


class TipoBeneficiario(BaseModel):
    """Modelo para tipo de beneficiario."""
    id: int
    descripcion: str
