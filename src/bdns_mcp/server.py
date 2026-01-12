"""Servidor MCP para buscar ayudas y subvenciones del BDNS."""

import asyncio
import json
from typing import Any
from mcp.server import Server
from mcp.types import Tool, TextContent
from mcp.server.stdio import stdio_server

from .api_client import BDNSClient


# Crear instancia del servidor MCP
app = Server("bdns-mcp")

# Cliente global de la API
client: BDNSClient | None = None


def format_resultado(resultado: dict) -> str:
    """Formatea un resultado de búsqueda para mostrar al usuario."""
    return f"""**{resultado['titulo']}**
- Código BDNS: {resultado['codigo_bdns']}
- Órgano: {resultado['organo']}
- Comunidad: {resultado.get('comunidad', 'N/A')}
- Fecha publicación: {resultado.get('fecha_publicacion', 'N/A')}
- Ver más: {resultado['url_detalle']}
"""


def format_detalle(detalle: dict) -> str:
    """Formatea el detalle de una convocatoria."""
    partes = [
        f"# {detalle['titulo']}",
        f"\n**Código BDNS:** {detalle['codigo_bdns']}",
    ]

    if detalle.get('titulo_cooficial'):
        partes.append(f"**Título cooficial:** {detalle['titulo_cooficial']}")

    # Órgano
    organo = detalle.get('organo', {})
    organo_texto = ' > '.join(filter(None, [
        organo.get('nivel1'),
        organo.get('nivel2'),
        organo.get('nivel3')
    ]))
    if organo_texto:
        partes.append(f"\n**Órgano convocante:** {organo_texto}")

    # Presupuesto
    if detalle.get('presupuesto_total'):
        presupuesto_formateado = f"{detalle['presupuesto_total']:,.2f}€".replace(',', '.')
        partes.append(f"**Presupuesto total:** {presupuesto_formateado}")

    # Beneficiarios
    if detalle.get('tipos_beneficiario'):
        partes.append(f"**Tipos de beneficiario:** {', '.join(detalle['tipos_beneficiario'])}")

    # Regiones
    if detalle.get('regiones'):
        partes.append(f"**Regiones:** {', '.join(detalle['regiones'])}")

    # Finalidad
    if detalle.get('finalidad'):
        partes.append(f"**Finalidad:** {detalle['finalidad']}")

    # Plazo
    if detalle.get('plazo'):
        plazo = detalle['plazo']
        estado = "✅ ABIERTO" if plazo.get('abierto') else "❌ CERRADO"
        partes.append(f"\n**Estado del plazo:** {estado}")

        if plazo.get('fecha_inicio'):
            partes.append(f"**Inicio:** {plazo['fecha_inicio']}")
        elif plazo.get('texto_inicio'):
            partes.append(f"**Inicio:** {plazo['texto_inicio']}")

        if plazo.get('fecha_fin'):
            partes.append(f"**Fin:** {plazo['fecha_fin']}")
        elif plazo.get('texto_fin'):
            partes.append(f"**Fin:** {plazo['texto_fin']}")

    # Bases reguladoras
    if detalle.get('bases_reguladoras'):
        bases = detalle['bases_reguladoras']
        if bases.get('titulo'):
            partes.append(f"\n**Bases reguladoras:** {bases['titulo']}")
        if bases.get('url'):
            partes.append(f"URL: {bases['url']}")

    # Documentos
    if detalle.get('documentos'):
        partes.append(f"\n**Documentos adjuntos:** ({len(detalle['documentos'])})")
        for doc in detalle['documentos'][:5]:  # Limitar a 5 primeros
            partes.append(f"  - {doc['nombre']}")
            if doc.get('descripcion'):
                partes.append(f"    {doc['descripcion']}")

    # URLs
    if detalle.get('url_sede_electronica'):
        partes.append(f"\n**Sede electrónica:** {detalle['url_sede_electronica']}")

    partes.append(f"**Portal BDNS:** {detalle['url_portal']}")

    return '\n'.join(partes)


