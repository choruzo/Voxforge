# Hoja de escucha ciega M1 — evaluación humana pendiente

- **Run:** `2026-12-18T13-43-40Z`
- **Estado:** `pendiente_escucha_humana`
- **Muestras ciegas:** `18` (archivos `SAMPLE_01.wav`..`SAMPLE_18.wav` en `artifacts/m1/listening_pack/`).
- **Clave de desenmascarado:** `artifacts/m1/listening_pack/blind_key.json` (fuera de `docs/`; no leerla antes de puntuar).
- **Objetivo:** evaluar inteligibilidad, prosodia, léxico/números/siglas, naturalidad y artefactos acústicos, incluyendo la comparación FP32 vs Q8_0 y `text_norm` OFF vs ON. La retro-transcripción automática (CrispASR + Cohere Nano Q4_K) es solo auxiliar y **no** sustituye esta escucha.

## Escala de puntuación (1–5)

Puntúe cada dimensión de forma independiente (5 = correcto, sin defectos; 4 = defecto leve; 3 = defecto perceptible; 2 = defecto grave; 1 = fallo total o ininteligible). Registre los defectos concretos usando la taxonomía de `docs/validation.md` (`D-PHON`, `D-SESEO`, `D-OMIT`, `D-HALL`, `D-TRUNC`, `D-PROSO`, `D-NUM`, `D-ACRO`, `D-CODE`, `D-VOICE`, `D-ART`).

| Dimensión | Qué evalúa |
|---|---|
| `D-PHON` | Corrección fonética y **distinción castellana** `/θ/` vs `/s/` (caza/casa, cierra/sierra, cocer/coser, zumo/sumo); no se deduce del ASR. |
| `D-PROS` | Prosodia: entonación de preguntas `¿…?` y exclamaciones `¡…!`, pausas, ritmo y continuidad entre chunks. |
| `D-LEX` | Léxico y pronunciación de números, fechas, horas, moneda, unidades, siglas, términos IT, *code-switching* y diccionario configurable. |
| `D-NAT` | Naturalidad global de la voz y ausencia de cortes o repeticiones. |
| `D-ART` | Artefactos acústicos: clics, ruido, saturación, silencios anómalos, cortes metálicos o truncamientos. |

## Datos del evaluador (rellenar por la persona oyente)

- Oyente (nombre o identificador): 
- Fecha: 
- Lengua nativa / variante: 
- Dispositivo de escucha: 

## Hoja de evaluación

