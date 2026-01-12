# MCP Server: Buscador de Ayudas y Subvenciones (BDNS)

## Objetivo
Crear un servidor MCP en Python que permita buscar ayudas y subvenciones públicas españolas usando la API del Sistema Nacional de Publicidad de Subvenciones (BDNS).

## API Base
- **URL Base**: `https://www.infosubvenciones.es/bdnstrans/api`
- **Autenticación**: No requiere (API pública)
- **Formato**: JSON
- **Encoding**: UTF-8 (puede requerir decodificación especial)

---

## HERRAMIENTAS MCP A IMPLEMENTAR

### 1. `buscar_ayudas`
Busca convocatorias de ayudas con filtros.

**Parámetros:**
- `texto` (str, opcional): Texto a buscar en el título
- `tipo_busqueda` (int, opcional): 0=frase exacta, 1=todas las palabras, 2=alguna palabra. Default: 2
- `comunidad` (str, opcional): Nombre de comunidad autónoma (ej: "ARAGÓN", "CATALUÑA")
- `tipo_beneficiario` (str, opcional): "autonomo", "pyme", "persona_fisica", "gran_empresa", "todos"
- `tipo_administracion` (str, opcional): "estatal", "autonomica", "local", "otros"
- `fecha_desde` (str, opcional): Fecha inicio formato DD/MM/YYYY
- `fecha_hasta` (str, opcional): Fecha fin formato DD/MM/YYYY
- `solo_abiertas` (bool, opcional): Solo mostrar convocatorias con plazo abierto. Default: false
- `max_resultados` (int, opcional): Máximo resultados. Default: 10, Max: 50

**Endpoint API:** `GET /convocatorias/busqueda`

**Parámetros API:**
```
?vpd=GE
&page=0
&pageSize={max_resultados}
&descripcion={texto}
&descripcionTipoBusqueda={tipo_busqueda}
&tipoAdministracion={C|A|L|O}
&regiones[]={id_region}
&tiposBeneficiario[]={id_tipo}
&fechaDesde={fecha}
&fechaHasta={fecha}
```

**Respuesta a devolver:**
```json
{
  "total": 1234,
  "resultados": [
    {
      "codigo_bdns": "789012",
      "titulo": "Ayudas para...",
      "organo": "MINISTERIO DE...",
      "comunidad": "ARAGÓN",
      "fecha_publicacion": "2025-01-10",
      "url_detalle": "https://www.infosubvenciones.es/bdnstrans/GE/es/convocatoria/789012"
    }
  ]
}
```

---

### 2. `detalle_ayuda`
Obtiene información completa de una convocatoria.

**Parámetros:**
- `codigo_bdns` (str, requerido): Código BDNS de la convocatoria

**Endpoint API:** `GET /convocatorias?numConv={codigo}&vpd=GE`

**Respuesta a devolver:**
```json
{
  "codigo_bdns": "789012",
  "titulo": "Ayudas para...",
  "titulo_cooficial": null,
  "organo": {
    "nivel1": "ARAGÓN",
    "nivel2": "DEPARTAMENTO DE...",
    "nivel3": null
  },
  "presupuesto_total": 500000.00,
  "tipos_beneficiario": ["PYME", "AUTÓNOMOS"],
  "regiones": ["ES24 - ARAGÓN"],
  "finalidad": "INDUSTRIA Y ENERGÍA",
  "plazo": {
    "abierto": true,
    "fecha_inicio": "2025-01-01",
    "fecha_fin": "2025-03-31",
    "texto_inicio": null,
    "texto_fin": null
  },
  "bases_reguladoras": {
    "titulo": "Orden de...",
    "url": "https://..."
  },
  "documentos": [
    {
      "id": 123456,
      "nombre": "Convocatoria.pdf",
      "descripcion": "Texto completo",
      "fecha": "2025-01-01"
    }
  ],
  "url_sede_electronica": "https://...",
  "url_portal": "https://www.infosubvenciones.es/bdnstrans/GE/es/convocatoria/789012"
}
```

---

### 3. `ultimas_ayudas`
Lista las últimas convocatorias publicadas.

**Parámetros:**
- `comunidad` (str, opcional): Filtrar por comunidad autónoma
- `max_resultados` (int, opcional): Máximo resultados. Default: 10, Max: 20

**Endpoint API:** `GET /convocatorias/ultimas?vpd=GE&pageSize={n}`

---

### 4. `listar_regiones`
Devuelve el catálogo de regiones disponibles.

**Parámetros:** Ninguno

**Endpoint API:** `GET /regiones?vpd=GE`

**Uso:** Para que el usuario sepa qué regiones puede filtrar y obtener sus IDs.

---

### 5. `listar_tipos_beneficiario`
Devuelve los tipos de beneficiario disponibles.

