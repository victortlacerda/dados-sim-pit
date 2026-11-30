#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
simulador_pit.py — Simulador do ensaio de integridade de baixa deformação (PIT)
================================================================================

O QUE ESTE PROGRAMA FAZ
-----------------------
Gera refletogramas sintéticos ROTULADOS de estacas (íntegras ou com defeito),
para treinar e avaliar classificadores automáticos de integridade.

Para cada amostra o programa:
  1. sorteia uma estaca (comprimento, diâmetro, concreto);
  2. sorteia um perfil de solo (uniforme ou em camadas, ponta em solo ou rocha);
  3. sorteia um defeito (tipo, profundidade, severidade, comprimento);
  4. resolve a equação da onda 1D na estaca, com o solo agindo no fuste e na ponta,
     para um golpe de martelo na cabeça;
  5. "passa" a velocidade da cabeça por um equipamento virtual (ruído, filtro,
     normalização, amplificação, conversão tempo → profundidade com erro de c e L);
  6. grava o refletograma, o sinal no tempo e TODOS os parâmetros usados (rótulos).

A teoria completa está em docs/ (um capítulo por assunto). Cada função abaixo
indica em qual capítulo o assunto é explicado.

CLASSES
-------
  0 integra | 1 estriccao | 2 bulbo | 3 trinca | 4 junta_fria

COMANDOS
--------
  python simulador_pit.py validar                       # checagens físicas
  python simulador_pit.py exemplos --saida figs         # figuras didáticas
  python simulador_pit.py gerar --n 20000 --saida banco_pit --nproc 8
  python simulador_pit.py baseline --banco banco_pit    # classificador de referência

DEPENDÊNCIAS
------------
  numpy (obrigatório); scipy (filtro passa-baixa); matplotlib (figuras);
  scikit-learn (baseline). Ver requirements.txt.

UNIDADES
--------
  SI em todo o código: m, s, kg, N, Pa. Exceções explícitas nos nomes:
  *_ms (milissegundos), *_db (decibéis), *_hz (hertz).
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import sys
import time
from dataclasses import dataclass, asdict

import numpy as np

# numba compila o laço no tempo (10x a 50x mais rápido). Opcional: sem ele, usa numpy.
try:
    from numba import njit
    _HAS_NUMBA = True
except Exception:  # pragma: no cover
    _HAS_NUMBA = False

try:
    from scipy.signal import butter, sosfiltfilt
    _HAS_SCIPY = True
except Exception:  # pragma: no cover - sem scipy o filtro é simplesmente pulado
    _HAS_SCIPY = False

AZUL = (21 / 255, 102 / 255, 209 / 255)   # cor de destaque das figuras

CLASSES = ["integra", "estriccao", "bulbo", "trinca", "junta_fria"]

# ---------------------------------------------------------------------------
# Tabelas de solo (docs/04_solo.md)
#   vs  : velocidade da onda de cisalhamento (m/s), faixa sorteada uniformemente
#   rho : massa específica (kg/m³), faixa sorteada uniformemente
#   nu  : coeficiente de Poisson (fixo por tipo)
# ---------------------------------------------------------------------------
SOLOS = {
    "argila_mole":    dict(vs=(70, 130),  rho=(1500, 1700), nu=0.48),
    "argila_rija":    dict(vs=(180, 320), rho=(1750, 1950), nu=0.45),
    "silte":          dict(vs=(130, 250), rho=(1650, 1850), nu=0.40),
    "areia_fofa":     dict(vs=(120, 200), rho=(1600, 1800), nu=0.33),
    "areia_compacta": dict(vs=(250, 420), rho=(1850, 2050), nu=0.30),
}
ROCHA = dict(vs=(900, 2500), rho=(2300, 2650), nu=0.25)

# Diâmetros comerciais sorteados (m)
DIAMETROS = [0.25, 0.30, 0.35, 0.40, 0.50, 0.60, 0.70, 0.80, 1.00, 1.20]


# ===========================================================================
# 1. CONFIGURAÇÃO — todas as faixas de sorteio ficam aqui (docs/06_banco_de_dados.md)
# ===========================================================================
@dataclass
class Config:
    # --- estaca ------------------------------------------------------------
    L_min: float = 6.0             # comprimento mínimo (m)
    L_max: float = 24.0            # comprimento máximo (m)
    LD_max: float = 45.0           # esbeltez máxima L/D (acima disso o PIT não "enxerga" a ponta)
    c_min: float = 3600.0          # velocidade de onda no concreto (m/s)
    c_max: float = 4300.0
    # --- defeito (docs/03_defeitos.md) ---------------------------------------
    z_min: float = 0.5             # profundidade mínima do defeito (m)
    z_max_rel: float = 0.92        # profundidade máxima do defeito (fração de L)
    estr_sev: tuple = (0.10, 0.60)   # estricção: redução de área (fração)
    estr_comp: tuple = (0.20, 2.00)  #            comprimento (m)
    bulbo_sev: tuple = (0.15, 1.00)  # bulbo: aumento de área (fração)
    bulbo_comp: tuple = (0.20, 2.00)
    trinca_sev: tuple = (0.30, 0.95) # trinca: fração da seção fissurada
    trinca_esp: tuple = (0.003, 0.03)  #        espessura efetiva (m), sorteio log-uniforme
    junta_sev: tuple = (0.20, 0.70)  # junta fria: redução do módulo E (fração)
    junta_esp: tuple = (0.05, 0.40)  #             espessura da zona contaminada (m)
    # --- solo (docs/04_solo.md) ---------------------------------------------
    p_estratificado: float = 0.6   # probabilidade de perfil em camadas
    n_camadas: tuple = (2, 4)      # nº de camadas quando estratificado
    p_rocha_ponta: float = 0.15    # probabilidade de ponta em rocha
    amort_novak: tuple = (0.15, 0.40)  # redutor do amortecedor de Novak (NÃO é o β de Rausche-Goble)
    kfac: float = 2.75             # mola do fuste por metro = kfac * G
    # --- ensaio e processamento (docs/05_processamento_sinal.md) ------------
    pulso_ms: tuple = (0.5, 1.5)   # duração do golpe (meio-seno)
    snr_db: tuple = (22.0, 45.0)   # relação sinal-ruído do ruído branco
    deriva_rel: tuple = (0.0, 0.03)     # amplitude da deriva de integração
    modo_cabeca_rel: tuple = (0.0, 0.08)  # amplitude da vibração da cabeça
    erro_c: float = 0.05           # desvio-padrão relativo da velocidade ASSUMIDA pelo operador
    erro_L: float = 0.02           # desvio-padrão relativo do comprimento DECLARADO
    ganho_var: float = 0.35        # variabilidade (lognormal) do ganho escolhido pelo operador
    ganho_max: float = 80.0        # ganho máximo permitido na ponta
    fc_hz: float = 4000.0          # frequência de corte do passa-baixa
    fs: float = 50000.0            # taxa de amostragem de saída (Hz)
    # --- discretização e formato de saída (docs/02_modelo_numerico.md) --------
    dz: float = 0.02               # tamanho do elemento (m)
    n_sub: int = 40                # subpontos por elemento para integrar defeitos finos
    n_z: int = 512                 # nº de pontos do refletograma
    z_rel_max: float = 1.30        # refletograma vai de z/L = 0 até 1,30
    t_janela_ms: float = 25.0      # duração do sinal no tempo gravado
    # --- banco de dados (docs/11_amostragem.md) ---------------------------------
    classes: tuple = tuple(CLASSES)
    pesos_classes: tuple | None = None   # None = classes balanceadas
    seed: int = 12345              # semente mestre (reprodutibilidade)
    amostragem: str = "sobol"      # "sobol" (quase-aleatório, recomendado) ou "aleatoria"
    realizacoes: int = 1           # nº de ensaios (ruído/operador diferentes) por estaca simulada
    frac_val: float = 0.10         # fração das ESTACAS para validação
    frac_teste: float = 0.10       # fração das ESTACAS para teste
    tam_parte: int = 2000          # estacas por arquivo parte_XXXX.npz
    float16: bool = False          # grava os sinais em float16 (metade do espaço)
    sem_tempo: bool = False        # não grava X_tempo (economiza ~70 % do espaço)
    perfil: str = "padrao"         # perfil de faixas (PERFIS), p.ex. conjuntos fora da distribuição


# Perfis: alterações nas faixas da Config para criar conjuntos de teste FORA da
# distribuição de treino (OOD). Servem para medir robustez (docs/11_amostragem.md).
PERFIS = {
    "padrao": {},
    "ood_ruido": dict(snr_db=(12.0, 22.0), modo_cabeca_rel=(0.08, 0.15),
                      deriva_rel=(0.03, 0.06), erro_c=0.08),
    "ood_geometria": dict(L_min=24.0, L_max=32.0, LD_max=60.0),
    "ood_solo": dict(amort_novak=(0.40, 0.60), p_rocha_ponta=0.40),
}


