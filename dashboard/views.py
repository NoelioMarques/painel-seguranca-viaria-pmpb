import os
from pathlib import Path
import pandas as pd
import plotly.express as px
import plotly.offline as opy
from django.shortcuts import render
from django.conf import settings

# Cache em memória do DataFrame para respostas instantâneas
_DATASET_CACHE = None
_DATASET_MTIME = None

# ==============================================================================
# PALETA CROMÁTICA INSTITUCIONAL DA POLÍCIA MILITAR DA PARAÍBA (PMPB / APMCB)
# Conforme Portaria nº 0461/2026/GCG-CG e Decreto Estadual nº 36.941/2016
# ==============================================================================
PMPB_RED = '#E30613'        # Goles (Vermelho oficial corporativo / Bandeira da PB)
PMPB_BLACK = '#1D1D1B'      # Sable (Preto oficial / viaturas, sinalização e uniformes)
PMPB_GOLD = '#D4AF37'       # Ouro heráldico (Dourado de distinção para contrastes)
PMPB_YELLOW = '#FFED00'     # Ouro puro (Amarelo oficial PMPB para faixas e destaques)
PMPB_GREEN = '#009640'      # Sinopla (Verde oficial da corporação)
PMPB_GRAY_DARK = '#706F6F'  # Gray escuro (K70 / Cinza oficial da PMPB)
PMPB_GRAY_LIGHT = '#C6C6C6' # Gray claro (K30 / Neutro institucional)
PMPB_BLUE = '#0047AB'       # Blau (Azul Heráldico do CComS / APMCB)

# Sequência padrão institucional para gráficos categóricos
PMPB_COLOR_SEQUENCE = [
    PMPB_RED, PMPB_BLACK, PMPB_GOLD, PMPB_GREEN, PMPB_GRAY_DARK, PMPB_BLUE
]

# Escala contínua oficial para o mapa de calor (Amarelo Ouro -> Âmbar -> Vermelho Goles -> Sable)
PMPB_HEATMAP_SCALE = [
    [0.0, '#FFED00'],
    [0.35, '#F59E0B'],
    [0.70, '#E30613'],
    [1.0, '#1D1D1B']
]


def format_brazilian(num, is_percentage=False, decimals=1):
    """Formata valores numéricos no padrão brasileiro."""
    if num is None:
        return "0"
    if is_percentage:
        formatted = f"{float(num):.{decimals}f}".replace(".", ",")
        return f"{formatted}%"
    return f"{int(num):,}".replace(",", ".")


def load_dataset():
    """
    Função auxiliar centralizada para carregar e tratar o CSV com Pandas uma única vez.
    Aplica tratamento de nulos, tipagens numéricas, conversão de coordenadas e datetime.
    """
    global _DATASET_CACHE, _DATASET_MTIME

    csv_path = settings.BASE_DIR / 'data' / 'datatran2026.csv'
    if not csv_path.exists():
        return pd.DataFrame()

    mtime = csv_path.stat().st_mtime
    if _DATASET_CACHE is not None and _DATASET_MTIME == mtime:
        return _DATASET_CACHE

    df = pd.read_csv(
        csv_path,
        sep=';',
        encoding='latin1',
        low_memory=False
    )

    # Conversão da data para datetime
    df['data_inversa'] = pd.to_datetime(df['data_inversa'], errors='coerce')

    # Tratamento e conversão de colunas numéricas
    numeric_columns = [
        'mortos', 'feridos', 'feridos_leves', 'feridos_graves',
        'ilesos', 'ignorados', 'pessoas', 'veiculos', 'br'
    ]
    for col in numeric_columns:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0).astype(int)

    # Conversão de latitude e longitude para numérico (tratando vírgula como ponto)
    if 'latitude' in df.columns:
        df['lat'] = pd.to_numeric(df['latitude'].astype(str).str.replace(',', '.'), errors='coerce')
    if 'longitude' in df.columns:
        df['lon'] = pd.to_numeric(df['longitude'].astype(str).str.replace(',', '.'), errors='coerce')

    # Tratamento de colunas de texto
    text_columns = [
        'uf', 'municipio', 'causa_acidente', 'tipo_acidente',
        'classificacao_acidente', 'fase_dia', 'condicao_metereologica',
        'tipo_pista', 'tracado_via'
    ]
    for col in text_columns:
        if col in df.columns:
            df[col] = df[col].fillna('Não Informado').astype(str).str.strip()

    # Extração de hora e padronização operacional
    if 'horario' in df.columns:
        df['hora'] = pd.to_numeric(df['horario'].astype(str).str.split(':').str[0], errors='coerce').fillna(0).astype(int)
    if 'dia_semana' in df.columns:
        df['dia_semana'] = df['dia_semana'].astype(str).str.strip().str.lower()
    if 'uso_solo' in df.columns:
        df['uso_solo'] = df['uso_solo'].fillna('Não Informado').astype(str).str.strip()
    if 'km' in df.columns:
        df['km_label'] = df['km'].astype(str).str.strip()

    _DATASET_CACHE = df
    _DATASET_MTIME = mtime
    return _DATASET_CACHE


def create_empty_figure(title):
    """Gera um gráfico vazio caso os filtros não retornem registros."""
    fig = px.scatter(title=f"<b>{title}</b>", template='plotly_white')
    fig.add_annotation(
        text="Nenhum dado encontrado para os filtros selecionados.",
        showarrow=False,
        font=dict(size=14, color="#64748b")
    )
    fig.update_layout(
        margin=dict(l=20, r=20, t=50, b=20),
        xaxis=dict(showgrid=False, showticklabels=False),
        yaxis=dict(showgrid=False, showticklabels=False)
    )
    return opy.plot(fig, output_type='div', include_plotlyjs=False, config={'responsive': True, 'displayModeBar': False})


def build_density_map(data_frame, **kwargs):
    """
    Constrói o mapa de calor/densidade garantindo compatibilidade entre
    plotly.express.density_map (Plotly >=5.24/7+) e plotly.express.density_mapbox (Plotly anterior a 5.24).
    Utiliza o estilo 'carto-positron' para carregamento rápido e confiável dos blocos do mapa sem erro 403.
    """
    map_kwargs = kwargs.copy()
    if hasattr(px, 'density_map'):
        if 'mapbox_style' in map_kwargs:
            map_kwargs['map_style'] = map_kwargs.pop('mapbox_style')
        if 'map_style' not in map_kwargs or map_kwargs['map_style'] == 'open-street-map':
            map_kwargs['map_style'] = 'carto-positron'
        return px.density_map(data_frame, **map_kwargs)
    else:
        if 'map_style' in map_kwargs:
            map_kwargs['mapbox_style'] = map_kwargs.pop('map_style')
        if 'mapbox_style' not in map_kwargs or map_kwargs['mapbox_style'] == 'open-street-map':
            map_kwargs['mapbox_style'] = 'carto-positron'
        return px.density_mapbox(data_frame, **map_kwargs)


