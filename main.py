#!/usr/bin/env python
"""
Linkeder CLI - LinkedIn Application Optimizer
Main entry point for the application
"""

import asyncio
import click
from pathlib import Path

from linkeder.core.config import config
from linkeder.core.logger import logger
from linkeder.ingestion.ingestion_service import IngestionService
from linkeder.cv_optimizer import CVOptimizer
from linkeder.opportunities import OpportunityFinder
from linkeder.contacts import ContactMapper
from linkeder.dashboard import start_dashboard
from linkeder.assistant import Assistant


@click.group()
@click.version_option(version="1.0.0")
def cli():
    """Linkeder - LinkedIn Application Optimizer
    
    Optimize your LinkedIn job search with AI-powered tools.
    """
    pass


@cli.command()
def sync():
    """Sync job applications from LinkedIn"""
    click.echo("🔄 Syncing applications from LinkedIn...")
    
    try:
        service = IngestionService()
        count = asyncio.run(service.sync_applications())
        click.echo(f"✅ Successfully synced {count} applications")
    except Exception as e:
        click.echo(f"❌ Error: {e}", err=True)
        logger.error(f"Sync failed: {e}")


@cli.command()
@click.option('--profile-url', default=None, help='Your LinkedIn profile URL (e.g., https://www.linkedin.com/in/your-name/)')
def analyze_profile(profile_url):
    """Analyze your LinkedIn profile to extract context for better job matching
    
    This command will:
    - Extract your profile information (headline, about, experience)
    - Gather your skills
    - Analyze your recent posts
    - Save all this context to improve AI-powered job recommendations
    
    The extracted context helps the AI understand your background better
    and find more relevant opportunities.
    
    If the automatic detection doesn't work, provide your profile URL:
    python main.py analyze-profile --profile-url https://www.linkedin.com/in/your-name/
    """
    click.echo("🔍 Analyzing your LinkedIn profile...")
    
    if profile_url:
        click.echo(f"📍 Using profile URL: {profile_url}")
    
    try:
        from linkeder.ingestion.linkedin_client import LinkedInClient
        from linkeder.core.data_store import data_store
        import json
        
        async def fetch_profile():
            client = LinkedInClient()
            async with client:
                await client.login()
                profile_data = await client.get_user_profile_context(profile_url=profile_url)
                return profile_data
        
        profile_data = asyncio.run(fetch_profile())
        
        if profile_data.get('name'):
            click.echo(f"\n👤 Perfil: {profile_data['name']}")
            click.echo(f"📋 Headline: {profile_data.get('headline', 'N/A')[:80]}")
            click.echo(f"📝 About: {len(profile_data.get('about', ''))} caracteres")
            click.echo(f"💼 Experiencias: {len(profile_data.get('experience', []))}")
            click.echo(f"🎯 Skills: {len(profile_data.get('skills', []))}")
            if profile_data.get('skills'):
                click.echo(f"   Top skills: {', '.join(profile_data['skills'][:5])}")
            click.echo(f"📱 Posts recientes: {len(profile_data.get('recent_posts', []))}")
            
            # Guardar contexto en archivo
            profile_path = Path('./data/profile_context.json')
            with open(profile_path, 'w', encoding='utf-8') as f:
                json.dump(profile_data, f, indent=2, ensure_ascii=False)
            
            click.echo(f"\n✅ Contexto del perfil guardado en {profile_path}")
            click.echo("\n💡 Este contexto será usado por la IA para:")
            click.echo("   - Generar mejores keywords de búsqueda")
            click.echo("   - Calcular matches más precisos")
            click.echo("   - Entender mejor tus preferencias profesionales")
        else:
            click.echo("⚠️  No se pudo extraer información del perfil")
            
    except Exception as e:
        click.echo(f"❌ Error: {e}", err=True)
        logger.error(f"Profile analysis failed: {e}", exc_info=True)


@cli.command()
@click.option('--cv-path', default=None, help='Path to CV PDF file')
def analyze_cv(cv_path):
    """Analyze CV against all job applications"""
    click.echo("📄 Analyzing CV...")
    
    try:
        optimizer = CVOptimizer(cv_path)
        optimizer.load_cv()
        
        results = optimizer.analyze_all_applications()
        
        click.echo(f"\n📊 Analysis Results:")
        click.echo(f"  Total Applications: {results['total_applications']}")
        click.echo(f"  Average Match Score: {results['avg_match_score']}%")
        click.echo(f"  Top Matches: {len(results['top_matches'])}")
        click.echo(f"  Low Matches: {len(results['low_matches'])}")
        
        if results['top_matches']:
            click.echo("\n🌟 Top Matches:")
            for match in results['top_matches'][:5]:
                click.echo(f"  - {match['title']} at {match['company']} ({match['score']:.1f}%)")
        
        if results['low_matches']:
            click.echo("\n⚠️  Low Matches:")
            for match in results['low_matches'][:5]:
                click.echo(f"  - {match['title']} at {match['company']} ({match['score']:.1f}%)")
                
    except Exception as e:
        click.echo(f"❌ Error: {e}", err=True)


