import pyodbc
from fastapi import HTTPException

# ---------------------------------------------------
# Configuración de conexión
# ---------------------------------------------------
SERVER = 'EDDCAZJ'
DATABASE = 'airbus380_acad'

# Cadena de conexión con autenticación de Windows
CONNECTION_STRING = (
    'DRIVER={ODBC Driver 17 for SQL Server};'
    f'SERVER={SERVER};'
    f'DATABASE={DATABASE};'
    'Trusted_Connection=yes;'
)

def get_connection():
    """
    Intenta abrir una conexión a SQL Server usando pyodbc y devuelve el objeto conexión.
    Si falla, lanza HTTPException(500) con detalle del error.
    """
    try:
        print(f"[Database] Conectando a {DATABASE}@{SERVER}...")
        conn = pyodbc.connect(CONNECTION_STRING)
        print("[Database] Conexión establecida ✅")
        return conn

    except pyodbc.Error as ex:
        # Manejo explícito de errores de ODBC
        sqlstate = ex.args[0] if len(ex.args) > 0 else "UNKNOWN"
        message  = ex.args[1] if len(ex.args) > 1 else str(ex)
        print(f"❌ [Database] SQLSTATE={sqlstate} | Mensaje: {message}")
        raise HTTPException(
            status_code=500,
            detail=f"Error de conexión a la base de datos: {message} (SQLSTATE: {sqlstate})"
        )

    except Exception as e:
        # Cualquier otro fallo imprevisto
        print(f"❌ [Database] ERROR inesperado: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Error inesperado al conectar a la base de datos: {e}"
        )