# ==============================================================================
# PÁGINA 1 — VISÃO GERAL (INDEX)
# ==============================================================================
def index(request):
    """
    Exibe 4 cartões KPI gerais, 1 gráfico de evolução temporal (linhas/área),
    1 gráfico de distribuição por classificação de gravidade (rosca) e um resumo executivo.
    """
    df_raw = load_dataset()
    if df_raw.empty:
        return render(request, 'dashboard/index.html', {'error_message': 'Dados indisponíveis.'})

    ufs_disponiveis = ['Todos'] + sorted(df_raw['uf'].dropna().unique().tolist())
    selected_uf = request.GET.get('uf', 'Todos').strip()
    if selected_uf not in ufs_disponiveis:
        selected_uf = 'Todos'

    df_filtered = df_raw if selected_uf == 'Todos' else df_raw[df_raw['uf'] == selected_uf]

    # Cálculos dos 4 KPIs Gerais
    total_acidentes = len(df_filtered)
    total_feridos = int(df_filtered['feridos'].sum()) if total_acidentes > 0 else 0
    total_feridos_leves = int(df_filtered['feridos_leves'].sum()) if total_acidentes > 0 else 0
    total_feridos_graves = int(df_filtered['feridos_graves'].sum()) if total_acidentes > 0 else 0
    total_mortos = int(df_filtered['mortos'].sum()) if total_acidentes > 0 else 0
    total_ilesos = int(df_filtered['ilesos'].sum()) if total_acidentes > 0 else 0
    total_pessoas = int(df_filtered['pessoas'].sum()) if total_acidentes > 0 else 0

    taxa_letalidade = (total_mortos / total_acidentes * 100) if total_acidentes > 0 else 0.0

    plotly_config = {'responsive': True, 'displayModeBar': False}

    if total_acidentes == 0:
        chart_time = create_empty_figure('Evolução Temporal das Ocorrências')
        chart_gravidade_donut = create_empty_figure('Classificação de Gravidade')
    else:
        # Gráfico 1: Linhas / Área - Evolução temporal diária
        df_time = (
            df_filtered.dropna(subset=['data_inversa'])
            .groupby('data_inversa')
            .size()
            .reset_index(name='total')
            .sort_values('data_inversa')
        )
        fig_time = px.area(
            df_time,
            x='data_inversa',
            y='total',
            title='<b>Evolução Temporal Diária dos Acidentes (2026)</b>',
            labels={'data_inversa': 'Data', 'total': 'Ocorrências'},
            template='plotly_white',
            color_discrete_sequence=[PMPB_RED]
        )
        fig_time.update_traces(
            line=dict(color=PMPB_RED, width=2.5),
            fillcolor='rgba(227, 6, 19, 0.12)',
            hovertemplate='<b>Data:</b> %{x|%d/%m/%Y}<br><b>Ocorrências:</b> %{y:,}<extra></extra>'
        )
        fig_time.update_layout(
            margin=dict(l=20, r=20, t=50, b=20),
            hovermode='x unified',
            font=dict(family='Inter, sans-serif', color=PMPB_BLACK),
            xaxis=dict(showgrid=False, linecolor='#cbd5e1'),
            yaxis=dict(gridcolor='#f1f5f9', linecolor='#cbd5e1')
        )
        chart_time = opy.plot(fig_time, output_type='div', include_plotlyjs=False, config=plotly_config)

        # Gráfico 2: Rosca (Donut) - Distribuição por Classificação de Gravidade
        df_class = df_filtered['classificacao_acidente'].value_counts().reset_index()
        df_class.columns = ['classificacao', 'total']
        cores_gravidade = {
            'Com Vítimas Feridas': PMPB_GOLD,    # Ouro Institucional PMPB
            'Sem Vítimas': PMPB_BLACK,           # Sable PMPB
            'Com Vítimas Fatais': PMPB_RED,      # Goles (Vermelho Oficial PMPB)
            'Não Informado': PMPB_GRAY_DARK      # Gray PMPB
        }
        fig_donut = px.pie(
            df_class,
            values='total',
            names='classificacao',
            hole=0.6,
            title='<b>Distribuição por Classificação de Gravidade</b>',
            template='plotly_white',
            color='classificacao',
            color_discrete_map=cores_gravidade
        )
        fig_donut.update_traces(
            textposition='inside',
            textinfo='percent+label',
            hovertemplate='<b>%{label}</b><br>Ocorrências: %{value:,}<br>Participação: %{percent}<extra></extra>',
            marker=dict(line=dict(color='#ffffff', width=2))
        )
        fig_donut.update_layout(
            margin=dict(l=20, r=20, t=50, b=20),
            font=dict(family='Inter, sans-serif', color=PMPB_BLACK),
            showlegend=True,
            legend=dict(orientation='h', yanchor='bottom', y=-0.15, xanchor='center', x=0.5)
        )
        chart_gravidade_donut = opy.plot(fig_donut, output_type='div', include_plotlyjs=False, config=plotly_config)

    # Resumo Executivo Estratégico
    acidentes_com_vitimas = (
        len(df_filtered[df_filtered['classificacao_acidente'].isin(['Com Vítimas Feridas', 'Com Vítimas Fatais'])])
        if total_acidentes > 0 else 0
    )
    pct_com_vitimas = (acidentes_com_vitimas / total_acidentes * 100) if total_acidentes > 0 else 0.0

    top_muni = df_filtered['municipio'].value_counts().idxmax().title() if total_acidentes > 0 else '-'
    top_uf_nome = df_filtered['uf'].value_counts().idxmax() if total_acidentes > 0 else '-'
    top_br_mode = df_filtered['br'].dropna()
    top_br = f"BR-{int(top_br_mode.mode().iloc[0]):03d}" if not top_br_mode.empty else '-'

    resumo_executivo = {
        'total_pessoas': format_brazilian(total_pessoas),
        'acidentes_com_vitimas': format_brazilian(acidentes_com_vitimas),
        'pct_com_vitimas': format_brazilian(pct_com_vitimas, is_percentage=True, decimals=1),
        'top_municipio': top_muni,
        'top_uf': top_uf_nome,
        'top_br': top_br,
    }

    context = {
        'active_tab': 'index',
        'ufs': ufs_disponiveis,
        'selected_uf': selected_uf,
        'total_acidentes_fmt': format_brazilian(total_acidentes),
        'total_feridos_fmt': format_brazilian(total_feridos),
        'total_feridos_graves_fmt': format_brazilian(total_feridos_graves),
        'total_feridos_leves_fmt': format_brazilian(total_feridos_leves),
        'total_mortos_fmt': format_brazilian(total_mortos),
        'total_ilesos_fmt': format_brazilian(total_ilesos),
        'taxa_letalidade_fmt': format_brazilian(taxa_letalidade, is_percentage=True, decimals=1),
        'chart_time': chart_time,
        'chart_gravidade_donut': chart_gravidade_donut,
        'resumo_executivo': resumo_executivo,
    }
    return render(request, 'dashboard/index.html', context)


