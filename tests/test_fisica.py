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


def test_split_por_estaca_sem_vazamento():
    """O plano divide por ESTACA: nenhum grupo em mais de um split, classes balanceadas."""
    cfg = sp.Config(seed=7)
    tarefas = sp.planejar(cfg, 500)
    assert len(tarefas) == 500
    assert len({t[0] for t in tarefas}) == 500            # grupos únicos
    from collections import Counter
    cont = Counter(t[2] for t in tarefas)
    assert set(cont.values()) == {100}                    # 100 por classe
    sp_ = Counter(t[4] for t in tarefas)
    assert sp_["teste"] == 50 and sp_["val"] == 50 and sp_["treino"] == 400


def test_sobol_dentro_das_faixas():
    """Vetores Sobol em [0,1) e parâmetros mapeados dentro das faixas da Config."""
    cfg = sp.Config(seed=3)
    for g, seed, classe, u, split in sp.planejar(cfg, 50):
        assert all(0.0 <= x < 1.0 for x in u)
        rng = np.random.default_rng(seed)
        est = sp.sortear_estaca(rng, cfg, u)
        assert cfg.L_min <= est["L"] <= cfg.L_max and 5 <= est["L"] / est["D"] <= cfg.LD_max
        d = sp.sortear_defeito(rng, cfg, classe, est["L"], u)
        if classe != "integra":
            assert cfg.z_min <= d["z0"] + d["comp"] / 2 <= cfg.z_max_rel * est["L"]


def test_realizacoes_mesma_fisica_ruido_diferente():
    """K ensaios da mesma estaca: rótulos físicos iguais, sinais diferentes."""
    cfg = sp.asdict(sp.Config(realizacoes=3))
    saida = sp.gerar_grupo((0, 99, "estriccao", None, cfg, "treino"))
    assert len(saida) == 3
    r0, r1 = saida[0][2], saida[1][2]
    for campo in ("L", "D", "c", "severidade", "z_topo_defeito", "perfil_solo"):
        assert r0[campo] == r1[campo]
    assert not np.array_equal(saida[0][0], saida[1][0])


def test_laco_compilado_igual_ao_numpy():
    """Versão compilada (numba) do laço no tempo = versão numpy de referência."""
    if sp._laco_rapido is None:
        return                                   # sem numba: nada a comparar
    est, solo = sp.caso_base()
    d = dict(tipo="bulbo", z0=5.0, comp=1.0, sev=0.5, transicao=0.1)
    mod = sp.montar_modelo(est, solo, d, sp.Config())
    n = 3000
    t = np.arange(n) * mod["dt"]
    F = np.where(t < 1e-3, np.sin(np.pi * t / 1e-3), 0.0)
    a = sp._laco_numpy(mod["k"], mod["m"], mod["ks"], mod["cs"], mod["dt"], F)
    b = sp._laco_rapido(mod["k"], mod["m"], mod["ks"], mod["cs"], mod["dt"], F)
    assert np.max(np.abs(a - b)) < 1e-9 * np.max(np.abs(a))