@cli.command()
@click.option('--profile-type', 
              type=click.Choice(['technical', 'data_science', 'software_engineering', 'business', 'ai_ml']),
              required=True,
              help='Type of CV profile to generate')
def generate_cv(profile_type):
    """Generate optimized CV version for specific profile"""
    click.echo(f"📝 Generating {profile_type} CV version...")
    
    try:
        optimizer = CVOptimizer()
        output_path = optimizer.generate_cv_version(profile_type)
        click.echo(f"✅ Generated CV version: {output_path}")
    except Exception as e:
        click.echo(f"❌ Error: {e}", err=True)


@cli.command()
@click.option('--gui', is_flag=True, default=True, help='Use graphical interface (default)')
@click.option('--keywords', default=None, help='Search keywords (CLI mode only)')
@click.option('--location', default='Peru', help='Job location (CLI mode only)')
@click.option('--ignore-saved', is_flag=True, default=False, help='Ignore saved progress and start from beginning')
@click.option('--limit', default=100, help='Maximum number of jobs per keyword (default: 100)')
@click.option('--enable-posts', is_flag=True, default=False, help='Enable searching in LinkedIn posts (slower, uses AI)')
def discover(gui, keywords, location, ignore_saved, limit, enable_posts):
    """Discover new job opportunities with AI-powered search
    
    Opens an interactive GUI where you can:
    - Enter keywords and custom preferences
    - Configure search filters (experience level, job type, modalities)
    - Set date ranges for job postings
    - Enable AI-powered analysis using your CV
    - Search in posts/publications in addition to formal job listings
    
    The AI will analyze your CV and combine it with your preferences to find
    the best matching opportunities.
    """
    if gui:
        click.echo("🚀 Opening AI-Powered Discovery Interface...")
        
        try:
            from linkeder.opportunities import OpportunityFinder
            from linkeder.opportunities.discovery_ui import DiscoveryUI
            
            finder = OpportunityFinder()
            
            # Función callback para manejar la búsqueda desde la UI
            async def search_callback(params):
                """Ejecutar búsqueda con los parámetros de la UI"""
                # Override search_posts con el flag de CLI si está presente
                if enable_posts:
                    params['search_posts'] = True
                
                click.echo(f"🔍 Iniciando búsqueda con IA...")
                click.echo(f"   Keywords: {params.get('keywords', 'N/A')}")
                click.echo(f"   Ubicación: {params.get('location', 'N/A')}")
                click.echo(f"   IA habilitada: {params.get('use_ai', False)}")
                click.echo(f"   Buscar en posts: {params.get('search_posts', False)}")
                click.echo(f"   Límite por keyword: {limit}")
                
                # Agregar configuraciones adicionales
                params['ignore_saved'] = ignore_saved
                params['limit_per_keyword'] = limit
                
                results = await finder.discover_opportunities_with_ai(params)
                
                click.echo(f"✅ Búsqueda completada: {results.get('total', 0)} oportunidades")
                return results
            
            # Iniciar UI
            ui = DiscoveryUI(search_callback)
            ui.run()
            
        except Exception as e:
            click.echo(f"❌ Error: {e}", err=True)
            logger.error(f"Discovery UI failed: {e}", exc_info=True)
    else:
        # Modo CLI clásico (sin UI)
        click.echo("🔍 Discovering new opportunities (CLI mode)...")
        
        if not keywords:
            click.echo("❌ --keywords required in CLI mode", err=True)
            return
        
        try:
            finder = OpportunityFinder()
            params = {
                'keywords': keywords,
                'location': location,
                'preferences': '',
                'use_ai': False,  # CLI mode no usa IA por defecto
                'search_posts': enable_posts,  # Solo si se pasa --enable-posts
                'ignore_saved': ignore_saved,
                'limit_per_keyword': limit
            }
            count = asyncio.run(finder.discover_opportunities_with_ai(params))
            click.echo(f"✅ Discovered {count.get('total', 0)} new opportunities")
        except Exception as e:
            click.echo(f"❌ Error: {e}", err=True)