# ==============================================================================
# PÁGINA 2 — ANÁLISE GEOGRÁFICA E RODOVIAS
# ==============================================================================
def analise_geografica(request):
    """
    Permite filtrar por UF e Rodovia (BR), exibe KPIs focados em localidade
    (UF mais crítica, Rodovia com mais registros, Município líder), 1 gráfico de barras
    com Top 10 Estados ou Municípios, 1 gráfico com Top 10 Rodovias (BRs) e uma
    tabela detalhada dos 15 trechos/municípios mais críticos.
    """
    df_raw = load_dataset()
    if df_raw.empty:
        return render(request, 'dashboard/geografico.html', {'error_message': 'Dados indisponíveis.'})

    ufs_disponiveis = ['Todos'] + sorted(df_raw['uf'].dropna().unique().tolist())
    brs_raw = sorted(df_raw['br'].dropna().astype(int).unique().tolist())
    brs_disponiveis = ['Todos'] + [f"BR-{b:03d}" for b in brs_raw]

    selected_uf = request.GET.get('uf', 'Todos').strip()
    selected_br = request.GET.get('br', 'Todos').strip()

    if selected_uf not in ufs_disponiveis:
        selected_uf = 'Todos'
    if selected_br not in brs_disponiveis:
        selected_br = 'Todos'

    df_filtered = df_raw
    if selected_uf != 'Todos':
        df_filtered = df_filtered[df_filtered['uf'] == selected_uf]
    if selected_br != 'Todos':
        try:
            br_num = int(selected_br.replace('BR-', ''))
            df_filtered = df_filtered[df_filtered['br'] == br_num]
        except ValueError:
            pass

    total_acidentes = len(df_filtered)
    total_mortos = int(df_filtered['mortos'].sum()) if total_acidentes > 0 else 0
    total_feridos = int(df_filtered['feridos'].sum()) if total_acidentes > 0 else 0

    # KPIs Focados em Localidade
    if total_acidentes > 0:
        top_uf = df_filtered['uf'].value_counts().idxmax()
        top_uf_count = format_brazilian(df_filtered['uf'].value_counts().max())

        top_br_mode = df_filtered['br'].dropna()
        top_br_int = int(top_br_mode.mode().iloc[0]) if not top_br_mode.empty else 0
        top_br_label = f"BR-{top_br_int:03d}"
        top_br_count = format_brazilian((df_filtered['br'] == top_br_int).sum())

        top_muni = df_filtered['municipio'].value_counts().idxmax().title()
        top_muni_count = format_brazilian(df_filtered['municipio'].value_counts().max())
    else:
        top_uf = 'Nenhum'
        top_uf_count = '0'
        top_br_label = 'N/D'
        top_br_count = '0'
        top_muni = 'Nenhum'
        top_muni_count = '0'

    plotly_config = {'responsive': True, 'displayModeBar': False}

    if total_acidentes == 0:
        chart_localidades = create_empty_figure('Volume por Localidade')
        chart_rodovias = create_empty_figure('Top Rodovias Federais')
    else:
        # Gráfico 1: Top Estados (se Todos) ou Top Municípios (se UF filtrada)
        if selected_uf == 'Todos':
            df_loc = df_filtered['uf'].value_counts().head(10).reset_index()
            df_loc.columns = ['localidade', 'total']
            df_loc = df_loc.sort_values('total', ascending=True)
            chart_loc_title = '<b>Top 10 Estados (UFs) com Maior Volume de Acidentes</b>'
            axis_loc_label = 'UF'
        else:
            df_loc = df_filtered['municipio'].value_counts().head(10).reset_index()
            df_loc.columns = ['localidade', 'total']
            df_loc['localidade'] = df_loc['localidade'].str.title()
            df_loc = df_loc.sort_values('total', ascending=True)
            chart_loc_title = f'<b>Top 10 Municípios com Maior Volume ({selected_uf})</b>'
            axis_loc_label = 'Município'

        fig_loc = px.bar(
            df_loc,
            x='total',
            y='localidade',
            orientation='h',
            title=chart_loc_title,
            labels={'localidade': axis_loc_label, 'total': 'Ocorrências'},
            template='plotly_white',
            color_discrete_sequence=[PMPB_RED]
        )
        fig_loc.update_traces(
            marker_color=PMPB_RED,
            hovertemplate='<b>%{y}</b><br>Ocorrências: %{x:,}<extra></extra>'
        )
        fig_loc.update_layout(
            margin=dict(l=20, r=20, t=50, b=20),
            font=dict(family='Inter, sans-serif', color=PMPB_BLACK),
            yaxis=dict(title='', automargin=True, linecolor='#cbd5e1'),
            xaxis=dict(title='Total de Ocorrências', gridcolor='#f1f5f9', linecolor='#cbd5e1')
        )
        chart_localidades = opy.plot(fig_loc, output_type='div', include_plotlyjs=False, config=plotly_config)

        # Gráfico 2: Top 10 Rodovias (BRs) mais perigosas
        df_br_agg = df_filtered.groupby('br').agg(
            acidentes=('id', 'count'),
            mortos=('mortos', 'sum')
        ).reset_index()
        df_br_agg['rodovia'] = df_br_agg['br'].apply(lambda b: f"BR-{int(b):03d}")
        df_br_top = df_br_agg.sort_values('acidentes', ascending=True).tail(10)

        fig_br = px.bar(
            df_br_top,
            x='acidentes',
            y='rodovia',
            orientation='h',
            title='<b>Top 10 Rodovias Federais (BRs) com Mais Acidentes</b>',
            labels={'rodovia': 'Rodovia Federal', 'acidentes': 'Ocorrências'},
            template='plotly_white',
            color_discrete_sequence=[PMPB_BLACK]
        )
        fig_br.update_traces(
            marker_color=PMPB_BLACK,
            hovertemplate='<b>%{y}</b><br>Ocorrências: %{x:,}<extra></extra>'
        )
        fig_br.update_layout(
            margin=dict(l=20, r=20, t=50, b=20),
            font=dict(family='Inter, sans-serif', color=PMPB_BLACK),
            yaxis=dict(title='', automargin=True, linecolor='#cbd5e1'),
            xaxis=dict(title='Total de Ocorrências', gridcolor='#f1f5f9', linecolor='#cbd5e1')
        )
        chart_rodovias = opy.plot(fig_br, output_type='div', include_plotlyjs=False, config=plotly_config)

    # Tabela detalhada dos 15 trechos/municípios mais críticos
    tabela_criticos = []
    if total_acidentes > 0:
        muni_group = (
            df_filtered.groupby(['municipio', 'uf'])
            .agg(
                acidentes=('id', 'count'),
                mortos=('mortos', 'sum'),
                feridos=('feridos', 'sum'),
                feridos_graves=('feridos_graves', 'sum'),
                br_frequente=('br', lambda s: s.mode().iloc[0] if not s.dropna().empty else '-')
            )
            .reset_index()
        )
        muni_group['letalidade'] = (muni_group['mortos'] / muni_group['acidentes'] * 100).round(1)
        muni_sorted = muni_group.sort_values(by=['acidentes', 'mortos'], ascending=False).head(15)

        for rank, (_, row) in enumerate(muni_sorted.iterrows(), start=1):
            let = row['letalidade']
            if row['mortos'] >= 20 or let >= 6.0:
                severidade_cor = 'bg-rose-100 text-rose-800 border-rose-200'
                severidade_label = 'Crítica'
            elif row['mortos'] >= 10 or let >= 3.0:
                severidade_cor = 'bg-amber-100 text-amber-800 border-amber-200'
                severidade_label = 'Moderada'
            else:
                severidade_cor = 'bg-slate-100 text-slate-700 border-slate-200'
                severidade_label = 'Atenção'

            br_num = row['br_frequente']
            br_label = f"BR-{int(br_num):03d}" if br_num != '-' else 'N/D'

            tabela_criticos.append({
                'posicao': rank,
                'municipio': row['municipio'].title(),
                'uf': row['uf'],
                'br_frequente': br_label,
                'acidentes': format_brazilian(row['acidentes']),
                'feridos': format_brazilian(row['feridos']),
                'feridos_graves': format_brazilian(row['feridos_graves']),
                'mortos': format_brazilian(row['mortos']),
                'letalidade': format_brazilian(let, is_percentage=True, decimals=1),
                'severidade_cor': severidade_cor,
                'severidade_label': severidade_label,
            })

    context = {
        'active_tab': 'geografico',
        'ufs': ufs_disponiveis,
        'brs': brs_disponiveis,
        'selected_uf': selected_uf,
        'selected_br': selected_br,
        'kpi_total_acidentes': format_brazilian(total_acidentes),
        'kpi_total_mortos': format_brazilian(total_mortos),
        'kpi_total_feridos': format_brazilian(total_feridos),
        'top_uf': top_uf,
        'top_uf_count': top_uf_count,
        'top_br_label': top_br_label,
        'top_br_count': top_br_count,
        'top_muni': top_muni,
        'top_muni_count': top_muni_count,
        'chart_localidades': chart_localidades,
        'chart_rodovias': chart_rodovias,
        'tabela_criticos': tabela_criticos,
    }
    return render(request, 'dashboard/geografico.html', context)


