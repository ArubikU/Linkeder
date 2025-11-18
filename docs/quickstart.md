# Guía de Inicio Rápido

## Instalación Rápida

```bash
# Clonar repositorio
git clone <repo-url>
cd Linkeder

# Crear entorno virtual
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Instalar dependencias
pip install -r requirements.txt
playwright install

# Inicializar proyecto
python main.py init
```

## Configuración Inicial

1. **Editar .env**
```env
LINKEDIN_EMAIL=tu_email@example.com
LINKEDIN_PASSWORD=tu_password
COHERE_API_KEY=tu_api_key
```

2. **Añadir tu CV**
```bash
# Copiar tu CV en PDF o Word
cp /ruta/a/tu/cv.pdf ./data/cv.pdf
# O si tienes Word (recomendado para edición):
cp /ruta/a/tu/cv.docx ./data/cv.docx
```

**Nota:** Se recomienda usar formato Word (.docx) si planeas optimizar tu CV, ya que preserva todos los estilos y formatos al hacer reemplazos de texto.

## Primer Uso

```bash
# 1. Sincronizar aplicaciones desde LinkedIn
python main.py sync

# 2. Analizar tu CV
python main.py analyze-cv

# 3. Ver dashboard
python main.py dashboard
# Abre http://localhost:8050 en tu navegador

# 4. Cargar perfil
python main.py analyze-profile --profile-url "https://www.linkedin.com/in/tu-perfil/"

# 5. Descubrir nuevas oportunidades
python main.py discover

# Con opciones avanzadas:
python main.py discover --limit 500                    # Buscar hasta 500 trabajos por keyword
python main.py discover --ignore-saved                 # Empezar desde cero
python main.py discover --enable-posts                 # Incluir búsqueda en posts (más lento, usa IA)
python main.py discover --limit 1000 --enable-posts    # Búsqueda exhaustiva

# 6. Ver recomendaciones
python main.py recommend
```

## Flujo de Trabajo Recomendado

### Diario
```bash
python main.py sync
python main.py discover
python main.py recommend
```

### Semanal
```bash
python main.py analyze-cv
python main.py contacts
python main.py dashboard
```

### Mensual
```bash
python main.py generate-cv --profile-type technical
python main.py generate-cv --profile-type data_science
```

## Optimización de CV con Word

Si usas un archivo Word (.docx), puedes optimizar tu CV para trabajos específicos preservando todo el formato:

```bash
# 1. Coloca tu CV en formato Word
cp tu_cv.docx ./data/cv.docx

# 2. En tu código Python:
from linkeder.cv_optimizer import CVOptimizer

optimizer = CVOptimizer('./data/cv.docx')

# Método 1: Reemplazos manuales
replacements = {
    "Desarrollador de Software": "Ingeniero de Software Senior",
    "Python, Java": "Python, Java, Go, Kubernetes",
    "2 años de experiencia": "3 años de experiencia"
}
new_cv = optimizer.replace_text_in_docx(replacements)
# Genera: ./data/cv_modified.docx con todos los estilos preservados

# Método 2: Optimización con IA (requiere Cohere)
new_cv, replacements = optimizer.optimize_cv_for_job(
    job_title="Senior Backend Engineer",
    job_description="Buscamos ingeniero con experiencia en Python, Go, microservicios..."
)
# La IA sugiere los mejores reemplazos automáticamente
```

**Ventajas de usar Word:**
- ✅ Preserva negritas, colores, fuentes, tamaños
- ✅ Mantiene tablas y diseño intacto
- ✅ No "tapa" texto como en PDF
- ✅ Reemplazo preciso sin afectar formato
- ✅ Funciona en headers, footers y tablas

### Instalación de dependencias adicionales

```bash
# Para trabajar con CVs en Word y PDFs
pip install python-docx PyMuPDF

# Nota: es "python-docx" no "docx"
```

### Error de login a LinkedIn
- Verifica tus credenciales en `.env`
- LinkedIn puede requerir verificación 2FA (desactívala temporalmente)
- Usa modo no headless para debug: `HEADLESS=false` en `.env`

### Error de Cohere API
- Verifica tu API key en `.env`
- Revisa límites de uso en tu cuenta Cohere

### Problemas con Playwright
```bash
playwright install --force
```

### Base de datos corrupta
```bash
rm ./data/linkeder.db
python main.py init
python main.py sync
```

## Comandos Útiles

```bash
# Ver ayuda general
python main.py --help

# Ver ayuda de comando específico
python main.py sync --help

# Exportar datos
python main.py export --output ./backup.csv

# Chat con asistente
python main.py chat
```

## Próximos Pasos

1. Lee `docs/architecture.md` para entender la estructura
2. Explora `docs/modules/` para detalles de cada módulo
3. Personaliza `config.yaml` según tus necesidades
4. Contribuye mejoras al proyecto

## Recursos

- [LinkedIn Terms of Service](https://www.linkedin.com/legal/user-agreement)
- [Cohere Documentation](https://docs.cohere.com/)
- [Playwright Documentation](https://playwright.dev/python/)

¡Feliz búsqueda de empleo! 🚀
