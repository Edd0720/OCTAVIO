from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
import pyodbc
import random
from datetime import datetime, timedelta
from database import get_connection # Asumo que get_connection se conecta a 'airbus380_acad' para obtener los IDs de vuelos.

router = APIRouter(
    prefix="/detalle_vuelos",
    tags=["Detalle Vuelos"]
)

class GenerationRequest(BaseModel):
    count: int

def fetch_mexican_flights_from_airbus380_db():
    conn = None
    try:
        conn = get_connection()
        cursor = conn.cursor()

        # ... (Mantén la sección de depuración para tu tranquilidad, si quieres) ...

        query_corregida = """
        SELECT DISTINCT v.cve_vuelos
        FROM vuelos v
        INNER JOIN aeropuertos ao ON v.cve_aeropuertos__origen = ao.cve_aeropuertos  -- ¡CORREGIDO: DOBLE GUION BAJO!
        INNER JOIN ciudades co ON ao.cve_ciudades = co.cve_ciudades
        INNER JOIN paises po ON co.cve_paises = po.cve_paises
        INNER JOIN aeropuertos ad ON v.cve_aeropuertos__destino = ad.cve_aeropuertos -- ¡CORREGIDO: DOBLE GUION BAJO!
        INNER JOIN ciudades cd ON ad.cve_ciudades = cd.cve_ciudades
        INNER JOIN paises pd ON cd.cve_paises = pd.cve_paises
        WHERE po.nombre = 'México' OR pd.nombre = 'México';
        """
        print(f"\n[Backend DEBUG] Consulta SQL que se intentará ejecutar:\n{query_corregida}\n") # Puedes dejarla para verificar el cambio
        cursor.execute(query_corregida)
        vuelos_ids = [row.cve_vuelos for row in cursor.fetchall()]

        if not vuelos_ids:
            print("[Backend] ERROR: No se encontraron vuelos relacionados con aeropuertos de México. Revisar datos en 'airbus380_acad' y las relaciones.")
            raise HTTPException(status_code=404, detail="No se encontraron vuelos relacionados con aeropuertos de México. Verifica los datos y las relaciones en las tablas: vuelos, aeropuertos, ciudades, paises.")
        
        print(f"[Backend] Se encontraron {len(vuelos_ids)} cve_vuelos mexicanos: {vuelos_ids[:5]}...")
        return vuelos_ids

    except pyodbc.Error as ex:
        sqlstate = ex.args[0]
        print(f"[Backend] Error de base de datos al obtener vuelos mexicanos: SQLSTATE {sqlstate} - Mensaje: {ex}")
        raise HTTPException(status_code=500, detail=f"Error al obtener vuelos mexicanos: {ex}")
    except Exception as ex:
        print(f"[Backend] Error inesperado en fetch_mexican_flights_from_airbus380_db: {ex}")
        raise HTTPException(status_code=500, detail=f"Error inesperado al obtener vuelos mexicanos: {ex}")
    finally:
        if conn:
            conn.close()
def generate_single_detalle_vuelo_data(vuelos_ids_mexico):
    if not vuelos_ids_mexico:
        raise ValueError("No hay IDs de vuelos para generar datos.")

    cve_vuelo = random.choice(vuelos_ids_mexico)
    
    # Capacidad entre 350 y 500, múltiplo de 50
    capacidad = random.choice([350, 400, 450, 500])
    
    # Fecha y hora de salida: cualquier día de 2023, hora en punto
    start_date = datetime(2023, 1, 1)
    end_date = datetime(2023, 12, 31)
    random_days_offset = random.randint(0, (end_date - start_date).days)
    random_date = start_date + timedelta(days=random_days_offset)
    random_hour = random.randint(0, 23)
    fecha_hora_salida = datetime(random_date.year, random_date.month, random_date.day, random_hour, 0, 0)
    
    return (cve_vuelo, fecha_hora_salida.strftime('%Y-%m-%d %H:%M:%S'), capacidad)


