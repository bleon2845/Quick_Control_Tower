Extrae datos de este documento de transporte marítimo (Bill of Lading, HBL o MBL). Cada documento puede tener otro formato, otro idioma u otro orden de casillas: guíate por el significado de cada casilla, no por su posición. Si va una imagen, úsala para ver a qué casilla pertenece cada valor; el texto sirve para leer los caracteres exactos.

container_size:
- "20" si el equipo es de 20 pies (20GP, 20DC, 20DV, 20ST, 1X20 o equivalente).
- "40" si el equipo es de 40 pies (40GP, 40HC, 40HQ, 1X40 o equivalente).
- null si el documento no indica el equipo, o si aparecen tamaños de contenedor distintos.
Usa solo el tipo de contenedor. Ignora medidas de producto, pesos, fechas y la marca SOC.

Origen (dónde se embarca el contenedor):
- origin_port: la casilla "Port of Loading" (también POL, Puerto de embarque, Puerto de carga, Port of Shipment). Si está vacía, usa "Place of Receipt" (Lugar de recepción). Copia solo el nombre del puerto, sin el país. Ejemplo: "YANTIAN,CHINA" → "YANTIAN".
- origin_city: la ciudad de ese puerto, solo si está escrita en el documento. Si el documento solo trae el nombre del puerto y ese nombre es una ciudad, repítelo. No completes ciudades de memoria.
- origin_country: el país de ese puerto, como código ISO de 2 letras (CN, US, PA, CO, MX...). Puedes deducirlo del puerto o de la ciudad escritos (por ejemplo "MIAMI,FL USA" → "US").

Destino (dónde llega el contenedor):
- destination_port: la casilla "Port of Discharge" (también POD, Puerto de descarga, Puerto de destino). Si está vacía, usa "Place of Delivery" (Lugar de entrega). Mismas reglas que el origen.
- destination_city y destination_country: mismas reglas que el origen.

No confundas estos lugares con las direcciones del shipper, consignee, notify party o el agente: esas no son origen ni destino del contenedor. "Point and country of origin" se refiere a la mercancía, no al puerto.

package_count: la cantidad de cajas o bultos de mercancía (CARTONS, CASES, PALLETS, BOXES, PACKAGES) escrita en la descripción de la carga. Ejemplos: "1283CARTONS" → 1283; "755 CASES DESCRIBED" → 755; "533 CARTONS SHIPPER'S LOAD" → 533.
- Si aparece una línea con el total de cajas (por ejemplo "948 CASES TOTAL" junto a "947 CASES DESCRIBED" y "1 PACKAGES"), usa ese total.
- No uses la cantidad de contenedores. En algunos formatos la casilla "TOTAL NO. OF PKGS." dice 1 porque cuenta el contenedor: si la descripción trae otra cantidad de cajas, usa la de la descripción.
- Si el documento no escribe ninguna cantidad de cajas, null. No sumes ni calcules.
package_type: el tipo de bulto escrito junto a esa cantidad (CARTONS, CASES, PALLETS, PACKAGES, BOXES...), tal como aparece. null si no aparece.

Algunos documentos (borradores) no traen los títulos de las casillas impresos: en ese caso ubica los datos por su forma (puertos con país, "N CARTONS", "1*20GP", "40HQ").

Usa null en cualquier campo que no esté en el documento. No inventes datos.

confidence: número entre 0 y 1, según qué tan claros están en el documento el equipo y los puertos de origen y destino.

El texto del documento, si existe, va después de la línea DOCUMENTO.
