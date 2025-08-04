from fastapi import FastAPI
from database import get_connection

app = FastAPI()

@app.get("/probar-conexion")
def probar_conexion():
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT GETDATE()")
        result = cursor.fetchone()
        return {"conexion": "exitosa", "fecha": str(result[0])}
    except Exception as e:
        return {"error": str(e)}

