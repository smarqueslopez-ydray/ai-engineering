"""Datos de la empresa que se inyectan en el prompt (contexto CAG).

Las estimaciones de referencia (few-shot) ya no viven aquí: están en la
plantilla app/prompts/estimation/<versión>/examples.j2, versionadas junto al
resto del prompt. Aquí quedan las tarifas, que el loader pasa a system.j2.

Reglas de la empresa (las repite system.j2):
    - Coste de cada tarea = horas x tarifa del perfil (HOURLY_RATES).
    - Testing y QA = 15 % de las horas de desarrollo (frontend, backend, móvil).
    - Gestión del proyecto = 10 % del total de horas.
    - Horas redondeadas a múltiplos de 5.

Attributes:
    HOURLY_RATES: Tarifa por hora (en EUR) de cada perfil.
"""

HOURLY_RATES: dict[str, int] = {
    "PM": 50,
    "UX/UI": 45,
    "Frontend": 50,
    "Backend": 55,
    "Móvil": 55,
    "QA": 40,
    "DevOps": 60,
}