# ==============================================================================
# PÁGINA 3 — CAUSAS, CLIMA E GRAVIDADE
# ==============================================================================
def analise_fatores(request):
    """
    Permite filtrar por Fase do Dia e Condição Meteorológica (além de UF),
    exibe KPIs de gravidade (Média de vítimas por acidente, Acidentes com vítimas fatais,
    Feridos graves e Pessoas envolvidas), 1 gráfico de barras horizontais com o Top 10
    Causas de Acidentes, 1 gráfico de barras agrupadas/empilhadas comparando Tipos de
    Acidente vs. Gravidade e 1 gráfico de distribuição por Fase do Dia / Clima.
    """
    df_raw = load_dataset()
    if df_raw.empty:
        return render(request, 'dashboard/fatores.html', {'error_message': 'Dados indisponíveis.'})

    ufs_disponiveis = ['Todos'] + sorted(df_raw['uf'].dropna().unique().tolist())
    fases_disponiveis = ['Todos'] + sorted(df_raw['fase_dia'].dropna().unique().tolist())
    climas_disponiveis = ['Todos'] + sorted(df_raw['condicao_metereologica'].dropna().unique().tolist())

    selected_uf = request.GET.get('uf', 'Todos').strip()
    selected_fase = request.GET.get('fase_dia', 'Todos').strip()
    selected_clima = request.GET.get('condicao_metereologica', 'Todos').strip()

    if selected_uf not in ufs_disponiveis:
        selected_uf = 'Todos'
    if selected_fase not in fases_disponiveis:
        selected_fase = 'Todos'
    if selected_clima not in climas_disponiveis:
        selected_clima = 'Todos'

    df_filtered = df_raw
    if selected_uf != 'Todos':
        df_filtered = df_filtered[df_filtered['uf'] == selected_uf]
    if selected_fase != 'Todos':
        df_filtered = df_filtered[df_filtered['fase_dia'] == selected_fase]
    if selected_clima != 'Todos':
        df_filtered = df_filtered[df_filtered['condicao_metereologica'] == selected_clima]

    total_acidentes = len(df_filtered)
    total_mortos = int(df_filtered['mortos'].sum()) if total_acidentes > 0 else 0
    total_feridos = int(df_filtered['feridos'].sum()) if total_acidentes > 0 else 0
    total_feridos_graves = int(df_filtered['feridos_graves'].sum()) if total_acidentes > 0 else 0
    total_pessoas = int(df_filtered['pessoas'].sum()) if total_acidentes > 0 else 0

    # KPIs de Gravidade
    if total_acidentes > 0:
        media_vitimas = (total_feridos + total_mortos) / total_acidentes
        media_vitimas_fmt = f"{media_vitimas:.2f}".replace('.', ',')
        acidentes_fatais = int((df_filtered['mortos'] > 0).sum())
        acidentes_fatais_fmt = format_brazilian(acidentes_fatais)
        pct_fatais = (acidentes_fatais / total_acidentes * 100)
        pct_fatais_fmt = format_brazilian(pct_fatais, is_percentage=True, decimals=1)
    else:
        media_vitimas_fmt = '0,00'
        acidentes_fatais_fmt = '0'
        pct_fatais_fmt = '0,0%'

    plotly_config = {'responsive': True, 'displayModeBar': False}

    if total_acidentes == 0:
        chart_top_causas = create_empty_figure('Top 10 Causas de Acidentes')
        chart_tipo_gravidade = create_empty_figure('Tipos de Acidente vs. Gravidade')
        chart_fase_clima = create_empty_figure('Distribuição por Fase / Clima')
    else:
        # Gráfico 1: Top 10 Principais Causas de Acidentes (Barras Horizontais)
        df_causas = (
            df_filtered['causa_acidente']
            .value_counts()
            .head(10)
            .reset_index()
        )
        df_causas.columns = ['causa', 'total']
        df_causas = df_causas.sort_values('total', ascending=True)

        fig_causas = px.bar(
            df_causas,
            x='total',
            y='causa',
            orientation='h',
            title='<b>Top 10 Principais Causas de Acidentes</b>',
            labels={'causa': 'Causa Principal', 'total': 'Ocorrências'},
            template='plotly_white',
            color_discrete_sequence=[PMPB_RED]
        )
        fig_causas.update_traces(
            marker_color=PMPB_RED,
            hovertemplate='<b>%{y}</b><br>Ocorrências: %{x:,}<extra></extra>'
        )
        fig_causas.update_layout(
            margin=dict(l=20, r=20, t=50, b=20),
            font=dict(family='Inter, sans-serif', color=PMPB_BLACK),
            yaxis=dict(title='', automargin=True, linecolor='#cbd5e1'),
            xaxis=dict(title='Total de Ocorrências', gridcolor='#f1f5f9', linecolor='#cbd5e1')
        )
        chart_top_causas = opy.plot(fig_causas, output_type='div', include_plotlyjs=False, config=plotly_config)

        # Gráfico 2: Barras Agrupadas/Empilhadas - Tipos de Acidente vs. Gravidade (ilesos, feridos, mortos)
        top_tipos = df_filtered['tipo_acidente'].value_counts().head(7).index
        df_sub = df_filtered[df_filtered['tipo_acidente'].isin(top_tipos)]
        grav_agg = df_sub.groupby('tipo_acidente')[['ilesos', 'feridos', 'mortos']].sum().reset_index()

        grav_melted = grav_agg.melt(
            id_vars='tipo_acidente',
            value_vars=['ilesos', 'feridos', 'mortos'],
            var_name='Condicao',
            value_name='Total'
        )
        grav_melted['Condicao'] = grav_melted['Condicao'].map({
            'ilesos': 'Ilesos',
            'feridos': 'Feridos',
            'mortos': 'Óbitos'
        })

        fig_grav = px.bar(
            grav_melted,
            x='tipo_acidente',
            y='Total',
            color='Condicao',
            barmode='stack',
            title='<b>Tipos de Acidente vs. Gravidade das Vítimas</b>',
            labels={'tipo_acidente': 'Tipo de Acidente', 'Total': 'Total de Envolvidos'},
            template='plotly_white',
            color_discrete_map={
                'Ilesos': PMPB_BLACK,       # Sable PMPB
                'Feridos': PMPB_GOLD,       # Ouro Institucional PMPB
                'Óbitos': PMPB_RED          # Goles (Vermelho PMPB)
            }
        )
        fig_grav.update_traces(
            hovertemplate='<b>%{x}</b><br>%{fullData.name}: %{y:,}<extra></extra>'
        )
        fig_grav.update_layout(
            margin=dict(l=20, r=20, t=50, b=20),
            font=dict(family='Inter, sans-serif', color=PMPB_BLACK),
            xaxis=dict(title='', tickangle=-15, linecolor='#cbd5e1'),
            yaxis=dict(title='Total de Envolvidos', gridcolor='#f1f5f9', linecolor='#cbd5e1'),
            legend=dict(orientation='h', yanchor='bottom', y=1.02, xanchor='right', x=1, title='')
        )
        chart_tipo_gravidade = opy.plot(fig_grav, output_type='div', include_plotlyjs=False, config=plotly_config)

        # Gráfico 3: Distribuição por Fase do Dia / Condição Meteorológica
        if selected_fase == 'Todos':
            df_dist = df_filtered['fase_dia'].value_counts().reset_index()
            df_dist.columns = ['categoria', 'total']
            chart_dist_title = '<b>Distribuição de Ocorrências por Fase do Dia</b>'
            cores_map = {
                'Pleno dia': PMPB_GOLD,       # Ouro (Dia)
                'Plena Noite': PMPB_BLACK,    # Sable (Noite)
                'Anoitecer': PMPB_RED,        # Goles (Crepúsculo)
                'Amanhecer': PMPB_GRAY_DARK   # Gray (Aurora)
            }
            fig_dist = px.pie(
                df_dist,
                values='total',
                names='categoria',
                hole=0.55,
                title=chart_dist_title,
                template='plotly_white',
                color='categoria',
                color_discrete_map=cores_map
            )
            fig_dist.update_traces(
                textposition='inside',
                textinfo='percent+label',
                hovertemplate='<b>%{label}</b><br>Ocorrências: %{value:,}<br>Participação: %{percent}<extra></extra>'
            )
        else:
            df_dist = df_filtered['condicao_metereologica'].value_counts().head(6).reset_index()
            df_dist.columns = ['categoria', 'total']
            df_dist = df_dist.sort_values('total', ascending=True)
            chart_dist_title = f'<b>Condição Meteorológica ({selected_fase})</b>'
            fig_dist = px.bar(
                df_dist,
                x='total',
                y='categoria',
                orientation='h',
                title=chart_dist_title,
                labels={'categoria': 'Condição do Tempo', 'total': 'Ocorrências'},
                template='plotly_white',
                color_discrete_sequence=[PMPB_RED]
            )
            fig_dist.update_traces(
                marker_color=PMPB_RED,
                hovertemplate='<b>%{y}</b><br>Ocorrências: %{x:,}<extra></extra>'
            )

        fig_dist.update_layout(
            margin=dict(l=20, r=20, t=50, b=20),
            font=dict(family='Inter, sans-serif', color=PMPB_BLACK),
            yaxis=dict(title='', automargin=True, linecolor='#cbd5e1') if selected_fase != 'Todos' else None,
            xaxis=dict(title='Total', gridcolor='#f1f5f9', linecolor='#cbd5e1') if selected_fase != 'Todos' else None
        )
        chart_fase_clima = opy.plot(fig_dist, output_type='div', include_plotlyjs=False, config=plotly_config)

    context = {
        'active_tab': 'fatores',
        'ufs': ufs_disponiveis,
        'fases_dia': fases_disponiveis,
        'condicoes_clima': climas_disponiveis,
        'selected_uf': selected_uf,
        'selected_fase': selected_fase,
        'selected_clima': selected_clima,
        'total_acidentes_fmt': format_brazilian(total_acidentes),
        'media_vitimas': media_vitimas_fmt,
        'acidentes_fatais': acidentes_fatais_fmt,
        'pct_fatais': pct_fatais_fmt,
        'feridos_graves': format_brazilian(total_feridos_graves),
        'total_pessoas': format_brazilian(total_pessoas),
        'total_mortos': format_brazilian(total_mortos),
        'chart_top_causas': chart_top_causas,
        'chart_tipo_gravidade': chart_tipo_gravidade,
        'chart_fase_clima': chart_fase_clima,
    }
    return render(request, 'dashboard/fatores.html', context)


