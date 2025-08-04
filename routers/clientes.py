from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel
import pyodbc
import random
from faker import Faker
from datetime import datetime, timedelta
from database import get_connection # Desde el database.py en la raíz

router = APIRouter(
    prefix="/clientes",
    tags=["Clientes"]
)

fake = Faker(['es_ES', 'es_MX']) # Para nombres y apellidos en español

class GenerationRequest(BaseModel):
    count: int

# --- Funciones Auxiliares (podrían ir en utils si se reutilizan mucho) ---
def fetch_catalogs_from_datos_db():
    """
    Obtiene estados, municipios, nombres y apellidos de la base de datos 'datos'.
    Ajusta los nombres de las tablas y columnas según tu base de datos 'datos'.
    """
    # IMPORTANTE: Asumimos que la DB 'datos' está en la misma instancia y es accesible.
    # Si 'datos' está en otra instancia, esta conexión DEBE CAMBIAR o usar un Linked Server.
    # Esta es una conexión SEPARADA a la base de datos 'datos'.
    # Si migraste las tablas a 'airbus380_acad', entonces conéctate a 'airbus380_acad' aquí.

    # EJEMPLO: Conexión a 'datos' si está en la misma instancia que 'airbus380_acad'
    # Deberías tener una función get_datos_connection() o similar si es una DB diferente
    # Por simplicidad, si migraste estados y municipios a airbus380_acad, usa get_connection() normal
    
    conn_datos = None
    try:
        # Intenta conectar a 'datos' (ajusta la cadena de conexión si es necesario)
        # O, si ya migraste estados y municipios a airbus380_acad, usa get_connection()
        # y lee desde ahí. Aquí asumiré que están en 'airbus380_acad' después de migración.
        conn_datos = get_connection() # Conectando a airbus380_acad
        cursor = conn_datos.cursor()

        # Obtener estados (asumiendo que la tabla 'estados' fue migrada a airbus380_acad)
        cursor.execute("SELECT cve_estado FROM dbo.estados")
        estados_ids = [row.cve_estado for row in cursor.fetchall()]

        # Obtener municipios (asumiendo que la tabla 'municipios' fue migrada a airbus380_acad)
        cursor.execute("SELECT cve_municipios, cve_estados FROM dbo.municipios")
        municipios_data = [{"cve_municipios": row.cve_municipios, "cve_estados": row.cve_estados} for row in cursor.fetchall()]
        
        # Para nombres y apellidos:
        # Si los migraste a tablas catálogo en 'airbus380_acad':
        # cursor.execute("SELECT nombre FROM dbo.nombres_catalogo")
        # nombres = [row.nombre for row in cursor.fetchall()]
        # cursor.execute("SELECT apellido FROM dbo.apellidos_catalogo")
        # apellidos = [row.apellido for row in cursor.fetchall()]

        # SI NO TIENES CATÁLOGOS DE NOMBRES/APELLIDOS, puedes usar Faker directamente,
        # aunque la tarea dice "tomados de la base de datos 'datos'".
        # Si es así, necesitas especificar de qué tabla en 'datos' sacar nombres/apellidos.
        # Como fallback, usaremos Faker para nombres si no se pueden obtener de la BD.
        # Para este ejemplo, vamos a simular que tenemos listas de nombres/apellidos.
        # DEBES REEMPLAZAR ESTO CON LA LÓGICA REAL PARA OBTENERLOS DE 'datos'
        nombres = [fake.first_name() for _ in range(200)] # Placeholder
        apellidos = [fake.last_name() for _ in range(200)] # Placeholder

        if not estados_ids or not municipios_data:
            raise HTTPException(status_code=500, detail="No se encontraron estados o municipios en la base de datos 'airbus380_acad'. Asegúrate de haberlos migrado.")
        if not nombres or not apellidos:
             print("Advertencia: Usando nombres/apellidos de Faker porque no se cargaron de 'datos'.")


        return estados_ids, municipios_data, nombres, apellidos

    except pyodbc.Error as ex:
        sqlstate = ex.args[0]
        print(f"Error de base de datos al obtener catálogos: {sqlstate} - {ex}")
        raise HTTPException(status_code=500, detail=f"Error al obtener catálogos de la BD: {ex}")
    finally:
        if conn_datos:
            conn_datos.close()


