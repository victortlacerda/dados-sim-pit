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
    # --- banco de dados -----------------------------------------------------
    classes: tuple = tuple(CLASSES)
    pesos_classes: tuple | None = None   # None = classes balanceadas
    seed: int = 12345              # semente mestre (reprodutibilidade)


# ===========================================================================
# 2. SORTEIO DOS PARÂMETROS
# ===========================================================================
def _u(rng, ab):
    """Sorteio uniforme no intervalo ab = (a, b)."""
    return float(rng.uniform(ab[0], ab[1]))


def sortear_estaca(rng, cfg: Config):
    """Sorteia L, D e o concreto. E é obtido de c e rho:  E = rho * c²."""
    for _ in range(100):
        L = _u(rng, (cfg.L_min, cfg.L_max))
        D = float(rng.choice(DIAMETROS))
        if 5 <= L / D <= cfg.LD_max:          # rejeita esbeltez fora da faixa
            break
    c = _u(rng, (cfg.c_min, cfg.c_max))
    rho = _u(rng, (2350.0, 2450.0))
    return dict(L=L, D=D, c=c, rho=rho, E=rho * c * c)


def sortear_solo(rng, cfg: Config, L):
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
                amort_novak=_u(rng, cfg.amort_novak))


def sortear_defeito(rng, cfg: Config, classe, L):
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
    if classe == "estriccao":
        sev, comp = _u(rng, cfg.estr_sev), _u(rng, cfg.estr_comp)
        trans = _u(rng, (0.0, 0.35)) * comp
    elif classe == "bulbo":
        sev, comp = _u(rng, cfg.bulbo_sev), _u(rng, cfg.bulbo_comp)
        trans = _u(rng, (0.0, 0.35)) * comp
    elif classe == "trinca":
        sev = _u(rng, cfg.trinca_sev)
        a, b = np.log(cfg.trinca_esp[0]), np.log(cfg.trinca_esp[1])
        comp = float(np.exp(rng.uniform(a, b)))   # log-uniforme: tantas de 3 mm quanto de 3 cm
        trans = 0.0
    elif classe == "junta_fria":
        sev, comp = _u(rng, cfg.junta_sev), _u(rng, cfg.junta_esp)
        trans = _u(rng, (0.0, 0.3)) * comp
    else:
        raise ValueError(f"classe desconhecida: {classe}")
    zc_min = cfg.z_min + comp / 2
    zc_max = max(zc_min + 1e-3, cfg.z_max_rel * L - comp / 2)
    zc = _u(rng, (zc_min, zc_max))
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


def integrar(mod, T_pulso, t_fim):
    """
    Integra no tempo o golpe meio-seno  F(t) = sin(π t / T)  para 0 ≤ t < T.
    Convenção: z e u positivos PARA BAIXO; força de compressão do martelo > 0.

    Equilíbrio do nó j:
      m_j·a_j = k_j (u_{j+1} − u_j) − k_{j−1}(u_j − u_{j−1}) − ks_j u_j − cs_j v_j + F(t)·[j=0]
    Esquema de Euler simplético, com o amortecedor tratado de forma semi-implícita
    (incondicionalmente estável para o termo viscoso):
      v ← (v + dt·f/m) / (1 + dt·cs/m);   u ← u + dt·v
    Retorna o tempo e a velocidade do nó da cabeça (o que o acelerômetro mede, integrado).
    """
    k, m, ks, cs, dt = mod["k"], mod["m"], mod["ks"], mod["cs"], mod["dt"]
    nt = int(math.ceil(t_fim / dt)) + 1
    t = np.arange(nt) * dt
    F = np.where(t < T_pulso, np.sin(np.pi * t / T_pulso), 0.0)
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
# 6. UMA AMOSTRA COMPLETA
# ===========================================================================
def simular(est, solo, d, cfg: Config, rng, T_pulso=None, ruido=True):
    """Modelo + integração + processamento para uma estaca/solo/defeito dados."""
    if T_pulso is None:
        T_pulso = _u(rng, cfg.pulso_ms) * 1e-3
    mod = montar_modelo(est, solo, d, cfg)
    # simula o suficiente para cobrir a janela fixa e z/L = z_rel_max mesmo com erro de c
    t_fim = max(cfg.t_janela_ms * 1e-3,
                1.1 * 2 * cfg.z_rel_max * est["L"] / (est["c"] * (1 - 3 * cfg.erro_c)))
    t_sim, v_sim = integrar(mod, T_pulso, t_fim)
    refl, sinal, info, bruto = processar(t_sim, v_sim, est, mod, cfg, rng, T_pulso, ruido)
    return refl, sinal, info, bruto, mod, T_pulso