def config_do_perfil(perfil="padrao", **extra):
    """Config padrão + alterações do perfil + argumentos extras."""
    if perfil not in PERFIS:
        sys.exit(f"perfil desconhecido: {perfil}. Opções: {', '.join(PERFIS)}")
    kw = dict(PERFIS[perfil])
    kw.update(extra)
    return Config(perfil=perfil, **kw)


# ===========================================================================
# 2. SORTEIO DOS PARÂMETROS (docs/11_amostragem.md)
# ---------------------------------------------------------------------------
# Cada parâmetro contínuo importante pode vir de uma coordenada u ∈ [0, 1) de um
# plano de experimentos quase-aleatório (Sobol). Assim o espaço de parâmetros é
# coberto de forma muito mais uniforme do que com sorteio aleatório puro.
# Se u não for dado (None), o parâmetro é sorteado com o gerador rng.
#
# Dimensões do plano Sobol (DIM_SOBOL = 9):
#   0 L        1 D        2 c          3 posição do defeito   4 severidade
#   5 comprimento do defeito           6 duração do golpe     7 amort_novak
#   8 transição do defeito
# ===========================================================================
DIM_SOBOL = 9


def _u(rng, ab):
    """Sorteio uniforme no intervalo ab = (a, b)."""
    return float(rng.uniform(ab[0], ab[1]))


def _q(u, ab, rng=None, log=False):
    """
    Leva u ∈ [0, 1) para o intervalo ab = (a, b); com log=True, a escala é logarítmica.
    Se u for None, sorteia com rng (uniforme ou log-uniforme).
    """
    if u is None:
        u = float(rng.random())
    if log:
        return float(np.exp(np.log(ab[0]) + u * (np.log(ab[1]) - np.log(ab[0]))))
    return float(ab[0] + u * (ab[1] - ab[0]))


def _uk(u, k):
    """Coordenada k do vetor Sobol, ou None se não há plano."""
    return None if u is None else float(u[k])


def sortear_estaca(rng, cfg: Config, u=None):
    """
    Sorteia L, D e o concreto. E é obtido de c e rho:  E = rho * c².
    D é escolhido entre os diâmetros comerciais que dão 5 ≤ L/D ≤ LD_max.
    """
    L = _q(_uk(u, 0), (cfg.L_min, cfg.L_max), rng)
    validos = [D for D in DIAMETROS if 5 <= L / D <= cfg.LD_max] or [min(DIAMETROS)]
    uD = _uk(u, 1)
    D = float(validos[min(len(validos) - 1, int((uD if uD is not None else rng.random()) * len(validos)))])
    c = _q(_uk(u, 2), (cfg.c_min, cfg.c_max), rng)
    rho = _u(rng, (2350.0, 2450.0))
    return dict(L=L, D=D, c=c, rho=rho, E=rho * c * c)


def sortear_solo(rng, cfg: Config, L, u=None):
    """
    Sorteia o perfil de solo ao longo do fuste e o material da ponta.
    Retorna camadas [{tipo, z0, z1, vs, rho, nu}], ponta, tipo dominante
    (o de maior espessura somada) e amort_novak. Ver docs/04_solo.md.
    """
    tipos = list(SOLOS)
    if rng.random() < cfg.p_estratificado:
        nc = int(rng.integers(cfg.n_camadas[0], cfg.n_camadas[1] + 1))
        cortes = np.sort(rng.uniform(0.1 * L, 0.95 * L, nc - 1))
        limites = np.concatenate([[0.0], cortes, [L]])
    else:
        nc = 1
        limites = np.array([0.0, L])
    camadas = []
    for i in range(nc):
        t = str(rng.choice(tipos))
        p = SOLOS[t]
        camadas.append(dict(tipo=t, z0=float(limites[i]), z1=float(limites[i + 1]),
                            vs=_u(rng, p["vs"]), rho=_u(rng, p["rho"]), nu=p["nu"]))
    if rng.random() < cfg.p_rocha_ponta:
        ponta = dict(tipo="rocha", vs=_u(rng, ROCHA["vs"]), rho=_u(rng, ROCHA["rho"]),
                     nu=ROCHA["nu"])
    else:                                     # ponta no mesmo solo da última camada
        b = camadas[-1]
        ponta = dict(tipo=b["tipo"], vs=b["vs"], rho=b["rho"], nu=b["nu"])
    esp = {}
    for cm in camadas:
        esp[cm["tipo"]] = esp.get(cm["tipo"], 0.0) + cm["z1"] - cm["z0"]
    dominante = max(esp, key=esp.get)
    return dict(camadas=camadas, ponta=ponta, dominante=dominante,
                amort_novak=_q(_uk(u, 7), cfg.amort_novak, rng))


def sortear_defeito(rng, cfg: Config, classe, L, u=None):
    """
    Sorteia o defeito da classe pedida. Campos:
      z0        topo do defeito (m)
      comp      comprimento/espessura (m)
      sev       severidade (significado depende do tipo, ver docs/03_defeitos.md)
      transicao largura da transição cossenoidal nas bordas (m)
    O centro do defeito é uniforme entre z_min e z_max_rel*L.
    """
    if classe == "integra":
        return dict(tipo="integra", z0=np.nan, comp=0.0, sev=0.0, transicao=0.0)
    us, uc, ut = _uk(u, 4), _uk(u, 5), _uk(u, 8)
    if classe == "estriccao":
        sev, comp = _q(us, cfg.estr_sev, rng), _q(uc, cfg.estr_comp, rng)
        trans = _q(ut, (0.0, 0.35), rng) * comp
    elif classe == "bulbo":
        sev, comp = _q(us, cfg.bulbo_sev, rng), _q(uc, cfg.bulbo_comp, rng)
        trans = _q(ut, (0.0, 0.35), rng) * comp
    elif classe == "trinca":
        sev = _q(us, cfg.trinca_sev, rng)
        comp = _q(uc, cfg.trinca_esp, rng, log=True)  # log-uniforme: tantas de 3 mm quanto de 3 cm
        trans = 0.0
    elif classe == "junta_fria":
        sev, comp = _q(us, cfg.junta_sev, rng), _q(uc, cfg.junta_esp, rng)
        trans = _q(ut, (0.0, 0.3), rng) * comp
    else:
        raise ValueError(f"classe desconhecida: {classe}")
    zc_min = cfg.z_min + comp / 2
    zc_max = max(zc_min + 1e-3, cfg.z_max_rel * L - comp / 2)
    zc = _q(_uk(u, 3), (zc_min, zc_max), rng)
    return dict(tipo=classe, z0=zc - comp / 2, comp=comp, sev=sev, transicao=trans)


# ===========================================================================
# 3. PERFIL DA ESTACA COM DEFEITO (docs/03_defeitos.md)
# ===========================================================================
def _janela(z, z0, z1, tr):
    """
    Função de forma do defeito: vale 1 dentro de [z0, z1] e 0 fora,
    com transição cossenoidal de largura tr nas duas bordas.
    """
    w = ((z >= z0) & (z <= z1)).astype(float)
    if tr > 0:
        a = (z >= z0) & (z < z0 + tr)
        w[a] = 0.5 - 0.5 * np.cos(np.pi * (z[a] - z0) / tr)
        b = (z > z1 - tr) & (z <= z1)
        w[b] = np.minimum(w[b], 0.5 - 0.5 * np.cos(np.pi * (z1 - z[b]) / tr))
    return w


def fatores_defeito(z, d):
    """
    Multiplicadores fA (área), fE (módulo) e fR (densidade) ao longo de z.
    A propriedade real é  A(z) = A0·fA,  E(z) = E0·fE,  rho(z) = rho0·fR.

      estricção : fA = 1 − s·w
      bulbo     : fA = 1 + s·w
      trinca    : fA = 1 − s·w  (só a parte não fissurada resiste)
                  fR = 1/fA     (a MASSA não muda: o concreto continua lá)
      junta fria: fE = 1 − s·w,  fR = 1 − 0,08·s·w  (concreto contaminado)
    """
    fA = np.ones_like(z)
    fE = np.ones_like(z)
    fR = np.ones_like(z)
    t = d["tipo"]
    if t == "integra":
        return fA, fE, fR
    w = _janela(z, d["z0"], d["z0"] + d["comp"], d["transicao"])
    s = d["sev"]
    if t == "estriccao":
        fA = 1 - s * w
    elif t == "bulbo":
        fA = 1 + s * w
    elif t == "trinca":
        fA = 1 - s * w
        fR = 1 / np.maximum(fA, 1e-6)
    elif t == "junta_fria":
        fE = 1 - s * w
        fR = 1 - 0.08 * s * w
    return fA, fE, fR