# ==============================================================================
# PÁGINA 4 — MAPA GEOGRÁFICO DE CALOR DA PARAÍBA (PB)
# ==============================================================================
def mapa_paraiba(request):
    """
    Filtra o DataFrame exclusivamente para o estado da Paraíba (uf == 'PB'),
    remove registros com latitude/longitude nulas ou inválidas, aplica filtros
    interativos via GET (Gravidade, BR, Município, Fase do Dia), calcula 3 cartões
    de KPIs dinâmicos e gera o mapa de calor com plotly.express.density_mapbox.
    """
    df_raw = load_dataset()
    if df_raw.empty:
        return render(request, 'dashboard/mapa_pb.html', {'error_message': 'Dados indisponíveis.'})

    # Filtrar exclusivamente para Paraíba e remover coordenadas nulas ou inválidas
    df_pb = df_raw[df_raw['uf'] == 'PB'].copy()
    if 'lat' not in df_pb.columns or 'lon' not in df_pb.columns:
        df_pb['lat'] = pd.to_numeric(df_pb['latitude'].astype(str).str.replace(',', '.'), errors='coerce')
        df_pb['lon'] = pd.to_numeric(df_pb['longitude'].astype(str).str.replace(',', '.'), errors='coerce')

    df_pb = df_pb.dropna(subset=['lat', 'lon'])
    df_pb = df_pb[(df_pb['lat'] != 0) & (df_pb['lon'] != 0)]

    # Opções disponíveis para os filtros específicos da Paraíba
    gravidade_opcoes = ['Todos', 'Com Óbitos', 'Com Vítimas', 'Sem Vítimas']
    brs_raw = sorted(df_pb['br'].dropna().astype(int).unique().tolist())
    brs_disponiveis = ['Todos'] + [f"BR-{b:03d}" for b in brs_raw if b > 0]
    municipios_disponiveis = ['Todos'] + sorted(df_pb['municipio'].dropna().unique().tolist())
    fases_disponiveis = ['Todos'] + sorted(df_pb['fase_dia'].dropna().unique().tolist())

    # Obter e validar parâmetros GET
    selected_gravidade = request.GET.get('gravidade', 'Todos').strip()
    selected_br = request.GET.get('br', 'Todos').strip()
    selected_municipio = request.GET.get('municipio', 'Todos').strip()
    selected_fase = request.GET.get('fase_dia', 'Todos').strip()

    if selected_gravidade not in gravidade_opcoes:
        selected_gravidade = 'Todos'
    if selected_br not in brs_disponiveis:
        selected_br = 'Todos'
    if selected_municipio not in municipios_disponiveis:
        selected_municipio = 'Todos'
    if selected_fase not in fases_disponiveis:
        selected_fase = 'Todos'

    # Aplicação dos filtros interativos
    df_filtered = df_pb.copy()

    if selected_gravidade == 'Com Óbitos':
        df_filtered = df_filtered[df_filtered['mortos'] > 0]
    elif selected_gravidade == 'Com Vítimas':
        df_filtered = df_filtered[(df_filtered['feridos'] > 0) | (df_filtered['mortos'] > 0)]
    elif selected_gravidade == 'Sem Vítimas':
        df_filtered = df_filtered[(df_filtered['feridos'] == 0) & (df_filtered['mortos'] == 0)]

    if selected_br != 'Todos':
        try:
            br_num = int(selected_br.replace('BR-', ''))
            df_filtered = df_filtered[df_filtered['br'] == br_num]
        except ValueError:
            pass

    if selected_municipio != 'Todos':
        df_filtered = df_filtered[df_filtered['municipio'] == selected_municipio]

    if selected_fase != 'Todos':
        df_filtered = df_filtered[df_filtered['fase_dia'] == selected_fase]

    # Cálculos dos 3 Cartões de KPIs dinâmicos da Paraíba
    total_acidentes_pb = len(df_filtered)
    total_feridos_pb = int(df_filtered['feridos'].sum()) if total_acidentes_pb > 0 else 0
    total_feridos_leves_pb = int(df_filtered['feridos_leves'].sum()) if total_acidentes_pb > 0 else 0
    total_feridos_graves_pb = int(df_filtered['feridos_graves'].sum()) if total_acidentes_pb > 0 else 0
    total_mortos_pb = int(df_filtered['mortos'].sum()) if total_acidentes_pb > 0 else 0
    taxa_letalidade_pb = (total_mortos_pb / total_acidentes_pb * 100) if total_acidentes_pb > 0 else 0.0

    # Geração do Mapa de Calor Interativo
    if total_acidentes_pb > 0:
        df_filtered['total_vitimas'] = df_filtered['feridos'] + df_filtered['mortos']
        df_filtered['br_label'] = df_filtered['br'].apply(lambda b: f"BR-{int(b):03d}" if b > 0 else 'Não Informada')
        df_filtered['municipio_fmt'] = df_filtered['municipio'].str.title()

        fig_mapa = build_density_map(
            df_filtered,
            lat='lat',
            lon='lon',
            radius=15,
            center={"lat": -7.15, "lon": -36.8},
            zoom=7,
            map_style="carto-positron",
            color_continuous_scale=PMPB_HEATMAP_SCALE,
            hover_name='municipio_fmt',
            hover_data={
                'lat': False,
                'lon': False,
                'br_label': True,
                'tipo_acidente': True,
                'total_vitimas': True
            },
            labels={
                'br_label': 'Rodovia',
                'tipo_acidente': 'Tipo de Acidente',
                'total_vitimas': 'Total de Vítimas'
            }
        )
        fig_mapa.update_traces(
            hovertemplate='<b>%{hovertext}</b><br>Rodovia: %{customdata[2]}<br>Tipo de Acidente: %{customdata[3]}<br>Total de Vítimas: %{customdata[4]}<extra></extra>'
        )
        fig_mapa.update_layout(
            margin=dict(l=0, r=0, t=0, b=0),
            height=620,
            font=dict(family='Inter, sans-serif')
        )
    else:
        # Mapa centralizado na Paraíba quando não há dados após filtro restritivo
        empty_df = pd.DataFrame({'lat': pd.Series(dtype=float), 'lon': pd.Series(dtype=float)})
        fig_mapa = build_density_map(
            empty_df,
            lat='lat',
            lon='lon',
            center={"lat": -7.15, "lon": -36.8},
            zoom=7,
            map_style="carto-positron"
        )
        fig_mapa.update_layout(
            margin=dict(l=0, r=0, t=0, b=0),
            height=620,
            annotations=[dict(
                text="Nenhum acidente encontrado para os filtros selecionados na Paraíba.",
                xref="paper", yref="paper",
                x=0.5, y=0.5,
                showarrow=False,
                font=dict(size=14, color="#64748b", family="Inter, sans-serif"),
                bgcolor="rgba(255, 255, 255, 0.9)",
                bordercolor="#cbd5e1",
                borderwidth=1,
                borderpad=10
            )]
        )

    chart_mapa = opy.plot(fig_mapa, output_type='div', include_plotlyjs=False, config={'responsive': True, 'displayModeBar': True})

    context = {
        'active_tab': 'mapa_pb',
        'gravidade_opcoes': gravidade_opcoes,
        'brs': brs_disponiveis,
        'municipios': municipios_disponiveis,
        'fases_dia': fases_disponiveis,
        'selected_gravidade': selected_gravidade,
        'selected_br': selected_br,
        'selected_municipio': selected_municipio,
        'selected_fase': selected_fase,
        'total_acidentes_pb_fmt': format_brazilian(total_acidentes_pb),
        'total_feridos_pb_fmt': format_brazilian(total_feridos_pb),
        'total_feridos_leves_pb_fmt': format_brazilian(total_feridos_leves_pb),
        'total_feridos_graves_pb_fmt': format_brazilian(total_feridos_graves_pb),
        'total_mortos_pb_fmt': format_brazilian(total_mortos_pb),
        'taxa_letalidade_pb_fmt': format_brazilian(taxa_letalidade_pb, is_percentage=True, decimals=1),
        'chart_mapa': chart_mapa,
    }
    return render(request, 'dashboard/mapa_pb.html', context)


