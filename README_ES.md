# Dell Inspiron 15 3515 — recuperación del BIOS SPI (1.28.0 → 1.39.0)

**Método experimental. Resultado real en una sola unidad. No es una herramienta de Dell ni una solución universal.**

## Qué pasó

- El equipo entraba al BIOS y detectaba el SSD, pero Windows Boot Manager mostraba "Windows Boot Manager has been blocked by the current security policy". Los ajustes de Secure Boot no persistían.
- Después de un reinicio forzado, dejó de completar el POST: pantalla sin imagen y tres destellos ámbar seguidos de uno blanco (3,1). La revisión de placa de ese equipo no tenía pila RTC independiente visible.
- Dell documenta el patrón 3,1 como un problema de batería CMOS/RTC. En este caso, modificar únicamente el APOB no solucionó el problema.
- La recuperación que sí funcionó fue construir una imagen completa de 16 MiB con BIOS 1.39.0, conservando tres sectores/rangos específicos del respaldo de la misma placa. Tras grabar y verificar el chip, la computadora volvió a arrancar y Windows comenzó a finalizar una actualización.
- El resultado no demuestra que el firmware sea la causa de todos los errores 3,1, ni que una reparación física del RTC sea innecesaria en otros equipos.

## Antes de continuar

Este procedimiento está dirigido a técnicos con experiencia en programación SPI, en equipos propios o autorizados para reparar. Una grabación errónea puede dejar la placa inutilizable. No usar para eliminar contraseñas ni eludir controles del propietario. Si hay BitLocker, contar previamente con la clave de recuperación; no borrar el TPM. La configuración de BIOS y las variables de arranque pueden restaurarse a valores de fábrica.

Primero, intentar el mecanismo oficial de recuperación de Dell si el equipo lo permite: recuperar el BIOS con Ctrl+Esc y el archivo oficial RCV en un USB FAT32 siguiendo la guía oficial. Consultar también el diagnóstico de LEDs y la alimentación del RTC. No utilizar programación externa como primera opción si está disponible la vía oficial.

## 1. Preparación

- Inspiron 15 3515 con la misma disposición interna de flash y versión de origen **1.28.0** (única combinación validada en el caso). El programa rechaza otras versiones/modelos/disposiciones. No usarlo para otros modelos o para una variante de placa diferente.
- Chip identificado físicamente: Winbond W25Q128FW, 128 Mbit = 16 MiB, 1,8 V nominal en el equipo probado. Confirmar la referencia exacta del chip en cada computadora. No asumir que placas de aspecto similar usan la misma tensión.
- Programador SPI compatible (en la reparación se utilizó un CH341A), pinza SOIC8 adecuada o instalación en zócalo, adaptador de **1,8 V que también convierta niveles lógicos**. Para el W25Q128FW, VCC de funcionamiento es 1,65–1,95 V. Confirmar que la alimentación y las señales no excedan los límites de su hoja de datos.
- Otro equipo con Python 3 (no requiere paquetes adicionales), software AsProgrammer u otro compatible con el programador.
- Descarga oficial de Dell para Inspiron 3515: versión 1.39.0. Descargar tanto el EXE como el RCV. La herramienta comprueba que ambos contienen exactamente el mismo payload de firmware que se usó en la reparación. Obtenerlos del sitio de Dell, no de mirrors desconocidos. Verificar la firma del EXE y los checksums que publique Dell si están disponibles.

Drivers Dell: https://www.dell.com/support/home/es-ar/product-support/product/inspiron-15-3515-laptop/drivers

Descargar la versión 1.39.0 desde la categoría BIOS (consultar versiones anteriores si la reemplazó otra actualización).

## 2. Respaldar el chip

1. Hacer cualquier respaldo disponible de los datos del SSD. Apagar el equipo; desconectar cargador y batería principal. Si hubiera otra fuente de alimentación de placa, aislarla según el manual de servicio. No alimentar la placa desde el cargador/batería mientras se conecta el programador.
2. Con el programador sin USB, conectar correctamente el adaptador de tensión y la pinza; comprobar la orientación del pin 1 y que todas las señales sean compatibles con el chip. Conectar el programador al USB.
3. Identificar el chip con el software y elegir exactamente el dispositivo físico de 16 MiB y tensión apropiada.
4. Leer el chip completo y guardar como `read1.bin`.
5. Hacer una segunda lectura independiente y guardarla como `read2.bin`. Deben coincidir byte a byte. No se trata de duplicar el mismo archivo: son dos lecturas físicas separadas.
6. Guardar copias de los originales a salvo. Si ambas lecturas difieren, **no borrar, no escribir**. Corregir contacto, conexión y niveles eléctricos. Si es inestable en circuito, recurrir a un técnico con experiencia en desoldar y leer fuera de placa.
7. Mantener ambos respaldos privados. Pueden contener Service Tag, licencia OEM, información TPM y configuración de seguridad.

## 3. Generar el archivo de tu equipo

Descomprimir este paquete en una carpeta y copiar los cuatro archivos:

- `read1.bin`
- `read2.bin`
- `Inspiron_3515_1.39.0.exe`
- `BIOS_IMG.rcv` (renombrar el RCV descargado si tiene otro nombre).

