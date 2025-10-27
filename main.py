# Creado por Elvin Coronado Reyes 
""" Contacto:  
Whasapp: +1 809-908-6262
Email: elvinreyes2456y@gmail.com
Likein: https://www.linkedin.com/in/elvin-coronado-reyes-0b1a2b1a6/
"""
from fastapi import FastAPI, Request, Query, HTTPException, Body
from fastapi.responses import HTMLResponse, StreamingResponse, JSONResponse, FileResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
import uvicorn
from datetime import date, datetime, timedelta
import re
from coneccionDB import conectar_sql_server
from crearpdf import (
    generar_pdf_en_memoria_factura_tienda,
    generar_pdf_en_memoria_factura_producto,
    generar_pdf_en_memoria_factura_vendedor,
    generar_pdf_en_memoria_reporte_ventas,
    genrerar_pdf_en_memoria_factura_tipo
)
from cachetools import cached, TTLCache

from cachetools import TTLCache
import os
from jinja2 import Environment, FileSystemLoader
from io import BytesIO
from esquema import Factura, FacturaDetalle
from urllib.parse import urlencode

## Inicialización de la aplicación y configuraciones

# Llamar a la instancia de FastAPI
app = FastAPI(title="Sistema de Facturación y Reportes", description="API para gestión de facturas y generación de reportes en PDF", version="1.0.0")

# Montar directorios estáticos y plantillas

# Nueva ruta: filtro para antigüedad de saldos
@app.get("/filtro-factura-tipos", response_class=HTMLResponse)
def filtro_factura_tipos(request: Request):
    clientes = obtener_clientes_credito()
    tiendas = obtener_tiendas()  # Obtenemos la lista de tiendas
    return templates.TemplateResponse("filtro_factura_tipos.html", {
        "request": request, 
        "clientes": clientes,
        "tiendas": tiendas  # Pasamos las tiendas a la plantilla
    })
app.mount("/static", StaticFiles(directory="static"), name="static")

# Función para formatear números con separadores de miles y dos decimales
def format_number(value):
    if value is None:
        return "-"
    try:
        return "{:,.2f}".format(float(value))
    except (ValueError, TypeError):
        return str(value)

# Función para formatear porcentajes
def format_percentage(value):
    if value is None:
        return "0.00%"
    try:
        return "{:.2f}%".format(float(value))
    except (ValueError, TypeError):
        return "0.00%"

# Configurar Jinja2Templates con filtros personalizados
templates = Jinja2Templates(directory="templates")
templates.env.filters["format_number"] = format_number
templates.env.filters["format_percentage"] = format_percentage

# Caches de datos con tiempo de vida (TTL)
clientes_credito_cache = TTLCache(maxsize=5000, ttl=3600)  # Solo clientes con facturas de crédito (tipo 2)
productos_cache = TTLCache(maxsize=5000, ttl=3600)  # 1 hora de vida, hasta 5000 productos


# ---
## Funciones auxiliares

# Función para obtener las tiendas de la base de datos
def obtener_tiendas():
    tiendas = []
    try:
        conexion = conectar_sql_server()
        cursor = conexion.cursor()
        cursor.execute("""
            SELECT DISTINCT 
                c.tienda as codigo,
                RTRIM(LTRIM(c.nombre)) as nombre
            FROM CUADVCGT c
            WHERE c.tienda IS NOT NULL AND c.nombre IS NOT NULL
            ORDER BY c.tienda ASC
        """)
        columnas = [column[0] for column in cursor.description]
        tiendas = [dict(zip(columnas, row)) for row in cursor.fetchall()]
        cursor.close()
        conexion.close()
    except Exception as e:
        print(f"Error al obtener tiendas: {e}")
    return tiendas


# ---
## Rutas de la aplicación (Endpoints)

### Rutas principales

# Ruta principal que renderiza la plantilla index.html
@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


### Rutas de Reporte de Ventas

# Ruta para el reporte de ventas (GET: muestra formulario y resultados)
@app.get("/reporte-ventas", response_class=HTMLResponse)
def reporte_ventas(request: Request, tienda: str = Query(None), fecha_inicio: str = Query(None), fecha_fin: str = Query(None)):
    # Obtener la lista de tiendas con nombre y código usando la función auxiliar
    tiendas = obtener_tiendas()
    
    resultados = []
    total = 0
    if tienda and fecha_inicio and fecha_fin:
        try:
            conexion = conectar_sql_server()
            cursor = conexion.cursor()
            consulta = (
                "SELECT v.tienda, v.documento, v.fecha, SUM(v.cantidad * v.precio) as total_venta "
                "FROM vdet v "
                "WHERE v.tienda = ? AND v.tipo = 1 AND v.fecha BETWEEN ? AND ? "
                "GROUP BY v.tienda, v.documento, v.fecha "
                "ORDER BY v.fecha ASC"
            )
            cursor.execute(consulta, tienda, fecha_inicio, fecha_fin)
            for row in cursor.fetchall():
                resultados.append({
                    "tienda": row[0],
                    "documento": row[1],
                    "fecha": row[2],
                    "total_venta": float(row[3])
                })
                total += float(row[3])
            cursor.close()
            conexion.close()
        except Exception as e:
            print(f"Error al consultar reporte de ventas: {e}")
    return templates.TemplateResponse("reporte_ventas.html", {
        "request": request,
        "tiendas": tiendas,
        "resultados": resultados,
        "total": total,
        "tienda_sel": tienda,
        "fecha_inicio": fecha_inicio,
        "fecha_fin": fecha_fin
    })

# Endpoint para exportar el reporte de ventas a PDF
@app.post("/pdf/reporte-ventas")
async def pdf_reporte_ventas(request: Request):
    form = await request.form()
    tienda = form.get("tienda")
    fecha_inicio = form.get("fecha_inicio")
    fecha_fin = form.get("fecha_fin")
    resultados = []
    if tienda and fecha_inicio and fecha_fin:
        try:
            conexion = conectar_sql_server()
            cursor = conexion.cursor()
            consulta = (
                "SELECT v.tienda, v.documento, v.fecha, SUM(v.precio) as total_venta "
                "FROM vdet v "
                "WHERE v.tienda = ? AND v.fecha BETWEEN ? AND ? "
                "GROUP BY v.tienda, v.documento, v.fecha "
                "ORDER BY v.fecha DESC"
            )
            cursor.execute(consulta, tienda, fecha_inicio, fecha_fin)
            for row in cursor.fetchall():
                resultados.append({
                    "tienda": row[0],
                    "documento": row[1],
                    "fecha": row[2],
                    "total_venta": float(row[3])
                })
            cursor.close()
            conexion.close()
        except Exception as e:
            print(f"Error al exportar PDF reporte ventas: {e}")
    buffer, nombre_archivo = generar_pdf_en_memoria_reporte_ventas(resultados)
    return StreamingResponse(buffer, media_type="application/pdf", headers={"Content-Disposition": f"inline; filename={nombre_archivo}"})



