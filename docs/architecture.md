# Arquitectura de Linkeder

## Visión General

Linkeder está diseñado con una arquitectura modular que separa responsabilidades y facilita el mantenimiento y extensión del sistema.

## Componentes Principales

### 1. Core (`linkeder/core/`)
Módulos fundamentales compartidos por todo el sistema:

- **config.py**: Gestión de configuración desde `.env` y `config.yaml`
- **logger.py**: Sistema de logging centralizado
- **data_store.py**: Capa de acceso a datos con SQLAlchemy

### 2. Ingestion (`linkeder/ingestion/`)
Extracción de datos desde LinkedIn:

- **linkedin_client.py**: Cliente Playwright para scraping
- **ingestion_service.py**: Orquestación de sincronización de datos

### 3. CV Optimizer (`linkeder/cv_optimizer/`)
Análisis y optimización de CV:

- **optimizer.py**: Motor de análisis y generación de versiones de CV
- Integración con Cohere para generación de contenido
- Cálculo de match scores con TF-IDF

### 4. Opportunities (`linkeder/opportunities/`)
Descubrimiento de oportunidades laborales:

- **finder.py**: Búsqueda y recomendación de empleos
- Algoritmos de similitud para matching

### 5. Contacts (`linkeder/contacts/`)
Mapeo de contactos profesionales:

- **mapper.py**: Descubrimiento de recruiters y hiring managers
- Generación de mensajes de networking

### 6. Dashboard (`linkeder/dashboard/`)
Visualización y analytics:

- **app.py**: Aplicación Dash con gráficos interactivos
- Actualización en tiempo real de métricas

### 7. Assistant (`linkeder/assistant/`)
Asistente conversacional IA:

- **chat.py**: Motor de chat con HuggingFace Transformers
- Generación de contenido y consejos

## Flujo de Datos

```
LinkedIn → Ingestion → Database → [CV Optimizer, Opportunities, Contacts]
                                         ↓
                                   Dashboard ← User
                                         ↓
                                    Assistant
```

## Base de Datos

SQLite con las siguientes tablas:

- **applications**: Postulaciones del usuario
- **opportunities**: Oportunidades descubiertas
- **contacts**: Contactos profesionales
- **cv_versions**: Versiones generadas del CV

## Tecnologías Clave

- **Playwright**: Automatización web
- **SQLAlchemy**: ORM para base de datos
- **Cohere**: Generación de texto con IA
- **Transformers**: Modelos de lenguaje
- **Dash/Plotly**: Visualización de datos
- **Click**: CLI framework
- **scikit-learn**: Machine learning para análisis

## Extensibilidad

El diseño modular permite:
- Añadir nuevos providers de datos (Indeed, Glassdoor, etc.)
- Integrar otros modelos de IA
- Extender funcionalidades del dashboard
- Agregar nuevos comandos CLI
