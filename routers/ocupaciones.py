from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
import pyodbc
import random
from database import get_connection

router = APIRouter(
    prefix="/ocupaciones",
    tags=["Ocupaciones"]
)

class GenerationRequest(BaseModel):
    count: int

def fetch_data_for_ocupaciones():
    conn = None
    try:
        conn = get_connection()
        cursor = conn.cursor()

        # Obtener todos los IDs de clientes
        cursor.execute("SELECT cve_clientes FROM dbo.clientes")
        clientes_ids = [row.cve_clientes for row in cursor.fetchall()]

        # Obtener detalles de vuelo con su capacidad y ocupación actual
        # Usamos un LEFT JOIN para contar las ocupaciones existentes
        query_detalles = """
        SELECT dv.cve_detalle_vuelos, dv.capacidad, COUNT(o.cve_ocupaciones) as ocupados
        FROM detalle_vuelos dv
        LEFT JOIN ocupaciones o ON dv.cve_detalle_vuelos = o.cve_detalle_vuelos
        GROUP BY dv.cve_detalle_vuelos, dv.capacidad
        """
        cursor.execute(query_detalles)
        # Crear un diccionario para fácil acceso y actualización de la ocupación
        detalles_vuelo_info = {
            row.cve_detalle_vuelos: {"capacidad": row.capacidad, "ocupados": row.ocupados}
            for row in cursor.fetchall()
        }
        
        if not clientes_ids:
            raise HTTPException(status_code=404, detail="No hay clientes en la base de datos. Genere clientes primero.")
        if not detalles_vuelo_info:
            raise HTTPException(status_code=404, detail="No hay detalles de vuelo en la base de datos. Genere detalles de vuelo primero.")

        return clientes_ids, detalles_vuelo_info

    except pyodbc.Error as ex:
        sqlstate = ex.args[0]
        print(f"Error de BD al obtener datos para ocupaciones: {sqlstate} - {ex}")
        raise HTTPException(status_code=500, detail=f"Error de BD al obtener datos para ocupaciones: {ex}")
    finally:
        if conn:
            conn.close()


@router.post("/generate")
async def generate_ocupaciones_endpoint(req: GenerationRequest):
    print(f"Solicitud para generar {req.count} ocupaciones.")
    
    try:
        clientes_ids, detalles_vuelo_info_live = fetch_data_for_ocupaciones()
    except HTTPException as e:
        raise e
    except Exception as e:
        print(f"Error inesperado obteniendo datos para ocupaciones: {e}")
        raise HTTPException(status_code=500, detail=f"Error inesperado obteniendo datos para ocupaciones: {e}")

    # Filtrar vuelos que ya están llenos
    available_detalle_vuelos_ids = [
        dv_id for dv_id, info in detalles_vuelo_info_live.items() if info["ocupados"] < info["capacidad"]
    ]

    if not available_detalle_vuelos_ids:
        raise HTTPException(status_code=400, detail="No hay vuelos con capacidad disponible para nuevas ocupaciones.")

    ocupaciones_data = []
    generated_for_this_run = 0
    
    # Intentar generar el número solicitado de ocupaciones
    # Esto puede ser menos que req.count si todos los vuelos se llenan
    max_attempts = req.count * 5 # Para evitar bucles infinitos si es difícil encontrar espacio

    for attempt in range(max_attempts):
        if generated_for_this_run >= req.count:
            break

        cve_detalle_vuelo = random.choice(available_detalle_vuelos_ids)
        vuelo_info = detalles_vuelo_info_live[cve_detalle_vuelo]

        if vuelo_info["ocupados"] < vuelo_info["capacidad"]:
            cve_cliente = random.choice(clientes_ids)
            # Aquí no estamos verificando si el cliente ya está en ESE vuelo,
            # la tarea solo dice que cve_clientes puede repetirse en la tabla ocupaciones.
            ocupaciones_data.append((cve_detalle_vuelo, cve_cliente))
            vuelo_info["ocupados"] += 1 # Actualizar conteo localmente
            generated_for_this_run += 1
            
            # Si el vuelo se llenó con esta ocupación, quitarlo de la lista de disponibles
            if vuelo_info["ocupados"] >= vuelo_info["capacidad"]:
                available_detalle_vuelos_ids.remove(cve_detalle_vuelo)
                if not available_detalle_vuelos_ids and generated_for_this_run < req.count :
                    print(f"Advertencia: Todos los vuelos disponibles se han llenado. Generadas {generated_for_this_run} ocupaciones de {req.count} solicitadas.")
                    break # Salir si no hay más vuelos disponibles
        
        if not available_detalle_vuelos_ids and generated_for_this_run < req.count:
            print(f"Advertencia: No más vuelos con espacio. Generadas {generated_for_this_run} ocupaciones de {req.count} solicitadas.")
            break


    conn = None
    inserted_count = 0
    try:
        conn = get_connection()
        cursor = conn.cursor()
        
        sql_insert = "INSERT INTO ocupaciones (cve_detalle_vuelos, cve_clientes) VALUES (?, ?)"
        
        batch_size = 2000 # Lotes grandes para esta tabla
        for i in range(0, len(ocupaciones_data), batch_size):
            batch = ocupaciones_data[i:i+batch_size]
            cursor.executemany(sql_insert, batch)
            conn.commit()
            inserted_count += len(batch)
            print(f"Lote de {len(batch)} ocupaciones insertado. Total: {inserted_count}/{len(ocupaciones_data)}")

        return {"message": f"Proceso completado. {inserted_count} ocupaciones generadas e insertadas.", "inserted_count": inserted_count, "requested_count": req.count}

    except pyodbc.Error as ex:
        sqlstate = ex.args[0]
        print(f"Error de BD al insertar ocupaciones: {sqlstate} - {ex}")
        raise HTTPException(status_code=500, detail=f"Error de BD al insertar ocupaciones: {ex}")
    except Exception as e:
        print(f"Error inesperado al insertar ocupaciones: {e}")
        raise HTTPException(status_code=500, detail=f"Error inesperado al insertar ocupaciones: {e}")
    finally:
        if conn:
            conn.close()