### Rutas de Facturas por Tienda

# Ruta para mostrar las facturas de tienda
@app.get("/facturas-tienda", response_class=HTMLResponse)
def facturas_tienda(request: Request, tienda: str = Query(None), fecha_inicio: str = Query(None), fecha_fin: str = Query(None)):
    resultados = []
    total = 0
    tiendas = obtener_tiendas()
    if tienda and fecha_inicio and fecha_fin:
        try:
            conexion = conectar_sql_server()
            cursor = conexion.cursor()
            consulta = (
                "SELECT documento, fecha, cliente, valor "
                "FROM CUADVCGT "
                "WHERE fecha BETWEEN ? AND ? AND tienda = ? AND tipo = 1"
            )
            cursor.execute(consulta, fecha_inicio, fecha_fin, tienda)
            columnas = [col[0] for col in cursor.description]
            for row in cursor.fetchall():
                fila = dict(zip(columnas, row))
                resultados.append(fila)
                total += float(fila['valor'])
            cursor.close()
            conexion.close()
        except Exception as e:
            print(f"Error al consultar la base de datos: {e}")

    return templates.TemplateResponse("facturas_tienda.html", {
        "request": request,
        "resultados": resultados,
        "total": total,
        "tiendas": tiendas,
        "tienda": tienda,
        "fecha_inicio": fecha_inicio,
        "fecha_fin": fecha_fin
    })

# Ruta para generar el PDF de las facturas de tienda
@app.post("/pdf/facturas-tienda")
async def pdf_facturas_tienda(request: Request):
    form = await request.form()
    tienda = form.get("tienda")
    fecha_inicio = form.get("fecha_inicio")
    fecha_fin = form.get("fecha_fin")
    resultados = []
    if tienda and fecha_inicio and fecha_fin:
        try:
            conexion = conectar_sql_server()
            cursor = conexion.cursor()
            consulta = (
                "SELECT documento, cliente, fecha, valor "
                "FROM CUADVCGT "
                "WHERE fecha BETWEEN ? AND ? AND tienda = ? AND tipo = 1"
            )
            cursor.execute(consulta, fecha_inicio, fecha_fin, tienda)
            columnas = [col[0] for col in cursor.description]
            for row in cursor.fetchall():
                fila = dict(zip(columnas, row))
                fila["valor"] = float(fila["valor"])
                resultados.append(fila)
            cursor.close()
            conexion.close()
        except Exception as e:
            print(f"Error al generar PDF: {e}")
    buffer, nombre_archivo = generar_pdf_en_memoria_factura_tienda(resultados)
    return StreamingResponse(buffer, media_type="application/pdf", headers={
        "Content-Disposition": f"inline; filename={nombre_archivo}"
    })


# ---
### Rutas de Facturas por Producto

# Ruta para mostrar las facturas de producto
@app.get("/facturas-producto", response_class=HTMLResponse)
def facturas_producto(request: Request, factura: str = Query(None)):
    resultados = []
    total_precio = 0
    if factura:
        try:
            conexion = conectar_sql_server()
            cursor = conexion.cursor()
            consulta = (
                "SELECT DISTINCT v.codigo, v.descripcion, v.precio "
                "FROM CUADVCGT AS c "
                "JOIN vdet AS v ON c.documento = v.documento AND c.tienda = v.tienda "
                "WHERE v.documento = ? AND c.tipo = 1"
            )
            cursor.execute(consulta, factura)
            columnas = [col[0] for col in cursor.description]
            for row in cursor.fetchall():
                fila = dict(zip(columnas, row))
                resultados.append(fila)
                try:
                    total_precio += float(fila['precio'])
                except:
                    pass
            cursor.close()
            conexion.close()
        except Exception as e:
            print(f"Error al consultar la base de datos: {e}")

    return templates.TemplateResponse("facturas_producto.html", {
        "request": request,
        "resultados": resultados,
        "total_precio": total_precio,
        "factura": factura
    })

# Ruta para generar el PDF de las facturas de producto
@app.post("/pdf/facturas-producto")
async def pdf_facturas_producto(request: Request):
    form = await request.form()
    factura = form.get("factura")
    resultados = []
    if factura:
        try:
            conexion = conectar_sql_server()
            cursor = conexion.cursor()
            consulta = (
                "SELECT DISTINCT v.codigo, v.descripcion, v.precio "
                "FROM CUADVCGT AS c "
                "JOIN vdet AS v ON c.documento = v.documento AND c.tienda = v.tienda "
                "WHERE v.documento = ? AND c.tipo = 1"
            )
            cursor.execute(consulta, factura)
            columnas = [col[0] for col in cursor.description]
            for row in cursor.fetchall():
                fila = dict(zip(columnas, row))
                fila["precio"] = float(fila["precio"])
                resultados.append(fila)
            cursor.close()
            conexion.close()
        except Exception as e:
            print(f"Error al generar PDF: {e}")
    buffer, nombre_archivo = generar_pdf_en_memoria_factura_producto(resultados)
    return StreamingResponse(buffer, media_type="application/pdf", headers={
        "Content-Disposition": f"inline; filename={nombre_archivo}"
    })


# ---
### Rutas de Facturas por Vendedor

# Ruta para mostrar las facturas de vendedor
@app.get("/facturas-vendedor", response_class=HTMLResponse)
def facturas_vendedor(request: Request, vendedor: str = Query(None), fecha_inicio: str = Query(None), fecha_fin: str = Query(None)):
    resultados = []
    total = 0
    if vendedor and fecha_inicio and fecha_fin:
        try:
            conexion = conectar_sql_server()
            cursor = conexion.cursor()
            consulta = (
                "SELECT documento, codigo, cantidad, precio, cantidad * precio AS valor "
                "FROM vdet "
                "WHERE fecha BETWEEN ? AND ? AND LEFT(vendedor, 4) = ?"
            )
            cursor.execute(consulta, fecha_inicio, fecha_fin, vendedor)
            columnas = [col[0] for col in cursor.description]
            for row in cursor.fetchall():
                fila = dict(zip(columnas, row))
                resultados.append(fila)
                total += float(fila['valor'])
            cursor.close()
            conexion.close()
        except Exception as e:
            print(f"Error al consultar la base de datos: {e}")

    return templates.TemplateResponse("facturas_vendedor.html", {
        "request": request,
        "resultados": resultados,
        "total": total,
        "vendedor": vendedor,
        "fecha_inicio": fecha_inicio,
        "fecha_fin": fecha_fin
    })