def impedancia_defeito(d):
    """
    Razão de impedâncias Zd/Z0 dentro do defeito — é o β de Rausche e Goble (1979) —
    e o coeficiente de reflexão
    de VELOCIDADE para onda longa:  R = (Z0 − Zd)/(Z0 + Zd) = (1 − r)/(1 + r).
    Impedância:  Z = A·sqrt(E·rho)  ⇔  Z = sqrt(EA · m'), com m' = massa por metro.

      estricção : r = 1 − s
      bulbo     : r = 1 + s
      trinca    : r = sqrt(1 − s)            (EA cai, massa não)
      junta fria: r = sqrt((1 − s)(1 − 0,08 s))
    R > 0  → reflexão com o MESMO sinal do impacto (redução de impedância).
    R < 0  → reflexão invertida (aumento de impedância).
    Atenção: para defeitos curtos frente ao comprimento de onda (trinca!),
    a reflexão real é muito menor que R — ver comp_sobre_lambda.
    """
    t, s = d["tipo"], d["sev"]
    if t == "integra":
        r = 1.0
    elif t == "estriccao":
        r = 1 - s
    elif t == "bulbo":
        r = 1 + s
    elif t == "trinca":
        r = math.sqrt(1 - s)
    elif t == "junta_fria":
        r = math.sqrt((1 - s) * (1 - 0.08 * s))
    else:
        raise ValueError(t)
    return r, (1 - r) / (1 + r)


def faixa_beta(beta):
    """
    Faixa de integridade do método β (Rausche e Goble, 1979), β = Z_defeito/Z_topo:
      β = 1,0        → uniforme (íntegra)
      0,8 ≤ β < 1,0  → dano leve
      0,6 ≤ β < 0,8  → dano
      β < 0,6        → ruptura
    O método foi pensado para REDUÇÕES de impedância; β > 1 (bulbo) é marcado
    como "aumento". Tolerância de 1e-9 para a estaca íntegra.
    """
    if beta > 1 + 1e-9:
        return "aumento"
    if beta >= 1 - 1e-9:
        return "uniforme"
    if beta >= 0.8:
        return "dano_leve"
    if beta >= 0.6:
        return "dano"
    return "ruptura"


# ===========================================================================
# 4. MODELO NUMÉRICO (docs/02_modelo_numerico.md)
# ===========================================================================
def montar_modelo(est, solo, d, cfg: Config):
    """
    Monta a cadeia massa-mola equivalente à estaca + solo.

    Estaca: n elementos de comprimento dz, n+1 nós.
      rigidez do elemento  k_i = 1 / ∫ dz/(E·A)   (molas em série → defeitos finos corretos)
      massa do elemento    m_i = ∫ rho·A dz        (metade para cada nó)
    Solo no fuste, por metro (Novak, alta frequência):
      k' = kfac · G,      c' = amort_novak · 2π r · rho_s · Vs,      G = rho_s · Vs²
    Ponta (análogo de Lysmer):
      k_t = 4 G r / (1 − ν),   c_t = 3,4 r² rho_s Vs / (1 − ν)
    Passo de tempo pelo limite de Gershgorin para a maior frequência do sistema:
      ω_max² ≤ max_j 2·(k_{j−1} + k_j + ks_j)/m_j ,   dt = 0,9 · 2/ω_max
    """
    L, D = est["L"], est["D"]
    r = D / 2
    A0 = math.pi * D * D / 4
    n = max(60, int(math.ceil(L / cfg.dz)))
    dz = L / n
    ns = cfg.n_sub
    # subpontos dentro de cada elemento (matriz n × ns)
    zs = (np.arange(n)[:, None] + (np.arange(ns)[None, :] + 0.5) / ns) * dz
    fA, fE, fR = fatores_defeito(zs, d)
    EA = est["E"] * fE * A0 * fA
    k = 1.0 / (dz * np.mean(1.0 / EA, axis=1))              # molas em série
    m_el = dz * np.mean(est["rho"] * fR * A0 * fA, axis=1)  # massa integrada
    m = np.zeros(n + 1)
    m[:-1] += 0.5 * m_el
    m[1:] += 0.5 * m_el

    # solo no fuste: cada nó recebe o solo do seu comprimento tributário
    zn = np.arange(n + 1) * dz
    trib = np.full(n + 1, dz)
    trib[0] = trib[-1] = dz / 2
    kp = np.zeros(n + 1)
    cp = np.zeros(n + 1)
    for cm in solo["camadas"]:
        sel = (zn >= cm["z0"]) & (zn <= cm["z1"] + 1e-9)
        G = cm["rho"] * cm["vs"] ** 2
        kp[sel] = cfg.kfac * G
        cp[sel] = solo["amort_novak"] * 2 * math.pi * r * cm["rho"] * cm["vs"]
    ks = kp * trib
    cs = cp * trib
    C_fuste = float(cs.sum())            # amortecimento total do fuste (N·s/m)

    # ponta
    p = solo["ponta"]
    Gp = p["rho"] * p["vs"] ** 2
    ks[-1] += 4 * Gp * r / (1 - p["nu"])
    cs[-1] += 3.4 * r * r * p["rho"] * p["vs"] / (1 - p["nu"])

    # passo de tempo estável
    ksum = ks.copy()
    ksum[:-1] += k
    ksum[1:] += k
    wmax = math.sqrt(float(np.max(2 * ksum / m)))
    dt = 0.9 * 2.0 / wmax
    Z0 = est["E"] * A0 / est["c"]        # impedância da seção íntegra (N·s/m)
    return dict(n=n, dz=dz, k=k, m=m, ks=ks, cs=cs, dt=dt, Z0=Z0, C_fuste=C_fuste, A0=A0)


def _laco_numpy(k, m, ks, cs, dt, F):
    """Laço no tempo, versão numpy (referência; usada quando não há numba)."""
    nt = F.size
    u = np.zeros_like(m)
    v = np.zeros_like(m)
    inv_m = 1.0 / m
    den = 1.0 / (1.0 + dt * cs * inv_m)
    dtim = dt * inv_m
    rec = np.empty(nt)
    f = np.empty_like(m)
    for it in range(nt):
        s = k * (u[1:] - u[:-1])        # força normal em cada elemento (tração > 0)
        np.multiply(ks, u, out=f)
        np.negative(f, out=f)           # f = −ks·u
        f[:-1] += s                     # elemento abaixo puxa o nó para baixo
        f[1:] -= s                      # elemento acima puxa o nó para cima
        f[0] += F[it]                   # martelo na cabeça
        v = (v + dtim * f) * den
        u += dt * v
        rec[it] = v[0]
    return rec


def _laco_puro(k, m, ks, cs, dt, F):
    """
    Laço no tempo escrito elemento a elemento (mesmo esquema de _laco_numpy).
    É esta versão que o numba compila para código de máquina: sem criar arrays
    a cada passo, sem divisões e sem desvios dentro do laço interno.
    """
    nt = F.shape[0]
    nn = m.shape[0]
    ne = nn - 1
    dtim = dt / m                       # dt/m, pré-calculado
    den = 1.0 / (1.0 + dt * cs / m)     # fator do amortecedor semi-implícito
    u = np.zeros(nn)
    v = np.zeros(nn)
    f = np.zeros(nn)
    rec = np.empty(nt)
    for it in range(nt):
        for j in range(nn):             # solo
            f[j] = -ks[j] * u[j]
        for i in range(ne):             # elementos: força normal s (tração > 0)
            s = k[i] * (u[i + 1] - u[i])
            f[i] += s                   # puxa o nó de cima para baixo
            f[i + 1] -= s               # puxa o nó de baixo para cima
        f[0] += F[it]                   # martelo
        for j in range(nn):
            v[j] = (v[j] + dtim[j] * f[j]) * den[j]
            u[j] += dt * v[j]
        rec[it] = v[0]
    return rec


if _HAS_NUMBA:
    _laco_rapido = njit(cache=True)(_laco_puro)
else:  # pragma: no cover
    _laco_rapido = None


