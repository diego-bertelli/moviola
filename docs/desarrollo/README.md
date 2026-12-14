# Documentación de diseño de Moviola

Esta carpeta junta lo que hay que saber para cambiar Moviola sin romperla: qué tiene que hacer, cómo está armada, por dónde se habla con ella, qué puede salir mal, cómo se prueba y cómo se publica. Para **usarla**, el lugar es el [manual](../MANUAL.md); para **correrla desde el código**, [`../DESARROLLO.md`](../DESARROLLO.md).

## Qué hay

| Documento | Qué contesta | Guía que sigue |
| --- | --- | --- |
| [`REQUISITOS.md`](REQUISITOS.md) | Qué tiene que hacer el programa, para quién y con qué calidad. Cada requisito, con la prueba que lo comprueba | [ISO/IEC/IEEE 29148](https://www.iso.org/standard/72089.html) |
| [`ARQUITECTURA.md`](ARQUITECTURA.md) | Cómo está partido, qué habla con qué y dónde corre | [arc42](https://arc42.org/overview) y el nivel de contenedores del [modelo C4](https://c4model.com/diagrams) |
| [`INTERFACES.md`](INTERFACES.md) | El servidor local, la API, el archivo `.moviola`, el contrato con Fotos y la línea de comandos | [IEEE 1016](https://standards.ieee.org/ieee/1016/4502) |
| [`AMENAZAS.md`](AMENAZAS.md) | Qué se protege, de quién, cada defensa con su prueba y lo que queda abierto | Las cuatro preguntas del [modelado de amenazas de OWASP](https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html) |
| [`PRUEBAS.md`](PRUEBAS.md) | Qué prueba cada grupo, dónde se corre, qué no se cubre y cuándo alcanza para publicar | [ISO/IEC/IEEE 29119-3](https://www.iso.org/standard/79429.html) |
| [`PUBLICAR.md`](PUBLICAR.md) | El procedimiento para sacar una versión, paso a paso | Las reglas del proyecto |
| [`DECISIONES.md`](DECISIONES.md) | Por qué se eligió cada cosa, por fecha | Una bitácora, en el espíritu de los [ADR](https://www.martinfowler.com/bliki/ArchitectureDecisionRecord.html) |
| [`ANDROID.md`](ANDROID.md) | Plan y estado de la versión para el teléfono | |

Históricos, que sirven de antecedente: [`CONTRATO.md`](CONTRATO.md) (el contrato de la primera etapa; lo reemplaza `INTERFACES.md`), [`AUDITORIA-F8.md`](AUDITORIA-F8.md), [`PLAN-FUNCIONES.md`](PLAN-FUNCIONES.md), [`PLAN-ARREGLOS-GRANDES.md`](PLAN-ARREGLOS-GRANDES.md) y [`PROPUESTAS.md`](PROPUESTAS.md).

Fuera de esta carpeta: [`SECURITY.md`](../../SECURITY.md) (cómo avisar de un problema y qué promete el diseño), [`CONTRIBUTING.md`](../../CONTRIBUTING.md), [`CHANGELOG.md`](../../CHANGELOG.md) y [`LICENCIA.md`](../../LICENCIA.md).

## Lo que no hay, a propósito

Las normas describen más documentos de los que un proyecto de una persona necesita. Estos se dejaron afuera:

| Documento | Por qué no |
| --- | --- |
| Plan de gestión del proyecto, de riesgos y de configuración | No hay equipo, presupuesto ni fechas que coordinar. Git y las reglas de trabajo cubren la configuración |
| Requisitos de negocio y de interesados, por separado | Quien decide y quien usa caben en una tabla de `REQUISITOS.md` |
| Diagramas de componentes y de código (niveles 3 y 4 de C4) | Se desactualizan con cada cambio. La tabla de bloques y los comentarios del código alcanzan |
| Casos de prueba escritos uno por uno | Cada prueba automática ya es el caso, y dice en palabras qué comprueba |
| Manual de operación y de soporte | No hay un servicio corriendo: el programa vive en la máquina de cada persona |
| Una ficha por cada decisión | Ya hay una bitácora. Pasarla a fichas es trabajo sin lector |

## Cómo se mantiene

Estos documentos describen el programa como está: los datos salen del código y de las pruebas. Un documento de diseño que nadie actualiza es peor que no tenerlo, así que cada uno se revisa cuando cambia lo que describe:

| Si cambia… | Se revisa |
| --- | --- |
| Una función que ve el usuario | `REQUISITOS.md` y el manual |
| Un módulo, una plataforma o una dependencia | `ARQUITECTURA.md` |
| Un método de la API, una ruta del servidor o una clave del `.moviola` | `INTERFACES.md` |
| Algo que recibe rutas o archivos de afuera, o una descarga | `AMENAZAS.md` |
| Una prueba nueva o una que deja de fallar | `PRUEBAS.md` y la tabla de `DESARROLLO.md` |
| Los pasos para armar o publicar | `PUBLICAR.md` |

Y todos juntos, en la auditoría de cada versión.

## Pendiente

- «Cómo está armado», en `DESARROLLO.md`, quedó en la 1.4: no nombra el modo Fotos, la interfaz única, Android ni el selector de archivos. `ARQUITECTURA.md` está al día.
- La tabla de pruebas de `DESARROLLO.md` describe 48 de los 90 archivos.
- Para decidir: si los requisitos que hoy no se cumplen quedan anotados en `REQUISITOS.md` o pasan a pedidos en GitHub, y los criterios de «cuándo alcanza para publicar» de `PRUEBAS.md`, que son una propuesta.