# Ruta para generar el PDF de las facturas de vendedor
@app.post("/pdf/facturas-vendedor")
async def pdf_facturas_vendedor(request: Request):
    form = await request.form()
    vendedor = form.get("vendedor")
    fecha_inicio = form.get("fecha_inicio")
    fecha_fin = form.get("fecha_fin")
    resultados = []
    if vendedor and fecha_inicio and fecha_fin:
        try:
            conexion = conectar_sql_server()
            cursor = conexion.cursor()
            consulta = (
                "SELECT documento, codigo, cantidad, precio, cantidad * precio AS valor "
                "FROM vdet "
                "WHERE fecha BETWEEN ? AND ? AND LEFT(vendedor, 4) = ?"
            )
            cursor.execute(consulta, fecha_inicio, fecha_fin, vendedor)
            columnas = [col[0] for col in cursor.description]
            for row in cursor.fetchall():
                fila = dict(zip(columnas, row))
                fila["cantidad"] = int(fila["cantidad"])
                fila["precio"] = float(fila["precio"])
                fila["valor"] = float(fila["valor"])
                resultados.append(fila)
            cursor.close()
            conexion.close()
        except Exception as e:
            print(f"Error al generar PDF de vendedor: {e}")
    buffer, nombre_archivo = generar_pdf_en_memoria_factura_vendedor(resultados)
    return StreamingResponse(buffer, media_type="application/pdf", headers={
        "Content-Disposition": f"inline; filename={nombre_archivo}"
    })



@app.get("/sistema-factura", response_class=HTMLResponse)
def sistema_factura(request: Request):
    """Muestra la vista principal del sistema de facturación."""
    return templates.TemplateResponse("sistema_factura.html", {"request": request})

@app.get("/crear-factura", response_class=HTMLResponse)
def crear_factura(request: Request):
    """Muestra el formulario para crear una nueva factura."""
    return templates.TemplateResponse("crear_factura.html", {"request": request})

@app.get("/ingresar-factura", response_class=HTMLResponse)
def mostrar_formulario(request: Request):
    """Muestra el formulario HTML para ingresar una nueva factura."""
    return templates.TemplateResponse("ingresar_factura.html", {"request": request})

@app.get("/editar-factura", response_class=HTMLResponse)
def editar_factura(request: Request):
    """Muestra el formulario para editar una factura existente."""
    return templates.TemplateResponse("editar_factura.html", {"request": request})

@app.get("/eliminar-factura", response_class=HTMLResponse)
def eliminar_factura(request: Request):
    """Muestra el formulario para eliminar una factura."""
    return templates.TemplateResponse("eliminar_factura.html", {"request": request})


# -- Seccion de la API para gestionar facturas --

