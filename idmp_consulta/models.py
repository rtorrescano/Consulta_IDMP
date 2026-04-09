from django.db import models, connection
from typing import List, Dict, Optional
import logging

logger = logging.getLogger('idmp_consulta')


class IDMPManager:
    """
    Manager optimizado para consultas IDMP con corrección de joins y tipos de datos.
    Versión enriquecida con toda la información regulatoria requerida.
    """
    
    @staticmethod
    def buscar_medicamentos(
        termino: str = '',
        sustancia: str = '',
        organizacion: str = '',
        registro_cofepris: str = ''
    ) -> List[Dict]:
        """
        Búsqueda optimizada con DISTINCT ON para evitar duplicados por sustancias múltiples.
        """
        query = """
            SELECT DISTINCT ON (mp.mp_id)
                mp.mp_id,
                mp.mpid,
                mpn.full_name as nombre_completo,
                mpn.invented_name_part as nombre_marca,
                mpn.strength_part as concentracion,
                mpn.pharmaceutical_dose_form_part as forma_farmaceutica,
                -- Agregado: sustancia principal (primera activa encontrada)
                (SELECT s.preferred_name 
                 FROM idmp_iso11616.pharmaceutical_ingredient pi2
                 JOIN idmp_iso11238.substance s ON s.sub_id = pi2.sub_id
                 WHERE pi2.php_id = mp.php_id AND pi2.is_active_ingredient = TRUE
                 ORDER BY pi2.sequence_number LIMIT 1) as principio_activo_principal,
                org.organization_name as laboratorio,
                org.country_code as pais_origen,
                ma.ma_number as registro_cofepris,
                ma.validity_period_start as fecha_autorizacion,
                ls.description as tipo_venta,
                auth_status.description as estatus_autorizacion,
                mp.status as estatus_idmp,
                mp.effective_date as fecha_efectiva
            FROM idmp_iso11615.medicinal_product mp
            LEFT JOIN idmp_iso11615.medicinal_product_name mpn 
                ON mpn.mp_id = mp.mp_id AND mpn.is_current = TRUE
            LEFT JOIN idmp_iso11615.marketing_authorisation ma 
                ON ma.mp_id = mp.mp_id
            LEFT JOIN idmp_iso11615.cat_legal_supply_status ls 
                ON ls.supply_status_id = ma.legal_supply_status_id
            LEFT JOIN idmp_iso11615.cat_authorisation_status auth_status 
                ON auth_status.status_id = ma.authorisation_status_id
            LEFT JOIN idmp_iso11239.organization org 
                ON org.org_id = ma.holder_org_id
            WHERE 1=1
        """
        
        params = []
        
        if termino:
            query += """
                AND (
                    mpn.full_name ILIKE %s 
                    OR mpn.invented_name_part ILIKE %s
                    OR mp.mpid ILIKE %s
                    OR EXISTS (
                        SELECT 1 FROM idmp_iso11616.pharmaceutical_ingredient pi
                        JOIN idmp_iso11238.substance s ON s.sub_id = pi.sub_id
                        WHERE pi.php_id = mp.php_id AND s.preferred_name ILIKE %s
                    )
                )
            """
            termino_like = f'%{termino}%'
            params.extend([termino_like, termino_like, termino_like, termino_like])
        
        if sustancia:
            query += """
                AND EXISTS (
                    SELECT 1 FROM idmp_iso11616.pharmaceutical_ingredient pi
                    JOIN idmp_iso11238.substance s ON s.sub_id = pi.sub_id
                    WHERE pi.php_id = mp.php_id AND s.preferred_name ILIKE %s
                )
            """
            params.append(f'%{sustancia}%')
        
        if organizacion:
            query += " AND org.organization_name ILIKE %s"
            params.append(f'%{organizacion}%')
        
        if registro_cofepris:
            query += " AND ma.ma_number ILIKE %s"
            params.append(f'%{registro_cofepris}%')
        
        query += " ORDER BY mp.mp_id, mpn.invented_name_part LIMIT 100"
        
        try:
            with connection.cursor() as cursor:
                cursor.execute(query, params)
                columns = [col[0] for col in cursor.description]
                return [dict(zip(columns, row)) for row in cursor.fetchall()]
        except Exception as e:
            logger.exception(f"Error en buscar_medicamentos: {str(e)}")
            return []
    
    @staticmethod
    def obtener_medicamento_completo(mp_id: str) -> Optional[Dict]:
        """
        Obtiene información del medicamento sin producto cartesiano.
        Separado en queries específicos para evitar duplicados.
        """
        # Query 1: Información básica del medicamento
        query_basico = """
            SELECT 
                mp.mp_id,
                mp.mpid,
                mpn.full_name as nombre_completo,
                mpn.invented_name_part as nombre_marca,
                mpn.scientific_name_part as nombre_cientifico,
                mpn.strength_part as concentracion,
                mpn.pharmaceutical_dose_form_part as forma_farmaceutica,
                mpn.formulation_part as formulacion,
                mpn.language_code as idioma,
                mpn.country_code as pais_nombre,
                php.php_id as id_producto_farmaceutico,
                php.phpid as codigo_producto_farmaceutico,
                php.is_approved as aprobado,
                php.approval_date as fecha_aprobacion,
                org.org_id as id_organizacion,
                org.orgid as codigo_organizacion,
                org.organization_name as laboratorio,
                org.legal_form as forma_legal,
                -- Dirección estructurada completa
                org.address_line_1 as direccion_calle,
                org.address_line_2 as direccion_calle_2,
                org.city as ciudad,
                org.state_province as estado,
                org.postal_code as codigo_postal,
                org.country_code as pais_laboratorio,
                org.phone as telefono,
                org.email as correo,
                org.website as sitio_web,
                ma.ma_id as id_autorizacion,
                ma.ma_number as registro_cofepris,
                ma.validity_period_start as fecha_inicio_vigencia,
                ma.validity_period_end as fecha_fin_vigencia,
                ma.jurisdiction as jurisdiccion,
                ls.code as codigo_tipo_venta,
                ls.description as tipo_venta,
                ls.prescription_requirement as requiere_receta,
                auth_status.code as codigo_estatus_autorizacion,
                auth_status.description as estatus_autorizacion,
                auth_status.is_final as es_final,
                mp.status as estatus_idmp,
                mp.effective_date as fecha_efectiva,
                mp.version_number as version_registro
            FROM idmp_iso11615.medicinal_product mp
            LEFT JOIN idmp_iso11615.medicinal_product_name mpn 
                ON mpn.mp_id = mp.mp_id AND mpn.is_current = TRUE
            LEFT JOIN idmp_iso11616.pharmaceutical_product php 
                ON php.php_id = mp.php_id
            LEFT JOIN idmp_iso11615.marketing_authorisation ma 
                ON ma.mp_id = mp.mp_id
            LEFT JOIN idmp_iso11615.cat_legal_supply_status ls 
                ON ls.supply_status_id = ma.legal_supply_status_id
            LEFT JOIN idmp_iso11615.cat_authorisation_status auth_status 
                ON auth_status.status_id = ma.authorisation_status_id
            LEFT JOIN idmp_iso11239.organization org 
                ON org.org_id = ma.holder_org_id
            WHERE mp.mp_id = %s
            LIMIT 1
        """
        
        try:
            with connection.cursor() as cursor:
                cursor.execute(query_basico, [mp_id])
                row = cursor.fetchone()
                if not row:
                    return None
                
                columns = [col[0] for col in cursor.description]
                resultado = dict(zip(columns, row))
                
                # Agregar listas relacionadas
                resultado['indicaciones'] = IDMPManager._obtener_indicaciones(cursor, mp_id)
                resultado['indicaciones_codificadas'] = IDMPManager._obtener_indicaciones_codificadas(cursor, mp_id)
                resultado['lotes_activos'] = IDMPManager._obtener_lotes_activos(cursor, mp_id)
                resultado['clasificacion_atc'] = IDMPManager._obtener_clasificacion_atc(cursor, mp_id)
                resultado['tipo_medicamento'] = IDMPManager._obtener_tipo_medicamento(cursor, mp_id)
                resultado['vida_util'] = IDMPManager._obtener_vida_util(cursor, mp_id)
                resultado['documentos'] = IDMPManager._obtener_documentos(cursor, mp_id)
                resultado['control_cambios'] = {
                    'historial': IDMPManager.obtener_historial_cambios(mp_id),
                    'version_registro': IDMPManager._obtener_version_registro(cursor, mp_id),
                    'version_catalogos': IDMPManager._obtener_version_catalogos()
                }
                
                return resultado
                
        except Exception as e:
            logger.exception(f"Error en obtener_medicamento_completo: {str(e)}")
            return None
    
    @staticmethod
    def obtener_medicamento_completo_enriquecido(mp_id: str) -> Optional[Dict]:
        """
        Versión completamente enriquecida con toda la información regulatoria.
        Incluye todos los vínculos y entidades relacionadas.
        """
        resultado = IDMPManager.obtener_medicamento_completo(mp_id)
        if not resultado:
            return None
        
        try:
            # Agregar información adicional que requiere nueva conexión
            resultado['empaques_completos'] = IDMPManager.obtener_empaques_completos(mp_id)
            resultado['resumen_empaques'] = IDMPManager.obtener_resumen_empaques(mp_id)
            resultado['composicion_completa'] = IDMPManager.obtener_composicion_completa(mp_id)
            resultado['producto_farmaceutico_detalle'] = IDMPManager.obtener_producto_farmaceutico_detalle(
                resultado.get('id_producto_farmaceutico')
            )
            
            return resultado
            
        except Exception as e:
            logger.exception(f"Error en obtener_medicamento_completo_enriquecido: {str(e)}")
            return resultado  # Retornar lo que se pudo obtener
    
    @staticmethod
    def _obtener_indicaciones(cursor, mp_id: str) -> List[Dict]:
        """Subquery para indicaciones terapéuticas (texto plano)."""
        query = """
            SELECT 
                indication_text as indicacion,
                intended_effect as efecto_previsto,
                disease_status as estado_enfermedad
            FROM idmp_clinical.therapeutic_indication
            WHERE mp_id = %s AND status = 'ACTIVE'
            ORDER BY indication_id
        """
        cursor.execute(query, [mp_id])
        columns = [col[0] for col in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]
    
    @staticmethod
    def _obtener_indicaciones_codificadas(cursor, mp_id: str) -> List[Dict]:
        """
        Obtiene indicaciones con codificación estándar (ICD-10, SNOMED).
        """
        # Verificar si existe la columna extension_attributes
        cursor.execute("""
            SELECT column_name 
            FROM information_schema.columns 
            WHERE table_schema = 'idmp_clinical' 
            AND table_name = 'therapeutic_indication'
            AND column_name = 'extension_attributes'
        """)
        tiene_extension = cursor.fetchone() is not None
        
        if tiene_extension:
            query = """
                SELECT 
                    ti.indication_id,
                    ti.indication_text as indicacion_texto,
                    ti.indication_as_disease_symptom_procedure as codigo_indicacion,
                    ti.disease_status as estado_enfermedad,
                    ti.intended_effect as efecto_previsto,
                    ti.timing_duration as duracion,
                    ti.age_range_low as edad_min,
                    ti.age_range_high as edad_max,
                    ti.gender as genero,
                    COALESCE(ti.extension_attributes->>'icd10_code', '') as codigo_icd10,
                    COALESCE(ti.extension_attributes->>'snomed_code', '') as codigo_snomed,
                    COALESCE(ti.extension_attributes->>'icd10_description', '') as descripcion_icd10
                FROM idmp_clinical.therapeutic_indication ti
                WHERE ti.mp_id = %s 
                AND ti.status = 'ACTIVE'
                ORDER BY ti.indication_id
            """
        else:
            query = """
                SELECT 
                    ti.indication_id,
                    ti.indication_text as indicacion_texto,
                    ti.indication_as_disease_symptom_procedure as codigo_indicacion,
                    ti.disease_status as estado_enfermedad,
                    ti.intended_effect as efecto_previsto,
                    ti.timing_duration as duracion,
                    ti.age_range_low as edad_min,
                    ti.age_range_high as edad_max,
                    ti.gender as genero,
                    '' as codigo_icd10,
                    '' as codigo_snomed,
                    '' as descripcion_icd10
                FROM idmp_clinical.therapeutic_indication ti
                WHERE ti.mp_id = %s 
                AND ti.status = 'ACTIVE'
                ORDER BY ti.indication_id
            """
        
            cursor.execute(query, [mp_id])
            columns = [col[0] for col in cursor.description]
            return [dict(zip(columns, row)) for row in cursor.fetchall()]

    @staticmethod
    def _obtener_lotes_activos(cursor, mp_id: str) -> List[Dict]:
        """Subquery para lotes activos."""
        query = """
            SELECT 
                bi.batch_number as numero_lote,
                bi.expiration_date as fecha_caducidad,
                bi.manufacturing_date as fecha_fabricacion,
                bi.batch_size as tamano_lote
            FROM idmp_manufacturing.batch_identifier bi
            WHERE bi.mp_id = %s
            ORDER BY bi.expiration_date DESC
            LIMIT 10
        """
        cursor.execute(query, [mp_id])
        columns = [col[0] for col in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]
    
    @staticmethod
    def _obtener_clasificacion_atc(cursor, mp_id: str) -> List[Dict]:
        """
        Obtiene clasificación ATC codificada con niveles.
        """
        query = """
            SELECT 
                pc.classification_type as nivel,
                pc.code_value as codigo,
                pc.code_system as sistema,
                pc.code_description as etiqueta,
                pc.effective_date as fecha_efectiva
            FROM idmp_iso11615.product_classification pc
            WHERE pc.mp_id = %s 
              AND pc.code_system = 'ATC'
              AND pc.status = 'ACTIVE'
            ORDER BY pc.classification_type, pc.code_value
        """
        cursor.execute(query, [mp_id])
        columns = [col[0] for col in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]
    
    @staticmethod
    def _obtener_tipo_medicamento(cursor, mp_id: str) -> List[Dict]:
        """
        Obtiene el tipo/clasificación del medicamento (incluyendo ATC y otras).
        """
        query = """
            SELECT 
                pc.code_system as sistema,
                pc.code_value as codigo,
                pc.code_description as descripcion,
                pc.classification_type as tipo_clasificacion,
                pc.effective_date as fecha_efectiva
            FROM idmp_iso11615.product_classification pc
            WHERE pc.mp_id = %s 
              AND pc.status = 'ACTIVE'
            ORDER BY pc.code_system, pc.classification_type
        """
        cursor.execute(query, [mp_id])
        columns = [col[0] for col in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]
    
    @staticmethod
    def _obtener_vida_util(cursor, mp_id: str) -> Optional[Dict]:
        """
        Obtiene información de vida útil y condiciones de almacenamiento.
        """
        query = """
            SELECT 
                sl.shelf_life_id,
                sl.shelf_life_time_period as periodo_vida_util,
                sl.shelf_life_time_period_date as fechas_vida_util,
                sl.storage_temperature_min as temp_min_celsius,
                sl.storage_temperature_max as temp_max_celsius,
                sl.storage_conditions as condiciones_almacenamiento,
                sl.special_precaution_for_storage as precauciones_especiales,
                sl.effective_date as fecha_efectiva,
                sl.status as estatus,
                st.code as tipo_almacenamiento,
                st.description as descripcion_almacenamiento,
                st.temperature_min_celsius as temp_estandar_min,
                st.temperature_max_celsius as temp_estandar_max
            FROM idmp_manufacturing.shelf_life_storage sl
            LEFT JOIN idmp_manufacturing.cat_storage_type st 
                ON sl.storage_type_id = st.storage_type_id
            WHERE sl.parent_id = %s
            AND sl.parent_type = 'MANUFACTURED_ITEM'
            AND sl.status = 'ACTIVE'
            ORDER BY sl.shelf_life_id
            LIMIT 1
        """
        
        cursor.execute(query, [mp_id])
        row = cursor.fetchone()
        if not row:
            return None
        columns = [col[0] for col in cursor.description]
        return dict(zip(columns, row))
    
    @staticmethod
    def _obtener_documentos(cursor, mp_id: str) -> List[Dict]:
        """
        Obtiene documentos regulatorios asociados al medicamento.
        """
        query = """
            SELECT 
                ad.document_id,
                ad.document_identifier as identificador,
                cdt.code as tipo_documento,
                cdt.description as descripcion_tipo,
                cdt.category as categoria_documento,
                ad.document_language as idioma,
                ad.media_type as formato,
                ad.storage_path as ruta_almacenamiento,
                ad.version_number as version,
                ad.effective_date[1] as fecha_documento
            FROM idmp_core.attached_document ad
            JOIN idmp_core.cat_document_type cdt 
                ON ad.document_type_id = cdt.document_type_id
            WHERE ad.parent_id = %s 
              AND ad.parent_type = 'MEDICINAL_PRODUCT'
            ORDER BY cdt.category, cdt.document_type_id
        """
        cursor.execute(query, [mp_id])
        columns = [col[0] for col in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]
    
    @staticmethod
    def _obtener_version_registro(cursor, mp_id: str) -> Optional[Dict]:
        """
        Obtiene versión actual del registro y fechas de autorización.
        """
        query = """
            SELECT 
                mp.version_number as version_registro,
                mp.effective_date as fecha_efectiva_registro,
                mp.status as estatus_idmp,
                ma.authorisation_status_date as fecha_estado_autorizacion,
                ma.date_of_first_authorisation as fecha_primera_autorizacion,
                ma.data_exclusivity_start_date as inicio_exclusividad_datos,
                ma.data_exclusivity_end_date as fin_exclusividad_datos
            FROM idmp_iso11615.medicinal_product mp
            LEFT JOIN idmp_iso11615.marketing_authorisation ma 
                ON ma.mp_id = mp.mp_id
            WHERE mp.mp_id = %s
        """
        cursor.execute(query, [mp_id])
        row = cursor.fetchone()
        if not row:
            return None
        columns = [col[0] for col in cursor.description]
        return dict(zip(columns, row))
    
    @staticmethod
    def _obtener_version_catalogos() -> List[Dict]:
        """
        Obtiene versiones de catálogos maestros activos.
        """
        query = """
            SELECT 
                md.mdid as id_maestro,
                md.data_type as tipo_dato,
                md.code_value as codigo,
                md.code_description as descripcion,
                md.version_number as version,
                md.effective_date as fecha_efectiva,
                md.status as estatus
            FROM idmp_iso11240.master_data md
            WHERE md.status = 'CURRENT'
            ORDER BY md.data_type, md.code_value
        """
        try:
            with connection.cursor() as cursor:
                cursor.execute(query)
                columns = [col[0] for col in cursor.description]
                return [dict(zip(columns, row)) for row in cursor.fetchall()]
        except Exception as e:
            logger.exception(f"Error en _obtener_version_catalogos: {str(e)}")
            return []
    
    @staticmethod
    def obtener_composicion_completa(mp_id: str) -> List[Dict]:
        """
        Obtiene ingredientes sin duplicados, incluyendo identificadores completos.
        """
        query = """
            SELECT 
                pi.ingredient_id,
                s.sub_id,
                s.sub_id_code as codigo_sustancia,
                s.preferred_name as sustancia,
                s.unii,
                s.cas_number,
                s.international_nonproprietary_name as nombre_inn,
                s.substance_class as clasificacion_sustancia,
                CASE 
                    WHEN pi.is_active_ingredient THEN 'PRINCIPIO ACTIVO' 
                    ELSE 'EXCIPIENTE' 
                END as tipo,
                ir.description as rol,
                COALESCE(
                    pi.strength_numerator_value || ' ' || pi.strength_numerator_unit,
                    'No especificado'
                ) as concentracion,
                pi.strength_numerator_value as valor_fuerza,
                pi.strength_numerator_unit as unidad_fuerza,
                pi.strength_denominator_value as valor_denominador,
                pi.strength_denominator_unit as unidad_denominador,
                pi.sequence_number as orden,
                pi.specified_sub_id as sustancia_especificada_id,
                pi.allergenic_indicator as es_alergenico
            FROM idmp_iso11615.medicinal_product mp
            JOIN idmp_iso11616.pharmaceutical_product php 
                ON php.php_id = mp.php_id
            JOIN idmp_iso11616.pharmaceutical_ingredient pi 
                ON pi.php_id = php.php_id
            JOIN idmp_iso11238.substance s 
                ON s.sub_id = pi.sub_id
            LEFT JOIN idmp_iso11238.cat_ingredient_role ir 
                ON ir.role_id = pi.ingredient_role_id
            WHERE mp.mp_id = %s
            ORDER BY pi.sequence_number, pi.is_active_ingredient DESC
        """
        
        try:
            with connection.cursor() as cursor:
                cursor.execute(query, [mp_id])
                columns = [col[0] for col in cursor.description]
                return [dict(zip(columns, row)) for row in cursor.fetchall()]
        except Exception as e:
            logger.exception(f"Error en obtener_composicion_completa: {str(e)}")
            return []
    
    @staticmethod
    def obtener_sustancia_completa(sub_id: str) -> Optional[Dict]:
        """
        Obtiene información completa de sustancia con todos los identificadores.
        """
        query = """
            SELECT 
                s.sub_id,
                s.sub_id_code as codigo_sustancia,
                s.unii,
                s.preferred_name as nombre_preferido,
                s.international_nonproprietary_name as nombre_inn,
                s.substance_class as clasificacion,
                s.cas_number,
                s.regulatory_status as estatus_regulatorio,
                s.effective_date as fecha_efectiva,
                s.status as estatus
            FROM idmp_iso11238.substance s
            WHERE s.sub_id = %s
        """
        try:
            with connection.cursor() as cursor:
                cursor.execute(query, [sub_id])
                row = cursor.fetchone()
                if not row:
                    return None
                columns = [col[0] for col in cursor.description]
                return dict(zip(columns, row))
        except Exception as e:
            logger.exception(f"Error en obtener_sustancia_completa: {str(e)}")
            return None
    
    @staticmethod
    def obtener_producto_farmaceutico_detalle(php_id: Optional[str]) -> Optional[Dict]:
        """
        Obtiene detalle completo del producto farmacéutico incluyendo 
        forma farmacéutica, vía de administración y unidad de presentación
        con descripciones de catálogos maestros.
        """
        if not php_id:
            return None
            
        query = """
            SELECT 
                php.php_id,
                php.phpid as codigo_producto_farmaceutico,
                php.is_approved as aprobado,
                php.approval_date as fecha_aprobacion,
                php.marketing_country as pais_comercializacion,
                php.version_number as version,
                -- Forma farmacéutica desde master_data
                md_ff.code_value as codigo_forma_farmaceutica,
                md_ff.code_description as forma_farmaceutica,
                -- Unidad de presentación desde master_data
                md_uop.code_value as codigo_unidad_presentacion,
                md_uop.code_description as unidad_presentacion,
                -- Vías de administración (array de UUIDs convertido a descripciones)
                php.routes_of_administration as rutas_administracion_ids
            FROM idmp_iso11616.pharmaceutical_product php
            LEFT JOIN idmp_iso11240.master_data md_ff
                ON php.administrable_dose_form_id = md_ff.md_id
                AND md_ff.data_type = 'PHARMACEUTICAL_DOSE_FORM'
            LEFT JOIN idmp_iso11240.master_data md_uop
                ON php.unit_of_presentation_id = md_uop.md_id
                AND md_uop.data_type = 'UNIT_OF_PRESENTATION'
            WHERE php.php_id = %s
        """
        
        try:
            with connection.cursor() as cursor:
                cursor.execute(query, [php_id])
                row = cursor.fetchone()
                if not row:
                    return None
                
                columns = [col[0] for col in cursor.description]
                resultado = dict(zip(columns, row))
                
                # Obtener descripciones de rutas de administración
                if resultado.get('rutas_administracion_ids'):
                    resultado['rutas_administracion'] = IDMPManager._obtener_rutas_administracion(
                        cursor, resultado['rutas_administracion_ids']
                    )
                
                return resultado
        except Exception as e:
            logger.exception(f"Error en obtener_producto_farmaceutico_detalle: {str(e)}")
            return None
    
    @staticmethod
    def _obtener_rutas_administracion(cursor, rutas_ids: List[str]) -> List[Dict]:
        """
        Convierte IDs de rutas de administración a descripciones.
        """
        if not rutas_ids:
            return []
        
        # Manejar tanto arrays de PostgreSQL como listas de Python
        if isinstance(rutas_ids, str):
            # Limpiar formato PostgreSQL array {uuid1,uuid2}
            rutas_ids = rutas_ids.strip('{}').split(',')
        
        query = """
            SELECT 
                md.md_id,
                md.code_value as codigo_ruta,
                md.code_description as descripcion_ruta
            FROM idmp_iso11240.master_data md
            WHERE md.md_id = ANY(%s)
              AND md.data_type = 'ROUTE_OF_ADMINISTRATION'
            ORDER BY md.code_value
        """
        try:
            cursor.execute(query, [rutas_ids])
            columns = [col[0] for col in cursor.description]
            return [dict(zip(columns, row)) for row in cursor.fetchall()]
        except Exception as e:
            logger.exception(f"Error en _obtener_rutas_administracion: {str(e)}")
            return []
    
    @staticmethod
    def obtener_empaques_completos(mp_id: str) -> List[Dict]:
        """
        CORREGIDO: Obtiene empaques desde packaged_medicinal_product 
        con toda la información relacionada.
        """
        query = """
            SELECT 
                pmp.pmp_id,
                pmp.pcid as id_empaque,
                pmp.package_description as contenedor,
                pmp.package_item_count as cantidad_items,
                pmp.status as estatus_empaque,
                -- Item fabricado
                mi.manufactured_item_id as id_item_fabricado,
                mi.manufactured_item_quality as calidad_item,
                -- Item de empaque
                pi.package_item_id as id_item_empaque,
                pi.material as material_empaque,
                pi.contained_item_count as items_contenidos,
                -- Tipo de componente
                cpt.component_type_id,
                cpt.code as tipo_componente,
                cpt.description as descripcion_componente,
                cpt.material_category as categoria_material,
                -- Documento/inserto (prospecto)
                ad.document_identifier as inserto,
                ad.storage_path as ruta_inserto,
                ad.version_number as version_inserto
            FROM idmp_iso11615.packaged_medicinal_product pmp
            LEFT JOIN idmp_manufacturing.manufactured_item mi
                ON pmp.manufactured_item_id = mi.manufactured_item_id
            LEFT JOIN idmp_manufacturing.package_item pi
                ON pmp.package_item_id = pi.package_item_id
            LEFT JOIN idmp_manufacturing.cat_package_component_type cpt
                ON pi.package_item_type_id = cpt.component_type_id
            LEFT JOIN idmp_core.attached_document ad
                ON ad.parent_id = pmp.mp_id 
                AND ad.parent_type = 'MEDICINAL_PRODUCT'
                AND ad.document_type_id = 5  -- Prospecto/PIL
            WHERE pmp.mp_id = %s
              AND pmp.status = 'ACTIVE'
            ORDER BY pmp.pcid, cpt.code
        """
        
        try:
            with connection.cursor() as cursor:
                cursor.execute(query, [mp_id])
                columns = [col[0] for col in cursor.description]
                return [dict(zip(columns, row)) for row in cursor.fetchall()]
        except Exception as e:
            logger.exception(f"Error en obtener_empaques_completos: {str(e)}")
            return []
    
    @staticmethod
    def obtener_resumen_empaques(mp_id: str) -> List[Dict]:
        """
        Obtiene resumen de empaques usando la vista v_resumen_empaques.
        Formato tabla: ID empaque | Contenedor | Cantidad | Inserto
        """
        query = """
            SELECT 
                "ID Empaque" as id_empaque,
                "Contenedor" as contenedor,
                "Cantidad" as cantidad,
                "Inserto" as inserto
            FROM v_resumen_empaques
            WHERE "ID Empaque" IN (
                SELECT pcid FROM idmp_iso11615.packaged_medicinal_product 
                WHERE mp_id = %s AND status = 'ACTIVE'
            )
        """
        try:
            with connection.cursor() as cursor:
                cursor.execute(query, [mp_id])
                columns = [col[0] for col in cursor.description]
                return [dict(zip(columns, row)) for row in cursor.fetchall()]
        except Exception as e:
            logger.exception(f"Error en obtener_resumen_empaques: {str(e)}")
            # Fallback si la vista no existe
            return IDMPManager._obtener_resumen_empaques_fallback(mp_id)
    
    @staticmethod
    def _obtener_resumen_empaques_fallback(mp_id: str) -> List[Dict]:
        """
        Fallback si la vista v_resumen_empaques no está disponible.
        """
        query = """
            SELECT 
                pmp.pcid as id_empaque,
                pmp.package_description as contenedor,
                pmp.package_item_count::text as cantidad,
                ad.document_identifier as inserto
            FROM idmp_iso11615.packaged_medicinal_product pmp
            LEFT JOIN idmp_core.attached_document ad
                ON ad.parent_id = pmp.mp_id 
                AND ad.parent_type = 'MEDICINAL_PRODUCT'
                AND ad.document_type_id = 5
            WHERE pmp.mp_id = %s
              AND pmp.status = 'ACTIVE'
        """
        try:
            with connection.cursor() as cursor:
                cursor.execute(query, [mp_id])
                columns = [col[0] for col in cursor.description]
                return [dict(zip(columns, row)) for row in cursor.fetchall()]
        except Exception as e:
            logger.exception(f"Error en fallback resumen_empaques: {str(e)}")
            return []
    
    @staticmethod
    def obtener_empaques(mp_id: str) -> List[Dict]:
        """
        MÉTODO LEGADO: Mantenido por compatibilidad.
        Usar obtener_empaques_completos() para nueva funcionalidad.
        """
        return IDMPManager.obtener_empaques_completos(mp_id)
    
    @staticmethod
    def obtener_historial_cambios(mp_id: str) -> List[Dict]:
        """
        Obtiene historial de cambios del registro.
        """
        query = """
            SELECT 
                cl.table_name as tabla,
                cl.operation as operacion,
                cl.old_values,
                cl.new_values,
                cl.changed_fields as campos_cambiados,
                cl.changed_by as usuario,
                cl.changed_at as fecha_cambio,
                cl.transaction_id
            FROM idmp_audit.change_log cl
            WHERE cl.record_id = %s
            ORDER BY cl.changed_at DESC
            LIMIT 50
        """
        
        try:
            with connection.cursor() as cursor:
                cursor.execute(query, [mp_id])
                columns = [col[0] for col in cursor.description]
                return [dict(zip(columns, row)) for row in cursor.fetchall()]
        except Exception as e:
            logger.exception(f"Error en obtener_historial_cambios: {str(e)}")
            return []
    
    @staticmethod
    def obtener_control_cambios_completo(mp_id: str) -> Dict:
        """
        Obtiene información completa de control y versiones.
        """
        return {
            'historial_cambios': IDMPManager.obtener_historial_cambios(mp_id),
            'version_registro': None,  # Se llena en obtener_medicamento_completo
            'version_catalogos': IDMPManager._obtener_version_catalogos(),
            'metadatos': {
                'fecha_consulta': 'NOW()',
                'sistema': 'IDMP-COFEPRIS',
                'version_api': '2.0'
            }
        }
    
    @staticmethod
    def obtener_empaques_pmp(pmp_id: str) -> List[Dict]:
        """
        Obtiene empaques específicos de un Packaged Medicinal Product.
        """
        query = """
            SELECT 
                pmp.pcid as codigo_empaque,
                pmp.package_description as descripcion,
                pmp.package_item_count as numero_items,
                mi.manufactured_item_id,
                mi.manufactured_item_quality as calidad,
                pi.package_item_id,
                pi.material as material_empaque,
                cpt.code as tipo_componente,
                cpt.description as descripcion_componente
            FROM idmp_iso11615.packaged_medicinal_product pmp
            LEFT JOIN idmp_manufacturing.manufactured_item mi
                ON pmp.manufactured_item_id = mi.manufactured_item_id
            LEFT JOIN idmp_manufacturing.package_item pi
                ON pmp.package_item_id = pi.package_item_id
            LEFT JOIN idmp_manufacturing.cat_package_component_type cpt
                ON pi.package_item_type_id = cpt.component_type_id
            WHERE pmp.pmp_id = %s
        """
        
        try:
            with connection.cursor() as cursor:
                cursor.execute(query, [pmp_id])
                columns = [col[0] for col in cursor.description]
                return [dict(zip(columns, row)) for row in cursor.fetchall()]
        except Exception as e:
            logger.exception(f"Error en obtener_empaques_pmp: {str(e)}")
            return []
    
    @staticmethod
    def obtener_organizacion_completa(org_id: str) -> Optional[Dict]:
        """
        Obtiene información completa de una organización con dirección estructurada.
        """
        query = """
            SELECT 
                org.org_id,
                org.orgid as codigo_organizacion,
                org.organization_name as nombre_organizacion,
                org.legal_form as forma_legal,
                org.country_code as pais,
                -- Dirección estructurada completa
                org.address_line_1 as direccion_calle_1,
                org.address_line_2 as direccion_calle_2,
                org.city as ciudad,
                org.state_province as estado_provincia,
                org.postal_code as codigo_postal,
                org.phone as telefono,
                org.email as correo_electronico,
                org.website as sitio_web,
                -- Tipo de organización
                cot.code as tipo_organizacion,
                cot.description as descripcion_tipo,
                org.effective_date as fecha_efectiva,
                org.status as estatus
            FROM idmp_iso11239.organization org
            LEFT JOIN idmp_iso11239.cat_organization_type cot
                ON org.organization_type_id = cot.org_type_id
            WHERE org.org_id = %s
        """
        
        try:
            with connection.cursor() as cursor:
                cursor.execute(query, [org_id])
                row = cursor.fetchone()
                if not row:
                    return None
                columns = [col[0] for col in cursor.description]
                return dict(zip(columns, row))
        except Exception as e:
            logger.exception(f"Error en obtener_organizacion_completa: {str(e)}")
            return None