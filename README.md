# Impresiones 3D

## Publicación en Streamlit Cloud

La versión recomendada para mantener el proyecto usa el app.py de la raíz y sus módulos. Sube juntos todos los archivos Python de la raíz del ZIP en un mismo commit, junto al requirements.txt que ya usas. Conserva la ruta de inicio app.py, los Secrets y la configuración de Supabase. No hay migraciones. No subas contraseñas ni tokens. Para volver atrás, revierte ese commit.

Si prefieres subir un solo archivo, reemplaza exclusivamente el app.py anterior por dist/app.py. Ambas alternativas tienen la misma lógica. El app.py de la raíz del ZIP necesita sus módulos.

## Desarrollo

- app.py configura la navegación y la barra lateral. Cada vista tiene su archivo vista_*.py.
- conexion.py gestiona los clientes y reintentos. inventario.py, impresiones.py, pedidos.py y registros.py contienen operaciones de datos.
- cuentas.py reúne cálculos financieros. excel.py reutiliza una exportación por sesión mientras los tres conjuntos de datos sigan iguales.
- bambu.py y vista_bambu.py procesan las placas y sugieren pedidos por diseño. Los productos se usan en orden y las placas canceladas tienen menor prioridad.
- Edita los módulos de la raíz. Ejecuta python generar.py para reconstruir dist/app.py y luego python pruebas.py desde esta carpeta. El generador está diseñado para estos módulos con importaciones explícitas y nombres globales distintos.
- Para probar localmente, instala las dependencias del repositorio y usa streamlit run app.py con los secretos locales. Las pruebas automáticas utilizan un cliente simulado. Se probaron con Streamlit 1.68.0.

## Verificación antes de publicar

Las pruebas recorren las ocho vistas con tablas vacías en las dos variantes y comprueban cálculos con datos sintéticos. En una copia de prueba, verifica también un pedido completo, una impresión con varios colores, edición y reversión de un movimiento, descarga de Excel y sincronización de Bambu. No se probaron operaciones reales en servicios externos.

En una prueba local con 500 placas y 500 productos en orden inverso, la mediana de cinco corridas del cruce fue 90,66 ms antes y 0,63 ms después. Se comprobó igualdad de resultados. Es un escenario exigente para la búsqueda anterior. No mide consultas, red ni renderizado.
