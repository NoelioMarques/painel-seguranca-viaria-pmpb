from django.test import TestCase, Client
from django.urls import reverse


class MultiPageDashboardTestCase(TestCase):
    def setUp(self):
        self.client = Client()

    def test_page_1_index_view(self):
        """Testa a Página 1 — Visão Geral (/) e seus componentes."""
        response = self.client.get(reverse('dashboard:index'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'dashboard/index.html')
        self.assertTemplateUsed(response, 'dashboard/base.html')

        content = response.content.decode('utf-8')
        self.assertIn('Painel Estratégico de Segurança Viária', content)
        self.assertIn('Total de Acidentes', content)
        self.assertIn('Total de Feridos', content)
        self.assertIn('Total de Óbitos', content)
        self.assertIn('Índice de Letalidade', content)
        self.assertIn('Resumo Executivo e Destaques Estratégicos', content)
        # Deve ter 2 gráficos Plotly
        self.assertEqual(content.count('class="plotly-graph-div"'), 2)

    def test_page_2_geografico_view(self):
        """Testa a Página 2 — Análise Geográfica e Rodovias (/geografico/)."""
        response = self.client.get(reverse('dashboard:geografico'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'dashboard/geografico.html')
        self.assertTemplateUsed(response, 'dashboard/base.html')

        content = response.content.decode('utf-8')
        self.assertIn('UF Mais Crítica', content)
        self.assertIn('Rodovia Mais Crítica', content)
        self.assertIn('Município Líder', content)
        self.assertIn('Top 15 Municípios e Trechos Rodoviários Críticos', content)
        # Deve ter 2 gráficos Plotly
        self.assertEqual(content.count('class="plotly-graph-div"'), 2)

    def test_page_2_geografico_filtered(self):
        """Testa filtros de UF e BR na Página 2."""
        response = self.client.get(reverse('dashboard:geografico'), {'uf': 'MG', 'br': 'BR-381'})
        self.assertEqual(response.status_code, 200)
        content = response.content.decode('utf-8')
        self.assertIn('MG', content)
        self.assertIn('BR-381', content)

    def test_page_3_fatores_view(self):
        """Testa a Página 3 — Causas, Clima e Gravidade (/fatores/)."""
        response = self.client.get(reverse('dashboard:fatores'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'dashboard/fatores.html')
        self.assertTemplateUsed(response, 'dashboard/base.html')

        content = response.content.decode('utf-8')
        self.assertIn('Média de Vítimas', content)
        self.assertIn('Acidentes Fatais', content)
        self.assertIn('Feridos Graves', content)
        self.assertIn('Top 10 Causas Principais de Acidentes', content)
        # Deve ter 3 gráficos Plotly
        self.assertEqual(content.count('class="plotly-graph-div"'), 3)

    def test_page_3_fatores_filtered(self):
        """Testa filtros de Fase do Dia e Clima na Página 3."""
        response = self.client.get(reverse('dashboard:fatores'), {'fase_dia': 'Pleno dia', 'condicao_metereologica': 'Chuva'})
        self.assertEqual(response.status_code, 200)
        content = response.content.decode('utf-8')
        self.assertIn('Pleno dia', content)
        self.assertIn('Chuva', content)

    def test_page_4_mapa_pb_view(self):
        """Testa a Página 4 — Mapa de Calor da Paraíba (/mapa-pb/)."""
        response = self.client.get(reverse('dashboard:mapa_pb'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'dashboard/mapa_pb.html')
        self.assertTemplateUsed(response, 'dashboard/base.html')

        content = response.content.decode('utf-8')
        self.assertIn('Mapa de Calor dos Acidentes — Paraíba (PB)', content)
        self.assertIn('Total de Acidentes na PB', content)
        self.assertIn('Total de Feridos na PB', content)
        self.assertIn('Total de Óbitos na PB', content)
        # Deve ter 1 gráfico/mapa Plotly
        self.assertEqual(content.count('class="plotly-graph-div"'), 1)

    def test_page_4_mapa_pb_filtered(self):
        """Testa filtros de BR, Gravidade e Município na Página 4."""
        response = self.client.get(reverse('dashboard:mapa_pb'), {'br': 'BR-230', 'gravidade': 'Com Óbitos', 'municipio': 'CAMPINA GRANDE'})
        self.assertEqual(response.status_code, 200)
        content = response.content.decode('utf-8')
        self.assertIn('CAMPINA GRANDE', content)
        self.assertEqual(content.count('class="plotly-graph-div"'), 1)

    def test_page_4_mapa_pb_empty_fallback(self):
        """Testa fallback elegante para filtro sem ocorrências sem quebrar a página."""
        response = self.client.get(reverse('dashboard:mapa_pb'), {'municipio': 'SOLEDADE', 'br': 'BR-101'})
        self.assertEqual(response.status_code, 200)
        content = response.content.decode('utf-8')
        self.assertIn('Nenhum acidente encontrado para os filtros selecionados na Paraíba', content)
        self.assertEqual(content.count('class="plotly-graph-div"'), 1)

    def test_navigation_bar_links(self):
        """Verifica se a barra de navegação contém os links corretos para as 6 páginas."""
        response = self.client.get(reverse('dashboard:index'))
        content = response.content.decode('utf-8')
        self.assertIn('href="/"', content)
        self.assertIn('href="/geografico/"', content)
        self.assertIn('href="/fatores/"', content)
        self.assertIn('href="/mapa-pb/"', content)
        self.assertIn('href="/operacional/"', content)
        self.assertIn('href="/municipio-pb/"', content)

    def test_page_5_operacional_view(self):
        """Testa a Página 5 — Planejamento Operacional & Escalas (/operacional/)."""
        response = self.client.get(reverse('dashboard:operacional'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'dashboard/operacional.html')
        self.assertTemplateUsed(response, 'dashboard/base.html')

        content = response.content.decode('utf-8')
        self.assertIn('Planejamento Operacional &amp; Gestão de Escalas', content)
        self.assertIn('Horário de Pico', content)
        self.assertIn('Dia Crítico', content)
        self.assertIn('Fim de Semana (Sex-Dom)', content)
        self.assertIn('Perímetro Urbano', content)
        self.assertIn('Diretrizes de Emprego Operacional — PMPB / BPTran', content)
        # Deve ter 3 gráficos Plotly (Heatmap, Turnos, Urbano vs Rural)
        self.assertEqual(content.count('class="plotly-graph-div"'), 3)

    def test_page_5_operacional_filtered(self):
        """Testa filtros de UF, tipo de dia e perímetro na Página 5."""
        response = self.client.get(reverse('dashboard:operacional'), {
            'uf': 'PB',
            'dia_tipo': 'Fim de Semana (Sex-Dom)',
            'perimetro': 'Urbano'
        })
        self.assertEqual(response.status_code, 200)
        content = response.content.decode('utf-8')
        self.assertIn('Paraíba (PB) — Foco PMPB', content)
        self.assertEqual(content.count('class="plotly-graph-div"'), 3)

    def test_page_6_municipio_pb_view(self):
        """Testa a Página 6 — Raio-X por Município da PB (/municipio-pb/)."""
        response = self.client.get(reverse('dashboard:municipio_pb'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'dashboard/municipio_pb.html')
        self.assertTemplateUsed(response, 'dashboard/base.html')

        content = response.content.decode('utf-8')
        self.assertIn('Dossiê Estratégico Municipal — Paraíba (PB)', content)
        self.assertIn('Sinistros Locais', content)
        self.assertIn('Severidade Local', content)
        self.assertIn('Rodovia Mais Demandada', content)
        self.assertIn('Ponto KM Mais Perigoso', content)
        self.assertIn('Ocorrências de Maior Gravidade em Joao Pessoa', content)
        # Deve ter 3 gráficos Plotly (Causas, KMs críticos, Série histórica)
        self.assertEqual(content.count('class="plotly-graph-div"'), 3)

    def test_page_6_municipio_pb_custom(self):
        """Testa seleção de outro município (Campina Grande) na Página 6."""
        response = self.client.get(reverse('dashboard:municipio_pb'), {'municipio': 'CAMPINA GRANDE'})
        self.assertEqual(response.status_code, 200)
        content = response.content.decode('utf-8')
        self.assertIn('Campina Grande', content)
        self.assertIn('BR-230', content)
        self.assertEqual(content.count('class="plotly-graph-div"'), 3)