def integrar(mod, T_pulso, t_fim):
    """
    Integra no tempo o golpe meio-seno  F(t) = sin(π t / T)  para 0 ≤ t < T.
    Convenção: z e u positivos PARA BAIXO; força de compressão do martelo > 0.

    Equilíbrio do nó j:
      m_j·a_j = k_j (u_{j+1} − u_j) − k_{j−1}(u_j − u_{j−1}) − ks_j u_j − cs_j v_j + F(t)·[j=0]
    Esquema de Euler simplético, com o amortecedor tratado de forma semi-implícita
    (incondicionalmente estável para o termo viscoso):
      v ← (v + dt·f/m) / (1 + dt·cs/m);   u ← u + dt·v
    Todas as forças do passo usam o u ANTIGO (atualização de u depois de todos os v).
    Usa a versão compilada (numba) se disponível; senão, a versão numpy.
    Retorna o tempo e a velocidade do nó da cabeça (o que o acelerômetro mede, integrado).
    """
    k, m, ks, cs, dt = mod["k"], mod["m"], mod["ks"], mod["cs"], mod["dt"]
    nt = int(math.ceil(t_fim / dt)) + 1
    t = np.arange(nt) * dt
    F = np.where(t < T_pulso, np.sin(np.pi * t / T_pulso), 0.0)
    if _laco_rapido is not None:
        rec = _laco_rapido(k, m, ks, cs, dt, F)
    else:
        rec = _laco_numpy(k, m, ks, cs, dt, F)
    return t, rec


# ===========================================================================
# 5. EQUIPAMENTO VIRTUAL E OPERADOR (docs/05_processamento_sinal.md)
# ===========================================================================
def passa_baixa(x, fs, fc):
    """Butterworth de 4ª ordem, fase zero (filtfilt). Sem scipy, devolve x."""
    if not _HAS_SCIPY or fc <= 0 or fc >= fs / 2:
        return x
    sos = butter(4, fc, btype="low", fs=fs, output="sos")
    return sosfiltfilt(sos, x)


def processar(t_sim, v_sim, est, mod, cfg: Config, rng, T_pulso, ruido=True):
    """
    Transforma a velocidade "verdadeira" da cabeça no que o ensaio mostra.
    Etapas (na ordem):
      1. reamostragem para fs;               2. normalização pelo pico do impacto;
      3. ruído branco (SNR sorteada);        4. deriva de integração (polinômio suave);
      5. modo de vibração da cabeça;         6. passa-baixa e renormalização;
      7. c assumido e L declarado com erro;  8. ganho exponencial (congelado após a ponta);
      9. eixo tempo → z/L_declarado:  z = c_assumida · t / 2.
    Com ruido=False as etapas 3–5 e os erros de c, L e ganho são desligados.
    Retorna: refletograma (n_z), sinal no tempo (janela fixa), info e (t, v, v_amplificado).
    """
    fs = cfg.fs
    t_fim = t_sim[-1]
    t = np.arange(0.0, t_fim, 1 / fs)
    v = np.interp(t, t_sim, v_sim)
    pico = np.max(np.abs(v[t < 2 * T_pulso])) + 1e-30
    v = v / pico

    info = dict(snr_db=np.inf, deriva=0.0, modo_cabeca=0.0)
    if ruido:
        snr = _u(rng, cfg.snr_db)
        v = v + rng.normal(0, 10 ** (-snr / 20), v.size)
        der = _u(rng, cfg.deriva_rel)
        tt = t / t_fim
        a1, a2 = rng.normal(0, 1, 2)
        v = v + der * (a1 * tt + a2 * tt * tt)
        amc = _u(rng, cfg.modo_cabeca_rel)
        fh = _u(rng, (0.5, 0.9)) * est["c"] / (math.pi * est["D"])   # ordem de grandeza c/(πD)
        tau = _u(rng, (0.5, 2.0)) * 1e-3
        v = v + amc * np.exp(-t / tau) * np.sin(2 * np.pi * fh * t + rng.uniform(0, 2 * np.pi))
        info.update(snr_db=snr, deriva=der, modo_cabeca=amc)
    v = passa_baixa(v, fs, cfg.fc_hz)
    v = v / (np.max(np.abs(v[t < 2 * T_pulso])) + 1e-30)

    # o que o operador ACHA que vale (em campo c e L nunca são exatos)
    c_ass = est["c"] * (1 + (rng.normal(0, cfg.erro_c) if ruido else 0.0))
    L_dec = est["L"] * (1 + (rng.normal(0, cfg.erro_L) if ruido else 0.0))
    t_ponta = 2 * L_dec / c_ass
    # ganho automático: compensa o amortecimento esperado ida-e-volta exp(−C_fuste/Z0)
    G = math.exp(mod["C_fuste"] / mod["Z0"])
    if ruido:
        G *= math.exp(rng.normal(0, cfg.ganho_var))
    G = float(np.clip(G, 1.0, cfg.ganho_max))
    t0 = T_pulso                       # o ganho começa depois do impacto
    ganho = np.exp(np.log(G) * np.clip((t - t0) / (t_ponta - t0), 0, 1))  # congela após a ponta
    va = v * ganho

    z_rel = np.linspace(0, cfg.z_rel_max, cfg.n_z)
    t_de_z = 2 * z_rel * L_dec / c_ass
    refl = np.nan_to_num(np.interp(t_de_z, t, va, right=np.nan), nan=0.0)

    nt_fix = int(round(cfg.t_janela_ms * 1e-3 * fs))
    sinal = np.zeros(nt_fix)
    nn = min(nt_fix, v.size)
    sinal[:nn] = v[:nn]
    info.update(c_assumida=c_ass, L_declarado=L_dec, ganho=G)
    return refl.astype(np.float32), sinal.astype(np.float32), info, (t, v, va)


# ===========================================================================
# 6. UMA ESTACA (GRUPO) COMPLETA
# ===========================================================================
def simular(est, solo, d, cfg: Config, rng, T_pulso=None, ruido=True):
    """Modelo + integração + processamento para uma estaca/solo/defeito dados."""
    if T_pulso is None:
        T_pulso = _u(rng, cfg.pulso_ms) * 1e-3
    mod, t_sim, v_sim = simular_fisica(est, solo, d, cfg, T_pulso)
    refl, sinal, info, bruto = processar(t_sim, v_sim, est, mod, cfg, rng, T_pulso, ruido)
    return refl, sinal, info, bruto, mod, T_pulso


def simular_fisica(est, solo, d, cfg: Config, T_pulso):
    """Só a parte cara: monta o modelo e integra a equação da onda."""
    mod = montar_modelo(est, solo, d, cfg)
    # simula o suficiente para cobrir a janela fixa e z/L = z_rel_max mesmo com erro de c
    t_fim = max(cfg.t_janela_ms * 1e-3,
                1.1 * 2 * cfg.z_rel_max * est["L"] / (est["c"] * (1 - 3 * cfg.erro_c)))
    t_sim, v_sim = integrar(mod, T_pulso, t_fim)
    return mod, t_sim, v_sim


def gerar_grupo(args):
    """
    Gera UMA estaca simulada (um "grupo") e K realizações do ensaio sobre ela.

    A física (a parte cara, ~50 ms) é resolvida uma vez só. Cada realização
    repete apenas o equipamento e o operador virtuais (ruído, deriva, modo de
    cabeça, c assumido, L declarado, ganho), como várias batidas na mesma estaca
    em campo. Todas as realizações recebem o mesmo `grupo` e o mesmo `split`,
    para que nunca haja a mesma estaca no treino e no teste (vazamento).

    args = (grupo, seed, classe, u, cfg_dict, split)
      u : vetor Sobol (DIM_SOBOL) ou None
    Retorna lista de (refletograma, sinal, rótulos), uma por realização.
    """
    grupo, seed, classe, u, cfg_dict, split = args
    cfg = Config(**cfg_dict)
    rng = np.random.default_rng([seed, 0])            # fluxo da física
    est = sortear_estaca(rng, cfg, u)
    solo = sortear_solo(rng, cfg, est["L"], u)
    d = sortear_defeito(rng, cfg, classe, est["L"], u)
    T = _q(_uk(u, 6), cfg.pulso_ms, rng) * 1e-3
    mod, t_sim, v_sim = simular_fisica(est, solo, d, cfg, T)
    r, R = impedancia_defeito(d)
    lam = est["c"] * T                                   # comprimento de onda do pulso (m)
    tem = classe != "integra"
    zc = d["z0"] + d["comp"] / 2 if tem else np.nan
    base = dict(
        grupo=grupo, split=split, seed=seed, classe=classe, classe_id=CLASSES.index(classe),
        z_topo_defeito=d["z0"], z_centro_defeito=zc,
        z_rel_defeito=zc / est["L"] if tem else np.nan,
        comprimento_defeito=d["comp"], severidade=d["sev"], transicao=d["transicao"],
        beta_RG=r, faixa_beta_RG=faixa_beta(r), R_teorico=R, comp_sobre_lambda=d["comp"] / lam,
        L=est["L"], D=est["D"], L_D=est["L"] / est["D"], c=est["c"], E=est["E"],
        rho=est["rho"], Z0=mod["Z0"],
        pulso_ms=T * 1e3, lambda_m=lam,
        solo_dominante=solo["dominante"], n_camadas=len(solo["camadas"]),
        perfil_solo="|".join(f'{c["tipo"]}:{c["z0"]:.1f}-{c["z1"]:.1f}:{c["vs"]:.0f}'
                              for c in solo["camadas"]),
        ponta=solo["ponta"]["tipo"], vs_ponta=solo["ponta"]["vs"], amort_novak=solo["amort_novak"],
        C_fuste_Z0=mod["C_fuste"] / mod["Z0"], perfil=cfg.perfil,
    )
    saida = []
    for k in range(cfg.realizacoes):
        rk = np.random.default_rng([seed, 1, k])          # fluxo do ensaio k
        refl, sinal, info, _ = processar(t_sim, v_sim, est, mod, cfg, rk, T, ruido=True)
        rot = dict(id=-1, realizacao=k, **base)
        rot.update(snr_db=info["snr_db"], deriva=info["deriva"], modo_cabeca=info["modo_cabeca"],
                   c_assumida=info["c_assumida"], L_declarado=info["L_declarado"],
                   ganho=info["ganho"])
        saida.append((refl, sinal, rot))
    return saida