# --- Función para generar un solo cliente (extracto corregido) ---
def generate_single_client_data(estados_ids, municipios_data, nombres, apellidos):
    nombre = random.choice(nombres)
    paterno = random.choice(apellidos)
    
    # --- CAMBIO AQUÍ ---
    # Opción 1: Simplemente asigna un apellido materno aleatorio siempre
    materno = random.choice(apellidos) 
    
    # Opción 2 (menos común, si quieres un comportamiento ligeramente diferente):
    # Asegúrate de que 'apellidos' no esté vacío antes de llamar a random.choice
    # if apellidos:
    #     materno = random.choice(apellidos)
    # else:
    #     materno = "Desconocido" # O maneja el error de otra forma
    # --- FIN DEL CAMBIO ---

    # Fecha de nacimiento aleatoria (entre 5 y 90 años)
    today = datetime.today()
    min_age_days = 5 * 365
    max_age_days = 90 * 365
    random_days = random.randint(min_age_days, max_age_days)
    fecha_nacimiento = today - timedelta(days=random_days)

    # Seleccionar estado y municipio aleatorio
    # Asegurar que el municipio pertenezca al estado seleccionado
    selected_estado_id = random.choice(estados_ids)
    possible_municipios = [m["cve_municipios"] for m in municipios_data if m["cve_estados"] == selected_estado_id]
    
    if not possible_municipios: # Fallback si un estado no tiene municipios (no debería pasar)
        selected_municipio_id = random.choice([m["cve_municipios"] for m in municipios_data])
    else:
        selected_municipio_id = random.choice(possible_municipios)

    return (nombre, paterno, materno, fecha_nacimiento.strftime('%Y-%m-%d'), selected_estado_id, selected_municipio_id)

# --- Endpoint ---
@router.post("/generate")
async def generate_clientes_endpoint(req: GenerationRequest):
    # Esta función se ejecutará en segundo plano
    # async def generate_in_background(num_records): # Si usas BackgroundTasks
    
    print(f"Solicitud para generar {req.count} clientes.")
    
    try:
        estados_ids, municipios_data, nombres, apellidos = fetch_catalogs_from_datos_db()
    except HTTPException as e:
        # Re-lanzar la excepción para que FastAPI la maneje y envíe el error al cliente
        raise e
    except Exception as e:
        print(f"Error inesperado obteniendo catálogos: {e}")
        raise HTTPException(status_code=500, detail=f"Error inesperado obteniendo catálogos: {e}")


    clientes_data = []
    for _ in range(req.count):
        clientes_data.append(generate_single_client_data(estados_ids, municipios_data, nombres, apellidos))

    conn = None
    inserted_count = 0
    try:
        conn = get_connection()
        cursor = conn.cursor()
        
        sql_insert = """
        INSERT INTO clientes (nombre, paterno, materno, fecha_nacimiento, cve_estados, cve_municipios)
        VALUES (?, ?, ?, ?, ?, ?)
        """
        
        # Insertar en lotes para mejor rendimiento
        batch_size = 1000 
        for i in range(0, len(clientes_data), batch_size):
            batch = clientes_data[i:i+batch_size]
            cursor.executemany(sql_insert, batch)
            conn.commit()
            inserted_count += len(batch)
            print(f"Lote de {len(batch)} clientes insertado. Total: {inserted_count}/{req.count}")

        return {"message": f"Proceso completado. {inserted_count} clientes generados e insertados exitosamente.", "inserted_count": inserted_count}

    except pyodbc.Error as ex:
        sqlstate = ex.args[0]
        print(f"Error de base de datos durante la inserción: {sqlstate} - {ex}")
        # Considera hacer rollback si algo falla conn.rollback()
        raise HTTPException(status_code=500, detail=f"Error de base de datos al insertar clientes: {ex}")
    except Exception as e:
        print(f"Error inesperado durante la inserción: {e}")
        raise HTTPException(status_code=500, detail=f"Error inesperado al insertar clientes: {e}")
    finally:
        if conn:
            conn.close()