def gerar_amostra(args):
    """Gera a amostra idx a partir da sua semente. Retorna (idx, refletograma, sinal, rótulos)."""
    idx, seed, classe, cfg_dict = args
    cfg = Config(**cfg_dict)
    rng = np.random.default_rng(seed)
    est = sortear_estaca(rng, cfg)
    solo = sortear_solo(rng, cfg, est["L"])
    d = sortear_defeito(rng, cfg, classe, est["L"])
    refl, sinal, info, _, mod, T = simular(est, solo, d, cfg, rng)
    r, R = impedancia_defeito(d)
    lam = est["c"] * T                                   # comprimento de onda do pulso (m)
    tem = classe != "integra"
    zc = d["z0"] + d["comp"] / 2 if tem else np.nan
    # dicionário completo em docs/06_banco_de_dados.md
    rot = dict(
        id=idx, seed=seed, classe=classe, classe_id=CLASSES.index(classe),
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
        C_fuste_Z0=mod["C_fuste"] / mod["Z0"],
        snr_db=info["snr_db"], deriva=info["deriva"], modo_cabeca=info["modo_cabeca"],
        c_assumida=info["c_assumida"], L_declarado=info["L_declarado"], ganho=info["ganho"],
    )
    return idx, refl, sinal, rot


# ===========================================================================
# 7. COMANDOS
# ===========================================================================
def cmd_gerar(a):
    """Gera o banco de dados (docs/06_banco_de_dados.md)."""
    cfg = Config(seed=a.seed, dz=a.dz)
    if a.classes:
        cfg.classes = tuple(a.classes.split(","))
    for c in cfg.classes:
        if c not in CLASSES:
            sys.exit(f"classe desconhecida: {c}")
    os.makedirs(a.saida, exist_ok=True)
    rng = np.random.default_rng(cfg.seed)
    nc = len(cfg.classes)
    if cfg.pesos_classes is None:                       # balanceado
        lista = [cfg.classes[i % nc] for i in range(a.n)]
        rng.shuffle(lista)
    else:
        p = np.array(cfg.pesos_classes, float)
        lista = list(rng.choice(cfg.classes, a.n, p=p / p.sum()))
    # uma semente por amostra: qualquer amostra pode ser refeita isoladamente
    seeds = rng.integers(0, 2**63 - 1, a.n, dtype=np.int64)
    cfg_dict = asdict(cfg)
    tarefas = [(i, int(seeds[i]), lista[i], cfg_dict) for i in range(a.n)]

    X_refl = np.zeros((a.n, cfg.n_z), np.float32)
    nt_fix = int(round(cfg.t_janela_ms * 1e-3 * cfg.fs))
    X_tempo = np.zeros((a.n, nt_fix), np.float32)
    rotulos = [None] * a.n
    t0 = time.time()
    if a.nproc > 1:
        from multiprocessing import Pool
        with Pool(a.nproc) as pool:
            it = pool.imap_unordered(gerar_amostra, tarefas, chunksize=8)
            for k, (i, r, s, rot) in enumerate(it, 1):
                X_refl[i], X_tempo[i], rotulos[i] = r, s, rot
                _progresso(k, a.n, t0)
    else:
        for k, tar in enumerate(tarefas, 1):
            i, r, s, rot = gerar_amostra(tar)
            X_refl[i], X_tempo[i], rotulos[i] = r, s, rot
            _progresso(k, a.n, t0)
    print()
    z_rel = np.linspace(0, cfg.z_rel_max, cfg.n_z).astype(np.float32)
    t = (np.arange(nt_fix) / cfg.fs).astype(np.float32)
    y = np.array([r["classe_id"] for r in rotulos], np.int64)
    np.savez_compressed(os.path.join(a.saida, "sinais.npz"), X_refl=X_refl,
                        X_tempo=X_tempo, y=y, z_rel=z_rel, t=t, classes=np.array(CLASSES))
    with open(os.path.join(a.saida, "rotulos.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rotulos[0].keys()))
        w.writeheader()
        w.writerows(rotulos)
    with open(os.path.join(a.saida, "config.json"), "w", encoding="utf-8") as fh:
        json.dump(cfg_dict, fh, indent=2, ensure_ascii=False)
    print(f"{a.n} amostras em {time.time() - t0:.0f} s -> {a.saida}")


def _progresso(k, n, t0):
    if k % max(1, n // 20) == 0 or k == n:
        el = time.time() - t0
        print(f"  {k}/{n}  ({el:.0f} s, faltam ~{el / k * (n - k):.0f} s)", flush=True)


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


def cmd_baseline(a):
    """
    Random Forest sobre o refletograma bruto — referência MÍNIMA (docs/08_resultados.md).
    Grava em <banco>/resultados_baseline/:
      relatorio.txt        precisão, recall, F1 e matriz de confusão
      predicoes_teste.csv  id, classe real, classe prevista (para análises próprias)
      detectabilidade.png  recall de cada classe de defeito por faixa de severidade
    """
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.model_selection import train_test_split
    from sklearn.metrics import classification_report, confusion_matrix
    dados = np.load(os.path.join(a.banco, "sinais.npz"))
    X, y, cls = dados["X_refl"], dados["y"], [str(c) for c in dados["classes"]]
    with open(os.path.join(a.banco, "rotulos.csv"), encoding="utf-8") as fh:
        rot = list(csv.DictReader(fh))
    idx = np.arange(len(y))
    itr, ite = train_test_split(idx, test_size=0.25, random_state=0, stratify=y)
    clf = RandomForestClassifier(n_estimators=300, n_jobs=-1, random_state=0)
    clf.fit(X[itr], y[itr])
    p = clf.predict(X[ite])
    nomes = [cls[i] for i in sorted(set(y))]
    linhas = [classification_report(y[ite], p, target_names=nomes, digits=3),
              "matriz de confusão (linhas = classe real, colunas = prevista):",
              "           " + " ".join(f"{n[:10]:>10s}" for n in nomes)]
    for n, li in zip(nomes, confusion_matrix(y[ite], p)):
        linhas.append(f"{n[:10]:>10s} " + " ".join(f"{x:>10d}" for x in li))
    texto = "\n".join(linhas)
    print(texto)
    out = os.path.join(a.banco, "resultados_baseline")
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "relatorio.txt"), "w", encoding="utf-8") as fh:
        fh.write(texto + "\n")
    with open(os.path.join(out, "predicoes_teste.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["id", "classe_real", "classe_prevista"])
        for i, pi in zip(ite, p):
            w.writerow([int(i), cls[y[i]], cls[pi]])
    # detectabilidade: recall por tercil de severidade, para cada tipo de defeito
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception:
        return
    fig, ax = plt.subplots(figsize=(8, 4))
    sev = np.array([float(rot[i]["severidade"]) for i in ite])
    acerto = (p == y[ite])
    for k, nome in enumerate(cls[1:], start=1):
        m = y[ite] == k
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
    ax.set_ylabel("recall")
    ax.set_ylim(0, 1)
    ax.set_title("Baseline RF — acerto cresce com a severidade", loc="left")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(out, "detectabilidade.png"), dpi=130)
    plt.close(fig)
    print("resultados em", out)


def main():
    ap = argparse.ArgumentParser(description="Simulador PIT 1D — refletogramas sintéticos rotulados")
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("gerar", help="gera o banco de dados")
    g.add_argument("--n", type=int, default=5000, help="número de amostras")
    g.add_argument("--saida", default="banco_pit", help="pasta de saída")
    g.add_argument("--nproc", type=int, default=max(1, (os.cpu_count() or 2) - 1), help="processos paralelos")
    g.add_argument("--seed", type=int, default=12345, help="semente mestre")
    g.add_argument("--dz", type=float, default=0.02, help="tamanho do elemento (m)")
    g.add_argument("--classes", default="", help="subconjunto, ex.: integra,estriccao,bulbo")
    e = sub.add_parser("exemplos", help="figuras didáticas")
    e.add_argument("--saida", default="figs")
    sub.add_parser("validar", help="checagens físicas")
    b = sub.add_parser("baseline", help="Random Forest de referência")
    b.add_argument("--banco", default="banco_pit")
    a = ap.parse_args()
    r = {"gerar": cmd_gerar, "exemplos": cmd_exemplos, "validar": cmd_validar,
         "baseline": cmd_baseline}[a.cmd](a)
    if a.cmd == "validar" and not r:
        sys.exit(1)


if __name__ == "__main__":
    main()
