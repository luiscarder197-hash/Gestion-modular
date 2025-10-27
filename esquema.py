from pydantic import BaseModel
from datetime import date
from typing import List

# --- Esquemas para la Creación de Facturas ---

# Esquema para una línea de producto que se recibe del formulario
class FacturaDetalle(BaseModel):
    codigo_producto: str
    descripcion: str
    cantidad: int
    precio_unitario: float

# Esquema para la factura completa que se recibe del formulario
class Factura(BaseModel):
    documento: str
    fecha: date
    cliente_nombre: str
    cliente_rnc: str
    vendedor: str
    detalles: List[FacturaDetalle]
    total_importe: float
    total_itbis: float
    total_final: float

# --- Esquemas para la Respuesta de la API --- 
