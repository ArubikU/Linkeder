# Linkeder - LinkedIn Application Optimizer

**Linkeder** es una plataforma inteligente diseñada para optimizar todo tu proceso de postulación laboral en LinkedIn. Combinando **Playwright en Python**, las **APIs oficiales y no oficiales de LinkedIn**, y modelos avanzados de IA, automatiza, analiza y potencia tus oportunidades profesionales.

## 🚀 Características

### 🔍 1. Análisis automático de tus postulaciones
- Escanea todas las vacantes a las que aplicaste en LinkedIn
- Extrae descripciones, requisitos, seniority, habilidades clave, ubicación, empresa y estado
- Guarda toda la información organizada en un **CSV dinámico** y base de datos SQLite

### 📄 2. Optimización inteligente del CV
- Analiza coincidencias con tus postulaciones
- Detecta skills faltantes, palabras clave omitidas y discrepancias de experiencia
- Sugiere mejoras personalizadas para aumentar tu match score en algoritmos ATS

### 🤖 3. Generación y comparación de versiones del CV
- Genera variaciones del CV adaptadas a diferentes perfiles:
  - Técnico
  - Data Science
  - Software Engineering
  - Business
  - AI/ML
- Compara cada versión con ofertas reales similares

### 🎯 4. Descubrimiento automático de nuevas oportunidades
- Busca empleos similares a aquellos donde ya aplicaste
- Prioriza vacantes donde el CV optimizado tenga mayor probabilidad de éxito
- Notifica nuevas oportunidades según tu perfil profesional

### 👥 5. Mapa de contactos recomendados
- Identifica reclutadores, HR Partners, Talent Acquisition y Hiring Managers
- Facilita contacto estratégico para aumentar tus posibilidades de entrevista
- Genera mensajes de networking personalizados

### 📊 6. Dashboard analítico
- Tendencias de tus postulaciones
- Empresas donde más postulas
- Sectores con mayor compatibilidad
- Porcentaje de coincidencia CV–vacante
- Predicción de probabilidad de respuesta

### 🧠 7. Asistente interactivo
- Chat con IA para ajustar estrategia de búsqueda
- Genera mensajes de networking para recruiters
- Propone mejoras continuas en base a tu progreso

## 📦 Instalación

### Requisitos
- Python 3.8 o superior
- pip

### Pasos

1. **Clonar el repositorio**
```bash
git clone <repository-url>
cd Linkeder
```

2. **Crear entorno virtual**
```bash
python -m venv venv
source venv/bin/activate  # En Windows: venv\Scripts\activate
```

3. **Instalar dependencias**
```bash
pip install -r requirements.txt
```

4. **Instalar Playwright browsers**
```bash
playwright install
```

5. **Inicializar configuración**
```bash
python main.py init
```

6. **Configurar credenciales**
Edita el archivo `.env` con tus credenciales:
```env
LINKEDIN_EMAIL=tu_email@example.com
LINKEDIN_PASSWORD=tu_password
COHERE_API_KEY=tu_cohere_api_key
```

## 🎯 Uso

### Comandos principales

**Sincronizar aplicaciones desde LinkedIn**
```bash
python main.py sync
```

**Analizar CV contra tus postulaciones**
```bash
python main.py analyze-cv --cv-path ./data/cv.pdf
```

**Generar versión optimizada del CV**
```bash
python main.py generate-cv --profile-type technical
```

**Descubrir nuevas oportunidades**
```bash
python main.py discover
```

**Ver recomendaciones personalizadas**
```bash
python main.py recommend --limit 20
```

**Descubrir contactos estratégicos**
```bash
python main.py contacts
```

**Iniciar dashboard analítico**
```bash
python main.py dashboard
```

**Chat con asistente IA**
```bash
python main.py chat
```

**Exportar datos a CSV**
```bash
python main.py export --output ./data/applications.csv
```

## 📁 Estructura del Proyecto

```
Linkeder/
├── linkeder/              # Paquete principal
│   ├── core/             # Módulos core (config, logger, data_store)
│   ├── ingestion/        # LinkedIn scraping y API
│   ├── cv_optimizer/     # Optimización de CV
│   ├── opportunities/    # Descubrimiento de oportunidades
│   ├── contacts/         # Mapeo de contactos
│   ├── dashboard/        # Dashboard analítico
│   └── assistant/        # Asistente IA
├── data/                 # Datos y CVs
├── logs/                 # Logs de aplicación
├── tests/                # Tests unitarios
├── docs/                 # Documentación
├── main.py              # CLI principal
├── config.yaml          # Configuración
├── requirements.txt     # Dependencias
└── .env                 # Variables de entorno
```

## 🔧 Configuración

### config.yaml
Personaliza comportamiento de la aplicación:
- Parámetros de scraping
- Umbrales de similitud
- Configuración del dashboard
- Parámetros del asistente IA

### .env
Credenciales y configuración sensible:
- LinkedIn credentials
- Cohere API key
- Database URL
- Dashboard host/port

## 🛡️ Privacidad & Seguridad

- Todos los datos se procesan localmente
- Credenciales almacenadas en `.env` (no versionado)
- Base de datos SQLite local
- Tú decides qué guardar, eliminar o exportar

## 🧪 Testing

```bash
pytest tests/
```

## 📚 Documentación Adicional

Ver carpeta `docs/` para:
- Arquitectura del sistema
- Guías de módulos
- Flujos de trabajo
- Ejemplos de uso

## 🤝 Contribuir

Las contribuciones son bienvenidas. Por favor:
1. Fork el proyecto
2. Crea una rama para tu feature
3. Commit tus cambios
4. Push a la rama
5. Abre un Pull Request

## 📄 Licencia

Este proyecto es de código abierto y está disponible bajo la licencia MIT.

## ⚠️ Disclaimer

Este proyecto es para uso educativo y personal. El scraping de LinkedIn debe hacerse respetando sus términos de servicio. Usa este software bajo tu propia responsabilidad.

## 🙏 Agradecimientos

- Playwright para automatización web
- Cohere para generación de texto IA
- HuggingFace Transformers para modelos de lenguaje
- Dash/Plotly para visualización de datos

---

**¡Buena suerte en tu búsqueda de empleo! 🚀**
