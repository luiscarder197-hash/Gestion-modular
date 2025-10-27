from fpdf import FPDF
from datetime import datetime
from io import BytesIO

class PDF(FPDF):
    def header(self):
        # La ruta a tu imagen. La he comentado para que el código funcione sin ella.
        self.image("static/images/logo.png", 10, 8, 70) 
        self.set_font("Arial", "B", 15)
        self.ln(15)
        self.cell(0, 10, "Factura - Refripartes S.A.", ln=True, align="C")
        self.set_font("Arial", "B", 12)
        self.cell(0, 10, f"Fecha: {datetime.now().strftime('%d-%m-%Y')}", ln=True, align="L")
        # Mostrar tipo de factura si está definido
        tipo_factura = getattr(self, 'tipo_factura', None)
        if tipo_factura:
            self.cell(0, 10, f"Tipo: {tipo_factura}", ln=True, align="L")
        self.ln(10)

    def footer(self):
        self.set_y(-15)
        self.set_font("Arial", "I", 8)
        self.cell(0, 10, f"Página {self.page_no()}", 0, 0, "C")

# --- Las funciones públicas ahora indican qué TIPO de PDF generar ---

# Aqui debes de agregar la funcion para reporte de ventas 
def generar_pdf_en_memoria_factura_tienda(datos, nombre_archivo="factura_refripartes_tienda.pdf"):
    # Llama a la función principal con el tipo 'tienda'
    return _generar_pdf(datos, nombre_archivo, tipo='tienda')

# aqui debes agregar la  funcion para reporte de productos
def generar_pdf_en_memoria_factura_producto(datos, nombre_archivo="factura_refripartes_producto.pdf"):
    # Llama a la función principal con el tipo 'producto'
    return _generar_pdf(datos, nombre_archivo, tipo='producto')

# aqui debes agregar la  funcion para reporte de vendedores 
def generar_pdf_en_memoria_factura_vendedor(datos, nombre_archivo="factura_refripartes_vendedor.pdf"):
    # Llama a la función principal con el tipo 'vendedor'
    return _generar_pdf(datos, nombre_archivo, tipo='vendedor')

# AQUI DEBES AGREGAR LA FUNCION PARA REPORTE DE VENTAS
def generar_pdf_en_memoria_reporte_ventas(datos, nombre_archivo="reporte_ventas.pdf"):
    # Llama a la función principal con el tipo 'reporte_ventas'
    return _generar_pdf(datos, nombre_archivo, tipo='reporte_ventas')

# Aqui debes de agregar la funcion de tipo de facturas 
def genrerar_pdf_en_memoria_factura_tipo(datos, nombre_archivo="factura_tipo.pdf", tipo_valor=None):
    return _generar_pdf(datos, nombre_archivo, tipo='factura-tipo', tipo_valor=tipo_valor)


# --- Función principal que ahora maneja MÚLTIPLES TIPOS de factura ---

