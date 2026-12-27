# Inventario de documentos fuente

Generado por `python -m jarvis.ingestion.inventory_report` sobre `data/manuals/`.
Todo el análisis es local: no se envió ningún documento a servicios externos.

## Resumen

- Archivos: 33 (31 contenidos distintos por SHA-256).
- Páginas (contando duplicados): 1221.
- Grupos de duplicados exactos: 2.
- Archivos con páginas de menos de 50 caracteres: 1.
- Archivos con error de lectura: 0.

## Duplicados exactos

- Canónica: `Quectel_BC660K-GL&BC950K-GL_HTTP(S)_Application_Note_V1.1.pdf`
  - alias: `Quectel_BC660K-GL_BC950K-GL_HTTP(S)_Application_Note_V1.1.pdf`
- Canónica: `Quectel_BC660K-GL&BC950K-GL_MQTT_Application_Note_V1.2.pdf`
  - alias: `Quectel_BC660K-GL_BC950K-GL_MQTT_Application_Note_V1.2.pdf`

## Piloto (config/corpus.yaml)

| document_id | archivo | verificación |
|---|---|---|
| quectel-at-commands-v1-5 | Quectel_BC660K-GL&BC950K-GL_AT_Commands_Manual_V1.5.pdf | ok |
| quectel-mqtt-v1-2 | Quectel_BC660K-GL&BC950K-GL_MQTT_Application_Note_V1.2.pdf | ok |
| quectel-psm-v1-0 | Quectel_BC660K-GL&BC950K-GL_PSM_Application_Note_V1.0.pdf | ok |
| quectel-network-searching-v1-1 | Quectel_BC660K-GL&BC950K-GL_Network_Searching_Scheme_Introduction_V1.1.pdf | ok |
| quectel-http-s-v1-1 | Quectel_BC660K-GL&BC950K-GL_HTTP(S)_Application_Note_V1.1.pdf | ok |
| quectel-coap-v1-1 | Quectel_BC660K-GL&BC950K-GL_CoAP_Application_Note_V1.1.pdf | ok |

## Archivos

Páginas de poco texto: señal de revisión manual, no prueba de que sean escaneadas.