**Parámetros:** Ninguno

**Endpoint API:** `GET /beneficiarios?vpd=GE`

---

## CATÁLOGOS Y MAPEOS

### Tipos de Beneficiario (API IDs)
```python
TIPOS_BENEFICIARIO = {
    "persona_fisica": 1,      # PERSONAS FÍSICAS QUE NO DESARROLLAN ACTIVIDAD ECONÓMICA
    "persona_juridica": 2,    # PERSONAS JURÍDICAS QUE NO DESARROLLAN ACTIVIDAD ECONÓMICA
    "pyme": 3,                # PYME Y PERSONAS FÍSICAS QUE DESARROLLAN ACTIVIDAD ECONÓMICA (incluye autónomos)
    "gran_empresa": 4,        # GRAN EMPRESA
    "sin_especificar": 5      # SIN INFORMACIÓN ESPECÍFICA
}
```

### Tipos de Administración
```python
TIPOS_ADMINISTRACION = {
    "estatal": "C",      # Administración del Estado
    "autonomica": "A",   # Comunidad Autónoma
    "local": "L",        # Entidad Local
    "otros": "O"         # Otros órganos
}
```

### Regiones principales (IDs a cachear o consultar)
El endpoint `/regiones?vpd=GE` devuelve un árbol con estructura:
```json
{
  "id": 3,
  "descripcion": "ES11 - GALICIA",
  "children": [
    {"id": 4, "descripcion": "ES111 - A Coruña", "children": []},
    {"id": 5, "descripcion": "ES112 - Lugo", "children": []}
  ]
}
```

Para simplificar, se puede:
1. Cachear el catálogo al inicio
2. Permitir búsqueda por nombre parcial (ej: "ARAGÓN" → buscar en descripciones)

---

## CONSIDERACIONES TÉCNICAS

### Encoding
La API puede devolver caracteres mal codificados. Usar:
```python
response.encoding = 'utf-8'
# o probar con response.content.decode('utf-8', errors='replace')
```

### Rate Limiting
- No documentado oficialmente
- Recomendación: máximo 1 request/segundo
- Implementar retry con backoff exponencial

### Paginación
```python
# Respuesta incluye:
{
  "totalElements": 604848,
  "totalPages": 12097,
  "pageable": {
    "pageNumber": 0,
    "pageSize": 50
  }
}
```

### Filtro de convocatorias abiertas
La API no tiene filtro directo. Se debe:
1. Obtener resultados
2. Filtrar en cliente donde `abierto == true` O `fechaFinSolicitud >= hoy`

---

## ESTRUCTURA DEL PROYECTO

```
bdns-mcp/
├── pyproject.toml
├── README.md
├── src/
│   └── bdns_mcp/
│       ├── __init__.py
│       ├── server.py          # MCP server principal
│       ├── api_client.py      # Cliente HTTP para BDNS
│       ├── models.py          # Dataclasses para respuestas
│       └── catalogos.py       # Mapeos y catálogos
└── tests/
    └── test_api.py
```

### Dependencias
```toml
[project]
name = "bdns-mcp"
version = "0.1.0"
dependencies = [
    "mcp>=1.0.0",
    "httpx>=0.27.0",
    "pydantic>=2.0.0"
]
```

---

## EJEMPLO DE USO ESPERADO

```
Usuario: ¿Qué ayudas hay para autónomos en Aragón?

Claude: [usa buscar_ayudas(tipo_beneficiario="pyme", comunidad="ARAGÓN")]

Encontré 23 ayudas disponibles para autónomos en Aragón:

1. **Ayudas para digitalización de pymes** (BDNS 789012)
   - Presupuesto: 500.000€
   - Plazo: Abierto hasta 31/03/2025

2. **Subvenciones para eficiencia energética** (BDNS 789013)
   - Presupuesto: 2.000.000€
   - Plazo: Abierto hasta 15/02/2025

¿Quieres ver el detalle de alguna?
```

---

## NOTAS ADICIONALES

1. **vpd=GE**: Siempre usar este parámetro (portal General de España)

2. **Fechas**: Formato español `DD/MM/YYYY` en la API

3. **Arrays en query**: Para múltiples valores usar `regiones[]=3&regiones[]=4`

4. **Documentos**: El endpoint `/convocatorias/documentos?idDocumento=X` devuelve el PDF binario

5. **Testing**: El dominio `www.infosubvenciones.es` es accesible públicamente, se puede testear directamente

---

## ESPECIFICACIÓN OPENAPI COMPLETA

El archivo OpenAPI completo está disponible en:
`https://www.infosubvenciones.es/bdnstrans/doc/swagger`

La especificación incluye todos los endpoints, parámetros y esquemas de respuesta detallados.
