"""Copia as figuras geradas pelos scripts para figuras/ com a numeração do artigo."""
import os, shutil

AQUI = os.path.dirname(os.path.abspath(__file__))
MAPA = [
    ('figs/exemplos_classes.png', 'Fig01_exemplos_classes.png'),
    ('figs/processamento.png', 'Fig02_processamento.png'),
    ('figs/oficial_cnn_matriz_confusao.png', 'Fig03_cnn_matriz_confusao.png'),
    ('figs/oficial_analise_comparacao.png', 'Fig04_comparacao_metodos.png'),
    ('figs/oficial_analise_detectabilidade.png', 'Fig05_detectabilidade.png'),
    ('figs/oficial_analise_mapa_hl_R.png', 'Fig06_mapa_hl_R.png'),
    ('figs/oficial_beta_exemplos.png', 'Fig07_beta_exemplos.png'),
    ('figs/efeito_solo.png', 'Fig08_efeito_solo.png'),
    ('figs/curva_aprendizado.png', 'Fig09_curva_aprendizado.png'),
]

for src, nome in MAPA:
    s = os.path.join(AQUI, *src.split('/'))
    if os.path.exists(s):
        shutil.copy2(s, os.path.join(AQUI, 'figuras', nome))
        print('ok ', nome)
    else:
        print('falta', src)