# ==============================================================================
# PÁGINA 5: PLANEJAMENTO OPERACIONAL & PLANTÃO (PMPB / BPTRAN)
# ==============================================================================
def planejamento_operacional(request):
    """
    Página 5 — Planejamento Operacional & Escalas PMPB/BPTran (/operacional/).
    Analisa a matriz de calor 24h x 7 dias, turnos policiais e uso do solo (urbano vs rural)
    para otimizar a alocação de viaturas, pontos de bloqueio e blitzes da Lei Seca.
    """
    df = load_dataset()
    if df.empty:
        context = {
            'active_tab': 'operacional',
            'ufs': ['PB', 'Todas'],
            'tipos_dia': ['Todos', 'Fim de Semana (Sex-Dom)', 'Dias Úteis (Seg-Qui)'],
            'perimetros': ['Todos', 'Urbano', 'Rural'],
            'selected_uf': 'PB',
            'selected_dia_tipo': 'Todos',
            'selected_perimetro': 'Todos',
            'total_acidentes_fmt': '0',
            'total_mortos_fmt': '0',
            'total_feridos_fmt': '0',
            'taxa_letalidade_fmt': '0,0%',
            'pico_hora_label': 'N/D',
            'pico_hora_count': '0',
            'pico_dia_label': 'N/D',
            'pico_dia_count': '0',
            'pct_fds_fmt': '0,0%',
            'pct_urbano_fmt': '0,0%',
            'chart_heatmap': create_empty_figure("Matriz de Emprego Operacional"),
            'chart_turnos': create_empty_figure("Severidade por Turno"),
            'chart_perimetro_hora': create_empty_figure("Distribuição Perimetral"),
            'recomendacoes_taticas': [],
        }
        return render(request, 'dashboard/operacional.html', context)

    # Parâmetros de Filtro
    all_ufs = sorted([u for u in df['uf'].unique() if u not in ['Não Informado', 'PB']])
    ufs_disponiveis = ['PB', 'Todas'] + all_ufs
    tipos_dia = ['Todos', 'Fim de Semana (Sex-Dom)', 'Dias Úteis (Seg-Qui)']
    perimetros = ['Todos', 'Urbano', 'Rural']

    selected_uf = request.GET.get('uf', 'PB').strip()
    selected_dia_tipo = request.GET.get('dia_tipo', 'Todos').strip()
    selected_perimetro = request.GET.get('perimetro', 'Todos').strip()

    filtered_df = df.copy()

    # Aplicação de Filtros
    if selected_uf != 'Todas' and selected_uf != 'Todos':
        filtered_df = filtered_df[filtered_df['uf'] == selected_uf]

    if selected_dia_tipo == 'Fim de Semana (Sex-Dom)':
        filtered_df = filtered_df[filtered_df['dia_semana'].isin(['sexta-feira', 'sábado', 'domingo'])]
    elif selected_dia_tipo == 'Dias Úteis (Seg-Qui)':
        filtered_df = filtered_df[filtered_df['dia_semana'].isin(['segunda-feira', 'terça-feira', 'quarta-feira', 'quinta-feira'])]

    if selected_perimetro == 'Urbano':
        filtered_df = filtered_df[filtered_df['uso_solo'] == 'Sim']
    elif selected_perimetro == 'Rural':
        filtered_df = filtered_df[filtered_df['uso_solo'] == 'Não']

    total_acidentes = len(filtered_df)
    total_mortos = filtered_df['mortos'].sum() if total_acidentes > 0 else 0
    total_feridos = filtered_df['feridos'].sum() if total_acidentes > 0 else 0
    taxa_letalidade = (total_mortos / total_acidentes * 100) if total_acidentes > 0 else 0.0

    # 1. KPI: Horário de Pico
    if total_acidentes > 0:
        hora_counts = filtered_df['hora'].value_counts()
        pico_hora = hora_counts.index[0]
        pico_hora_count = hora_counts.iloc[0]
        pico_hora_label = f"{pico_hora:02d}:00 às {pico_hora:02d}:59"
    else:
        pico_hora_label = "N/D"
        pico_hora_count = 0

    # 2. KPI: Dia Mais Crítico
    dia_map_display = {
        'segunda-feira': 'Segunda-feira',
        'terça-feira': 'Terça-feira',
        'quarta-feira': 'Quarta-feira',
        'quinta-feira': 'Quinta-feira',
        'sexta-feira': 'Sexta-feira',
        'sábado': 'Sábado',
        'domingo': 'Domingo'
    }
    if total_acidentes > 0:
        dia_counts = filtered_df['dia_semana'].value_counts()
        top_dia_raw = dia_counts.index[0]
        pico_dia_label = dia_map_display.get(top_dia_raw, top_dia_raw.title())
        pico_dia_count = dia_counts.iloc[0]
    else:
        pico_dia_label = "N/D"
        pico_dia_count = 0

    # 3. KPI: Concentração Fim de Semana
    if total_acidentes > 0:
        fds_count = len(filtered_df[filtered_df['dia_semana'].isin(['sexta-feira', 'sábado', 'domingo'])])
        pct_fds = (fds_count / total_acidentes * 100)
    else:
        pct_fds = 0.0

    # 4. KPI: Predominância Perimetral (Urbano vs Rural)
    if total_acidentes > 0:
        urbano_count = len(filtered_df[filtered_df['uso_solo'] == 'Sim'])
        pct_urbano = (urbano_count / total_acidentes * 100)
    else:
        pct_urbano = 0.0

    # --------------------------------------------------------------------------
    # Gráfico 1: Matriz de Calor 24 Horas × 7 Dias da Semana
    # --------------------------------------------------------------------------
    dia_cols = ['segunda-feira', 'terça-feira', 'quarta-feira', 'quinta-feira', 'sexta-feira', 'sábado', 'domingo']
    dia_labels = ['Segunda', 'Terça', 'Quarta', 'Quinta', 'Sexta', 'Sábado', 'Domingo']

    if total_acidentes > 0:
        matrix = filtered_df.groupby(['hora', 'dia_semana']).size().unstack(fill_value=0)
        for d in dia_cols:
            if d not in matrix.columns:
                matrix[d] = 0
        matrix = matrix.reindex(index=range(24), columns=dia_cols, fill_value=0)

        fig_heat = px.imshow(
            matrix.values,
            x=dia_labels,
            y=[f"{h:02d}h" for h in range(24)],
            labels=dict(x="Dia da Semana", y="Horário", color="Ocorrências"),
            color_continuous_scale=PMPB_HEATMAP_SCALE,
            aspect="auto",
            template="plotly_white"
        )
        fig_heat.update_layout(
            title=dict(
                text="<b>Matriz de Emprego Operacional: Horário × Dia da Semana</b>",
                font=dict(size=14, color=PMPB_BLACK, family="Inter, sans-serif")
            ),
            margin=dict(l=50, r=20, t=50, b=40),
            height=460,
            font=dict(family="Inter, sans-serif", size=11),
            coloraxis_colorbar=dict(
                title=dict(text="Sinistros", font=dict(size=11)),
                thickness=12,
                len=0.8
            )
        )
        fig_heat.update_traces(
            hovertemplate="<b>%{x}</b> às <b>%{y}</b><br>Ocorrências: %{z}<extra></extra>"
        )
        chart_heatmap = opy.plot(fig_heat, output_type='div', include_plotlyjs=False, config={'responsive': True, 'displayModeBar': False})
    else:
        chart_heatmap = create_empty_figure("Matriz de Emprego Operacional")

    # --------------------------------------------------------------------------
    # Gráfico 2: Severidade por Turno Policial
    # --------------------------------------------------------------------------
    if total_acidentes > 0:
        def classificar_turno(hora):
            if 0 <= hora < 6:
                return '1. Madrugada (00h-06h)'
            elif 6 <= hora < 12:
                return '2. Manhã (06h-12h)'
            elif 12 <= hora < 18:
                return '3. Tarde (12h-18h)'
            else:
                return '4. Noite (18h-24h)'

        filtered_df_turnos = filtered_df.copy()
        filtered_df_turnos['turno'] = filtered_df_turnos['hora'].apply(classificar_turno)
        turno_agg = filtered_df_turnos.groupby('turno').agg(
            acidentes=('id', 'count'),
            mortos=('mortos', 'sum'),
            feridos=('feridos', 'sum')
        ).reset_index().sort_values('turno')
        turno_agg['letalidade'] = (turno_agg['mortos'] / turno_agg['acidentes'] * 100).round(1)

        fig_turnos = px.bar(
            turno_agg,
            x='turno',
            y='acidentes',
            text='acidentes',
            custom_data=['mortos', 'letalidade'],
            labels={'turno': 'Turno de Serviço Policial', 'acidentes': 'Total de Ocorrências'},
            color_discrete_sequence=[PMPB_BLACK],
            template='plotly_white'
        )
        fig_turnos.update_traces(
            textposition='outside',
            hovertemplate="<b>%{x}</b><br>Ocorrências: %{y}<br>Óbitos: %{customdata[0]}<br>Letalidade: %{customdata[1]}%<extra></extra>",
            marker_line_color=PMPB_RED,
            marker_line_width=1.5
        )
        fig_turnos.update_layout(
            title=dict(
                text="<b>Volume e Severidade por Turno de Serviço Policial</b>",
                font=dict(size=14, color=PMPB_BLACK, family="Inter, sans-serif")
            ),
            margin=dict(l=20, r=20, t=50, b=40),
            height=340,
            font=dict(family="Inter, sans-serif", size=11)
        )
        chart_turnos = opy.plot(fig_turnos, output_type='div', include_plotlyjs=False, config={'responsive': True, 'displayModeBar': False})
    else:
        chart_turnos = create_empty_figure("Severidade por Turno")

    # --------------------------------------------------------------------------
    # Gráfico 3: Distribuição Horária por Perímetro (Urbano vs Rural)
    # --------------------------------------------------------------------------
    if total_acidentes > 0:
        perim_agg = filtered_df.groupby(['hora', 'uso_solo']).size().unstack(fill_value=0)
        if 'Sim' not in perim_agg.columns:
            perim_agg['Sim'] = 0
        if 'Não' not in perim_agg.columns:
            perim_agg['Não'] = 0
        perim_agg = perim_agg.reindex(range(24), fill_value=0).reset_index()

        fig_perim = px.line(
            template='plotly_white'
        )
        fig_perim.add_scatter(
            x=[f"{h:02d}h" for h in perim_agg['hora']],
            y=perim_agg['Sim'],
            name='Urbano (Perímetro Urbano)',
            line=dict(color=PMPB_RED, width=3),
            mode='lines+markers'
        )
        fig_perim.add_scatter(
            x=[f"{h:02d}h" for h in perim_agg['hora']],
            y=perim_agg['Não'],
            name='Rural (Trechos Rurais)',
            line=dict(color=PMPB_GOLD, width=3),
            mode='lines+markers'
        )
        fig_perim.update_layout(
            title=dict(
                text="<b>Curva Horária de Risco: Perímetro Urbano vs. Rural</b>",
                font=dict(size=14, color=PMPB_BLACK, family="Inter, sans-serif")
            ),
            margin=dict(l=20, r=20, t=50, b=40),
            height=340,
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
            font=dict(family="Inter, sans-serif", size=11)
        )
        fig_perim.update_traces(
            hovertemplate="Horário: <b>%{x}</b><br>Ocorrências: %{y}<extra></extra>"
        )
        chart_perimetro_hora = opy.plot(fig_perim, output_type='div', include_plotlyjs=False, config={'responsive': True, 'displayModeBar': False})
    else:
        chart_perimetro_hora = create_empty_figure("Distribuição Perimetral")

    # --------------------------------------------------------------------------
    # Recomendações Táticas Operacionais PMPB / BPTran
    # --------------------------------------------------------------------------
    recomendacoes_taticas = [
        {
            'prioridade': 'Prioridade 1',
            'janela': 'Sexta e Sábado • 18h00 às 02h00',
            'foco': 'Operação Lei Seca & Fiscalização de Alcoolemia',
            'descricao': 'Pico de saídas de pista e colisões transversais impulsionadas por consumo de álcool e velocidade excessiva nos acessos urbanos.',
            'modalidade': 'Pontos de Bloqueio com Bafômetro (BPTran)',
            'cor_badge': 'bg-red-50 text-pmpb-red border-red-200'
        },
        {
            'prioridade': 'Prioridade 2',
            'janela': 'Domingo • 16h00 às 22h00',
            'foco': 'Operação Retorno & Fluidez Rodoviária',
            'descricao': 'Sobrecarga de tráfego com retorno de praias e eventos. Alto risco de colisões traseiras e manobras proibidas de ultrapassagem.',
            'modalidade': 'Patrulhamento Ostensivo com Giroflex Ligado',
            'cor_badge': 'bg-amber-50 text-pmpb-gold border-amber-200'
        },
        {
            'prioridade': 'Prioridade 3',
            'janela': 'Segunda a Sexta • 06h30 às 08h30 e 17h00 às 19h00',
            'foco': 'Proteção de Travessia e Redução de Atropelamentos',
            'descricao': 'Concentração de acidentes em perímetros urbanos envolvendo motociclistas e pedestres nos trechos de passagem de comunidades.',
            'modalidade': 'Viaturas Base em Passarelas e Cruzamentos',
            'cor_badge': 'bg-slate-100 text-pmpb-black border-slate-200'
        },
        {
            'prioridade': 'Prioridade 4',
            'janela': 'Todos os Dias • 00h00 às 05h00',
            'foco': 'Fadiga, Dormência ao Volante e Velocidade Extrema',
            'descricao': 'Menor volume absoluto de ocorrências, porém a maior taxa de letalidade observada, com alto índice de vítimas fatais presas nas ferragens.',
            'modalidade': 'Radares Portáteis e Alertas Luminosos',
            'cor_badge': 'bg-blue-50 text-pmpb-blue border-blue-200'
        }
    ]

    context = {
        'active_tab': 'operacional',
        'ufs': ufs_disponiveis,
        'tipos_dia': tipos_dia,
        'perimetros': perimetros,
        'selected_uf': selected_uf,
        'selected_dia_tipo': selected_dia_tipo,
        'selected_perimetro': selected_perimetro,
        'total_acidentes_fmt': format_brazilian(total_acidentes),
        'total_mortos_fmt': format_brazilian(total_mortos),
        'total_feridos_fmt': format_brazilian(total_feridos),
        'taxa_letalidade_fmt': format_brazilian(taxa_letalidade, is_percentage=True, decimals=1),
        'pico_hora_label': pico_hora_label,
        'pico_hora_count': format_brazilian(pico_hora_count),
        'pico_dia_label': pico_dia_label,
        'pico_dia_count': format_brazilian(pico_dia_count),
        'pct_fds_fmt': format_brazilian(pct_fds, is_percentage=True, decimals=1),
        'pct_urbano_fmt': format_brazilian(pct_urbano, is_percentage=True, decimals=1),
        'chart_heatmap': chart_heatmap,
        'chart_turnos': chart_turnos,
        'chart_perimetro_hora': chart_perimetro_hora,
        'recomendacoes_taticas': recomendacoes_taticas,
    }
    return render(request, 'dashboard/operacional.html', context)


