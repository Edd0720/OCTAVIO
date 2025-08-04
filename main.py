from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles # Si tienes archivos CSS/JS locales
import os

# Importar los routers directamente desde sus módulos.
# Asumiendo que tus archivos de router se llaman:
# - routers/clientes_router.py
# - routers/detalle_vuelos_router.py
# - routers/ocupaciones_router.py
# Si los nombres de tus archivos son diferentes (por ejemplo, clientes.py),
# ajusta la parte después de 'routers.' accordingly.
from routers.clientes import router as clientes_router_instance
from routers.detalle_vuelos import router as detalle_vuelos_router_instance
from routers.ocupaciones import router as ocupaciones_router_instance

from database import get_connection # Asegúrate que database.py esté accesible

# Inicializar la aplicación FastAPI
app = FastAPI(title="Airbus380 Data Generator API")

# Configurar el directorio de templates (donde está index.html)
# BASE_DIR obtendrá la ruta del directorio donde se encuentra main.py
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
templates = Jinja2Templates(directory=os.path.join(BASE_DIR, "templates"))

# (Opcional) Configurar directorio de archivos estáticos si tienes CSS/JS propios
# Descomenta la siguiente línea si tienes una carpeta 'static' con CSS/JS
# app.mount("/static", StaticFiles(directory=os.path.join(BASE_DIR, "static")), name="static")

# Ruta para servir el index.html en la raíz del dominio (http://127.0.0.1:8000/)
@app.get("/", response_class=HTMLResponse)
async def serve_frontend(request: Request):
    try:
        # Intenta conectar a la base de datos para verificar la conexión
        conn = get_connection()
        conn.close()
        db_status = "Conectado"
        db_status_color = "green"
    except Exception as e:
        # Si hay un error de conexión, muestra un mensaje de error
        db_status = f"Error de conexión: {str(e)[:50]}..."
        db_status_color = "red"
        print(f"Error al intentar conectar a la DB para el frontend: {e}")

    # Renderiza la plantilla index.html y pasa el estado de la base de datos
    return templates.TemplateResponse("index.html", {
        "request": request,
        "db_status": db_status,
        "db_status_color": db_status_color
    })


@app.get("/api/db_status")
async def get_api_db_status():
    """
    Endpoint para que el frontend verifique el estado de la conexión a la base de datos.
    Devuelve un JSON con el estado.
    """
    conn = None # Inicializa conn a None
    try:
        conn = get_connection() # Tu función ya lanza HTTPException si hay error
        cursor = conn.cursor()
        cursor.execute("SELECT 1") # Prueba simple para asegurar la conexión activa
        cursor.close()
        
        return {"status": "conectado", "message": "Conexión a la base de datos exitosa."}
    
    except HTTPException as e:
        # get_connection() ya lanzó una HTTPException, re-lanzamos para que FastAPI la maneje
        raise e 
    
    except pyodbc.Error as ex:
        # Captura errores específicos de pyodbc si get_connection() no los convierte a HTTPException
        # Esto es un fallback, pero tu get_connection ya debería manejar esto.
        sqlstate = ex.args[0] if len(ex.args) > 0 else "UNKNOWN"
        message = ex.args[1] if len(ex.args) > 1 else str(ex)
        print(f"❌ [Backend] Error pyodbc al verificar estado de DB: SQLSTATE={sqlstate} | Mensaje: {message}")
        raise HTTPException(
            status_code=500,
            detail=f"Desconectado - Error en la base de datos: {message} (SQLSTATE: {sqlstate})"
        )
    except Exception as e:
        # Captura cualquier otra excepción inesperada
        print(f"❌ [Backend] Error inesperado al verificar estado de DB: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Desconectado - Error inesperado: {e}"
        )
    finally:
        if conn:
            try:
                conn.close()
                # print("[Database] Conexión de estado de DB cerrada.") # Opcional: imprimir en log
            except Exception as close_ex:
                print(f"⚠️ [Database] Error al cerrar conexión de estado de DB en /api/db_status: {close_ex}")

# Incluir los routers de las entidades en la aplicación principal.
# Usamos las instancias de router que importamos con los alias (e.g., clientes_router_instance).
# Todos los endpoints definidos en estos routers estarán bajo el prefijo "/api".
app.include_router(clientes_router_instance, prefix="/api")
app.include_router(detalle_vuelos_router_instance, prefix="/api")
app.include_router(ocupaciones_router_instance, prefix="/api")

# Bloque para ejecutar la aplicación con Uvicorn directamente
if __name__ == "__main__":
    import uvicorn
    # Es importante NO importar los routers aquí de nuevo, ya que ya están importados
    # y configurados en la aplicación 'app' en la parte superior del archivo.
    # La línea 'from routers import clientes_router, detalle_vuelos_router, ocupaciones_router'
    # que tenías antes era redundante y causaba el ImportError.
    uvicorn.run(app, host="0.0.0.0", port=8000) # Ejecuta la aplicación en el puerto 8000