def _generar_pdf(datos, nombre_archivo, tipo, tipo_valor=None):
    pdf = PDF()
    # Determinar el tipo de factura para mostrar en el encabezado
    if tipo == 'factura-tipo':
        # El tipo se pasa explícitamente desde el endpoint
        if tipo_valor == '1':
            pdf.tipo_factura = 'Ventas Contado'
        elif tipo_valor == '2':
            pdf.tipo_factura = 'Ventas Crédito'
        else:
            pdf.tipo_factura = 'Ventas Contado'
    pdf.add_page()
    pdf.set_font("Arial", size=10)
    pdf.set_fill_color(23, 63, 95)
    
    total = 0
    
    # --- SECCIÓN PARA FACTURA DE TIENDA ---
    if tipo == 'tienda':
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("Arial", "B", 10)
        pdf.cell(30, 10, "Documento", 1, 0, 'C', fill=True)
        pdf.cell(75, 10, "Cliente", 1, 0, 'C', fill=True)
        pdf.cell(30, 10, "Fecha", 1, 0, 'C', fill=True)
        pdf.cell(45, 10, "Valor", 1, 1, 'C', fill=True)

        pdf.set_text_color(0, 0, 0)
        pdf.set_font("Arial", size=10)
        for fila in datos:
            cliente_procesado = str(fila["cliente"]).lower()
            valor_formateado = f"${fila['valor']:,.2f}"
            pdf.cell(30, 10, str(fila["documento"]), 1, 0, 'C')
            pdf.cell(75, 10, cliente_procesado, 1, 0, 'C')
            pdf.cell(30, 10, fila["fecha"].strftime("%d-%m-%Y"), 1, 0, 'C')
            pdf.cell(45, 10, valor_formateado, 1, 1, 'R')
            total += fila["valor"]

        pdf.set_font("Arial", "B", 10)
        pdf.cell(135, 10, "Total", 1, 0, 'R')
        pdf.cell(45, 10, f"${total:,.2f}", 1, 1, 'R')
        # -- Fin seccion de tienda -- 

    # --- SECCIÓN PARA FACTURA DE PRODUCTO ---
    elif tipo == 'producto':
        # Columnas: Código, Descripción, Precio
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("Arial", "B", 10)
        pdf.cell(30, 10, "Código", 1, 0, 'C', fill=True)
        pdf.cell(110, 10, "Descripción", 1, 0, 'C', fill=True)
        pdf.cell(40, 10, "Precio", 1, 1, 'C', fill=True)

        pdf.set_text_color(0, 0, 0)
        pdf.set_font("Arial", size=10)
        
        # El 'total' ya está inicializado en 0 al principio de la función
        
        for fila in datos:
            # 1. Sumamos el precio de la fila actual al total general
            #    Es importante usar el valor numérico, no el formateado.
            total += fila['precio']
            
            # Formateamos el precio para mostrarlo en la celda
            precio_formateado = f"${fila['precio']:,.2f}"
            
            pdf.cell(30, 10, str(fila["codigo"]), 1, 0, 'L')
            pdf.cell(110, 10, str(fila["descripcion"]), 1, 0, 'C')
            pdf.cell(40, 10, precio_formateado, 1, 1, 'R')

        # 2. Al terminar el bucle, dibujamos la fila del total
        pdf.set_font("Arial", "B", 10)
        total_formateado = f"${total:,.2f}"
        pdf.cell(140, 10, "Total", 1, 0, 'R') 
        # Celda para el monto total, alineada a la derecha
        pdf.cell(40, 10, total_formateado, 1, 1, 'R')
        # -- Fin seccion de producto --

    # --- SECCIÓN PARA FACTURA DE VENDEDOR ---
    elif tipo == 'vendedor':
        # Columnas: Documento, Código, Cantidad, Precio, Valor
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("Arial", "B", 10)
        pdf.cell(40, 10, "Documento", 1, 0, 'C', fill=True)
        pdf.cell(40, 10, "Código", 1, 0, 'C', fill=True)
        pdf.cell(30, 10, "Cantidad", 1, 0, 'C', fill=True)
        pdf.cell(35, 10, "Precio", 1, 0, 'C', fill=True)
        pdf.cell(35, 10, "Valor", 1, 1, 'C', fill=True)

        pdf.set_text_color(0, 0, 0)
        pdf.set_font("Arial", size=10)
        for fila in datos:
            precio_formateado = f"${fila['precio']:,.2f}"
            valor_formateado = f"${fila['valor']:,.2f}"
            pdf.cell(40, 10, str(fila["documento"]), 1, 0, 'L')
            pdf.cell(40, 10, str(fila["codigo"]), 1, 0, 'L')
            pdf.cell(30, 10, str(fila["cantidad"]), 1, 0, 'C')
            pdf.cell(35, 10, precio_formateado, 1, 0, 'R')
            pdf.cell(35, 10, valor_formateado, 1, 1, 'R')
            total += fila["valor"]
        
        pdf.set_font("Arial", "B", 10)
        pdf.cell(145, 10, "Total", 1, 0, 'R')
        pdf.cell(35, 10, f"${total:,.2f}", 1, 1, 'R')
     # -- Fin seccion de vendedor -- 

 # --- SECCIÓN PARA REPORTE VENTAS ---
    elif tipo == 'reporte_ventas':
        # Columnas: Tienda, Documento, Fecha, Total Venta
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("Arial", "B", 10)
        pdf.cell(40, 10, "Tienda", 1, 0, 'C', fill=True)
        pdf.cell(50, 10, "Documento", 1, 0, 'C', fill=True)
        pdf.cell(40, 10, "Fecha", 1, 0, 'C', fill=True)
        pdf.cell(50, 10, "Total Venta", 1, 1, 'C', fill=True)

        pdf.set_text_color(0, 0, 0)
        pdf.set_font("Arial", size=10)
        for fila in datos:
            total_venta_formateado = f"${fila['total_venta']:,.2f}"
            pdf.cell(40, 10, str(fila["tienda"]), 1, 0, 'L')
            pdf.cell(50, 10, str(fila["documento"]), 1, 0, 'L')
            pdf.cell(40, 10, fila["fecha"].strftime("%d-%m-%Y"), 1, 0, 'C')
            pdf.cell(50, 10, total_venta_formateado, 1, 1, 'R')
            total += fila["total_venta"]

        pdf.set_font("Arial", "B", 10)
        pdf.cell(130, 10, "Total General", 1, 0, 'R')
        pdf.cell(50, 10, f"${total:,.2f}", 1, 1, 'R')
        # -- Fin sección reporte ventas --

