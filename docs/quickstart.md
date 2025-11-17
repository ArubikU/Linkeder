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
# Copiar tu CV en PDF
cp /ruta/a/tu/cv.pdf ./data/cv.pdf
```

## Primer Uso

```bash
# 1. Sincronizar aplicaciones desde LinkedIn
python main.py sync

# 2. Analizar tu CV
python main.py analyze-cv

# 3. Ver dashboard
python main.py dashboard
# Abre http://localhost:8050 en tu navegador

# 4. Descubrir nuevas oportunidades
python main.py discover

# 5. Ver recomendaciones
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

## Resolución de Problemas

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
