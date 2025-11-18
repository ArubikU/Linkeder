"""
Discovery UI - Interfaz gráfica para búsqueda de oportunidades
"""

import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import threading
import asyncio

from linkeder.core.logger import logger


class DiscoveryUI:
    """Interfaz gráfica mejorada para configurar y ejecutar búsqueda de oportunidades con IA"""
    
    def __init__(self, on_search_callback):
        """
        Inicializar UI
        
        Args:
            on_search_callback: Función async a llamar cuando se inicie la búsqueda
        """
        self.on_search_callback = on_search_callback
        self.root = tk.Tk()
        self.root.title("Linkeder - Descubrir Oportunidades con IA 🚀")
        self.root.geometry("850x850")
        self.root.resizable(True, True)
        
        # Variables
        self.keywords_var = tk.StringVar()
        self.location_var = tk.StringVar(value="Peru")
        self.job_type_var = tk.StringVar(value="Cualquiera")
        self.remote_var = tk.BooleanVar(value=False)
        self.hybrid_var = tk.BooleanVar(value=False)
        self.onsite_var = tk.BooleanVar(value=False)
        self.date_range_var = tk.StringVar(value="Última semana")
        self.search_posts_var = tk.BooleanVar(value=False)  # Por defecto NO buscar en posts
        self.use_ai_var = tk.BooleanVar(value=True)
        
        # Variables para niveles de experiencia (múltiple selección)
        self.exp_practicante_var = tk.BooleanVar(value=False)
        self.exp_junior_var = tk.BooleanVar(value=False)
        self.exp_semisenior_var = tk.BooleanVar(value=False)
        self.exp_senior_var = tk.BooleanVar(value=False)
        self.exp_lead_var = tk.BooleanVar(value=False)
        
        self._create_widgets()
        
    def _create_widgets(self):
        """Crear widgets de la interfaz"""
        # Frame principal con scroll
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        
        row = 0
        
        # Título
        title_label = ttk.Label(
            main_frame, 
            text="🔍 Descubrir Oportunidades con IA",
            font=("Helvetica", 16, "bold")
        )
        title_label.grid(row=row, column=0, columnspan=2, pady=(0, 20))
        row += 1
        
        # Keywords
        ttk.Label(main_frame, text="Keywords / Tecnologías:", font=("Helvetica", 10, "bold")).grid(
            row=row, column=0, sticky=tk.W, pady=(0, 5)
        )
        row += 1
        
        keywords_entry = ttk.Entry(main_frame, textvariable=self.keywords_var, width=60)
        keywords_entry.grid(row=row, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 5))
        row += 1
        
        ttk.Label(
            main_frame, 
            text="Ej: Python, React, Machine Learning, DevOps",
            font=("Helvetica", 8),
            foreground="gray"
        ).grid(row=row, column=0, columnspan=2, sticky=tk.W, pady=(0, 10))
        row += 1
        
        # Preferencias personalizadas
        ttk.Label(main_frame, text="Preferencias Adicionales:", font=("Helvetica", 10, "bold")).grid(
            row=row, column=0, sticky=tk.W, pady=(10, 5)
        )
        row += 1
        
        self.preferences_text = scrolledtext.ScrolledText(
            main_frame, 
            width=60, 
            height=5,
            wrap=tk.WORD
        )
        self.preferences_text.grid(row=row, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 5))
        self.preferences_text.insert("1.0", "Ej: Busco trabajos con oportunidades de crecimiento, " +
                                     "empresas tech innovadoras, cultura ágil, trabajo colaborativo...")
        row += 1
        
        # Ubicación
        ttk.Label(main_frame, text="Ubicación:", font=("Helvetica", 10, "bold")).grid(
            row=row, column=0, sticky=tk.W, pady=(10, 5)
        )
        row += 1
        
        location_entry = ttk.Entry(main_frame, textvariable=self.location_var, width=30)
        location_entry.grid(row=row, column=0, sticky=tk.W, pady=(0, 10))
        row += 1
        
        # Nivel de experiencia (múltiple selección)
        ttk.Label(main_frame, text="Nivel de Experiencia:", font=("Helvetica", 10, "bold")).grid(
            row=row, column=0, sticky=tk.W, pady=(5, 5)
        )
        row += 1
        
        exp_frame = ttk.Frame(main_frame)
        exp_frame.grid(row=row, column=0, columnspan=2, sticky=tk.W, pady=(0, 5))
        
        ttk.Checkbutton(exp_frame, text="Practicante", variable=self.exp_practicante_var).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Checkbutton(exp_frame, text="Junior", variable=self.exp_junior_var).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Checkbutton(exp_frame, text="Semi-Senior", variable=self.exp_semisenior_var).pack(side=tk.LEFT, padx=(0, 10))
        row += 1
        
        exp_frame2 = ttk.Frame(main_frame)
        exp_frame2.grid(row=row, column=0, columnspan=2, sticky=tk.W, pady=(0, 10))
        
        ttk.Checkbutton(exp_frame2, text="Senior", variable=self.exp_senior_var).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Checkbutton(exp_frame2, text="Lead/Principal", variable=self.exp_lead_var).pack(side=tk.LEFT, padx=(0, 10))
        row += 1
        
        # Tipo de empleo
        ttk.Label(main_frame, text="Tipo de Empleo:", font=("Helvetica", 10, "bold")).grid(
            row=row, column=0, sticky=tk.W, pady=(5, 5)
        )
        row += 1
        
        job_type_combo = ttk.Combobox(
            main_frame,
            textvariable=self.job_type_var,
            values=["Cualquiera", "Jornada completa", "Media jornada", "Contrato", "Temporal", "Freelance"],
            width=28,
            state="readonly"
        )
        job_type_combo.grid(row=row, column=0, sticky=tk.W, pady=(0, 10))
        row += 1
        
        # Modalidad de trabajo
        ttk.Label(main_frame, text="Modalidad de Trabajo:", font=("Helvetica", 10, "bold")).grid(
            row=row, column=0, sticky=tk.W, pady=(5, 5)
        )
        row += 1
        
        modality_frame = ttk.Frame(main_frame)
        modality_frame.grid(row=row, column=0, columnspan=2, sticky=tk.W, pady=(0, 10))
        
        ttk.Checkbutton(modality_frame, text="Remoto", variable=self.remote_var).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Checkbutton(modality_frame, text="Híbrido", variable=self.hybrid_var).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Checkbutton(modality_frame, text="Presencial", variable=self.onsite_var).pack(side=tk.LEFT)
        row += 1
        
        # Rango de fechas
        ttk.Label(main_frame, text="Rango de Fechas:", font=("Helvetica", 10, "bold")).grid(
            row=row, column=0, sticky=tk.W, pady=(5, 5)
        )
        row += 1
        
        date_combo = ttk.Combobox(
            main_frame,
            textvariable=self.date_range_var,
            values=["Últimas 24 horas", "Última semana", "Último mes", "Cualquier momento"],
            width=28,
            state="readonly"
        )
        date_combo.grid(row=row, column=0, sticky=tk.W, pady=(0, 10))
        row += 1
        
        # Opciones de búsqueda
        ttk.Label(main_frame, text="Opciones de Búsqueda:", font=("Helvetica", 10, "bold")).grid(
            row=row, column=0, sticky=tk.W, pady=(5, 5)
        )
        row += 1
        
        options_frame = ttk.Frame(main_frame)
        options_frame.grid(row=row, column=0, columnspan=2, sticky=tk.W, pady=(0, 10))
        
        ttk.Checkbutton(
            options_frame, 
            text="Buscar en publicaciones/posts (además de ofertas formales)", 
            variable=self.search_posts_var
        ).pack(anchor=tk.W)
        
        ttk.Checkbutton(
            options_frame, 
            text="Usar IA para análisis inteligente de oportunidades", 
            variable=self.use_ai_var
        ).pack(anchor=tk.W)
        row += 1
        
        # Botón de búsqueda
        search_button = ttk.Button(
            main_frame,
            text="🚀 Iniciar Búsqueda",
            command=self._on_search,
            style="Accent.TButton"
        )
        search_button.grid(row=row, column=0, columnspan=2, pady=(20, 10))
        row += 1
        
        # Status label
        self.status_label = ttk.Label(
            main_frame,
            text="Configura los parámetros y presiona 'Iniciar Búsqueda'",
            foreground="gray"
        )
        self.status_label.grid(row=row, column=0, columnspan=2, pady=(5, 0))
        
    def _on_search(self):
        """Manejar evento de búsqueda"""
        # Validar que al menos haya keywords o preferencias
        keywords = self.keywords_var.get().strip()
        preferences = self.preferences_text.get("1.0", tk.END).strip()
        
        if not keywords and not preferences:
            messagebox.showwarning(
                "Campos requeridos",
                "Por favor ingresa al menos keywords o preferencias personalizadas"
            )
            return
        
        # Recopilar parámetros
        params = self._collect_parameters()
        
        # Actualizar status
        self.status_label.config(
            text="🔄 Buscando oportunidades... Esto puede tomar varios minutos",
            foreground="blue"
        )
        self.root.update()
        
        # Ejecutar búsqueda en thread separado para no bloquear UI
        search_thread = threading.Thread(
            target=self._run_search,
            args=(params,),
            daemon=True
        )
        search_thread.start()
    
    def _collect_parameters(self) -> Dict:
        """Recopilar todos los parámetros de búsqueda"""
        # Calcular fechas basado en el rango seleccionado
        date_range = self.date_range_var.get()
        date_posted = None
        
        if date_range == "Últimas 24 horas":
            date_posted = "r86400"  # LinkedIn code for last 24h
        elif date_range == "Última semana":
            date_posted = "r604800"  # LinkedIn code for last week
        elif date_range == "Último mes":
            date_posted = "r2592000"  # LinkedIn code for last month
        
        # Recopilar modalidades seleccionadas
        modalities = []
        if self.remote_var.get():
            modalities.append("remote")
        if self.hybrid_var.get():
            modalities.append("hybrid")
        if self.onsite_var.get():
            modalities.append("onsite")
        
        # Recopilar niveles de experiencia seleccionados
        experience_levels = []
        if self.exp_practicante_var.get():
            experience_levels.append("Practicante")
        if self.exp_junior_var.get():
            experience_levels.append("Junior")
        if self.exp_semisenior_var.get():
            experience_levels.append("Semi-Senior")
        if self.exp_senior_var.get():
            experience_levels.append("Senior")
        if self.exp_lead_var.get():
            experience_levels.append("Lead/Principal")
        
        return {
            'keywords': self.keywords_var.get().strip(),
            'preferences': self.preferences_text.get("1.0", tk.END).strip(),
            'location': self.location_var.get().strip(),
            'experience_levels': experience_levels,  # Ahora es una lista
            'job_type': self.job_type_var.get(),
            'modalities': modalities,
            'date_posted': date_posted,
            'search_posts': self.search_posts_var.get(),
            'use_ai': self.use_ai_var.get()
        }
    
    def _run_search(self, params: Dict):
        """Ejecutar búsqueda en thread separado con async support"""
        try:
            # Crear un nuevo event loop para el thread
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            
            # Ejecutar callback async
            results = loop.run_until_complete(self.on_search_callback(params))
            loop.close()
            
            # Actualizar status con resultados
            self.root.after(
                0,
                lambda: self.status_label.config(
                    text=f"✅ Búsqueda completada. {results.get('total', 0)} oportunidades encontradas",
                    foreground="green"
                )
            )
            
            # Mostrar resultados en la UI
            self._show_results(results)
            
            # Mostrar mensaje de éxito
            self.root.after(
                0,
                lambda: messagebox.showinfo(
                    "Búsqueda completada",
                    f"Se encontraron {results.get('total', 0)} oportunidades.\n" +
                    f"Top matches guardadas en la base de datos.\n\n" +
                    f"Ejecuta 'python main.py recommend' para ver recomendaciones detalladas."
                )
            )
            
        except Exception as e:
            error_msg = str(e)
            logger.error(f"Error en búsqueda: {error_msg}", exc_info=True)
            self.root.after(
                0,
                lambda msg=error_msg: self.status_label.config(
                    text=f"❌ Error en búsqueda: {msg}",
                    foreground="red"
                )
            )
            self.root.after(
                0,
                lambda msg=error_msg: messagebox.showerror(
                    "Error",
                    f"Ocurrió un error durante la búsqueda:\n{msg}"
                )
            )
    
    def _show_results(self, results: Dict):
        """Mostrar resultados en una ventana adicional"""
        if not results.get('opportunities'):
            return
        
        # Crear ventana de resultados
        results_window = tk.Toplevel(self.root)
        results_window.title(f"Resultados - {results.get('total', 0)} oportunidades")
        results_window.geometry("900x600")
        
        # Frame principal
        main_frame = ttk.Frame(results_window, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # Título
        title_label = ttk.Label(
            main_frame,
            text=f"🎯 Top {len(results.get('opportunities', []))} Oportunidades Encontradas",
            font=("Helvetica", 14, "bold")
        )
        title_label.pack(pady=(0, 10))
        
        # Crear Treeview para mostrar resultados
        tree_frame = ttk.Frame(main_frame)
        tree_frame.pack(fill=tk.BOTH, expand=True)
        
        # Scrollbars
        vsb = ttk.Scrollbar(tree_frame, orient="vertical")
        hsb = ttk.Scrollbar(tree_frame, orient="horizontal")
        
        # Treeview
        tree = ttk.Treeview(
            tree_frame,
            columns=("titulo", "empresa", "ubicacion", "score", "tipo"),
            show="headings",
            yscrollcommand=vsb.set,
            xscrollcommand=hsb.set
        )
        
        vsb.config(command=tree.yview)
        hsb.config(command=tree.xview)
        
        # Configurar columnas
        tree.heading("titulo", text="Título")
        tree.heading("empresa", text="Empresa")
        tree.heading("ubicacion", text="Ubicación")
        tree.heading("score", text="Match %")
        tree.heading("tipo", text="Tipo")
        
        tree.column("titulo", width=300)
        tree.column("empresa", width=200)
        tree.column("ubicacion", width=150)
        tree.column("score", width=80)
        tree.column("tipo", width=100)
        
        # Insertar datos
        for opp in results.get('opportunities', []):
            tree.insert("", tk.END, values=(
                opp.get('title', ''),
                opp.get('company', ''),
                opp.get('location', ''),
                f"{opp.get('score', 0):.1f}%",
                opp.get('type', 'Oferta')
            ))
        
        # Empaquetar
        tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        
        tree_frame.grid_rowconfigure(0, weight=1)
        tree_frame.grid_columnconfigure(0, weight=1)
    
    def run(self):
        """Ejecutar loop de la UI"""
        self.root.mainloop()
    
    def destroy(self):
        """Cerrar UI"""
        self.root.destroy()