En Windows: instalar Python 3 desde https://www.python.org/downloads/ y ejecutar `BUILD_WINDOWS.bat`.

O desde una terminal situada en la carpeta:

```
python build_bios.py
```

En un sistema que use python3 en vez de python:

```
python3 build_bios.py
```

También se pueden indicar rutas distintas con `python build_bios.py --help`.

Si aparece SUCCESS, genera `Inspiron3515_1.39.0_PRIVATE.bin` con el tamaño de **16.777.216 bytes** e informa CRC32 y SHA-256. Anotar el CRC32: será diferente para cada placa. No utilizar un archivo generado si se informó STOP. El programa no programará nada por su cuenta ni sobrescribirá respaldos.

### Detalles técnicos

El componente Insyde `$_IFLASH_BIOSIMG` contiene el payload completo de 16 MiB. Los dos contenedores de Dell que se usaron tenían el mismo SHA-256 del payload:

```
f8cb4bbeadb6808bddc45a26f6ab5defc16f606406006bc147d7a5587e6bafca
```

Esto es el hash calculado durante la reparación, no un checksum de contenedor publicado por Dell. El script restringe la imagen destino a ese payload, comprueba modelo, versión, estructuras de directorios AMD y las cabeceras de volúmenes UEFI, y conserva estos rangos del propio respaldo (extremo final excluido):

| Desde | Hasta | Descripción inferida/verificada |
|---|---|---|
| 0x000000 | 0x001000 | Identificación de fábrica, incluido Service Tag |
| 0x041000 | 0x061000 | Datos no volátiles del PSP, relacionados con fTPM |
| 0xC8A000 | 0xC8B000 | Datos de activación OEM de Windows, si existen |

El resto se toma del firmware oficial, incluidos los valores iniciales de las variables y el APOB vacío (0x465000–0x475000). No se modifica el código firmado de la actualización. Esto no es una comprobación criptográfica integral de la imagen final ni confirma qué otros datos específicos pueden regenerarse. No se garantiza conservar el estado de BitLocker ni otras variables de usuario.

La herramienta se ensayó creando un archivo **idéntico byte por byte al BIN que hizo arrancar la unidad reparada**. No se ha ensayado en otras placas. La licencia OEM y los dumps de esa unidad no forman parte del paquete.

## 4. Grabar

1. Mantener cargador y batería desconectados. Si se movió la pinza desde el respaldo, verificar otra vez el contacto comparando el respaldo original con el contenido del chip **antes de borrar**.
2. Abrir el BIN nuevo, no el EXE ni el RCV, en el software de programación. Confirmar tamaño de 16 MiB y CRC32 igual al informado por el generador. No comparar el chip original contra el BIN nuevo: naturalmente difieren.
3. En AsProgrammer, sobre el chip correcto, ejecutar la secuencia de desprotección de escritura **del chip SPI** (si es necesaria), borrado, comprobación de chip vacío, escritura y verificación. Si el menú encadena borrado/escritura/verificación, confirmar que termina con verificación exitosa. No modificar otros ajustes del chip fuera de los necesarios.
4. Si hay error en una etapa, no intentar arrancar con una grabación incompleta. Revisar la comunicación; si es posible, restaurar de forma verificada el respaldo original. No acumular intentos a ciegas.
5. Tras una verificación completa sin errores, desconectar primero el USB del programador, retirar la pinza y reconectar batería y cargador.

## 5. Primer arranque

Encender normalmente. Dar tiempo al primer arranque; en el caso se recomendó esperar hasta 5 minutos. Si Windows está actualizando o el firmware muestra progreso, mantener alimentación y dejar que termine. No hacer otro reinicio forzado. Comprobar:

- BIOS 1.39.0, Service Tag correcto, SSD detectado y arranque UEFI.
- Activación de Windows y estado de BitLocker (no limpiar TPM).
- Fecha y hora; configuraciones de arranque y Secure Boot; ejecutar ePSA con F12 si hay dudas.
- Apagado y nuevo arranque normales.

Si sigue el código 3,1, no insistir con más flashes: revisar la alimentación RTC y otras causas de placa. El método no reemplaza el diagnóstico electrónico.

## Referencias

- Dell, recuperación oficial del BIOS: https://www.dell.com/support/kbdoc/es-es/000132453/recuperaci-n-del-bios-en-una-computadora-o-tableta-dell-despu-s-de-una-falla-de-arranque-o-post
- Dell, códigos LED Inspiron: https://www.dell.com/support/kbdoc/en-us/000140521/a-reference-guide-to-the-inspiron-notebook-diagnostic-indicators
- Winbond W25Q128FW, hoja de datos (copia en distribuidor): https://media.digikey.com/pdf/Data%20Sheets/Winbond%20PDFs/W25Q128FW_Rev.K_May18%2C2017.pdf
- Guía técnica de AMD PSP y directorios, coreboot: https://doc.coreboot.org/soc/amd/psp_integration.html
- Formato Insyde iFlash: https://github.com/platomav/BIOSUtilities/blob/main/biosutilities/insyde_ifd_extract.py

**Compartir solamente este ZIP y el procedimiento. No publicar el BIN generado ni los respaldos originales de ninguna computadora.**