# ==============================================================================
# PÁGINA 6: FICHA TÉCNICA / RAIO-X POR MUNICÍPIO DA PARAÍBA (PMPB)
# ==============================================================================
def raio_x_municipio(request):
    """
    Página 6 — Ficha Técnica / Raio-X por Município da PB (/municipio-pb/).
    Gera um dossiê diagnóstico completo de segurança viária para qualquer município
    da Paraíba atendido pelas rodovias federais.
    """
    df = load_dataset()
    if df.empty:
        context = {
            'active_tab': 'municipio_pb',
            'municipios': [],
            'brs': ['Todas'],
            'selected_municipio': 'JOAO PESSOA',
            'selected_br': 'Todas',
            'muni_ranking_label': 'N/D',
            'muni_acidentes_fmt': '0',
            'muni_mortos_fmt': '0',
            'muni_feridos_fmt': '0',
            'muni_letalidade_fmt': '0,0%',
            'pct_do_estado_fmt': '0,0%',
            'br_principal_label': 'N/D',
            'br_principal_pct_fmt': '0,0%',
            'km_critico_label': 'N/D',
            'km_critico_count_fmt': '0',
            'chart_causas_muni': create_empty_figure("Causas Principais"),
            'chart_kms_muni': create_empty_figure("Quilômetros Críticos"),
            'chart_temporal_muni': create_empty_figure("Série Mensal"),
            'batalhao_pm': 'Comando de Policiamento Regional (CPR)',
            'diagnostico_tatico': 'Sem dados suficientes.',
            'top_ocorrencias_graves': [],
        }
        return render(request, 'dashboard/municipio_pb.html', context)

    # Filtrar exclusivamente municípios da Paraíba (PB)
    pb_df = df[df['uf'] == 'PB'].copy()
    total_pb_acidentes = len(pb_df)

    # Ranking geral de municípios da Paraíba por total de sinistros
    muni_ranking_series = pb_df['municipio'].value_counts()
    municipios_disponiveis = [
        {'id': m, 'nome': m.title(), 'total': c}
        for m, c in muni_ranking_series.items()
    ]

    selected_muni = request.GET.get('municipio', 'JOAO PESSOA').strip().upper()
    if selected_muni not in muni_ranking_series.index and len(muni_ranking_series) > 0:
        selected_muni = muni_ranking_series.index[0]

    # DataFrame do município selecionado
    muni_df = pb_df[pb_df['municipio'] == selected_muni].copy()

    # Rodovias BRs que cortam o município
    brs_raw = sorted([int(b) for b in muni_df['br'].unique() if b != 0 and b != '-'])
    brs_disponiveis = ['Todas'] + [f"BR-{b:03d}" for b in brs_raw]

    selected_br = request.GET.get('br', 'Todas').strip()
    muni_filtered = muni_df.copy()
    if selected_br != 'Todas':
        try:
            br_num = int(selected_br.replace('BR-', ''))
            muni_filtered = muni_filtered[muni_filtered['br'] == br_num]
        except ValueError:
            pass

    muni_acidentes = len(muni_filtered)
    muni_mortos = muni_filtered['mortos'].sum() if muni_acidentes > 0 else 0
    muni_feridos = muni_filtered['feridos'].sum() if muni_acidentes > 0 else 0
    muni_letalidade = (muni_mortos / muni_acidentes * 100) if muni_acidentes > 0 else 0.0
    pct_do_estado = (muni_acidentes / total_pb_acidentes * 100) if total_pb_acidentes > 0 else 0.0

    # Posição no Ranking Estadual
    if selected_muni in muni_ranking_series.index:
        pos_rank = list(muni_ranking_series.index).index(selected_muni) + 1
        muni_ranking_label = f"{pos_rank}º lugar ({pos_rank} de {len(muni_ranking_series)} na PB)"
    else:
        muni_ranking_label = "N/D"

    # Rodovia Principal no Município
    if muni_acidentes > 0:
        br_counts = muni_filtered['br'].value_counts()
        top_br_num = br_counts.index[0]
        br_principal_label = f"BR-{int(top_br_num):03d}" if top_br_num != 0 else "Estadual / Trecho Urbano"
        br_principal_pct = (br_counts.iloc[0] / muni_acidentes * 100)
    else:
        br_principal_label = "N/D"
        br_principal_pct = 0.0

    # KM Mais Crítico do Município
    if muni_acidentes > 0:
        km_counts = muni_filtered[muni_filtered['km_label'].isin(['Não Informado', 'nan', '']) == False]['km_label'].value_counts()
        if len(km_counts) > 0:
            top_km_val = km_counts.index[0]
            km_critico_label = f"KM {top_km_val}"
            km_critico_count = km_counts.iloc[0]
        else:
            km_critico_label = "N/D"
            km_critico_count = 0
    else:
        km_critico_label = "N/D"
        km_critico_count = 0

    # --------------------------------------------------------------------------
    # Gráfico 1: Top 7 Causas no Município
    # --------------------------------------------------------------------------
    if muni_acidentes > 0:
        causas_series = muni_filtered['causa_acidente'].value_counts().head(7).reset_index()
        causas_series.columns = ['causa', 'total']
        causas_series = causas_series.sort_values('total', ascending=True)

        fig_causas = px.bar(
            causas_series,
            x='total',
            y='causa',
            orientation='h',
            text='total',
            labels={'causa': 'Fator Determinante', 'total': 'Ocorrências'},
            color_discrete_sequence=[PMPB_RED],
            template='plotly_white'
        )
        fig_causas.update_traces(
            textposition='outside',
            hovertemplate="<b>%{y}</b><br>Ocorrências: %{x}<extra></extra>"
        )
        fig_causas.update_layout(
            title=dict(
                text=f"<b>Causas Determinantes Mais Frequentes — {selected_muni.title()}</b>",
                font=dict(size=14, color=PMPB_BLACK, family="Inter, sans-serif")
            ),
            margin=dict(l=20, r=40, t=50, b=20),
            height=320,
            font=dict(family="Inter, sans-serif", size=11),
            yaxis=dict(autorange="reversed")
        )
        chart_causas_muni = opy.plot(fig_causas, output_type='div', include_plotlyjs=False, config={'responsive': True, 'displayModeBar': False})
    else:
        chart_causas_muni = create_empty_figure("Causas Principais")

    # --------------------------------------------------------------------------
    # Gráfico 2: KMs Mais Críticos (Onde Alocar Viaturas)
    # --------------------------------------------------------------------------
    if muni_acidentes > 0:
        km_valid = muni_filtered[muni_filtered['km_label'].isin(['Não Informado', 'nan', '']) == False]
        if len(km_valid) > 0:
            top_kms = km_valid.groupby(['km_label', 'br']).agg(
                acidentes=('id', 'count'),
                mortos=('mortos', 'sum'),
                feridos=('feridos', 'sum')
            ).reset_index().sort_values('acidentes', ascending=False).head(7)

            top_kms['label'] = top_kms.apply(lambda r: f"BR-{int(r['br']):03d} • KM {r['km_label']}", axis=1)
            top_kms = top_kms.sort_values('acidentes', ascending=True)

            fig_kms = px.bar(
                top_kms,
                x='acidentes',
                y='label',
                orientation='h',
                text='acidentes',
                custom_data=['mortos', 'feridos'],
                labels={'label': 'Trecho Quilométrico', 'acidentes': 'Ocorrências'},
                color_discrete_sequence=[PMPB_BLACK],
                template='plotly_white'
            )
            fig_kms.update_traces(
                textposition='outside',
                hovertemplate="<b>%{y}</b><br>Acidentes: %{x}<br>Óbitos: %{customdata[0]}<br>Feridos: %{customdata[1]}<extra></extra>",
                marker_line_color=PMPB_GOLD,
                marker_line_width=1.5
            )
            fig_kms.update_layout(
                title=dict(
                    text="<b>Quilômetros (KMs) mais Perigosos no Município</b>",
                    font=dict(size=14, color=PMPB_BLACK, family="Inter, sans-serif")
                ),
                margin=dict(l=20, r=40, t=50, b=20),
                height=320,
                font=dict(family="Inter, sans-serif", size=11),
                yaxis=dict(autorange="reversed")
            )
            chart_kms_muni = opy.plot(fig_kms, output_type='div', include_plotlyjs=False, config={'responsive': True, 'displayModeBar': False})
        else:
            chart_kms_muni = create_empty_figure("Quilômetros Críticos")
    else:
        chart_kms_muni = create_empty_figure("Quilômetros Críticos")

    # --------------------------------------------------------------------------
    # Gráfico 3: Série Mensal no Município
    # --------------------------------------------------------------------------
    if muni_acidentes > 0 and 'data_inversa' in muni_filtered.columns:
        muni_filtered_dates = muni_filtered.dropna(subset=['data_inversa']).copy()
        if len(muni_filtered_dates) > 0:
            muni_filtered_dates['mes_ano'] = muni_filtered_dates['data_inversa'].dt.strftime('%m/%Y')
            muni_filtered_dates['mes_sort'] = muni_filtered_dates['data_inversa'].dt.to_period('M')
            mensal = muni_filtered_dates.groupby(['mes_sort', 'mes_ano']).size().reset_index(name='total')
            mensal = mensal.sort_values('mes_sort')

            fig_tempo = px.area(
                mensal,
                x='mes_ano',
                y='total',
                labels={'mes_ano': 'Mês', 'total': 'Ocorrências'},
                color_discrete_sequence=[PMPB_RED],
                template='plotly_white'
            )
            fig_tempo.update_traces(
                mode='lines+markers',
                marker=dict(size=6, color=PMPB_RED),
                line=dict(width=2.5, color=PMPB_RED),
                fillcolor='rgba(227, 6, 19, 0.12)',
                hovertemplate="Mês: <b>%{x}</b><br>Acidentes: %{y}<extra></extra>"
            )
            fig_tempo.update_layout(
                title=dict(
                    text="<b>Evolução Mensal de Sinistros no Município (2026)</b>",
                    font=dict(size=14, color=PMPB_BLACK, family="Inter, sans-serif")
                ),
                margin=dict(l=20, r=20, t=50, b=20),
                height=300,
                font=dict(family="Inter, sans-serif", size=11)
            )
            chart_temporal_muni = opy.plot(fig_tempo, output_type='div', include_plotlyjs=False, config={'responsive': True, 'displayModeBar': False})
        else:
            chart_temporal_muni = create_empty_figure("Série Mensal")
    else:
        chart_temporal_muni = create_empty_figure("Série Mensal")

    # --------------------------------------------------------------------------
    # Batalhões de Referência e Diretrizes Estratégicas PMPB
    # --------------------------------------------------------------------------
    batalhoes_map = {
        'JOAO PESSOA': ('1º BPM / 5º BPM / BPTran', 'Comando de Policiamento Regional Metropolitano (CPRM)'),
        'CABEDELO': ('6ª CIPM / BPTran', 'Comando de Policiamento Regional Metropolitano (CPRM)'),
        'BAYEUX': ('4ª CIPM', 'Comando de Policiamento Regional Metropolitano (CPRM)'),
        'SANTA RITA': ('7º BPM', 'Comando de Policiamento Regional Metropolitano (CPRM)'),
        'CAMPINA GRANDE': ('2º BPM / 10º BPM / BPTran', 'Comando de Policiamento Regional I (CPR-I)'),
        'QUEIMADAS': ('2ª CIPM', 'Comando de Policiamento Regional I (CPR-I)'),
        'PATOS': ('3º BPM', 'Comando de Policiamento Regional II (CPR-II)'),
        'SOUSA': ('14º BPM', 'Comando de Policiamento Regional II (CPR-II)'),
        'CAJAZEIRAS': ('6º BPM', 'Comando de Policiamento Regional II (CPR-II)'),
        'GUARABIRA': ('4º BPM', 'Comando de Policiamento Regional I (CPR-I)'),
        'MAMANGUAPE': ('2ª CIPM', 'Comando de Policiamento Regional Metropolitano (CPRM)'),
        'CONDE': ('1ª CIPM', 'Comando de Policiamento Regional Metropolitano (CPRM)'),
    }

    opm_info = batalhoes_map.get(
        selected_muni,
        ('Companhia Independente / Batalhão de Área', 'Comando de Policiamento Regional (CPR) / BPTran')
    )
    batalhao_pm = opm_info[0]
    cpr_pm = opm_info[1]

    # Lista das ocorrências mais graves no município para exibição tática
    top_ocorrencias_graves = []
    if muni_acidentes > 0:
        graves_df = muni_filtered.sort_values(by=['mortos', 'feridos_graves', 'pessoas'], ascending=False).head(5)
        for _, row in graves_df.iterrows():
            data_str = row['data_inversa'].strftime('%d/%m/%Y') if pd.notnull(row['data_inversa']) else 'N/D'
            br_label = f"BR-{int(row['br']):03d}" if row['br'] != 0 else 'N/D'
            km_val = row['km_label'] if row['km_label'] not in ['Não Informado', 'nan', ''] else 'S/KM'
            top_ocorrencias_graves.append({
                'data': data_str,
                'br_km': f"{br_label} • KM {km_val}",
                'tipo': row['tipo_acidente'].title(),
                'causa': row['causa_acidente'],
                'mortos': row['mortos'],
                'feridos': row['feridos'],
                'pessoas': row['pessoas'],
            })

    context = {
        'active_tab': 'municipio_pb',
        'municipios': municipios_disponiveis,
        'brs': brs_disponiveis,
        'selected_municipio': selected_muni,
        'selected_br': selected_br,
        'muni_ranking_label': muni_ranking_label,
        'muni_acidentes_fmt': format_brazilian(muni_acidentes),
        'muni_mortos_fmt': format_brazilian(muni_mortos),
        'muni_feridos_fmt': format_brazilian(muni_feridos),
        'muni_letalidade_fmt': format_brazilian(muni_letalidade, is_percentage=True, decimals=1),
        'pct_do_estado_fmt': format_brazilian(pct_do_estado, is_percentage=True, decimals=1),
        'br_principal_label': br_principal_label,
        'br_principal_pct_fmt': format_brazilian(br_principal_pct, is_percentage=True, decimals=1),
        'km_critico_label': km_critico_label,
        'km_critico_count_fmt': format_brazilian(km_critico_count),
        'chart_causas_muni': chart_causas_muni,
        'chart_kms_muni': chart_kms_muni,
        'chart_temporal_muni': chart_temporal_muni,
        'batalhao_pm': batalhao_pm,
        'cpr_pm': cpr_pm,
        'top_ocorrencias_graves': top_ocorrencias_graves,
    }
    return render(request, 'dashboard/municipio_pb.html', context)