| Muestra | Texto original | Lectura esperada (referencia hablada) | D-PHON (1–5) | D-PROS (1–5) | D-LEX (1–5) | D-NAT (1–5) | D-ART (1–5) | Defectos observados (D-*) | Notas |
|---|---|---|---|---|---|---|---|---|---|
| `SAMPLE_01.wav` | El servicio escucha en 127.0.0.1:8080 con v2.14.3, guarda los datos en /datos/Voxforge y opera en el rango -5 a 12 °C. | El servicio escucha en ciento veintisiete punto cero punto cero punto uno dos puntos ocho mil ochenta con versión dos punto catorce punto tres, guarda los datos en /datos/vóxforch y opera en el rango menos cinco a doce grados Celsius. |  |  |  |  |  |  |  |
| `SAMPLE_02.wav` | Hace 21 días pagamos 100 euros; el contrato es de 101 años, el primer servidor es el 1.º y la tercera prueba es la 3.ª. | Hace veintiún días pagamos cien euros; el contrato es de ciento un años, el primer servidor es el primero y la tercera prueba es la tercera. |  |  |  |  |  |  |  |
| `SAMPLE_03.wav` | La reunión es el 18/12/2026 a las 14:30 h, sube un 99,5 % y cuesta 1.250,75 €. | La reunión es el dieciocho de diciembre de dos mil veintiséis a las dos y media, sube un noventa y nueve coma cinco por ciento y cuesta mil doscientos cincuenta euros con setenta y cinco céntimos. |  |  |  |  |  |  |  |
| `SAMPLE_04.wav` | Perdona, ¿me puedes decir dónde está la parada del autobús que va a la plaza del centro a las siete y cuarto? | Perdona, ¿me puedes decir dónde está la parada del autobús que va a la plaza del centro a las siete y cuarto? |  |  |  |  |  |  |  |
| `SAMPLE_05.wav` | El pipeline de streaming llama al endpoint del runtime y procesa cada chunk con el benchmark en local. | El pipeline de estriming llama al endpoint del runtime y procesa cada chunk con el bénchmark en local. |  |  |  |  |  |  |  |
| `SAMPLE_06.wav` | El servidor HTTP devuelve código 422 con RTF de 0,35 en CPU Ryzen 7 7730U usando Docker y JSON. | El servidor hache te te pe devuelve código cuatrocientos veintidós con erre te efe de cero coma treinta y cinco en ce pe ú raizen siete siete mil setecientos treinta u usando dóker y jota ese o ene. |  |  |  |  |  |  |  |
| `SAMPLE_07.wav` | La caza no es la casa, cierra no es sierra, cocer no es coser y el zumo no es sumo. | La caza no es la casa, cierra no es sierra, cocer no es coser y el zumo no es sumo. |  |  |  |  |  |  |  |
| `SAMPLE_08.wav` | El equipo de Voxforge prepara una demo del prototipo de síntesis de voz para español peninsular que corre en la CPU, revisa la versión v2.14.3, comprueba que el servidor HTTP responde en 14 ms, mide un 99,5 % de disponibilidad con 4,5 GiB de memoria, prueba el streaming, la API y un benchmark con 5 repeticiones, y verifica la cancelación al desconectar un cliente y el cierre limpio del runtime. | El equipo de vóxforch prepara una demo del prototipo de síntesis de voz para español peninsular que corre en la ce pe ú, revisa la versión dos punto catorce punto tres, comprueba que el servidor hache te te pe responde en catorce milisegundos, mide un noventa y nueve coma cinco por ciento de disponibilidad con cuatro coma cinco gibibytes de memoria, prueba el estriming, la a pe i y un bénchmark con cinco repeticiones, y verifica la cancelación al desconectar un cliente y el cierre limpio del runtime. |  |  |  |  |  |  |  |
| `SAMPLE_09.wav` | La caza no es la casa, cierra no es sierra, cocer no es coser y el zumo no es sumo. | La caza no es la casa, cierra no es sierra, cocer no es coser y el zumo no es sumo. |  |  |  |  |  |  |  |
| `SAMPLE_10.wav` | El equipo de Voxforge prepara una demo del prototipo de síntesis de voz para español peninsular que corre en la CPU, revisa la versión v2.14.3, comprueba que el servidor HTTP responde en 14 ms, mide un 99,5 % de disponibilidad con 4,5 GiB de memoria, prueba el streaming, la API y un benchmark con 5 repeticiones, y verifica la cancelación al desconectar un cliente y el cierre limpio del runtime. | El equipo de vóxforch prepara una demo del prototipo de síntesis de voz para español peninsular que corre en la ce pe ú, revisa la versión dos punto catorce punto tres, comprueba que el servidor hache te te pe responde en catorce milisegundos, mide un noventa y nueve coma cinco por ciento de disponibilidad con cuatro coma cinco gibibytes de memoria, prueba el estriming, la a pe i y un bénchmark con cinco repeticiones, y verifica la cancelación al desconectar un cliente y el cierre limpio del runtime. |  |  |  |  |  |  |  |
| `SAMPLE_11.wav` | El servidor HTTP devuelve código 422 con RTF de 0,35 en CPU Ryzen 7 7730U usando Docker y JSON. | El servidor hache te te pe devuelve código cuatrocientos veintidós con erre te efe de cero coma treinta y cinco en ce pe ú raizen siete siete mil setecientos treinta u usando dóker y jota ese o ene. |  |  |  |  |  |  |  |
| `SAMPLE_12.wav` | La reunión es el 18/12/2026 a las 14:30 h, sube un 99,5 % y cuesta 1.250,75 €. | La reunión es el dieciocho de diciembre de dos mil veintiséis a las dos y media, sube un noventa y nueve coma cinco por ciento y cuesta mil doscientos cincuenta euros con setenta y cinco céntimos. |  |  |  |  |  |  |  |
| `SAMPLE_13.wav` | Medimos 24 kHz y 16 ms con 4,5 GiB de memoria a 37 °C usando la API, la CPU, TTS, HTTP y JSON. | Medimos veinticuatro kilohercios y dieciséis milisegundos con cuatro coma cinco gibibytes de memoria a treinta y siete grados Celsius usando la a pe i, la ce pe ú, te te ese, hache te te pe y jota ese o ene. |  |  |  |  |  |  |  |
| `SAMPLE_14.wav` | Medimos 24 kHz y 16 ms con 4,5 GiB de memoria a 37 °C usando la API, la CPU, TTS, HTTP y JSON. | Medimos veinticuatro kilohercios y dieciséis milisegundos con cuatro coma cinco gibibytes de memoria a treinta y siete grados Celsius usando la a pe i, la ce pe ú, te te ese, hache te te pe y jota ese o ene. |  |  |  |  |  |  |  |
| `SAMPLE_15.wav` | El pipeline de streaming llama al endpoint del runtime y procesa cada chunk con el benchmark en local. | El pipeline de estriming llama al endpoint del runtime y procesa cada chunk con el bénchmark en local. |  |  |  |  |  |  |  |
| `SAMPLE_16.wav` | El servicio escucha en 127.0.0.1:8080 con v2.14.3, guarda los datos en /datos/Voxforge y opera en el rango -5 a 12 °C. | El servicio escucha en ciento veintisiete punto cero punto cero punto uno dos puntos ocho mil ochenta con versión dos punto catorce punto tres, guarda los datos en /datos/vóxforch y opera en el rango menos cinco a doce grados Celsius. |  |  |  |  |  |  |  |
| `SAMPLE_17.wav` | Perdona, ¿me puedes decir dónde está la parada del autobús que va a la plaza del centro a las siete y cuarto? | Perdona, ¿me puedes decir dónde está la parada del autobús que va a la plaza del centro a las siete y cuarto? |  |  |  |  |  |  |  |
| `SAMPLE_18.wav` | Hace 21 días pagamos 100 euros; el contrato es de 101 años, el primer servidor es el 1.º y la tercera prueba es la 3.ª. | Hace veintiún días pagamos cien euros; el contrato es de ciento un años, el primer servidor es el primero y la tercera prueba es la tercera. |  |  |  |  |  |  |  |

## Cierre de la evaluación

- Muestras escuchadas: ____ / 18
- Defectos críticos detectados (si alguno): 
- Observaciones sobre `text_norm` OFF vs ON: 
- Observaciones sobre FP32 vs Q8_0: 
- Observaciones sobre Castilian 24L vs Spanish 6L: 
- Firma / fecha: 

**Estado final:** `pendiente_escucha_humana` — no se han inventado ni rellenado puntuaciones.