@app.post("/guardar-factura")
async def guardar_factura(factura: Factura):
    """
    Recibe los datos de la factura y los guarda en las tablas CUADVCGT y VDET.
    """
    conexion = None
    cursor = None
    
    try:
        # --- 1. VALIDAR SI YA EXISTE EL DOCUMENTO ---
        conexion = conectar_sql_server()
        if not conexion:
            raise HTTPException(status_code=500, detail="No se pudo conectar a la base de datos")
        cursor = conexion.cursor()
        cursor.execute("SELECT COUNT(*) FROM CUADVCGT WHERE documento = ?", (factura.documento,))
        existe = cursor.fetchone()[0]
        if existe:
            raise HTTPException(status_code=400, detail=f"Ya existe una factura con el documento '{factura.documento}'")

        # --- 2. CALCULAR TOTALES ---
        subtotal_general = sum(item.cantidad * item.precio_unitario for item in factura.detalles)
        TASA_ITBIS = 0.18
        itbis_general = round(subtotal_general * TASA_ITBIS, 2)
        neto_general = subtotal_general + itbis_general

        # --- 3. INSERTAR LA CABECERA EN CUADVCGT ---
        sql_cabecera = """
            INSERT INTO CUADVCGT (
                documento, fecha, cliente, valor, descuento, itbis, neto, tipo, 
                tipodesc, nula, codcl, opertipo, descrtipo, fechahora, tdoc, 
                condicion, mes, vii, gruponcf, tipouso, rnc_ced, idc, ncf, 
                ncfmodi, itbisfactu, monto_fact, appfact, rnc2, nota, modi, 
                sel, fechafa, usuario, vendedor, vfinanc, cadpago, tienda
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        valores_cabecera = (
            factura.documento, factura.fecha, factura.cliente_nombre, subtotal_general,
            0.0, itbis_general, neto_general, 1, '', 0, 'SIN-CODIGO', 'FVC', 
            'Ventas de contado', datetime.now(), 'FAC', 'CONTADO', 
            factura.fecha.strftime('%B'), 0, '', '', factura.cliente_rnc, '', '', '', 0.0, 0.0, 
            '', '', '', 0, 0, factura.fecha, 'WebApp', factura.vendedor, 0, '', '001'
        )
        cursor.execute(sql_cabecera, valores_cabecera)

        # --- 4. INSERTAR CADA LÍNEA DE DETALLE EN VDET ---
        sql_detalle = """
            INSERT INTO VDET (
                documento, codigo, fecha, descripcion, cantidad, precio, bruto, 
                itbis, vitbis, neto, nula, modelo, vii, tipo, tipodesc, 
                familia, subfamilia, autoriza, tdoc, vendedor, cliente, mes, 
                costo, compania, tienda
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        for detalle in factura.detalles:
            # Ahora usamos los campos del modelo FacturaDetalle
            descripcion_producto = detalle.descripcion
            
            bruto_linea = detalle.cantidad * detalle.precio_unitario
            itbis_linea = round(bruto_linea * TASA_ITBIS, 2)
            neto_linea = bruto_linea + itbis_linea
            costo_producto = detalle.precio_unitario * 0.7  # Simulación

            valores_detalle = (
                factura.documento, detalle.codigo_producto, factura.fecha, descripcion_producto,
                detalle.cantidad, detalle.precio_unitario, bruto_linea, itbis_linea, 
                itbis_linea, neto_linea, 0, '', 0, 1, 'Ventas de contado', '', '', 
                '', 'FAC', factura.vendedor, factura.cliente_nombre, factura.fecha.strftime('%B'),
                costo_producto, '001', '001'
            )
            cursor.execute(sql_detalle, valores_detalle)

        # --- 5. CONFIRMAR LA TRANSACCIÓN ---
        conexion.commit()
        return {"mensaje": f"Factura {factura.documento} guardada exitosamente"}

    except Exception as e:
        try:
            if conexion and hasattr(conexion, 'connected') and conexion.connected:
                conexion.rollback()
        except:
            pass
        print(f"Error al guardar factura: {e}")
        raise HTTPException(status_code=500, detail=f"Error en la base de datos: {e}")
    finally:
        if cursor:
            try: cursor.close()
            except: pass
        if conexion:
            try: conexion.close()
            except: pass

# Lógica para buscar, editar y eliminar facturas
@app.get("/buscar-factura/{codigo}")
async def buscar_factura(codigo: str):
    """Busca una factura por su código y devuelve sus detalles."""
    try:
        conexion = conectar_sql_server()
        if not conexion:
            raise HTTPException(status_code=500, detail="No se pudo conectar a la base de datos")
        cursor = conexion.cursor()
        cursor.execute("SELECT documento, fecha, cliente, valor, itbis, neto FROM CUADVCGT WHERE documento = ?", (codigo,))
        factura = cursor.fetchone()
        if not factura:
            return JSONResponse(status_code=404, content={"error": f"No se encontró la factura con el documento '{codigo}'"})
        
        cursor.execute("SELECT codigo, descripcion, cantidad, precio FROM vdet WHERE documento = ?", (codigo,))
        detalles = [
            {
                "codigo_producto": row[0],
                "descripcion": row[1],
                "cantidad": row[2],
                "precio_unitario": row[3]
            } for row in cursor.fetchall()
        ]
        cursor.close()
        conexion.close()
        return {
            "documento": factura[0],
            "fecha": factura[1].strftime('%Y-%m-%d') if hasattr(factura[1], 'strftime') else str(factura[1]),
            "cliente_nombre": factura[2],
            "valor": factura[3],
            "itbis": factura[4],
            "neto": factura[5],
            "detalles": detalles
        }
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": f"Error al buscar factura: {e}"})

@app.put("/editar-factura/{codigo}")
async def editar_factura(codigo: str, datos: dict = Body(...)):
    """Edita una factura y sus detalles por su código."""
    conexion = None
    cursor = None
    try:
        conexion = conectar_sql_server()
        if not conexion:
            raise HTTPException(status_code=500, detail="No se pudo conectar a la base de datos")
        cursor = conexion.cursor()
        
        cursor.execute("SELECT COUNT(*) FROM CUADVCGT WHERE documento = ?", (codigo,))
        existe = cursor.fetchone()[0]
        if not existe:
            return JSONResponse(status_code=404, content={"error": f"No existe una factura con el documento '{codigo}'"})

        cursor.execute("""
            UPDATE CUADVCGT SET fecha=?, cliente=?, valor=?, itbis=?, neto=? WHERE documento=?
        """, (
            datos.get("fecha"),
            datos.get("cliente_nombre"),
            datos.get("valor"),
            datos.get("itbis"),
            datos.get("neto"),
            codigo
        ))

        cursor.execute("DELETE FROM vdet WHERE documento = ?", (codigo,))
        for det in datos.get("detalles", []):
            cursor.execute("""
                INSERT INTO vdet (documento, codigo, fecha, descripcion, cantidad, precio, bruto, itbis, vitbis, neto, nula, modelo, vii, tipo, tipodesc, familia, subfamilia, autoriza, tdoc, vendedor, cliente, mes, costo, compania, tienda)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                codigo, det["codigo_producto"], datos.get("fecha"), det.get("descripcion", ""),
                det["cantidad"], det["precio_unitario"], det["cantidad"] * det["precio_unitario"],
                round(det["cantidad"] * det["precio_unitario"] * 0.18, 2),
                round(det["cantidad"] * det["precio_unitario"] * 0.18, 2),
                det["cantidad"] * det["precio_unitario"] * 1.18, 0, '', 0, 1, 'Ventas de contado', '', '', '', 'FAC', '', datos.get("cliente_nombre", ""),
                datos.get("fecha", "")[5:7] if datos.get("fecha") else '',
                det["precio_unitario"] * 0.7, '001', '001'
            ))

        conexion.commit()
        return {"mensaje": f"Documento editado con éxito"}
    except Exception as e:
        if conexion: conexion.rollback()
        return JSONResponse(status_code=500, content={"error": f"Error al editar factura: {e}"})
    finally:
        if cursor:
            try: cursor.close()
            except: pass
        if conexion:
            try: conexion.close()
            except: pass

@app.delete("/eliminar-linea-factura/{documento}/{codigo_producto}")
async def eliminar_linea_factura(documento: str, codigo_producto: str):
    """Elimina una línea de producto de una factura."""
    try:
        conexion = conectar_sql_server()
        if not conexion:
            raise HTTPException(status_code=500, detail="No se pudo conectar a la base de datos")
        cursor = conexion.cursor()
        cursor.execute("DELETE FROM vdet WHERE documento = ? AND codigo = ?", (documento, codigo_producto))
        conexion.commit()
        cursor.close()
        conexion.close()
        return {"mensaje": f"Producto eliminado de la factura correctamente"}
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": f"Error al eliminar producto: {e}"})

@app.delete("/eliminar-factura/{documento}")
async def eliminar_factura_completa(documento: str):
    """Elimina una factura completa (cabecera y detalles)."""
    try:
        conexion = conectar_sql_server()
        if not conexion:
            raise HTTPException(status_code=500, detail="No se pudo conectar a la base de datos")
        cursor = conexion.cursor()
        cursor.execute("DELETE FROM vdet WHERE documento = ?", (documento,))
        cursor.execute("DELETE FROM CUADVCGT WHERE documento = ?", (documento,))
        conexion.commit()
        cursor.close()
        conexion.close()
        return {"mensaje": f"Factura eliminada correctamente"}
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": f"Error al eliminar factura: {e}"})

# -- Seccion de la API para consultas de productos y validaciones --

@app.get("/buscar-producto/{codigo_producto}")
async def buscar_producto(codigo_producto: str):
    """Busca un producto en la tabla de existencias y devuelve su descripción."""
    conexion = None
    cursor = None
    sql = "SELECT descripcion FROM existencias WHERE codigo = ?"
    
    try:
        conexion = conectar_sql_server()
        if not conexion:
            raise HTTPException(status_code=500, detail="No se pudo conectar a la base de datos")
        
        cursor = conexion.cursor()
        cursor.execute(sql, codigo_producto)
        producto = cursor.fetchone()
        
        if not producto:
            raise HTTPException(status_code=404, detail="Producto no encontrado")
        
        return {"descripcion": producto.descripcion}
    except Exception as e:
        print(f"Error al buscar producto: {e}")
        raise HTTPException(status_code=500, detail="Error en la base de datos al buscar el producto")
    finally:
        if cursor: cursor.close()
        if conexion: conexion.close()

@app.get("/validar-documento/{documento}")
async def validar_documento(documento: str):
    """Valida si ya existe un documento de factura."""
    conexion = None
    cursor = None
    try:
        conexion = conectar_sql_server()
        if not conexion:
            raise HTTPException(status_code=500, detail="No se pudo conectar a la base de datos")
        cursor = conexion.cursor()
        cursor.execute("SELECT COUNT(*) FROM CUADVCGT WHERE documento = ?", (documento,))
        existe = cursor.fetchone()[0]
        if existe:
            raise HTTPException(status_code=400, detail=f"Ya existe una factura con el documento '{documento}'")
        return {"ok": True}
    except HTTPException as e:
        raise e
    except Exception as e:
        print(f"Error al validar documento: {e}")
        raise HTTPException(status_code=500, detail="Error en la base de datos al validar el documento")
    finally:
        if cursor: cursor.close()
        if conexion: conexion.close()

# --- Seccion de precarga de caches ---

# Precargar la cache de clientes al iniciar el servicio

# Precargar ambas cachés al iniciar el servicio
@app.on_event("startup")
def precargar_caches():
    try:
        obtener_clientes_credito()
        print("Cache de clientes de crédito precargada correctamente.")
    except Exception as e:
        print(f"Error al precargar cache de clientes de crédito: {e}")

    try:
        obtener_productos_distintos()
        print("Cache de productos precargada correctamente.")
    except Exception as e:
        print(f"Error al precargar cache de productos: {e}")


# --- Seccion de clientes ---

# Endpoint para obtener clientes distintos para el modal de búsqueda
@cached(clientes_credito_cache)
def obtener_clientes_credito():
    conexion = conectar_sql_server()
    cursor = conexion.cursor()
    # Solo clientes con facturas de tipo 2 (crédito)
    cursor.execute('''
        SELECT
            MAX(TRIM(cliente)) AS cliente,
            TRIM(rnc_ced) AS rnc
        FROM CUADVCGT
        WHERE
            cliente IS NOT NULL AND TRIM(cliente) <> ''
            AND rnc_ced IS NOT NULL AND TRIM(rnc_ced) <> ''
            AND tipo = 2
        GROUP BY TRIM(rnc_ced)
        ORDER BY rnc ASC;
    ''')
    clientes = [{"nombre": str(row[0]), "rnc": str(row[1])} for row in cursor.fetchall()]
    cursor.close()
    conexion.close()
    return clientes

@app.get("/clientes-distintos")
async def clientes_distintos():
    try:
        return obtener_clientes_credito()
    except Exception as e:
        print(f"Error al obtener clientes de crédito: {e}")
        return JSONResponse(status_code=500, content={"error": "Error al obtener clientes de crédito"})

# Endpoint para buscar clientes por nombre o RNC, con paginación
@app.get("/buscar-clientes")
async def buscar_clientes(query: str = "", limit: int = 20):
    try:
        conexion = conectar_sql_server()
        cursor = conexion.cursor()
        
        # Limpiar la consulta de espacios al inicio y final
        query_limpia = query.strip()
        
        if not query_limpia:
            # Si no hay consulta, retornar los primeros registros ordenados
            cursor.execute(
                ''' 
                SELECT TOP (?)
                    cliente, 
                    rnc_ced
                FROM (
                    SELECT DISTINCT
                        cliente,
                        rnc_ced
                    FROM CUADVCGT
                    WHERE cliente IS NOT NULL 
                        AND TRIM(cliente) <> ''
                        AND rnc_ced IS NOT NULL 
                        AND TRIM(rnc_ced) <> ''
                ) AS subquery
                ORDER BY cliente;
                ''',
                (limit,)
            )
        else:
            # Si hay consulta, buscar clientes que empiecen con el texto
            filtro = f"{query_limpia}%"
            cursor.execute(
                ''' 
                SELECT TOP (?)
                    cliente,
                    rnc_ced,
                    ordenamiento
                FROM (
                    SELECT DISTINCT
                        cliente,
                        rnc_ced,
                        CASE 
                            WHEN RTRIM(LTRIM(cliente)) LIKE ? THEN 1
                            WHEN rnc_ced LIKE ? THEN 2
                            ELSE 3 
                        END as ordenamiento
                    FROM CUADVCGT
                    WHERE (
                        RTRIM(LTRIM(cliente)) LIKE ? 
                        OR rnc_ced LIKE ?
                    )
                    AND cliente IS NOT NULL 
                    AND TRIM(cliente) <> ''
                    AND rnc_ced IS NOT NULL 
                    AND TRIM(rnc_ced) <> ''
                ) AS subquery
                ORDER BY 
                    ordenamiento,
                    cliente;
                ''',
                (limit, filtro, filtro, filtro, filtro)
            )
        # El orden en la consulta SQL es `cliente` (columna 0) y `rnc_ced` (columna 1).
        # Corrección: Asignamos `row[0]` a `nombre` y `row[1]` a `rnc`.
        clientes = [{"nombre": str(row[0]), "rnc": str(row[1])} for row in cursor.fetchall()]
        cursor.close()
        conexion.close()
        return clientes
    except Exception as e:
        print(f"Error en buscar_clientes: {e}")
        return JSONResponse(status_code=500, content={"error": "Error al buscar clientes"})


# --- Seccion de productos ---

# Endpoint para obtener productos distintos para el modal de búsqueda
@cached(productos_cache)
def obtener_productos_distintos():
    conexion = conectar_sql_server()
    cursor = conexion.cursor()

    cursor.execute(
    '''SELECT DISTINCT
        TRIM(codigo) AS codigo,
        TRIM(descripcion) AS descripcion,
        TRIM(modelo) AS modelo
    FROM existencias
    WHERE
        codigo IS NOT NULL AND TRIM(codigo) <> ''
        AND descripcion IS NOT NULL AND TRIM(descripcion) <> ''
    ORDER BY
        codigo ASC;
    ''')

    # Ajusta los nombres de las columnas para que coincidan con la consulta
    productos = [{"codigo": str(row[0]), "descripcion": str(row[1]), "modelo": str(row[2])} for row in cursor.fetchall()]
    cursor.close()
    conexion.close()
    return productos

@app.get("/productos-distintos")
async def productos_distintos():
    try:
        return obtener_productos_distintos()
    except Exception as e:
        print(f"Error al obtener productos distintos: {e}")
        return JSONResponse(status_code=500, content={"error": "Error al obtener productos"})

# Endpoint para buscar productos por código, descripción o modelo
@app.get("/buscar-productos")
async def buscar_productos(query: str = "", limit: int = 50):
    try:
        conexion = conectar_sql_server()
        cursor = conexion.cursor()
        
        filtro = f"%{query.strip().replace(' ', '%')}%"
        cursor.execute(
            '''
            SELECT DISTINCT TOP (?) codigo, descripcion, modelo
            FROM existencias
            WHERE
                (codigo LIKE ? OR descripcion LIKE ? OR modelo LIKE ?)
                AND codigo IS NOT NULL AND TRIM(codigo) <> ''
                AND descripcion IS NOT NULL AND TRIM(descripcion) <> ''
            ORDER BY
                codigo ASC;
            ''',
            (limit, filtro, filtro, filtro)
        )
        # Ajusta los nombres de las columnas para que coincidan con la consulta
        productos = [{"codigo": str(row[0]), "descripcion": str(row[1]), "modelo": str(row[2])} for row in cursor.fetchall()]
        cursor.close()
        conexion.close()
        return productos
    except Exception as e:
        print(f"Error en buscar_productos: {e}")
        return JSONResponse(status_code=500, content={"error": "Error al buscar productos"})


# --- Seccion de utilidades de documentos ---

# Endpoint para obtener el siguiente documento BO disponible
@app.get("/siguiente-documento-bo")
async def siguiente_documento_bo():
    conexion = None
    cursor = None
    try:
        conexion = conectar_sql_server()
        if not conexion:
            raise HTTPException(status_code=500, detail="No se pudo conectar a la base de datos")
        cursor = conexion.cursor()
        cursor.execute("SELECT TOP 1 documento FROM vdet WHERE documento LIKE 'BO%' ORDER BY documento DESC")
        row = cursor.fetchone()
        if row and row[0]:
            ultimo = row[0]
            # Extraer el número y sumarle 1
            match = re.match(r"BO(\d+)", ultimo)
            if match:
                siguiente = int(match.group(1)) + 1
                nuevo_doc = f"BO{siguiente:06d}"
            else:
                nuevo_doc = "BO000001"
        else:
            nuevo_doc = "BO000001"
        return {"siguiente": nuevo_doc}
    except Exception as e:
        print(f"Error al obtener siguiente documento BO: {e}")
        raise HTTPException(status_code=500, detail="Error al obtener el siguiente documento BO")
    finally:
        if cursor:
            cursor.close()
        if conexion:
            conexion.close()

# --- Definimos las rutas base del proyecto de manera robusta ---
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, 'static')
TEMPLATES_DIR = os.path.join(BASE_DIR, 'templates')

def obtener_ultima_factura_data():
    """Obtiene los datos completos de la última factura agregada a la BD."""
    conexion = None
    cursor = None
    try:
        conexion = conectar_sql_server()
        if not conexion:
            print("No se pudo establecer la conexión a la base de datos.")
            return None, None
        
        cursor = conexion.cursor()
        
        # Encontrar el último documento, asumiendo que "fecha" es la columna de fecha de la factura
        cursor.execute("SELECT TOP 1 documento, cliente, rnc_ced, fecha, vendedor FROM CUADVCGT ORDER BY fecha DESC, documento DESC")
        factura_data = cursor.fetchone()
        
        if not factura_data:
            return None, None
        
        documento_id = factura_data[0]
        
        # Consulta corregida para los detalles de los productos, pidiendo solo columnas existentes
        cursor.execute("SELECT codigo, descripcion, modelo, cantidad, precio, itbis FROM VDET WHERE documento = ?", (documento_id,))
        items_data_cruda = cursor.fetchall()
        
        # Ahora, procesamos los datos para calcular importe y total_linea
        items_data_procesada = []
        for row in items_data_cruda:
            # Los índices son los de la consulta: 0=codigo, 1=descripcion, 2=modelo, 3=cantidad, 4=precio, 5=itbis
            importe = row[3] * row[4]  # cantidad * precio
            total_linea = importe + row[5] # importe + itbis
            
            # Reconstruimos la fila con los valores calculados
            items_data_procesada.append(
                (row[0], row[1], row[2], row[3], row[4], importe, row[5], total_linea)
            )
        
        return factura_data, items_data_procesada
    except Exception as e:
        print(f"Error en la consulta de la base de datos: {e}")
        return None, None
    finally:
        if cursor:
            cursor.close()
        if conexion:
            conexion.close()
            
    # La función devuelve solo dos valores: los datos de la factura y los ítems
        return factura_data, items_data_procesada

# --- El endpoint para generar el PDF ---

@app.get("/factura-web", response_class=HTMLResponse)
async def factura_web(request: Request):
    """
    Renderiza la plantilla de factura con los datos de la última factura, solo como HTML.
    """
    factura_data, items_data = obtener_ultima_factura_data()
    if not factura_data:
        return HTMLResponse("<h2>No se encontraron facturas en la base de datos.</h2>")

    # Diccionario para consolidar los artículos por código
    consolidated_items = {}
    
    for row in items_data:
        codigo = row[0]
        
        if codigo in consolidated_items:
            # Si el artículo ya existe, suma las cantidades y recalcula los totales
            consolidated_items[codigo]["cantidad"] += row[3]
            consolidated_items[codigo]["importe"] += row[5]
            consolidated_items[codigo]["itbis"] += row[6]
            consolidated_items[codigo]["total"] += row[7]
        else:
            # Si el artículo no existe, agrégalo al diccionario
            consolidated_items[codigo] = {
                "codigo": row[0],
                "descripcion": row[1],
                "modelo": row[2],
                "cantidad": row[3],
                "precio": row[4],
                "importe": row[5],
                "itbis": row[6],
                "total": row[7]
            }
    
    # Convierte el diccionario consolidado a una lista para la plantilla
    consolidated_items_list = list(consolidated_items.values())

    vendedor_orden_str = factura_data[4] if len(factura_data) > 4 and factura_data[4] else ""
    match = re.search(r'(\d+)([A-Z\s]+)', vendedor_orden_str)
    if match:
        orden = match.group(1)
        vendedor = match.group(2).strip()
    else:
        orden = "N/A"
        vendedor = "N/A"

    # Recalcula los totales usando la lista consolidada
    subtotal = sum(item["importe"] for item in consolidated_items_list)
    itbis_total = sum(item["itbis"] for item in consolidated_items_list)
    total_final = sum(item["total"] for item in consolidated_items_list)
    direccion_cliente = "N/A"

    # --- Formatear los valores de los totales ---
    subtotal_formateado = f"{subtotal:,.2f}"
    itbis_total_formateado = f"{itbis_total:,.2f}"
    total_final_formateado = f"{total_final:,.2f}"

    data = {
        "factura_info": {
            "factura_no": factura_data[0] if len(factura_data) > 0 and factura_data[0] else "N/A",
            "fecha": factura_data[3].strftime("%d/%m/%Y") if factura_data[3] else "N/A",
            "orden": orden,
            "vendedor": vendedor,
            "condicion": "CONTADO"
        },
        "cliente_info": {
            "nombre": factura_data[1] if len(factura_data) > 1 and factura_data[1] else "N/A",
            "direccion": direccion_cliente,
            "rnc": factura_data[2] if len(factura_data) > 2 and factura_data[2] else "N/A"
        },
        "items": [
            {
                "codigo": row["codigo"], "descripcion": row["descripcion"], "modelo": row["modelo"],
                "cantidad": f"{row['cantidad']:.2f}",
                "precio": f"{row['precio']:.2f}",
                "importe": f"{row['importe']:,.2f}",
                "itbis": f"{row['itbis']:,.2f}",
                "total": f"{row['total']:,.2f}"
            } for row in consolidated_items_list
        ],
        "totales": {
            "subtotal": subtotal_formateado,
            "itbis": itbis_total_formateado,
            "total": total_final_formateado
        },
        "empresa_info": {
            "rnc": "1-01-0133231",
            "sucursal": "27 de Febrero",
            "direccion": "Av. 27 de Febrero No. 587",
            "provincia": "Santo Domingo R.D.",
            "telefono": "(809) 535-4648 / (809) 539-8484 / Fax: (809) 539-8181",
            "email": "febrero27@refripartes.com.do",
            "web": "www.refripartes.com"
        }
    }
    return templates.TemplateResponse("factura.html", {"request": request, **data})

# --- Función auxiliar para obtener resultados de factura tipo ---
def obtener_resultados_factura_tipo(tipo, fecha_inicio, fecha_fin, cliente=None, tienda=None):
    resultados = []
    if tipo != "2" or not (fecha_inicio and fecha_fin):
        return resultados
    try:
        if not cliente:
            return resultados
            
        conexion = conectar_sql_server()
        cursor = conexion.cursor()
        
        # Preparar los parámetros de la consulta
        params = []
        
        # Construir la consulta base
        consulta = """
            SELECT
                c.cliente,
                c.codcl,
                c.tienda,
                c.nombre,
                c.documento,
                c.fecha,
                c.opertipo,
                SUM(ISNULL(v.cantidad * v.precio, 0)) as monto
            FROM
                [INFORMES].[dbo].[CUADVCGT] c
            LEFT JOIN
                [INFORMES].[dbo].[vdet] v ON c.documento = v.documento
            WHERE
                c.tipo = 2
                AND c.fecha BETWEEN ? AND ?
                AND RTRIM(LTRIM(c.cliente)) = RTRIM(LTRIM(?))
        """
        params.extend([fecha_inicio, fecha_fin, cliente.strip()])
        
        # Agregar filtro de tienda si se especifica
        if tienda:
            consulta += " AND c.tienda = ?"
            params.append(tienda)
            
        # Agregar GROUP BY y ORDER BY
        consulta += """
            GROUP BY
                c.cliente, c.codcl, c.tienda, c.nombre, c.documento, c.fecha, c.opertipo
            ORDER BY
                c.cliente, c.tienda, c.fecha
        """
        
        print(f"[DEBUG SQL] Consulta final: {consulta}")
        print(f"[DEBUG SQL] Parámetros: {params}")
        # Ejecutar la consulta
        cursor.execute(consulta, tuple(params))
        datos = cursor.fetchall()
        print(f"[DEBUG SQL] Registros encontrados: {len(datos)}")
        if datos:
            print(f"[DEBUG SQL] Primeros 3 registros: {datos[:3]}")
        
        cursor.close()
        conexion.close()

        # Agrupar por cliente y sucursal
        estructura = {}
        for row in datos:
            cliente = row[0]
            codcl = row[1] if row[1] else 'none'
            tienda = row[2]
            nombre_tienda = row[3].strip() if row[3] else ''  # Limpiamos espacios del nombre de la sucursal
            documento = row[4]
            fecha_emision = row[5]
            opertipo = row[6]
            monto = float(row[7])
            if isinstance(fecha_emision, datetime):
                fecha_emision = fecha_emision.date()
            hoy = datetime.now().date()
            dias = (hoy - fecha_emision).days if fecha_emision else 0
            # Determinar el rango de antigüedad
            if dias <= 30:
                rango = 'rango_1_30'
            elif dias <= 60:
                rango = 'rango_31_60'
            elif dias <= 90:
                rango = 'rango_61_90'
            else:
                rango = 'rango_mas_91'

            clave_cliente = (cliente, codcl)
            if clave_cliente not in estructura:
                estructura[clave_cliente] = {
                    'cliente': cliente,
                    'codcl': codcl,
                    'sucursales': {}
                }
            sucursales = estructura[clave_cliente]['sucursales']
            if tienda not in sucursales:
                nombre_limpio = row[3].strip() if row[3] else ''
                nombre_completo = f'Sucursal {nombre_limpio}' if nombre_limpio else f'Sucursal {tienda}'
                sucursales[tienda] = {
                    'tienda': tienda,
                    'codigo': row[2],  # Guardamos el código de la tienda
                    'nombre': nombre_completo,  # Nombre con el prefijo "Sucursal"
                    'facturas': [],
                    'subtotal_rangos': {'rango_1_30': 0, 'rango_31_60': 0, 'rango_61_90': 0, 'rango_mas_91': 0},
                    'subtotal_total': 0
                }
            # Crear la factura con los montos en cada rango
            factura = {
                'documento': documento,
                'fecha': fecha_emision.strftime('%d/%m/%Y') if fecha_emision else '',
                'opertipo': opertipo,
                'monto': monto,
                'rango_1_30': monto if rango == 'rango_1_30' else 0,
                'rango_31_60': monto if rango == 'rango_31_60' else 0,
                'rango_61_90': monto if rango == 'rango_61_90' else 0,
                'rango_mas_91': monto if rango == 'rango_mas_91' else 0,
                'total': monto
            }
            sucursales[tienda]['facturas'].append(factura)
            sucursales[tienda]['subtotal_rangos'][rango] += monto
            sucursales[tienda]['subtotal_total'] += monto

        # Convertir la estructura a una lista para la plantilla
        resultados = []
        for (cliente, codcl), datos_cliente in estructura.items():
            sucursales = []
            subtotal_cliente_rangos = {'rango_1_30': 0, 'rango_31_60': 0, 'rango_61_90': 0, 'rango_mas_91': 0}
            subtotal_cliente_total = 0
            for tienda, datos_sucursal in datos_cliente['sucursales'].items():
                sucursales.append(datos_sucursal)
                for k in subtotal_cliente_rangos:
                    subtotal_cliente_rangos[k] += datos_sucursal['subtotal_rangos'][k]
                subtotal_cliente_total += datos_sucursal['subtotal_total']
            resultados.append({
                'cliente': cliente,
                'codcl': codcl,
                'sucursales': sucursales,
                'subtotal_cliente_rangos': subtotal_cliente_rangos,
                'subtotal_cliente_total': subtotal_cliente_total
            })
    except Exception as e:
        print(f"Error en obtener_resultados_factura_tipo: {e}")
    return resultados

# Ruta para ver factura tipos contado y credito
@app.get("/ver_facturas_tipos", response_class=HTMLResponse)
async def factura_tipos_html(request: Request, tipo: str = Query(None), fecha_inicio: str = Query(None), fecha_fin: str = Query(None), cliente: str = Query(None), tienda: str = Query(None)):
    try:
        resultados_raw = obtener_resultados_factura_tipo(tipo, fecha_inicio, fecha_fin, cliente, tienda)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error al obtener resultados: {str(e)}")
    
    # Transformar los datos al formato que espera la plantilla
    clientes = []
    gran_total = {
        'total_1_30': 0,
        'total_31_60': 0,
        'total_61_90': 0,
        'total_mas_91': 0,
        'total': 0
    }

    for resultado in resultados_raw:
        cliente_data = {
            'nombre': resultado['cliente'],
            'codigo': resultado['codcl'],
            'limite_credito': 100000.00,  # TODO: Obtener el límite real de crédito
            'sucursales': [],
            'subtotal_1_30': resultado['subtotal_cliente_rangos']['rango_1_30'],
            'subtotal_31_60': resultado['subtotal_cliente_rangos']['rango_31_60'],
            'subtotal_61_90': resultado['subtotal_cliente_rangos']['rango_61_90'],
            'subtotal_mas_91': resultado['subtotal_cliente_rangos']['rango_mas_91'],
            'total': resultado['subtotal_cliente_total']
        }

        # Calcular porcentajes del cliente
        if cliente_data['total'] > 0:
            cliente_data['porcentaje_1_30'] = (cliente_data['subtotal_1_30'] / cliente_data['total']) * 100
            cliente_data['porcentaje_31_60'] = (cliente_data['subtotal_31_60'] / cliente_data['total']) * 100
            cliente_data['porcentaje_61_90'] = (cliente_data['subtotal_61_90'] / cliente_data['total']) * 100
            cliente_data['porcentaje_mas_91'] = (cliente_data['subtotal_mas_91'] / cliente_data['total']) * 100
        else:
            cliente_data['porcentaje_1_30'] = 0
            cliente_data['porcentaje_31_60'] = 0
            cliente_data['porcentaje_61_90'] = 0
            cliente_data['porcentaje_mas_91'] = 0

        # Procesar sucursales
        for sucursal in resultado['sucursales']:
            sucursal_data = {
                'codigo': sucursal['codigo'],
                'nombre': sucursal['nombre'],  # Usamos el nombre que viene de la base de datos
                'subtotal_1_30': sucursal['subtotal_rangos']['rango_1_30'],
                'subtotal_31_60': sucursal['subtotal_rangos']['rango_31_60'],
                'subtotal_61_90': sucursal['subtotal_rangos']['rango_61_90'],
                'subtotal_mas_91': sucursal['subtotal_rangos']['rango_mas_91'],
                'total': sucursal['subtotal_total'],
                'facturas': []
            }

            # Procesar facturas
            for factura in sucursal['facturas']:
                factura_data = {
                    'numero': factura['documento'],
                    'fecha': factura['fecha'],
                    'tipo': factura['opertipo'],
                    'dias_1_30': factura['rango_1_30'],
                    'dias_31_60': factura['rango_31_60'],
                    'dias_61_90': factura['rango_61_90'],
                    'dias_mas_91': factura['rango_mas_91'],
                    'total': factura['total']
                }
                sucursal_data['facturas'].append(factura_data)

            cliente_data['sucursales'].append(sucursal_data)

        clientes.append(cliente_data)
        
        # Acumular totales generales
        gran_total['total_1_30'] += cliente_data['subtotal_1_30']
        gran_total['total_31_60'] += cliente_data['subtotal_31_60']
        gran_total['total_61_90'] += cliente_data['subtotal_61_90']
        gran_total['total_mas_91'] += cliente_data['subtotal_mas_91']
        gran_total['total'] += cliente_data['total']

    # Calcular porcentajes del gran total
    if gran_total['total'] > 0:
        gran_total['porcentaje_1_30'] = (gran_total['total_1_30'] / gran_total['total']) * 100
        gran_total['porcentaje_31_60'] = (gran_total['total_31_60'] / gran_total['total']) * 100
        gran_total['porcentaje_61_90'] = (gran_total['total_61_90'] / gran_total['total']) * 100
        gran_total['porcentaje_mas_91'] = (gran_total['total_mas_91'] / gran_total['total']) * 100
    else:
        gran_total['porcentaje_1_30'] = 0
        gran_total['porcentaje_31_60'] = 0
        gran_total['porcentaje_61_90'] = 0
        gran_total['porcentaje_mas_91'] = 0

    return templates.TemplateResponse("factura_tipos.html", {
        "request": request,
        "fecha_corte": datetime.now().strftime('%d/%m/%Y'),
        "clientes": clientes,
        "gran_total": gran_total
    })


# Endpoint para verificar si existen resultados antes de redirigir
@app.get("/ver_facturas_tipos/check")
async def ver_facturas_tipos_check(tipo: str = Query(None), fecha_inicio: str = Query(None), fecha_fin: str = Query(None), cliente: str = Query(None), tienda: str = Query(None)):
    try:
        resultados_raw = obtener_resultados_factura_tipo(tipo, fecha_inicio, fecha_fin, cliente, tienda)
        has_data = len(resultados_raw) > 0
        # Construir URL de redirección con parámetros
        params = {k: v for k, v in [("tipo", tipo), ("fecha_inicio", fecha_inicio), ("fecha_fin", fecha_fin), ("cliente", cliente), ("tienda", tienda)] if v}
        url = "/ver_facturas_tipos"
        if params:
            url = url + "?" + urlencode(params)
        return JSONResponse({"has_data": has_data, "count": len(resultados_raw), "url": url})
    except Exception as e:
        return JSONResponse({"has_data": False, "error": str(e)}, status_code=500)


# -- Ruta para generar el PDF de facturas tipos -- 
@app.get("/pdf/factura-tipo")
async def pdf_factura_tipo(tipo: str = Query(None), fecha_inicio: str = Query(None), fecha_fin: str = Query(None)):
    resultados = obtener_resultados_factura_tipo(tipo, fecha_inicio, fecha_fin)
    buffer, nombre_archivo = genrerar_pdf_en_memoria_factura_tipo(resultados, tipo_valor=tipo)
    return StreamingResponse(buffer, media_type="application/pdf", headers={
        "Content-Disposition": f"inline; filename={nombre_archivo}"
    })


if __name__ == "__main__":
    
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
