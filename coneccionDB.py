import pyodbc
import os
from dotenv import load_dotenv

def conectar_sql_server(server=None, database=None, usuario=None, password=None):
    # Cargar variables de entorno desde .env si no se pasan como argumentos
    load_dotenv()
    server = server or os.getenv('SERVER')
    database = database or os.getenv('DATABASE')
    usuario = usuario or os.getenv('USER')
    password = password or os.getenv('PASSWORD')
    try:
        conexion = pyodbc.connect(
            f'DRIVER={{ODBC Driver 17 for SQL Server}};'
            f'SERVER={server};'
            f'DATABASE={database};'
            f'UID={usuario};'
            f'PWD={password}'
        )
        print('Conexión exitosa a SQL Server')
        return conexion
    except Exception as e:
        print(f'Error al conectar a SQL Server: {e}')
        return None
    
conectar_sql_server()