"""Cliente HTTP para la API BDNS."""

import asyncio
from datetime import datetime
from typing import Optional
import httpx
from .models import (
    RespuestaBusqueda,
    ResultadoBusqueda,
    DetalleConvocatoria,
    OrganoConvocante,
    PlazoConvocatoria,
    BasesReguladoras,
    DocumentoConvocatoria,
    Region,
    TipoBeneficiario,
)
from .catalogos import get_tipo_beneficiario_id, get_tipo_administracion_codigo


class BDNSClient:
    """Cliente para interactuar con la API del BDNS."""

    BASE_URL = "https://www.infosubvenciones.es/bdnstrans/api"
    VPD = "GE"  # Portal General de España

    def __init__(self):
        self.client = httpx.AsyncClient(timeout=30.0)
        self._last_request_time = 0
        self._min_request_interval = 1.0  # Rate limit: 1 request/segundo
        self._regiones_cache: Optional[list[Region]] = None

    async def _wait_rate_limit(self):
        """Espera el tiempo necesario para respetar el rate limit."""
        current_time = asyncio.get_event_loop().time()
        time_since_last = current_time - self._last_request_time
        if time_since_last < self._min_request_interval:
            await asyncio.sleep(self._min_request_interval - time_since_last)
        self._last_request_time = asyncio.get_event_loop().time()

    async def _request(
        self, method: str, endpoint: str, params: Optional[dict] = None, retries: int = 3
    ) -> dict:
        """Realiza una petición HTTP con retry y manejo de encoding."""
        await self._wait_rate_limit()

        for attempt in range(retries):
            try:
                response = await self.client.request(method, f"{self.BASE_URL}{endpoint}", params=params)
                response.raise_for_status()

                # Manejo especial de encoding UTF-8
                response.encoding = "utf-8"
                return response.json()

            except httpx.HTTPStatusError as e:
                if attempt == retries - 1:
                    raise
                # Backoff exponencial
                await asyncio.sleep(2**attempt)

            except Exception as e:
                if attempt == retries - 1:
                    raise
                await asyncio.sleep(2**attempt)

        raise Exception("Max retries exceeded")

    async def _buscar_region_por_nombre(self, nombre: str) -> Optional[int]:
        """Busca el ID de una región por su nombre (parcial)."""
        if not self._regiones_cache:
            regiones_data = await self._request("GET", "/regiones", params={"vpd": self.VPD})
            self._regiones_cache = [Region(**r) for r in regiones_data]

        nombre_upper = nombre.upper()

        def buscar_en_arbol(regiones: list[Region]) -> Optional[int]:
            for region in regiones:
                if nombre_upper in region.descripcion.upper():
                    return region.id
                if region.children:
                    resultado = buscar_en_arbol(region.children)
                    if resultado:
                        return resultado
            return None

        return buscar_en_arbol(self._regiones_cache)

    async def buscar_ayudas(
        self,
        texto: Optional[str] = None,
        tipo_busqueda: int = 2,
        comunidad: Optional[str] = None,
        tipo_beneficiario: Optional[str] = None,
        tipo_administracion: Optional[str] = None,
        fecha_publicacion_desde: Optional[str] = None,
        fecha_publicacion_hasta: Optional[str] = None,
        max_resultados: int = 10,
    ) -> RespuestaBusqueda:
        """Busca convocatorias de ayudas con filtros."""
        params = {
            "vpd": self.VPD,
            "page": 0,
            "pageSize": min(max_resultados, 50),
        }

        if texto:
            params["descripcion"] = texto
            params["descripcionTipoBusqueda"] = tipo_busqueda

        if tipo_administracion:
            codigo = get_tipo_administracion_codigo(tipo_administracion)
            if codigo:
                params["tipoAdministracion"] = codigo

        if comunidad:
            region_id = await self._buscar_region_por_nombre(comunidad)
            if region_id:
                params["regiones[]"] = region_id

        if tipo_beneficiario:
            beneficiario_id = get_tipo_beneficiario_id(tipo_beneficiario)
            if beneficiario_id:
                params["tiposBeneficiario[]"] = beneficiario_id

        if fecha_publicacion_desde:
            params["fechaDesde"] = fecha_publicacion_desde

        if fecha_publicacion_hasta:
            params["fechaHasta"] = fecha_publicacion_hasta

        data = await self._request("GET", "/convocatorias/busqueda", params=params)

        # Procesar resultados
        resultados = []
        for item in data.get("content", []):
            # Extraer información básica
            codigo = item.get("numeroConvocatoria", "")
            titulo = item.get("descripcion", "")

            # Extraer órgano (nivel más específico disponible)
            organo = item.get("nivel3") or item.get("nivel2") or item.get("nivel1") or ""

            # Extraer región principal
            comunidad = item.get("nivel2") if item.get("nivel1") == "AUTONOMICA" else None

            # Fecha de publicación
            fecha_pub = item.get("fechaRecepcion")

            # URL de detalle
            url_detalle = f"https://www.infosubvenciones.es/bdnstrans/GE/es/convocatoria/{codigo}"

            resultados.append(
                ResultadoBusqueda(
                    codigo_bdns=codigo,
                    titulo=titulo,
                    organo=organo,
                    comunidad=comunidad,
                    fecha_publicacion=fecha_pub,
                    url_detalle=url_detalle,
                )
            )

        return RespuestaBusqueda(total=data.get("totalElements", 0), resultados=resultados)

    async def detalle_ayuda(self, codigo_bdns: str) -> DetalleConvocatoria:
        """Obtiene información completa de una convocatoria."""
        params = {"numConv": codigo_bdns, "vpd": self.VPD}

        data = await self._request("GET", "/convocatorias", params=params)

        # Extraer información
        item = data[0] if isinstance(data, list) and data else data

        # Órgano convocante
        organo = OrganoConvocante(
            nivel1=item.get("organoNivel1", {}).get("descripcion"),
            nivel2=item.get("organoNivel2", {}).get("descripcion"),
            nivel3=item.get("organoNivel3", {}).get("descripcion"),
        )

        # Presupuesto
        presupuesto = item.get("importeTotal")

        # Tipos de beneficiario
        tipos_benef = [t.get("descripcion", "") for t in item.get("tiposBeneficiario", [])]

        # Regiones
        regiones = [r.get("descripcion", "") for r in item.get("regiones", [])]

        # Finalidad
        finalidad = item.get("finalidad", {}).get("descripcion")

        # Plazo
        plazo = None
        if "abierto" in item:
            plazo = PlazoConvocatoria(
                abierto=item.get("abierto", False),
                fecha_inicio=item.get("fechaInicioSolicitud"),
                fecha_fin=item.get("fechaFinSolicitud"),
                texto_inicio=item.get("textoFechaInicioSolicitud"),
                texto_fin=item.get("textoFechaFinSolicitud"),
            )

        # Bases reguladoras
        bases = None
        if item.get("baseReguladora"):
            br = item.get("baseReguladora", {})
            bases = BasesReguladoras(
                titulo=br.get("descripcion"), url=br.get("url")
            )

        # Documentos
        documentos = []
        for doc in item.get("documentos", []):
            documentos.append(
                DocumentoConvocatoria(
                    id=doc.get("id", 0),
                    nombre=doc.get("nombre", ""),
                    descripcion=doc.get("descripcion"),
                    fecha=doc.get("fecha"),
                )
            )

        # URLs
        url_sede = item.get("urlSedeElectronica")
        url_portal = f"https://www.infosubvenciones.es/bdnstrans/GE/es/convocatoria/{codigo_bdns}"

        return DetalleConvocatoria(
            codigo_bdns=codigo_bdns,
            titulo=item.get("descripcion", ""),
            titulo_cooficial=item.get("descripcionOtraLengua"),
            organo=organo,
            presupuesto_total=presupuesto,
            tipos_beneficiario=tipos_benef,
            regiones=regiones,
            finalidad=finalidad,
            plazo=plazo,
            bases_reguladoras=bases,
            documentos=documentos,
            url_sede_electronica=url_sede,
            url_portal=url_portal,
        )

    async def ultimas_ayudas(self, max_resultados: int = 10) -> RespuestaBusqueda:
        """Lista las últimas convocatorias publicadas."""
        params = {
            "vpd": self.VPD,
            "pageSize": min(max_resultados, 20),
        }

        data = await self._request("GET", "/convocatorias/ultimas", params=params)

        # Procesar resultados (similar a buscar_ayudas)
        resultados = []
        for item in data.get("content", []):
            codigo = item.get("numeroConvocatoria", "")
            titulo = item.get("descripcion", "")

            organo = item.get("nivel3") or item.get("nivel2") or item.get("nivel1") or ""

            comunidad_item = item.get("nivel2") if item.get("nivel1") == "AUTONOMICA" else None

            fecha_pub = item.get("fechaRecepcion")
            url_detalle = f"https://www.infosubvenciones.es/bdnstrans/GE/es/convocatoria/{codigo}"

            resultados.append(
                ResultadoBusqueda(
                    codigo_bdns=codigo,
                    titulo=titulo,
                    organo=organo,
                    comunidad=comunidad_item,
                    fecha_publicacion=fecha_pub,
                    url_detalle=url_detalle,
                )
            )

        return RespuestaBusqueda(total=data.get("totalElements", 0), resultados=resultados)

    async def listar_regiones(self) -> list[Region]:
        """Devuelve el catálogo de regiones disponibles."""
        if self._regiones_cache:
            return self._regiones_cache

        data = await self._request("GET", "/regiones", params={"vpd": self.VPD})
        self._regiones_cache = [Region(**r) for r in data]
        return self._regiones_cache

    async def listar_tipos_beneficiario(self) -> list[TipoBeneficiario]:
        """Devuelve los tipos de beneficiario disponibles."""
        data = await self._request("GET", "/beneficiarios", params={"vpd": self.VPD})
        return [TipoBeneficiario(**t) for t in data]

    async def close(self):
        """Cierra el cliente HTTP."""
        await self.client.aclose()