@router.post("/generate")
async def generate_detalle_vuelos_endpoint(req: GenerationRequest):
    print(f"[Backend] Solicitud para generar {req.count} detalles de vuelo recibida.")
    
    try:
        vuelos_ids_mexico = fetch_mexican_flights_from_airbus380_db()
        if not vuelos_ids_mexico:
            # Esto ya debería ser manejado por la HTTPException en fetch_mexican_flights_from_airbus380_db
            # pero es una doble verificación.
            raise HTTPException(status_code=500, detail="No se pudo obtener la lista de vuelos mexicanos para la generación.")
    except HTTPException as e:
        print(f"[Backend] Error HTTP al obtener vuelos mexicanos: {e.detail}")
        raise e
    except Exception as e:
        print(f"[Backend] Error inesperado obteniendo vuelos mexicanos: {e}")
        raise HTTPException(status_code=500, detail=f"Error inesperado obteniendo vuelos mexicanos: {e}")

    detalles_vuelos_data = []
    for _ in range(req.count):
        try:
            detalles_vuelos_data.append(generate_single_detalle_vuelo_data(vuelos_ids_mexico))
        except ValueError as e:
            print(f"[Backend] Error al generar datos de un solo vuelo: {e}. Abortando generación.")
            raise HTTPException(status_code=500, detail=f"Error interno al generar datos de vuelo: {e}")

    if not detalles_vuelos_data:
        print("[Backend] No se generaron datos de detalles de vuelo, la lista está vacía.")
        return {"message": "No se generaron datos de detalles de vuelo.", "inserted_count": 0}

    conn = None
    inserted_count = 0
    try:
        # Asumo que get_connection() para esta parte se conecta a la DB donde quieres insertar 'detalle_vuelos'
        # que podría ser diferente a 'airbus380_acad' o la misma.
        conn = get_connection()
        cursor = conn.cursor()
        
        sql_insert = """
        INSERT INTO detalle_vuelos (cve_vuelos, fecha_hora_salida, capacidad)
        VALUES (?, ?, ?)
        """
        print(f"[Backend] Intentando insertar {len(detalles_vuelos_data)} registros en detalle_vuelos.")
        print(f"[Backend] Primer registro de ejemplo: {detalles_vuelos_data[0]}") # Para depuración

        batch_size = 500
        for i in range(0, len(detalles_vuelos_data), batch_size):
            batch = detalles_vuelos_data[i:i+batch_size]
            try:
                cursor.executemany(sql_insert, batch)
                conn.commit()
                inserted_count += len(batch)
                print(f"[Backend] Lote de {len(batch)} detalles de vuelo insertado. Total: {inserted_count}/{req.count}")
            except pyodbc.Error as batch_ex:
                sqlstate_batch = batch_ex.args[0]
                print(f"[Backend] ERROR de BD en el lote {i // batch_size + 1}: SQLSTATE {sqlstate_batch} - Mensaje: {batch_ex}")
                # Intentar revertir si algo falla en un lote (opcional, si no se quiere inserción parcial)
                # conn.rollback()
                raise HTTPException(status_code=500, detail=f"Error de BD al insertar lote de detalles de vuelo: {batch_ex}")

        print(f"[Backend] Proceso de inserción de detalles de vuelo completado. Registros insertados: {inserted_count}.")
        return {
            "message": f"Proceso completado. {inserted_count} detalles de vuelo generados e insertados.",
            "inserted_count": inserted_count,
            "requested_count": req.count # Añadir requested_count para que el frontend lo use
        }

    except pyodbc.Error as ex:
        sqlstate = ex.args[0]
        print(f"[Backend] ERROR de BD al insertar detalles de vuelo: SQLSTATE {sqlstate} - Mensaje: {ex}")
        # Si hubo un error antes de commitear todo, intenta un rollback si la conexión está activa.
        if conn:
            conn.rollback() # Importante para evitar transacciones incompletas
        raise HTTPException(status_code=500, detail=f"Error de BD al insertar detalles de vuelo: {ex}")
    except Exception as e:
        print(f"[Backend] ERROR inesperado al insertar detalles de vuelo: {e}")
        if conn:
            conn.rollback()
        raise HTTPException(status_code=500, detail=f"Error inesperado al insertar detalles de vuelo: {e}")
    finally:
        if conn:
            conn.close()
            print("[Backend] Conexión a la base de datos cerrada.")