@app.list_tools()
async def list_tools() -> list[Tool]:
    """Lista las herramientas disponibles."""
    return [
        Tool(
            name="buscar_ayudas",
            description="Busca convocatorias de ayudas y subvenciones con filtros",
            inputSchema={
                "type": "object",
                "properties": {
                    "texto": {
                        "type": "string",
                        "description": "Texto a buscar en el título de la convocatoria",
                    },
                    "tipo_busqueda": {
                        "type": "integer",
                        "description": "Tipo de búsqueda: 0=frase exacta, 1=todas las palabras, 2=alguna palabra",
                        "default": 2,
                    },
                    "comunidad": {
                        "type": "string",
                        "description": "Nombre de la comunidad autónoma (ej: ARAGÓN, CATALUÑA)",
                    },
                    "tipo_beneficiario": {
                        "type": "string",
                        "description": "Tipo de beneficiario",
                        "enum": ["persona_fisica", "persona_juridica", "pyme", "autonomo", "gran_empresa", "sin_especificar"],
                    },
                    "tipo_administracion": {
                        "type": "string",
                        "description": "Tipo de administración convocante",
                        "enum": ["estatal", "autonomica", "local", "otros"],
                    },
                    "fecha_publicacion_desde": {
                        "type": "string",
                        "description": "Fecha de publicación desde (formato DD/MM/YYYY). Filtra convocatorias publicadas a partir de esta fecha",
                    },
                    "fecha_publicacion_hasta": {
                        "type": "string",
                        "description": "Fecha de publicación hasta (formato DD/MM/YYYY). Filtra convocatorias publicadas hasta esta fecha",
                    },
                    "max_resultados": {
                        "type": "integer",
                        "description": "Máximo número de resultados (max: 50)",
                        "default": 10,
                    },
                },
            },
        ),
        Tool(
            name="detalle_ayuda",
            description="Obtiene información completa de una convocatoria específica",
            inputSchema={
                "type": "object",
                "properties": {
                    "codigo_bdns": {
                        "type": "string",
                        "description": "Código BDNS de la convocatoria",
                    },
                },
                "required": ["codigo_bdns"],
            },
        ),
        Tool(
            name="ultimas_ayudas",
            description="Lista las últimas convocatorias publicadas",
            inputSchema={
                "type": "object",
                "properties": {
                    "max_resultados": {
                        "type": "integer",
                        "description": "Máximo número de resultados (max: 20)",
                        "default": 10,
                    },
                },
            },
        ),
        Tool(
            name="listar_regiones",
            description="Devuelve el catálogo de regiones/comunidades autónomas disponibles",
            inputSchema={
                "type": "object",
                "properties": {},
            },
        ),
        Tool(
            name="listar_tipos_beneficiario",
            description="Devuelve los tipos de beneficiario disponibles",
            inputSchema={
                "type": "object",
                "properties": {},
            },
        ),
    ]


@app.call_tool()
async def call_tool(name: str, arguments: Any) -> list[TextContent]:
    """Ejecuta una herramienta."""
    global client

    if not client:
        client = BDNSClient()

    try:
        if name == "buscar_ayudas":
            resultado = await client.buscar_ayudas(
                texto=arguments.get("texto"),
                tipo_busqueda=arguments.get("tipo_busqueda", 2),
                comunidad=arguments.get("comunidad"),
                tipo_beneficiario=arguments.get("tipo_beneficiario"),
                tipo_administracion=arguments.get("tipo_administracion"),
                fecha_publicacion_desde=arguments.get("fecha_publicacion_desde"),
                fecha_publicacion_hasta=arguments.get("fecha_publicacion_hasta"),
                max_resultados=arguments.get("max_resultados", 10),
            )

            # Formatear respuesta
            if resultado.resultados:
                texto = f"Se encontraron {resultado.total} ayudas. Mostrando {len(resultado.resultados)} resultados:\n\n"
                for r in resultado.resultados:
                    texto += format_resultado(r.model_dump()) + "\n"
            else:
                texto = "No se encontraron ayudas con los criterios especificados."

            return [TextContent(type="text", text=texto)]

        elif name == "detalle_ayuda":
            codigo = arguments["codigo_bdns"]
            detalle = await client.detalle_ayuda(codigo)
            texto = format_detalle(detalle.model_dump())
            return [TextContent(type="text", text=texto)]

        elif name == "ultimas_ayudas":
            resultado = await client.ultimas_ayudas(
                max_resultados=arguments.get("max_resultados", 10),
            )

            if resultado.resultados:
                texto = f"Últimas {len(resultado.resultados)} convocatorias publicadas:\n\n"
                for r in resultado.resultados:
                    texto += format_resultado(r.model_dump()) + "\n"
            else:
                texto = "No se encontraron convocatorias."

            return [TextContent(type="text", text=texto)]

        elif name == "listar_regiones":
            regiones = await client.listar_regiones()

            def formatear_arbol(regiones_lista, nivel=0):
                texto = ""
                for r in regiones_lista:
                    indent = "  " * nivel
                    texto += f"{indent}- {r.descripcion} (ID: {r.id})\n"
                    if r.children:
                        texto += formatear_arbol(r.children, nivel + 1)
                return texto

            texto = "Regiones disponibles:\n\n" + formatear_arbol(regiones)
            return [TextContent(type="text", text=texto)]

        elif name == "listar_tipos_beneficiario":
            tipos = await client.listar_tipos_beneficiario()
            texto = "Tipos de beneficiario disponibles:\n\n"
            for t in tipos:
                texto += f"- {t.descripcion} (ID: {t.id})\n"
            return [TextContent(type="text", text=texto)]

        else:
            return [TextContent(type="text", text=f"Herramienta desconocida: {name}")]

    except Exception as e:
        return [TextContent(type="text", text=f"Error: {str(e)}")]


async def main():
    """Punto de entrada principal del servidor."""
    async with stdio_server() as (read_stream, write_stream):
        await app.run(read_stream, write_stream, app.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(main())
