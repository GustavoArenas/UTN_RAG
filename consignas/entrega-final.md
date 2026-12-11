# Trabajo Final Integrador - Asistente Autónomo Corporativo

**Curso:** Desarrollo Avanzado de Aplicaciones con LLMs (RAG y Agentes)
**Fuente:** `Consigna EFI---.pdf`

## Objetivo

Lograr un despliegue arquitectónico completo de un agente autónomo avanzado asistido por un sistema RAG corporativo de alta precisión y baja latencia. El prototipo simula un caso de negocio real y demuestra la capacidad del modelo para razonar y actuar de manera independiente sobre los datos de la empresa.

## Consigna

Los alumnos asumen el rol de **Arquitectos de IA** y construyen un **"Asistente de Inteligencia Interna"**. El sistema no solo responde preguntas basándose en documentos no estructurados de la empresa. También tiene la autonomía para tomar acciones consultando bases de datos tabulares, e integra así fuentes de conocimiento diversas y dinámicas.

## Setup y requisitos previos

### 1. Hardware y entorno de desarrollo local

- **Computadora estándar:** una notebook o PC tradicional alcanza. La carga pesada de inferencia y razonamiento se delega por red a modelos fundacionales (Gemini Pro, GPT-4o, Claude 3.5).
- **Entorno de ejecución:** Python 3.9+ instalado localmente.
- **IDE:** Visual Studio Code, PyCharm o Jupyter Notebooks. Estos últimos resultan cómodos para experimentar y probar nodos en LangGraph o LlamaIndex.

### 2. Bases de datos (el "mundo exterior")

No hace falta levantar servidores complejos ni costosos.

- **Base de datos vectorial:** se recomiendan los free tiers de Pinecone o Weaviate en la nube. Quien prefiera trabajar todo en local y tenga experiencia puede levantar Milvus con Docker.
- **Base de datos relacional (SQL):** para simular consultas tabulares del agente, lo más pragmático es SQLite local (un solo archivo, sin motores adicionales) o un proyecto gratuito en Supabase.

### 3. Gestión de APIs y costos operativos

- **Claves de acceso:** hay que crear cuentas de desarrollador y generar API Keys válidas para los modelos de razonamiento elegidos (OpenAI, Anthropic o Google).
- **Costos de experimentación:** las herramientas de orquestación y las bases de datos sugeridas son Open Source o gratuitas, pero el consumo de tokens de los LLMs tiene costo. Hay que contemplar un saldo mínimo, usualmente entre USD 5 y USD 10, para cubrir las múltiples peticiones del agente y las evaluaciones masivas con RAGAS.

## Actividades y entregables por fase

### Fase 1: Memoria Corporativa (RAG)

- Implementar chunking avanzado, con especial atención a **Parent-Document Retrieval**.
- Persistir la información en una base vectorial como Pinecone, Weaviate o Milvus.

### Fase 2: Interacción con el mundo exterior

- Definir esquemas de forma estricta y programar herramientas de **Function Calling**.
- El modelo debe poder ejecutar de forma segura consultas SQL sobre una base relacional de prueba, o realizar búsquedas web complementarias.

### Fase 3: Cerebro y orquestación

- El comportamiento del agente debe estar controlado de manera determinística.
- Se puede optar por:
  - flujos complejos basados en grafos de estados con **LangGraph**, o
  - patrones de colaboración entre agentes especializados con **CrewAI**.

### Fase 4: Validación de calidad

- Como entregable de cierre, presentar una evaluación del sistema con el framework **RAGAS**.
- Demostrar métricas automatizadas de precisión fundamentales, como **fidelidad (faithfulness)** y **relevancia de la respuesta**.

## Criterios de evaluación

| Criterio | Peso | Expectativa de aprobación |
|---|---|---|
| Integridad del contexto | 35% | El sistema RAG recupera información relevante sin perder el significado original. Evita alucinaciones y respalda sus respuestas de forma consistente en los documentos indexados. |
| Toma de decisiones | 35% | El agente es resolutivo y elige correctamente, de manera autónoma, cuándo buscar en el vector de documentos y cuándo usar la herramienta SQL para consultar tablas estructuradas. |
| Estabilidad del flujo | 30% | El orquestador maneja con eficiencia los ciclos de retroalimentación internos y permite que el agente se recupere de forma elegante si una herramienta falla o no encuentra los datos esperados. |
