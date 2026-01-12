"""Catálogos y mapeos para la API BDNS."""

# Tipos de Beneficiario (API IDs)
TIPOS_BENEFICIARIO = {
    "persona_fisica": 1,      # PERSONAS FÍSICAS QUE NO DESARROLLAN ACTIVIDAD ECONÓMICA
    "persona_juridica": 2,    # PERSONAS JURÍDICAS QUE NO DESARROLLAN ACTIVIDAD ECONÓMICA
    "pyme": 3,                # PYME Y PERSONAS FÍSICAS QUE DESARROLLAN ACTIVIDAD ECONÓMICA (incluye autónomos)
    "gran_empresa": 4,        # GRAN EMPRESA
    "sin_especificar": 5      # SIN INFORMACIÓN ESPECÍFICA
}

# Alias para facilitar búsqueda
ALIAS_BENEFICIARIO = {
    "autonomo": "pyme",
    "autonomos": "pyme",
    "autónomo": "pyme",
    "autónomos": "pyme",
}

# Tipos de Administración
TIPOS_ADMINISTRACION = {
    "estatal": "C",      # Administración del Estado
    "autonomica": "A",   # Comunidad Autónoma
    "local": "L",        # Entidad Local
    "otros": "O"         # Otros órganos
}

def get_tipo_beneficiario_id(tipo: str) -> int | None:
    """Obtiene el ID de tipo de beneficiario a partir del nombre."""
    tipo_lower = tipo.lower()

    # Primero verificar alias
    if tipo_lower in ALIAS_BENEFICIARIO:
        tipo_lower = ALIAS_BENEFICIARIO[tipo_lower]

    return TIPOS_BENEFICIARIO.get(tipo_lower)

def get_tipo_administracion_codigo(tipo: str) -> str | None:
    """Obtiene el código de tipo de administración."""
    return TIPOS_ADMINISTRACION.get(tipo.lower())
