"""
Testes automáticos da física do simulador (rodar com 05_testes.bat ou `pytest`).
Cada teste corresponde a uma verificação descrita em docs/07_validacao.md.
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import simulador_pit as sp  # noqa: E402


def test_ponta_livre_chega_em_2L_sobre_c():
    """Sem solo, a reflexão da ponta chega em 2L/c (erro < 2 %)."""
    r = sp.checar_ponta_livre()
    assert r["erro_rel"] < 0.02


def test_ponta_livre_duplica_na_cabeca():
    """Onda refletida em ponta livre volta à cabeça livre com amplitude 2."""
    r = sp.checar_ponta_livre()
    assert abs(r["amplitude"] - 2.0) < 0.1


def test_sinal_das_reflexoes():
    """Redução de impedância → 1º lobo positivo; aumento (bulbo) → negativo."""
    for s in sp.checar_sinais():
        assert s["ok"], s


def test_convergencia_da_malha():
    """dz = 2 cm difere menos de 2 % da solução com dz = 1 cm."""
    e = sp.checar_convergencia()
    assert e[0.02] < 0.02


def test_reprodutibilidade_pela_semente():
    """A mesma semente gera exatamente a mesma amostra."""
    cfg = sp.asdict(sp.Config())
    a = sp.gerar_amostra((0, 42, "bulbo", cfg))
    b = sp.gerar_amostra((0, 42, "bulbo", cfg))
    assert np.array_equal(a[1], b[1])            # refletograma idêntico
    assert np.array_equal(a[2], b[2])            # sinal no tempo idêntico
    assert str(a[3]) == str(b[3])                # rótulos idênticos (str: NaN != NaN)


def test_coeficiente_reflexao_teorico():
    """R = (1 − r)/(1 + r) com r = Zd/Z0 de cada tipo de defeito."""
    r, R = sp.impedancia_defeito(dict(tipo="estriccao", sev=0.5))
    assert abs(r - 0.5) < 1e-12 and abs(R - 1 / 3) < 1e-12
    r, R = sp.impedancia_defeito(dict(tipo="trinca", sev=0.75))
    assert abs(r - 0.5) < 1e-12          # sqrt(1 − 0,75)
    r, R = sp.impedancia_defeito(dict(tipo="bulbo", sev=1.0))
    assert abs(R + 1 / 3) < 1e-12


def test_faixas_do_metodo_beta():
    """Faixas de Rausche e Goble (1979)."""
    assert sp.faixa_beta(1.0) == "uniforme"
    assert sp.faixa_beta(0.9) == "dano_leve"
    assert sp.faixa_beta(0.7) == "dano"
    assert sp.faixa_beta(0.5) == "ruptura"
    assert sp.faixa_beta(1.3) == "aumento"