| archivo | MB | páginas | páginas con poco texto | notas |
|---|---:|---:|---|---|
| 0943012b273d980caeb0844538dace92.pdf | 1.10 | 31 |  | avisos del motor: 1 tipo(s) |
| AN_396_FTDI_Drivers_Installation_Guide_for_Windows_10_11.pdf | 1.36 | 30 |  |  |
| BC660K-GL, BC950K-GL.pdf | 0.90 | 159 |  | avisos del motor: 1 tipo(s) |
| BC660K_NB1_TelecomAR_Consolidado.pdf | 0.14 | 4 | 3, 4 |  |
| BC660K_NB1_TelecomAR_Sequence.pdf | 0.00 | 2 |  |  |
| BC660K_NB1_TelecomAR_Sequence_FULL.pdf | 0.01 | 3 |  |  |
| BC660K_RAI_Transaction_Sequence.pdf | 0.00 | 1 |  |  |
| Quectel_Application Manual For Module Access to AWS IoT Platform.pdf | 3.16 | 28 |  |  |
| Quectel_BC660K-GL&BC66&BC66-NA_Compatible_Design_V1.1.pdf | 0.54 | 35 |  | avisos del motor: 1 tipo(s) |
| Quectel_BC660K-GL&BC66&BC66-NA_Compatible_Reference_Design_V1.0.pdf | 0.26 | 15 |  | avisos del motor: 1 tipo(s) |
| Quectel_BC660K-GL&BC680Z-EU_Compatible_Design_V1.0.pdf | 0.71 | 38 |  |  |
| Quectel_BC660K-GL&BC950K-GL_AT_Commands_Manual_V1.5.pdf | 0.86 | 166 |  | piloto; avisos del motor: 1 tipo(s) |
| Quectel_BC660K-GL&BC950K-GL_CoAP_Application_Note_V1.1.pdf | 0.24 | 32 |  | piloto; avisos del motor: 1 tipo(s) |
| Quectel_BC660K-GL&BC950K-GL_DFOTA_Application_Note_V1.2.pdf | 0.33 | 28 |  | avisos del motor: 1 tipo(s) |
| Quectel_BC660K-GL&BC950K-GL_HTTP(S)_Application_Note_V1.1.pdf | 0.23 | 32 |  | piloto; avisos del motor: 1 tipo(s) |
| Quectel_BC660K-GL&BC950K-GL_Log_Capture_Guide_V1.1.pdf | 0.65 | 26 |  | avisos del motor: 1 tipo(s) |
| Quectel_BC660K-GL&BC950K-GL_Low_Power_Design_Guide_V1.1.pdf | 0.37 | 27 |  | avisos del motor: 1 tipo(s) |
| Quectel_BC660K-GL&BC950K-GL_LwM2M_Application_Note_V1.2.pdf | 1.08 | 56 |  | avisos del motor: 1 tipo(s) |
| Quectel_BC660K-GL&BC950K-GL_MQTT_Application_Note_V1.2.pdf | 0.42 | 34 |  | piloto; avisos del motor: 1 tipo(s) |
| Quectel_BC660K-GL&BC950K-GL_Network_Searching_Scheme_Introduction_V1.1.pdf | 0.24 | 21 |  | piloto; avisos del motor: 1 tipo(s) |
| Quectel_BC660K-GL&BC950K-GL_PSM_Application_Note_V1.0.pdf | 0.44 | 18 |  | piloto; avisos del motor: 1 tipo(s) |
| Quectel_BC660K-GL&BC950K-GL_SSL_Application_Note_V1.1.pdf | 0.23 | 25 |  | avisos del motor: 1 tipo(s) |
| Quectel_BC660K-GL&BC950K-GL_TCP(IP)_Application_Note_V1.3.pdf | 0.36 | 43 |  | avisos del motor: 1 tipo(s) |
| Quectel_BC660K-GL&BC950K-GL_Terminal_Applications_Design_Note_V1.0.pdf | 0.19 | 18 |  | avisos del motor: 1 tipo(s) |
| Quectel_BC660K-GL&BC950K-GL_Throughput_Test_Guide_V1.2.pdf | 0.29 | 18 |  | avisos del motor: 1 tipo(s) |
| Quectel_BC660K-GL-TE-B_User_Guide_V1.0.pdf | 1.17 | 31 |  | avisos del motor: 1 tipo(s) |
| Quectel_BC660K-GL_Antenna_Tuning_Switch_Design_Guide_V1.0.pdf | 0.25 | 14 |  |  |
| Quectel_BC660K-GL_BC950K-GL_HTTP(S)_Application_Note_V1.1.pdf | 0.23 | 32 |  | duplicado de Quectel_BC660K-GL&BC950K-GL_HTTP(S)_Application_Note_V1.1.pdf; avisos del motor: 1 tipo(s) |
| Quectel_BC660K-GL_BC950K-GL_MQTT_Application_Note_V1.2.pdf | 0.42 | 34 |  | duplicado de Quectel_BC660K-GL&BC950K-GL_MQTT_Application_Note_V1.2.pdf; avisos del motor: 1 tipo(s) |
| Quectel_BC660K-GL_Hardware_Design_V1.5.pdf | 1.73 | 68 |  | avisos del motor: 1 tipo(s) |
| Quectel_BC660K-GL_Reference_Design_V1.1.pdf | 0.24 | 13 |  |  |
| e20e013d-ea30-45b9-a849-abb177d51969.pdf | 2.12 | 16 |  | avisos del motor: 1 tipo(s) |
| e5bcivsatkfbvd2wn8qgg5d07mc385q5.pdf | 0.75 | 123 |  | avisos del motor: 1 tipo(s) |
