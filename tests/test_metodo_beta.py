"""
Testes do método β automático (metodo_beta.py) e da análise (analise_detectabilidade.py).
Ver docs/13_metodo_beta_e_detectabilidade.md.
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import simulador_pit as sp  # noqa: E402
import metodo_beta as mb  # noqa: E402

PARAM = (0.13, 3, 1.25)      # limiar, k da tendência, início da busca (calibração típica)


def _ler(d, solo="argila_rija"):
    est, s = sp.caso_base(solo_tipo=solo, amort_novak=0.2)
    refl, *_ = sp.simular(est, s, d, sp.Config(), np.random.default_rng(0), T_pulso=0.8e-3, ruido=False)
    return mb.ler_refletograma(refl, *PARAM), est


def test_integra_ideal_e_integra():
    p, _ = _ler(sp.INTEGRA)
    assert p["grupo"] == "integra" and p["beta"] == 1.0


def test_bulbo_ideal_aumento_com_beta_certo():
    """Bulbo +60 %: β real 1,6; o método deve achar 'aumento' e β próximo."""
    p, est = _ler(dict(tipo="bulbo", z0=6.0, comp=1.5, sev=0.6, transicao=0))
    assert p["grupo"] == "aumento"
    assert abs(p["beta"] - 1.6) < 0.15
    assert abs(p["zrel"] - 6.0 / est["L"]) < 0.05          # estima o TOPO do defeito


def test_estriccao_ideal_reducao_pelo_primeiro_lobo():
    """Estricção −40 %: o 1º lobo (topo) é positivo, mesmo com o lobo da base maior."""
    p, _ = _ler(dict(tipo="estriccao", z0=6.0, comp=1.5, sev=0.4, transicao=0))
    assert p["grupo"] == "reducao"
    assert abs(p["beta"] - 0.6) < 0.15


def test_formula_de_rausche_goble():
    """a = 2·R_v na cabeça livre → β = (1 − a/2)/(1 + a/2)."""
    z = mb.Z_REL
    x = np.exp(-((z - 0.05) / 0.02) ** 2)                    # impacto
    x = x + 0.5 * np.exp(-((z - 0.5) / 0.02) ** 2)           # reflexão positiva de 0,5
    x = x + 1.5 * np.exp(-((z - 1.05) / 0.02) ** 2)          # ponta
    p = mb.ler_refletograma(x, 0.1, 0, 1.25)
    assert p["grupo"] == "reducao"
    assert abs(p["beta"] - (1 - 0.25) / (1 + 0.25)) < 0.02


def test_remover_tendencia_preserva_reflexao_e_tira_rampa():
    z = np.linspace(0, 1, 400)
    w = 0.05
    rampa = 0.5 * z
    pulso = 0.3 * np.exp(-((z - 0.5) / 0.01) ** 2)
    r = mb.remover_tendencia(rampa + pulso, z, w, 3)
    assert abs(r[200]) > 0.2                                  # a reflexão fica
    assert abs(np.median(r[:150])) < 0.05                     # a rampa sai
