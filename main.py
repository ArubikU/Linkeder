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
def discover():
    """Discover new job opportunities"""
    click.echo("🔍 Discovering new opportunities...")
    
    try:
        finder = OpportunityFinder()
        count = asyncio.run(finder.discover_similar_opportunities())
        click.echo(f"✅ Discovered {count} new opportunities")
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