def gerar_amostra(args):
    """Compatibilidade: (idx, seed, classe, cfg_dict) → (idx, refl, sinal, rot) da 1ª realização."""
    idx, seed, classe, cfg_dict = args
    refl, sinal, rot = gerar_grupo((idx, seed, classe, None, cfg_dict, "treino"))[0]
    rot["id"] = idx
    return idx, refl, sinal, rot


# ===========================================================================
# 7. COMANDOS
# ===========================================================================
def planejar(cfg: Config, n):
    """
    Monta a lista de tarefas (uma por estaca): classe, semente, vetor Sobol e split.
      - classes balanceadas (ou com pesos_classes);
      - plano Sobol embaralhado SEPARADO por classe (cobertura uniforme em cada classe);
      - split treino/val/teste sorteado por estaca, estratificado por classe.
    """
    rng = np.random.default_rng(cfg.seed)
    nc = len(cfg.classes)
    if cfg.pesos_classes is None:
        contagem = [n // nc + (1 if i < n % nc else 0) for i in range(nc)]
    else:
        p = np.array(cfg.pesos_classes, float)
        contagem = list(np.bincount(rng.choice(nc, n, p=p / p.sum()), minlength=nc))
    tarefas = []
    for ic, (classe, m) in enumerate(zip(cfg.classes, contagem)):
        if m == 0:
            continue
        if cfg.amostragem == "sobol":
            import warnings
            from scipy.stats import qmc
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")    # aviso de n não potência de 2 (inofensivo)
                U = qmc.Sobol(d=DIM_SOBOL, scramble=True, seed=cfg.seed * 31 + ic).random(m)
        else:
            U = [None] * m
        ordem = rng.permutation(m)
        n_te = int(round(cfg.frac_teste * m))
        n_va = int(round(cfg.frac_val * m))
        split = np.array(["treino"] * m, dtype=object)
        split[ordem[:n_te]] = "teste"
        split[ordem[n_te:n_te + n_va]] = "val"
        sementes = rng.integers(0, 2**63 - 1, m, dtype=np.int64)
        for j in range(m):
            u = None if U[j] is None else [float(x) for x in U[j]]
            tarefas.append([classe, int(sementes[j]), u, str(split[j])])
    rng.shuffle(tarefas)                       # mistura as classes ao longo das partes
    return [(g, t[1], t[0], t[2], t[3]) for g, t in enumerate(tarefas)]


def cmd_gerar(a):
    """
    Gera o banco em partes (docs/06 e docs/11). Pode ser interrompido e retomado:
    rodar de novo o MESMO comando pula as partes já prontas.
    """
    cfg = config_do_perfil(a.perfil, seed=a.seed, dz=a.dz, amostragem=a.amostragem,
                           realizacoes=a.realizacoes, tam_parte=a.tam_parte,
                           float16=a.float16, sem_tempo=a.sem_tempo)
    if a.classes:
        cfg.classes = tuple(a.classes.split(","))
    for c in cfg.classes:
        if c not in CLASSES:
            sys.exit(f"classe desconhecida: {c}")
    cfg_dict = asdict(cfg)
    cfg_dict["n_estacas"] = a.n
    pasta_partes = os.path.join(a.saida, "partes")
    os.makedirs(pasta_partes, exist_ok=True)
    arq_cfg = os.path.join(a.saida, "config.json")
    if os.path.exists(arq_cfg):
        with open(arq_cfg, encoding="utf-8") as fh:
            antigo = json.load(fh)
        if json.loads(json.dumps(cfg_dict)) != antigo:
            sys.exit(f"[ERRO] {a.saida} já tem um banco com OUTRA configuração. "
                     "Use outra pasta ou apague a existente.")
        print("Banco existente com a mesma configuração: retomando (partes prontas serão puladas).")
    with open(arq_cfg, "w", encoding="utf-8") as fh:
        json.dump(cfg_dict, fh, indent=2, ensure_ascii=False)
    cfg_dict.pop("n_estacas")

    tarefas = planejar(cfg, a.n)
    tp = cfg.tam_parte
    n_partes = int(math.ceil(a.n / tp))
    dtype = np.float16 if cfg.float16 else np.float32
    K = cfg.realizacoes
    print(f"{a.n} estacas x {K} realizações = {a.n * K} sinais | {n_partes} partes | "
          f"{a.nproc} processos | amostragem {cfg.amostragem} | perfil {cfg.perfil}")
    print("laço no tempo:", "numba (compilado)" if _HAS_NUMBA else
          "numpy (instale numba para ~8x mais velocidade)")
    t0 = time.time()
    feitas = 0
    feitas_antes = None
    pool = None
    if a.nproc > 1:
        from multiprocessing import Pool
        pool = Pool(a.nproc)
    try:
        for j in range(n_partes):
            arq_npz = os.path.join(pasta_partes, f"parte_{j:04d}.npz")
            arq_csv = os.path.join(pasta_partes, f"rotulos_{j:04d}.csv")
            lote = tarefas[j * tp:(j + 1) * tp]
            if os.path.exists(arq_npz) and os.path.exists(arq_csv):
                feitas += len(lote)
                continue
            if feitas_antes is None:
                feitas_antes = feitas          # estacas já prontas ao retomar (não contam no ritmo)
            args = [(g, sd, cl, u, cfg_dict, sp_) for (g, sd, cl, u, sp_) in lote]
            res = pool.map(gerar_grupo, args, chunksize=4) if pool else list(map(gerar_grupo, args))
            itens = [x for grupo in res for x in grupo]
            for i, (_, _, rot) in enumerate(itens):
                rot["id"] = lote[0][0] * K + i            # id global = posição no banco
            X_refl = np.stack([x[0] for x in itens]).astype(dtype)
            dados = dict(X_refl=X_refl, y=np.array([x[2]["classe_id"] for x in itens], np.int64),
                         id=np.array([x[2]["id"] for x in itens], np.int64))
            if not cfg.sem_tempo:
                dados["X_tempo"] = np.stack([x[1] for x in itens]).astype(dtype)
            tmp = arq_npz + ".tmp.npz"
            np.savez_compressed(tmp, **dados)
            with open(arq_csv + ".tmp", "w", newline="", encoding="utf-8") as fh:
                w = csv.DictWriter(fh, fieldnames=list(itens[0][2].keys()))
                w.writeheader()
                w.writerows([x[2] for x in itens])
            os.replace(arq_csv + ".tmp", arq_csv)        # grava "atômico": nunca fica parte pela metade
            os.replace(tmp, arq_npz)
            feitas += len(lote)
            el = time.time() - t0
            novas = feitas - feitas_antes
            resta = el / max(novas, 1) * (a.n - feitas)
            print(f"  parte {j + 1}/{n_partes}  ({feitas}/{a.n} estacas, {el / 60:.1f} min, "
                  f"faltam ~{resta / 60:.1f} min)", flush=True)
    finally:
        if pool:
            pool.close()
            pool.join()
    # índice: rótulos de todas as partes num CSV só, e eixos
    with open(os.path.join(a.saida, "rotulos.csv"), "w", newline="", encoding="utf-8") as fo:
        escritor = None
        for j in range(n_partes):
            with open(os.path.join(pasta_partes, f"rotulos_{j:04d}.csv"), encoding="utf-8") as fh:
                for linha in csv.DictReader(fh):
                    if escritor is None:
                        escritor = csv.DictWriter(fo, fieldnames=list(linha.keys()))
                        escritor.writeheader()
                    escritor.writerow(linha)
    nt_fix = int(round(cfg.t_janela_ms * 1e-3 * cfg.fs))
    np.savez(os.path.join(a.saida, "eixos.npz"),
             z_rel=np.linspace(0, cfg.z_rel_max, cfg.n_z).astype(np.float32),
             t=(np.arange(nt_fix) / cfg.fs).astype(np.float32), classes=np.array(CLASSES))
    print(f"[OK] {a.n * K} sinais em {time.time() - t0:.0f} s -> {a.saida}")


COLUNAS_BASICAS = ("id", "grupo", "realizacao", "split", "classe", "severidade", "perfil")


def carregar_banco(pasta, tempo=False, split=None, colunas=COLUNAS_BASICAS):
    """
    Lê um banco gerado por `gerar` (todas as partes).
      tempo   : também carrega X_tempo
      split   : "treino", "val", "teste" ou None (tudo)
      colunas : colunas do rotulos.csv a manter (None = todas). Ler só as
                necessárias economiza muita memória em bancos de 10⁵ linhas;
                para análises completas, prefira pandas.read_csv.
    Retorna dict com X_refl, y, rot (lista de dicts) e, se pedido, X_tempo.
    Também lê o formato antigo (um único sinais.npz).
    """
    with open(os.path.join(pasta, "rotulos.csv"), encoding="utf-8") as fh:
        leitor = csv.reader(fh)
        cab = next(leitor)
        sel = [i for i, c in enumerate(cab) if colunas is None or c in colunas]
        nomes = [cab[i] for i in sel]
        i_split = cab.index("split") if "split" in cab else None
        # filtra o split DURANTE a leitura: só as linhas pedidas ficam na memória
        rot, mascara = [], []
        for lin in leitor:
            ok = split is None or (lin[i_split] if i_split is not None else "treino") == split
            mascara.append(ok)
            if ok:
                rot.append(dict(zip(nomes, (lin[i] for i in sel))))
    m = None if split is None else np.array(mascara, dtype=bool)   # máscara para os sinais
    antigo = os.path.join(pasta, "sinais.npz")
    if os.path.exists(antigo):
        d = np.load(antigo)
        X, y = d["X_refl"], d["y"]
        Xt = d["X_tempo"] if tempo else None
        if m is not None:
            X, y = X[m], y[m]
            Xt = Xt[m] if Xt is not None else None
    else:
        # lê parte por parte e já descarta as linhas de outros splits:
        # o pico de memória fica no tamanho do split pedido, não do banco inteiro
        Xs, ys, Xts = [], [], []
        j, ini = 0, 0
        while os.path.exists(os.path.join(pasta, "partes", f"parte_{j:04d}.npz")):
            d = np.load(os.path.join(pasta, "partes", f"parte_{j:04d}.npz"))
            yj = d["y"]
            mj = slice(None) if m is None else m[ini:ini + len(yj)]
            Xs.append(d["X_refl"][mj].astype(np.float32)); ys.append(yj[mj])
            if tempo:
                Xts.append(d["X_tempo"][mj].astype(np.float32))
            ini += len(yj)
            j += 1
        X = np.concatenate(Xs) if Xs else np.zeros((0, 512), np.float32)
        y = np.concatenate(ys) if ys else np.zeros(0, np.int64)
        del Xs
        Xt = np.concatenate(Xts) if tempo and Xts else None
    out = dict(X_refl=X, y=y, rot=rot)
    if Xt is not None:
        out["X_tempo"] = Xt
    return out


def caso_base(L=15.0, D=0.5, c=4000.0, solo_tipo="argila_rija", amort_novak=0.25):
    """Estaca e solo fixos (valores médios da tabela) para figuras e testes."""
    rho = 2400.0
    est = dict(L=L, D=D, c=c, rho=rho, E=rho * c * c)
    p = SOLOS[solo_tipo]
    vs, rs = float(np.mean(p["vs"])), float(np.mean(p["rho"]))
    cam = [dict(tipo=solo_tipo, z0=0.0, z1=L, vs=vs, rho=rs, nu=p["nu"])]
    solo = dict(camadas=cam, ponta=dict(tipo=solo_tipo, vs=vs, rho=rs, nu=p["nu"]),
                dominante=solo_tipo, amort_novak=amort_novak)
    return est, solo


INTEGRA = dict(tipo="integra", z0=np.nan, comp=0, sev=0, transicao=0)


def cmd_exemplos(a):
    """Figuras didáticas usadas na documentação (docs/03 e docs/04)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    os.makedirs(a.saida, exist_ok=True)
    cfg = Config()
    est, solo = caso_base()
    L = est["L"]
    zz = np.linspace(0, cfg.z_rel_max, cfg.n_z) * L
    defs = [
        INTEGRA,
        dict(tipo="estriccao", z0=6.0, comp=1.0, sev=0.4, transicao=0.1),
        dict(tipo="bulbo", z0=6.0, comp=1.0, sev=0.6, transicao=0.1),
        dict(tipo="trinca", z0=6.0, comp=0.02, sev=0.85, transicao=0),
        dict(tipo="junta_fria", z0=6.0, comp=0.25, sev=0.55, transicao=0.03),
    ]
    # 1) uma estaca por classe, sem e com ruído
    fig, ax = plt.subplots(len(defs), 1, figsize=(9, 11), sharex=True)
    for i, d in enumerate(defs):
        for ruido, cor, lw in [(False, "0.6", 2.2), (True, AZUL, 1.0)]:
            refl, *_ = simular(est, solo, d, cfg, np.random.default_rng(7 + i), T_pulso=1e-3, ruido=ruido)
            ax[i].plot(zz, refl, color=cor, lw=lw, label="com ruído e erros de campo" if ruido else "ideal")
        if d["tipo"] != "integra":
            ax[i].axvspan(d["z0"], d["z0"] + max(d["comp"], 0.05), color="orange", alpha=0.3)
            tit = f'{d["tipo"]}  (topo a {d["z0"]} m, comprimento {d["comp"]} m, severidade {d["sev"]})'
        else:
            tit = "integra"
        ax[i].axvline(L, color="k", ls="--", lw=0.8)
        ax[i].axhline(0, color="k", lw=0.5)
        ax[i].set_ylabel("v (norm.)")
        ax[i].set_title(tit, fontsize=10, loc="left")
        ax[i].set_ylim(-1.5, 1.5)
    ax[0].legend(fontsize=8, loc="lower left")
    ax[-1].set_xlabel("profundidade (m)  — L = 15 m (tracejado), D = 0,5 m, argila rija, pulso 1 ms")
    fig.tight_layout()
    fig.savefig(os.path.join(a.saida, "exemplos_classes.png"), dpi=130)
    plt.close(fig)

    # 2) varredura de severidade (estricção) e de profundidade (bulbo)
    fig, ax = plt.subplots(1, 2, figsize=(12, 4.2))
    cmap = plt.get_cmap("Blues")
    for j, s in enumerate([0.1, 0.25, 0.4, 0.55, 0.7]):
        d = dict(tipo="estriccao", z0=6.0, comp=1.0, sev=s, transicao=0.1)
        refl, *_ = simular(est, solo, d, cfg, np.random.default_rng(0), T_pulso=1e-3, ruido=False)
        ax[0].plot(zz, refl, color=cmap(0.35 + 0.13 * j), label=f"redução de área {int(s*100)} %")
    ax[0].set_title("Estricção com topo a 6 m — efeito da severidade", loc="left")
    for j, z0 in enumerate([2, 5, 8, 11]):
        d = dict(tipo="bulbo", z0=z0, comp=1.0, sev=0.6, transicao=0.1)
        refl, *_ = simular(est, solo, d, cfg, np.random.default_rng(0), T_pulso=1e-3, ruido=False)
        ax[1].plot(zz, refl, color=cmap(0.4 + 0.18 * j), label=f"topo a {z0} m")
    ax[1].set_title("Bulbo +60 % de área — efeito da profundidade", loc="left")
    for x in ax:
        x.axvline(L, color="k", ls="--", lw=0.8); x.axhline(0, color="k", lw=0.5)
        x.set_xlabel("profundidade (m)"); x.legend(fontsize=8); x.set_ylim(-1.5, 1.5)
    fig.tight_layout()
    fig.savefig(os.path.join(a.saida, "varreduras.png"), dpi=130)
    plt.close(fig)

    # 3) efeito do solo na estaca íntegra, sem amplificação
    fig, ax = plt.subplots(figsize=(9, 4))
    for j, st in enumerate(SOLOS):
        e2, s2 = caso_base(solo_tipo=st)
        _, _, _, (t, v, _), mod, _ = simular(e2, s2, INTEGRA, cfg, np.random.default_rng(0),
                                             T_pulso=1e-3, ruido=False)
        ax.plot(t * e2["c"] / 2, v, color=cmap(0.3 + 0.15 * j),
                label=f"{st}  (C_fuste/Z0 = {mod['C_fuste']/mod['Z0']:.2f})")
    ax.axvline(L, color="k", ls="--", lw=0.8); ax.axhline(0, color="k", lw=0.5)
    ax.set_xlim(0, 1.3 * L); ax.set_ylim(-0.4, 1.1)
    ax.set_xlabel("profundidade (m)"); ax.set_ylabel("v (norm., sem ganho)")
    ax.set_title("Estaca íntegra — atenuação pelo solo (sem amplificação)", loc="left")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(a.saida, "efeito_solo.png"), dpi=130)
    plt.close(fig)

    # 4) cadeia de processamento: sinal bruto → amplificado
    fig, ax = plt.subplots(figsize=(9, 4))
    d = defs[1]
    _, _, info, (t, v, va), _, _ = simular(est, solo, d, cfg, np.random.default_rng(3), T_pulso=1e-3)
    ax.plot(t * 1e3, v, color="0.6", lw=1.5, label="velocidade normalizada (sem ganho)")
    ax.plot(t * 1e3, va, color=AZUL, lw=1.2, label=f"com ganho exponencial (G = {info['ganho']:.1f} na ponta)")
    ax.axvline(2 * L / est["c"] * 1e3, color="k", ls="--", lw=0.8)
    ax.axhline(0, color="k", lw=0.5)
    ax.set_xlim(0, 2.6 * L / est["c"] * 1e3); ax.set_ylim(-1.5, 1.5)
    ax.set_xlabel("tempo (ms)  — tracejado: 2L/c"); ax.set_ylabel("v (norm.)")
    ax.set_title("Processamento: amplificação exponencial (estricção a 6 m)", loc="left")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(a.saida, "processamento.png"), dpi=130)
    plt.close(fig)
    print("figuras em", a.saida)


# ---------------------------------------------------------------------------
# Validação física (docs/07_validacao.md) — também usada pelos testes em tests/
# ---------------------------------------------------------------------------
def checar_ponta_livre(cfg=None):
    """Estaca sem solo: a reflexão da ponta deve chegar em 2L/c com amplitude 2."""
    cfg = cfg or Config()
    est, solo = caso_base(L=12.0, c=4000.0, solo_tipo="argila_mole", amort_novak=0.0)
    for cm in solo["camadas"]:
        cm["vs"] = 1.0                    # solo praticamente inexistente
    solo["ponta"]["vs"] = 1.0
    T = 1e-3
    _, _, _, (t, v, _), _, _ = simular(est, solo, INTEGRA, cfg, np.random.default_rng(0), T, False)
    jan = t > 2 * T
    t_pico = t[jan][np.argmax(v[jan])] - T / 2   # pico do meio-seno está em T/2
    esperado = 2 * est["L"] / est["c"]
    return dict(t_chegada=t_pico, t_esperado=esperado,
                erro_rel=abs(t_pico - esperado) / esperado, amplitude=float(v[jan].max()))


def checar_sinais(cfg=None):
    """Sinal do 1º lobo da reflexão de cada defeito (diferença para a estaca íntegra)."""
    cfg = cfg or Config()
    est, solo = caso_base(L=12.0, amort_novak=0.1)
    T = 1e-3
    _, _, _, (t, v0, _), _, _ = simular(est, solo, INTEGRA, cfg, np.random.default_rng(0), T, False)
    out = []
    for tipo, sev, comp, esperado in [("estriccao", 0.5, 1.0, +1), ("bulbo", 0.8, 1.0, -1),
                                      ("trinca", 0.9, 0.02, +1), ("junta_fria", 0.6, 0.3, +1)]:
        d = dict(tipo=tipo, z0=5.0, comp=comp, sev=sev, transicao=0.0)
        _, _, _, (_, v, _), _, _ = simular(est, solo, d, cfg, np.random.default_rng(0), T, False)
        dv = v - v0
        t_ref = 2 * d["z0"] / est["c"]
        w = dv[(t > t_ref) & (t < t_ref + 2 * T)]
        i1 = int(np.argmax(np.abs(w) > 0.3 * np.max(np.abs(w))))   # início do 1º lobo
        _, R = impedancia_defeito(d)
        out.append(dict(tipo=tipo, lobo=float(w[i1]), esperado=esperado, R_teorico=R,
                        ok=bool(np.sign(w[i1]) == esperado)))
    return out


def checar_convergencia():
    """Compara a resposta com dz = 4, 2 e 1 cm (referência = 1 cm)."""
    est, solo = caso_base(L=12.0, amort_novak=0.1)
    d = dict(tipo="estriccao", z0=5.0, comp=0.5, sev=0.4, transicao=0.0)
    vs = {}
    for dz in (0.04, 0.02, 0.01):
        _, _, _, (_, v, _), _, _ = simular(est, solo, d, Config(dz=dz), np.random.default_rng(0), 1e-3, False)
        vs[dz] = v
    n = min(map(len, vs.values()))
    return {dz: float(np.max(np.abs(vs[dz][:n] - vs[0.01][:n]))) for dz in (0.04, 0.02)}


def cmd_validar(a):
    ok = True
    r = checar_ponta_livre()
    print(f"[ponta livre] chegada {r['t_chegada']*1e3:.3f} ms, esperado 2L/c = {r['t_esperado']*1e3:.3f} ms "
          f"(erro {r['erro_rel']*100:.2f} %); amplitude {r['amplitude']:.2f} (esperado 2: duplicação na cabeça livre)")
    ok &= r["erro_rel"] < 0.02 and abs(r["amplitude"] - 2) < 0.1
    for s in checar_sinais():
        print(f"[{s['tipo']:10s}] sinal do 1º lobo {s['lobo']:+.3f} | esperado {s['esperado']:+d} "
              f"| R teórico (onda longa) {s['R_teorico']:+.3f}  {'OK' if s['ok'] else 'FALHOU'}")
        ok &= s["ok"]
    e = checar_convergencia()
    print(f"[convergência] máx |v(dz) − v(1 cm)|: dz = 4 cm → {e[0.04]:.4f};  dz = 2 cm → {e[0.02]:.4f}")
    ok &= e[0.02] < 0.02
    print("VALIDAÇÃO:", "OK" if ok else "VERIFICAR")
    return ok


def _subamostra(n_tot, n_max, seed=0):
    """Índices de uma subamostra estratificável de tamanho n_max (ou tudo)."""
    idx = np.arange(n_tot)
    if n_max and n_tot > n_max:
        idx = np.sort(np.random.default_rng(seed).choice(n_tot, n_max, replace=False))
    return idx


def _relatorio(yv, p, cls):
    from sklearn.metrics import classification_report, confusion_matrix
    nomes = [cls[i] for i in sorted(set(yv) | set(p))]
    rot_ids = sorted(set(yv) | set(p))
    linhas = [classification_report(yv, p, labels=rot_ids, target_names=nomes, digits=3,
                                     zero_division=0),
              "matriz de confusão (linhas = classe real, colunas = prevista):",
              "           " + " ".join(f"{n[:10]:>10s}" for n in nomes)]
    for n, li in zip(nomes, confusion_matrix(yv, p, labels=rot_ids)):
        linhas.append(f"{n[:10]:>10s} " + " ".join(f"{x:>10d}" for x in li))
    return "\n".join(linhas)


def cmd_baseline(a):
    """
    Random Forest sobre o refletograma bruto — referência MÍNIMA (docs/08_resultados.md).
    Treina no split "treino" (até --max-treino sinais) e avalia no split "teste".
    Com --ood, avalia também em bancos fora da distribuição (todos os sinais deles).
    Grava em <banco>/resultados_baseline/: relatorio.txt, predicoes_teste.csv,
    detectabilidade.png.
    """
    from sklearn.ensemble import RandomForestClassifier
    tr = carregar_banco(a.banco, split="treino")
    te = carregar_banco(a.banco, split="teste")
    if len(te["y"]) == 0:                     # banco antigo, sem split: 75/25
        from sklearn.model_selection import train_test_split
        tudo = carregar_banco(a.banco)
        i1, i2 = train_test_split(np.arange(len(tudo["y"])), test_size=0.25, random_state=0,
                                  stratify=tudo["y"])
        tr = dict(X_refl=tudo["X_refl"][i1], y=tudo["y"][i1], rot=[tudo["rot"][i] for i in i1])
        te = dict(X_refl=tudo["X_refl"][i2], y=tudo["y"][i2], rot=[tudo["rot"][i] for i in i2])
    cls = CLASSES
    it = _subamostra(len(tr["y"]), a.max_treino)
    print(f"treino: {len(it)} sinais | teste: {len(te['y'])} sinais")
    clf = RandomForestClassifier(n_estimators=300, n_jobs=-1, random_state=0)
    clf.fit(tr["X_refl"][it], tr["y"][it])
    p = clf.predict(te["X_refl"])
    texto = "=== teste (mesma distribuição do treino) ===\n" + _relatorio(te["y"], p, cls)
    for pasta in (a.ood or []):
        ood = carregar_banco(pasta)
        po = clf.predict(ood["X_refl"])
        texto += (f"\n\n=== fora da distribuição: {pasta} ({ood['rot'][0].get('perfil', '?')}) "
                  f"— acurácia {np.mean(po == ood['y']):.3f} ===\n" + _relatorio(ood["y"], po, cls))
    print(texto)
    out = os.path.join(a.banco, "resultados_baseline")
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "relatorio.txt"), "w", encoding="utf-8") as fh:
        fh.write(texto + "\n")
    with open(os.path.join(out, "predicoes_teste.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["id", "grupo", "classe_real", "classe_prevista"])
        for r, yi, pi in zip(te["rot"], te["y"], p):
            w.writerow([r["id"], r.get("grupo", r["id"]), cls[yi], cls[pi]])
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception:
        return
    fig, ax = plt.subplots(figsize=(8, 4))
    sev = np.array([float(r["severidade"]) for r in te["rot"]])
    acerto = (p == te["y"])
    for k, nome in enumerate(cls[1:], start=1):
        m = te["y"] == k
        if m.sum() < 9:
            continue
        q = np.quantile(sev[m], [0, 1 / 3, 2 / 3, 1])
        xs, ys = [], []
        for j in range(3):
            mm = m & (sev >= q[j]) & (sev <= q[j + 1])
            xs.append(sev[mm].mean()); ys.append(acerto[mm].mean())
        ax.plot(xs, ys, "o-", label=nome, color=plt.get_cmap("Blues")(0.35 + 0.15 * k))
    ax.axhline(1 / len(cls), color="k", ls=":", lw=0.8, label="acaso")
    ax.set_xlabel("severidade média do tercil (significado por tipo: docs/03)")
    ax.set_ylabel("recall"); ax.set_ylim(0, 1)
    ax.set_title("Baseline RF — acerto por severidade", loc="left")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(out, "detectabilidade.png"), dpi=130)
    plt.close(fig)
    print("resultados em", out)


def cmd_curva(a):
    """
    Curva de aprendizado (docs/11_amostragem.md): treina o Random Forest com
    1k, 2k, 4k, ... sinais do split "treino" e avalia sempre no MESMO split "teste".
    Se dobrar o treino ainda melhora a acurácia em mais de 1 ponto percentual,
    o banco ainda é pequeno para esse modelo.
    Grava <banco>/resultados_baseline/curva_aprendizado.csv e .png.
    """
    from sklearn.ensemble import RandomForestClassifier
    tr = carregar_banco(a.banco, split="treino")
    te = carregar_banco(a.banco, split="teste")
    if len(te["y"]) == 0:
        sys.exit("[ERRO] banco sem split de teste (formato antigo). Gere de novo com `gerar`.")
    ns = []
    n = 1000
    while n < min(len(tr["y"]), a.max_treino):
        ns.append(n); n *= 2
    ns.append(min(len(tr["y"]), a.max_treino))
    out = os.path.join(a.banco, "resultados_baseline")
    os.makedirs(out, exist_ok=True)
    linhas = []
    perm = np.random.default_rng(0).permutation(len(tr["y"]))
    print("n_treino  acuracia  recall por classe (" + ", ".join(CLASSES) + ")   tempo")
    for n in ns:
        t0 = time.time()
        it = perm[:n]
        clf = RandomForestClassifier(n_estimators=200, n_jobs=-1, random_state=0)
        clf.fit(tr["X_refl"][it], tr["y"][it])
        p = clf.predict(te["X_refl"])
        acc = float(np.mean(p == te["y"]))
        rec = [float(np.mean(p[te["y"] == k] == k)) if np.any(te["y"] == k) else np.nan
               for k in range(len(CLASSES))]
        linhas.append([n, acc] + rec)
        print(f"{n:>8d}  {acc:8.3f}  " + " ".join(f"{r:.2f}" for r in rec) + f"   {time.time()-t0:.0f} s",
              flush=True)
    with open(os.path.join(out, "curva_aprendizado.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["n_treino", "acuracia"] + [f"recall_{c}" for c in CLASSES])
        w.writerows(linhas)
    if len(linhas) >= 2:
        ganho = (linhas[-1][1] - linhas[-2][1]) * 100
        razao = linhas[-1][0] / linhas[-2][0]
        veredito = ("MAIS DADOS AINDA AJUDAM" if ganho > 1.0 else "curva estabilizada para este modelo")
        print(f"último aumento ({razao:.1f}x): {ganho:+.1f} pontos percentuais → {veredito}")
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        L_ = np.array(linhas, float)
        fig, ax = plt.subplots(figsize=(7, 4))
        ax.semilogx(L_[:, 0], L_[:, 1], "o-", color=AZUL, lw=2, label="acurácia")
        for k, c in enumerate(CLASSES):
            ax.semilogx(L_[:, 0], L_[:, 2 + k], ":", lw=1, label=f"recall {c}")
        ax.axhline(1 / len(CLASSES), color="k", ls=":", lw=0.8)
        ax.set_xlabel("sinais de treino (escala log)"); ax.set_ylabel("teste")
        ax.set_ylim(0, 1); ax.legend(fontsize=7, ncol=2)
        ax.set_title("Curva de aprendizado — Random Forest", loc="left")
        fig.tight_layout()
        fig.savefig(os.path.join(out, "curva_aprendizado.png"), dpi=130)
        plt.close(fig)
    except Exception:
        pass


def main():
    ap = argparse.ArgumentParser(description="Simulador PIT 1D — refletogramas sintéticos rotulados")
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("gerar", help="gera o banco de dados (em partes, com retomada)")
    g.add_argument("--n", type=int, default=5000, help="número de ESTACAS simuladas")
    g.add_argument("--realizacoes", type=int, default=1,
                   help="ensaios por estaca (ruído/operador diferentes); total de sinais = n × realizacoes")
    g.add_argument("--saida", default="banco_pit", help="pasta de saída")
    g.add_argument("--nproc", type=int, default=max(1, (os.cpu_count() or 2) - 1), help="processos paralelos")
    g.add_argument("--seed", type=int, default=12345, help="semente mestre")
    g.add_argument("--dz", type=float, default=0.02, help="tamanho do elemento (m)")
    g.add_argument("--classes", default="", help="subconjunto, ex.: integra,estriccao,bulbo")
    g.add_argument("--amostragem", default="sobol", choices=["sobol", "aleatoria"])
    g.add_argument("--perfil", default="padrao", choices=list(PERFIS),
                   help="faixas de parâmetros (padrao ou conjuntos fora da distribuição)")
    g.add_argument("--tam-parte", type=int, default=2000, help="estacas por arquivo de parte")
    g.add_argument("--float16", action="store_true", help="grava sinais em float16")
    g.add_argument("--sem-tempo", action="store_true", help="não grava X_tempo")
    e = sub.add_parser("exemplos", help="figuras didáticas")
    e.add_argument("--saida", default="figs")
    sub.add_parser("validar", help="checagens físicas")
    b = sub.add_parser("baseline", help="Random Forest de referência")
    b.add_argument("--banco", default="banco_pit")
    b.add_argument("--max-treino", type=int, default=40000, help="máximo de sinais de treino")
    b.add_argument("--ood", nargs="*", default=[], help="pastas de bancos fora da distribuição")
    c = sub.add_parser("curva", help="curva de aprendizado")
    c.add_argument("--banco", default="banco_pit")
    c.add_argument("--max-treino", type=int, default=64000)
    a = ap.parse_args()
    r = {"gerar": cmd_gerar, "exemplos": cmd_exemplos, "validar": cmd_validar,
         "baseline": cmd_baseline, "curva": cmd_curva}[a.cmd](a)
    if a.cmd == "validar" and not r:
        sys.exit(1)


if __name__ == "__main__":
    main()
