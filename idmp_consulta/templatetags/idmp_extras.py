# templatetags/idmp_extras.py
from django import template

register = template.Library()

@register.filter
def status_class(value):
    """Retorna clase CSS basada en el estado."""
    if not value:
        return 'default'
    value = str(value).upper()
    if value in ['VIGENTE', 'ACTIVE', 'CURRENT', 'APROBADO']:
        return 'success'
    elif value in ['SUSPENDIDO', 'PENDIENTE', 'EN_TRAMITE']:
        return 'warning'
    elif value in ['CANCELADO', 'VENCIDO', 'RETIRADO', 'RECHAZADO']:
        return 'danger'
    return 'default'

@register.filter
def status_icon(value):
    """Retorna icono basado en el estado."""
    if not value:
        return 'question-sign'
    value = str(value).upper()
    if value in ['VIGENTE', 'ACTIVE', 'CURRENT', 'APROBADO']:
        return 'ok-sign'
    elif value in ['SUSPENDIDO', 'PENDIENTE']:
        return 'time'
    elif value in ['CANCELADO', 'VENCIDO', 'RETIRADO']:
        return 'remove-sign'
    return 'question-sign'

@register.filter
def get_active_ingredient(composicion):
    """Retorna el primer ingrediente activo de la lista."""
    if not composicion:
        return None
    for ing in composicion:
        if ing.get('tipo') == 'PRINCIPIO ACTIVO' or ing.get('es_activo'):
            return ing
    return composicion[0] if composicion else None

@register.filter
def gender_display(value):
    """Muestra género de forma legible."""
    if value == 'MALE':
        return 'Masculino'
    elif value == 'FEMALE':
        return 'Femenino'
    return 'Ambos sexos'