# -- Seccion para exportar tipo de factura en pdf ---
    elif tipo == 'factura-tipo':
        # Columnas: Cliente, Documento, Fecha, Monto, Día de Rango
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("Arial", "B", 10)
        pdf.cell(50, 10, "Cliente", 1, 0, 'C', fill=True)
        pdf.cell(40, 10, "Documento", 1, 0, 'C', fill=True)
        pdf.cell(30, 10, "Fecha", 1, 0, 'C', fill=True)
        pdf.cell(35, 10, "Monto", 1, 0, 'C', fill=True)
        pdf.cell(45, 10, "Día de Rango", 1, 1, 'C', fill=True)

        pdf.set_text_color(0, 0, 0)
        for fila in datos:
            pdf.set_font("Arial", size=9)
            pdf.cell(50, 10, str(fila.get("cliente", "")), 1, 0, 'L')
            pdf.set_font("Arial", size=10)
            pdf.cell(40, 10, str(fila.get("documento", "")), 1, 0, 'L')
            fecha_val = fila.get("fecha", "")
            fecha_str = str(fecha_val) if fecha_val else ""
            pdf.cell(30, 10, fecha_str, 1, 0, 'C')
            try:
                monto_val = float(fila.get("monto", 0))
            except Exception:
                monto_val = 0.0
            pdf.cell(35, 10, f"${monto_val:,.2f}", 1, 0, 'R')
            pdf.cell(45, 10, str(fila.get("rango_dia", "")), 1, 1, 'C')

    # --- Salida del PDF en memoria (común para todos los tipos) ---
    pdf_bytes = pdf.output(dest='S').encode('latin1')
    buffer = BytesIO(pdf_bytes)
    buffer.seek(0)
    return buffer, nombre_archivo



# Ejemplo de uso:
# encabezados = ['Documento', 'Fecha', 'Cliente', 'Valor']
# datos = [
#     ['DOC001', '2023-01-01', 'Juan', 100.00],
#     ['DOC002', '2023-01-02', 'Ana', 200.00]
# ]
# exportar_pdf(encabezados, datos, 'reporte.pdf')

# Si necesitas probar la generación de PDF, puedes descomentar y usar el siguiente bloque:
# if __name__ == "__main__":


# crear la factura que imprimen para ventas

"""
|---------- LOGO: REFRIPARTES ------------------|
|  RNC:                                         |    
|  Direccion:                                   |
|  Telefono:                                    |
|  Correo:                                      | 
|  Web:                                         |
|-----------------------------------------------|

|----------  CLIENTE ----------------------|
|  NOMBRE:                                 |  
|  RNC:                                    |    
|  Direccion:                              |
|  Telefono:                               |
|  Correo:                                 | 
|                                          |
|------------------------------------------|


|---------- COMPROBANTE FISCAL -----------|
|  NCF: E320000001                        | 
|-----------------------------------------|

|----------  FACTURA --------------------|
|  NUMERO FACTURA:                       |  
|  FECHA:                                |
|  CODIGO VENDEDOR:                      |
|  NOMBRE VENDEDOR:                      |
|  CONDICIONES DE PAGO:                  |
|----------------------------------------|

|----------  ARTICULOS VENDIDOS -----------------------------------------------|
|  CODIGO | DESCRIPCION | CANTIDAD | PRECIO | IMPORTE | ITBIS | TOTAL |        |
|------------------------------------------------------------------------------|

|----------  TOTALES -------------------|
|  SUBTOTAL RD$:                        |
|  ITBIS RD$:                           |
|  TOTAL RD$:                           |
|---------------------------------------|
"""
