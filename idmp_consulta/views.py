from django.shortcuts import render, redirect
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.core.paginator import Paginator
from django.contrib import messages
from .models import IDMPManager
import logging

def home(request):
    """Vista inicial con formulario de búsqueda."""
    return render(request, 'idmp_consulta/buscar.html')


@require_http_methods(["GET", "POST"])
def buscar_medicamentos(request):
    """
    Vista de búsqueda de medicamentos con múltiples criterios.
    """
    context = {
        'titulo': 'Consulta de Medicamentos - COFEPRIS IDMP',
        'resultados': [],
        'total_resultados': 0,
    }
    
    if request.method == 'POST' or request.GET.get('q'):
        termino = request.POST.get('termino', '') or request.GET.get('q', '')
        sustancia = request.POST.get('sustancia', '')
        organizacion = request.POST.get('organizacion', '')
        registro = request.POST.get('registro', '')
        
        try:
            resultados = IDMPManager.buscar_medicamentos(
                termino=termino,
                sustancia=sustancia,
                organizacion=organizacion,
                registro_cofepris=registro
            )
            
            context.update({
                'resultados': resultados,
                'total_resultados': len(resultados),
                'termino_busqueda': termino or sustancia or organizacion or registro,
                'filtros_aplicados': {
                    'termino': termino,
                    'sustancia': sustancia,
                    'organizacion': organizacion,
                    'registro': registro,
                }
            })
            
            if not resultados:
                messages.info(request, 'No se encontraron medicamentos con los criterios especificados.')
                
        except Exception as e:
            logger.error(f"Error en búsqueda: {str(e)}")
            messages.error(request, 'Ocurrió un error al realizar la búsqueda. Por favor intente nuevamente.')
    
    return render(request, 'idmp_consulta/resultado.html', context)




logger = logging.getLogger(__name__)

def detalle_medicamento(request, mp_id):
    """
    Vista detallada de un medicamento específico.
    """
    # DEBUG: Verificar qué llega
    logger.info(f"🔍 Solicitando detalle para mp_id: {mp_id}")
    
    try:
        # Verificar que IDMPManager esté disponible
        medicamento = IDMPManager.obtener_medicamento_completo(mp_id)
        logger.info(f"📦 Medicamento obtenido: {medicamento}")
        
        if not medicamento:
            messages.error(request, 'Medicamento no encontrado.')
            return redirect('buscar')
        
        # Obtener datos relacionados con manejo individual de errores
        composicion = IDMPManager.obtener_composicion_completa(mp_id) or []
        empaques = IDMPManager.obtener_empaques(mp_id) or []
        historial = IDMPManager.obtener_historial_cambios(mp_id) or []
        
        # DEBUG: Verificar datos
        logger.info(f"🧪 Composición: {len(composicion)} items")
        logger.info(f"📦 Empaques: {len(empaques)} items")
        logger.info(f"📜 Historial: {len(historial)} items")
        
        context = {
            'titulo': f"{medicamento.get('nombre_marca', 'Medicamento')} - Detalle IDMP",
            'medicamento': medicamento,
            'composicion': composicion,
            'empaques': empaques,
            'historial': historial,
            'total_ingredientes': len(composicion) if composicion else 0,
            'total_empaques': len(empaques) if empaques else 0,
        }
        
        return render(request, 'idmp_consulta/detalle_medicamento.html', context)
        
    except Exception as e:
        logger.exception(f"❌ Error al cargar detalle {mp_id}: {str(e)}")
        messages.error(request, f'Error al cargar la información: {str(e)}')
        return redirect('buscar')

def api_busqueda(request):
    """
    API endpoint para búsqueda AJAX.
    """
    termino = request.GET.get('q', '')
    limit = min(int(request.GET.get('limit', 10)), 50)
    
    try:
        resultados = IDMPManager.buscar_medicamentos(termino=termino)[:limit]
        return JsonResponse({
            'success': True,
            'count': len(resultados),
            'results': resultados
        })
    except Exception as e:
        logger.error(f"Error en API búsqueda: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


def api_autocomplete_sustancias(request):
    """
    Autocompletado para campo de sustancias.
    """
    termino = request.GET.get('q', '')
    
    query = """
        SELECT DISTINCT preferred_name as sustancia, unii, cas_number
        FROM idmp_iso11238.substance
        WHERE preferred_name ILIKE %s AND status = 'ACTIVE'
        ORDER BY preferred_name
        LIMIT 10
    """
    
    from django.db import connection
    with connection.cursor() as cursor:
        cursor.execute(query, [f'%{termino}%'])
        columns = [col[0] for col in cursor.description]
        resultados = [dict(zip(columns, row)) for row in cursor.fetchall()]
    
    return JsonResponse({
        'suggestions': resultados
    })


def api_autocomplete_organizaciones(request):
    """
    Autocompletado para campo de organizaciones.
    """
    termino = request.GET.get('q', '')
    
    query = """
        SELECT DISTINCT organization_name as organizacion, orgid, country_code
        FROM idmp_iso11239.organization
        WHERE organization_name ILIKE %s AND status = 'ACTIVE'
        ORDER BY organization_name
        LIMIT 10
    """
    
    from django.db import connection
    with connection.cursor() as cursor:
        cursor.execute(query, [f'%{termino}%'])
        columns = [col[0] for col in cursor.description]
        resultados = [dict(zip(columns, row)) for row in cursor.fetchall()]
    
    return JsonResponse({
        'suggestions': resultados
    })