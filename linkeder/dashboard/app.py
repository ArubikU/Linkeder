"""
Dashboard module for analytics and visualization
"""

from typing import Dict, List
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import pandas as pd
from datetime import datetime, timedelta

import dash
from dash import dcc, html, Input, Output
import plotly.express as px

from linkeder.core.config import config
from linkeder.core.data_store import data_store, Application
from linkeder.core.logger import logger


class DashboardApp:
    """Dashboard application for Linkeder analytics"""
    
    def __init__(self):
        """Initialize dashboard"""
        self.app = dash.Dash(__name__, title="Linkeder Dashboard")
        self.host = config.dashboard_host
        self.port = config.dashboard_port
        self.refresh_interval = config.get('dashboard.refresh_interval_seconds', 300)
        
        self._setup_layout()
        self._setup_callbacks()
    
    def _setup_layout(self):
        """Setup dashboard layout"""
        self.app.layout = html.Div([
            html.H1("Linkeder Dashboard", style={'textAlign': 'center', 'color': '#0077B5'}),
            
            # Refresh interval
            dcc.Interval(
                id='interval-component',
                interval=self.refresh_interval * 1000,  # milliseconds
                n_intervals=0
            ),
            
            # Summary cards
            html.Div([
                html.Div([
                    html.H3("Total Applications"),
                    html.H2(id='total-applications', children='0')
                ], className='card', style={'padding': '20px', 'margin': '10px', 'backgroundColor': '#f0f0f0'}),
                
                html.Div([
                    html.H3("Avg Match Score"),
                    html.H2(id='avg-match-score', children='0%')
                ], className='card', style={'padding': '20px', 'margin': '10px', 'backgroundColor': '#f0f0f0'}),
                
                html.Div([
                    html.H3("Top Company"),
                    html.H2(id='top-company', children='-')
                ], className='card', style={'padding': '20px', 'margin': '10px', 'backgroundColor': '#f0f0f0'}),
            ], style={'display': 'flex', 'justifyContent': 'space-around'}),
            
            # Charts
            html.Div([
                html.Div([
                    html.H3("Applications Timeline"),
                    dcc.Graph(id='applications-timeline')
                ], style={'width': '48%', 'display': 'inline-block'}),
                
                html.Div([
                    html.H3("Top Companies"),
                    dcc.Graph(id='top-companies')
                ], style={'width': '48%', 'display': 'inline-block', 'float': 'right'}),
            ]),
            
            html.Div([
                html.Div([
                    html.H3("Match Score Distribution"),
                    dcc.Graph(id='match-scores')
                ], style={'width': '48%', 'display': 'inline-block'}),
                
                html.Div([
                    html.H3("Application Status"),
                    dcc.Graph(id='status-distribution')
                ], style={'width': '48%', 'display': 'inline-block', 'float': 'right'}),
            ]),
            
            html.Div([
                html.H3("Recent Applications"),
                html.Div(id='recent-applications-table')
            ], style={'margin': '20px'}),
        ])
    
    def _setup_callbacks(self):
        """Setup dashboard callbacks"""
        
        @self.app.callback(
            [
                Output('total-applications', 'children'),
                Output('avg-match-score', 'children'),
                Output('top-company', 'children'),
                Output('applications-timeline', 'figure'),
                Output('top-companies', 'figure'),
                Output('match-scores', 'figure'),
                Output('status-distribution', 'figure'),
                Output('recent-applications-table', 'children'),
            ],
            [Input('interval-component', 'n_intervals')]
        )
        def update_dashboard(n):
            """Update all dashboard components"""
            try:
                data = self._get_dashboard_data()
                
                return (
                    str(data['total_applications']),
                    f"{data['avg_match_score']:.1f}%",
                    data['top_company'],
                    data['timeline_fig'],
                    data['companies_fig'],
                    data['scores_fig'],
                    data['status_fig'],
                    data['recent_table']
                )
            except Exception as e:
                logger.error(f"Dashboard update failed: {e}")
                return ('0', '0%', '-', {}, {}, {}, {}, html.Div())
    
    def _get_dashboard_data(self) -> Dict:
        """Get data for dashboard"""
        session = data_store.get_session()
        try:
            applications = session.query(Application).all()
            
            if not applications:
                return self._empty_data()
            
            df = pd.DataFrame([app.to_dict() for app in applications])
            
            # Calculate metrics
            total = len(applications)
            avg_score = df['match_score'].mean() if 'match_score' in df else 0
            top_company = df['company'].value_counts().index[0] if len(df) > 0 else '-'
            
            # Create timeline chart
            if 'applied_date' in df and df['applied_date'].notna().any():
                df['applied_date'] = pd.to_datetime(df['applied_date'])
                timeline_df = df.groupby(df['applied_date'].dt.date).size().reset_index()
                timeline_df.columns = ['date', 'count']
                timeline_fig = px.line(timeline_df, x='date', y='count', 
                                     title='Applications Over Time')
            else:
                timeline_fig = {}
            
            # Top companies chart
            company_counts = df['company'].value_counts().head(10)
            companies_fig = px.bar(x=company_counts.values, y=company_counts.index,
                                  orientation='h', title='Top 10 Companies')
            
            # Match scores histogram
            if 'match_score' in df and df['match_score'].sum() > 0:
                scores_fig = px.histogram(df, x='match_score', nbins=20,
                                        title='Match Score Distribution')
            else:
                scores_fig = {}
            
            # Status distribution
            status_counts = df['status'].value_counts()
            status_fig = px.pie(values=status_counts.values, names=status_counts.index,
                               title='Application Status')
            
            # Recent applications table
            recent = df.sort_values('applied_date', ascending=False).head(10)
            recent_table = html.Table([
                html.Thead(html.Tr([
                    html.Th('Title'), html.Th('Company'), 
                    html.Th('Status'), html.Th('Match Score')
                ])),
                html.Tbody([
                    html.Tr([
                        html.Td(row['title']),
                        html.Td(row['company']),
                        html.Td(row['status']),
                        html.Td(f"{row['match_score']:.1f}%")
                    ]) for _, row in recent.iterrows()
                ])
            ], style={'width': '100%', 'borderCollapse': 'collapse', 'border': '1px solid #ddd'})
            
            return {
                'total_applications': total,
                'avg_match_score': avg_score,
                'top_company': top_company,
                'timeline_fig': timeline_fig,
                'companies_fig': companies_fig,
                'scores_fig': scores_fig,
                'status_fig': status_fig,
                'recent_table': recent_table
            }
            
        finally:
            session.close()
    
    def _empty_data(self) -> Dict:
        """Return empty data structure"""
        return {
            'total_applications': 0,
            'avg_match_score': 0,
            'top_company': '-',
            'timeline_fig': {},
            'companies_fig': {},
            'scores_fig': {},
            'status_fig': {},
            'recent_table': html.Div("No data available")
        }
    
    def run(self, debug: bool = False):
        """
        Run dashboard server
        
        Args:
            debug: Enable debug mode
        """
        logger.info(f"Starting dashboard at http://{self.host}:{self.port}")
        self.app.run_server(
            host=self.host,
            port=self.port,
            debug=debug
        )


def start_dashboard(debug: bool = False):
    """Start the dashboard application"""
    app = DashboardApp()
    app.run(debug=debug)