@cli.command()
@click.option('--cv-path', default=None, help='Path to CV PDF file')
@click.option('--limit', default=20, help='Number of recommendations')
def recommend(cv_path, limit):
    """Get recommended job opportunities"""
    click.echo("💡 Getting recommendations...")
    
    try:
        optimizer = CVOptimizer(cv_path)
        cv_text = optimizer.load_cv()
        
        finder = OpportunityFinder()
        recommendations = finder.get_recommendations(cv_text)
        
        if not recommendations:
            click.echo("No recommendations available. Run 'discover' first.")
            return
        
        click.echo(f"\n🎯 Top {min(limit, len(recommendations))} Recommendations:")
        for i, rec in enumerate(recommendations[:limit], 1):
            click.echo(f"\n{i}. {rec['title']} at {rec['company']}")
            click.echo(f"   Location: {rec['location']}")
            click.echo(f"   Match Score: {rec['similarity_score']:.1f}%")
            click.echo(f"   URL: {rec['url']}")
            
    except Exception as e:
        click.echo(f"❌ Error: {e}", err=True)


@cli.command()
def contacts():
    """Discover professional contacts"""
    click.echo("👥 Discovering contacts...")
    
    try:
        mapper = ContactMapper()
        count = asyncio.run(mapper.discover_contacts_for_applications())
        click.echo(f"✅ Discovered {count} new contacts")
        
        # Show sample contacts
        all_contacts = mapper.get_all_contacts()
        if all_contacts:
            click.echo(f"\n📇 Sample Contacts:")
            for contact in all_contacts[:5]:
                click.echo(f"  - {contact['name']} ({contact['role']}) at {contact['company']}")
                
    except Exception as e:
        click.echo(f"❌ Error: {e}", err=True)


@cli.command()
@click.option('--debug', is_flag=True, help='Enable debug mode')
def dashboard(debug):
    """Start analytics dashboard"""
    click.echo("📊 Starting dashboard...")
    click.echo(f"🌐 Dashboard will be available at http://{config.dashboard_host}:{config.dashboard_port}")
    
    try:
        start_dashboard(debug=debug)
    except KeyboardInterrupt:
        click.echo("\n👋 Dashboard stopped")
    except Exception as e:
        click.echo(f"❌ Error: {e}", err=True)


@cli.command()
def chat():
    """Start interactive AI assistant"""
    click.echo("🤖 Starting AI Assistant...")
    click.echo("Type 'exit' or 'quit' to end the conversation.\n")
    
    try:
        assistant = Assistant()
        
        while True:
            user_input = click.prompt("You", type=str)
            
            if user_input.lower() in ['exit', 'quit', 'q']:
                click.echo("👋 Goodbye!")
                break
            
            response = assistant.chat(user_input)
            click.echo(f"Assistant: {response}\n")
            
    except KeyboardInterrupt:
        click.echo("\n👋 Goodbye!")
    except Exception as e:
        click.echo(f"❌ Error: {e}", err=True)


@cli.command()
@click.option('--output', default='./data/applications.csv', help='Output CSV file path')
def export(output):
    """Export applications to CSV"""
    click.echo(f"📤 Exporting applications to {output}...")
    
    try:
        from linkeder.core.data_store import data_store
        data_store.export_to_csv('applications', output)
        click.echo(f"✅ Exported to {output}")
    except Exception as e:
        click.echo(f"❌ Error: {e}", err=True)


@cli.command()
def init():
    """Initialize Linkeder configuration"""
    click.echo("🚀 Initializing Linkeder...")
    
    # Create necessary directories
    directories = ['data', 'data/cv_versions', 'logs']
    for dir_name in directories:
        Path(dir_name).mkdir(parents=True, exist_ok=True)
        click.echo(f"✅ Created directory: {dir_name}")
    
    # Check for .env file
    if not Path('.env').exists():
        if Path('.env.example').exists():
            import shutil
            shutil.copy('.env.example', '.env')
            click.echo("✅ Created .env file from template")
            click.echo("⚠️  Please edit .env and add your credentials")
        else:
            click.echo("⚠️  .env.example not found")
    
    # Initialize database
    from linkeder.core.data_store import data_store
    click.echo("✅ Database initialized")
    
    click.echo("\n🎉 Linkeder is ready!")
    click.echo("\nNext steps:")
    click.echo("  1. Edit .env file with your credentials")
    click.echo("  2. Run 'linkeder sync' to sync your applications")
    click.echo("  3. Run 'linkeder analyze-cv' to analyze your CV")


if __name__ == '__main__':
    cli()
