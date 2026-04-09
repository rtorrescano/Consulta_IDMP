from django import template
import locale

register = template.Library()

@register.filter
def intcomma(value):
    """
    Convierte un número a formato con separadores de miles.
    Ejemplo: 1000000 → 1,000,000
    """
    try:
        return "{:,}".format(int(value))
    except (ValueError, TypeError):
        return value