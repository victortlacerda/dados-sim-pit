#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
metodo_beta.py — Método β clássico (Rausche e Goble, 1979) aplicado automaticamente
===================================================================================

PARA QUE SERVE
--------------
Dá a referência "da prática" contra a qual a rede neural é comparada: o que um
engenheiro obteria lendo cada refletograma com o método β, de forma sistemática
e sem cansaço, nos mesmos sinais de teste.

O ALGORITMO (docs/13_metodo_beta_e_detectabilidade.md)
------------------------------------------------------
Para cada refletograma (o mesmo X_refl, amplificado, que a rede recebe):
  1. Pulso de impacto: pico inicial e o ponto em que o sinal volta abaixo de 10 %
     do pico. A largura w (em z/L) é c·T/2 / L, a "resolução" do ensaio.
  2. Janela de busca: de (início)·w até um pouco antes da ponta. O trecho logo abaixo
     da cabeça é a "zona cega" do PIT, coberto pela cauda do impacto; o início
     (1,25, 1,5 ou 1,75·w) é um dos parâmetros calibrados. A ponta é localizada
     pela maior reflexão entre 0,85 e 1,25·L (o eixo usa c e L estimados, com erro;
     a ponta pode aparecer antes de L). O método β olha só o fuste.
  3. Remoção de tendência, só dentro da janela: subtrai-se uma média móvel de k
     larguras de pulso (passa-alta). A resposta elástica do solo forma uma "bacia"
     larga depois do impacto; o engenheiro a desconta ao ler o sinal, e o
     algoritmo também precisa descontar (k = 0: não remove).
  4. Primeiro lobo: o primeiro ponto da janela com |v| > limiar. O SINAL desse lobo
     diz o tipo: positivo → redução de impedância; negativo → aumento.
     (Na estricção, o lobo da base, negativo, costuma ser MAIOR que o do topo;
     por isso vale o primeiro lobo, não o maior.)
  5. Amplitude a = extremo do lobo (até ele trocar de sinal).
     A reflexão medida na cabeça livre é o DOBRO da onda refletida (docs/01, 1.4):
       R_v = a/2   e   β = (1 − R_v)/(1 + R_v)        (Rausche e Goble, 1979)
  6. Profundidade: o pico do lobo chega meio pulso depois da frente da reflexão,
     então z_topo ≈ z_pico − w/2 (comparado ao centro do defeito nas métricas).
  Sem lobo acima do limiar → estaca classificada como íntegra (β = 1).

  O método NÃO distingue estricção, trinca e junta fria (todas reduzem a impedância),
  por isso é avaliado em 3 grupos: íntegra / redução de Z / aumento de Z.

CALIBRAÇÃO JUSTA
----------------
O limiar e k são escolhidos no split "treino" (maior acurácia em 3 grupos,
grade de 9 limiares × 5 valores de k × 3 inícios de janela = 135 combinações). A avaliação usa só o split "teste" e os bancos OOD — o
mesmo protocolo da rede neural.

USO
---
  python metodo_beta.py --banco banco_pit --ood banco_ood_ruido banco_ood_geometria banco_ood_solo
Saídas em --saida (padrão resultados_beta/): parametros.json, relatorio.txt,
metricas.json, predicoes_teste.csv, predicoes_<ood>.csv, exemplos.png, metodo_beta.log
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import simulador_pit as sp  # noqa: E402

GRUPOS = ["integra", "reducao", "aumento"]
GRUPO_DA_CLASSE = {"integra": "integra", "estriccao": "reducao", "trinca": "reducao",
                   "junta_fria": "reducao", "bulbo": "aumento"}
COLUNAS = ("id", "grupo", "split", "classe", "beta_RG", "faixa_beta_RG", "z_rel_defeito",
           "z_topo_defeito", "L")
Z_REL = np.linspace(0, 1.3, 512)
_ARQ_LOG = None


def log(msg=""):
    print(msg, flush=True)
    if _ARQ_LOG:
        with open(_ARQ_LOG, "a", encoding="utf-8") as fh:
            for linha in str(msg).splitlines() or [""]:
                fh.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}  {linha}\n")


# ===========================================================================
# 1. O MÉTODO
# ===========================================================================
def remover_tendencia(x, z, w, k):
    """
    Passa-alta: subtrai uma média móvel de largura k·w (k larguras de pulso).
    Variações mais lentas que o pulso (resposta do solo, deriva) são removidas;
    as reflexões, que têm a largura do pulso, ficam. k = 0 não remove nada.
    """
    if k <= 0:
        return x.astype(np.float64)
    n = max(3, int(round(k * w / (z[1] - z[0]))) | 1)       # nº ímpar de pontos
    n = min(n, (len(x) // 2) * 2 - 1)                         # cabe na janela
    pad = np.pad(x.astype(np.float64), n // 2, mode="reflect")
    media = np.convolve(pad, np.ones(n) / n, mode="valid")
    return x - media


def ler_refletograma(x, limiar, tendencia, inicio=1.5, z=Z_REL, z_fim=0.97):
    """
    Aplica o método β a UM refletograma x (normalizado pelo pico do impacto).
      limiar    : amplitude mínima de um lobo para contar como reflexão
      tendencia : k da remoção de tendência (média móvel de k larguras de pulso; 0 = não remove)
      inicio    : início da busca, em larguras de pulso w (zona cega abaixo da cabeça)
    Retorna dict(grupo, beta, zrel, amplitude, largura_pulso, janela=(i0, i1), r=sinal lido).
    """
    # 1. pulso de impacto
    ini = int(np.argmax(x[: np.searchsorted(z, 0.5)]))
    abaixo = np.nonzero(x[ini:] < 0.1 * x[ini])[0]
    fim = ini + (int(abaixo[0]) if len(abaixo) else 1)
    w = max(float(z[fim]), 2 * (z[1] - z[0]))       # largura do impacto em z/L ≈ c·T/2/L
    # 2. janela de busca: do fim do impacto + meio pulso até antes da ponta.
    #    A ponta é localizada pela maior reflexão em z/L de 0,85 a 1,25 (positiva em solo,
    #    negativa em rocha): a frente dela fica meio pulso antes do pico, e a janela
    #    termina um quarto de pulso antes da frente (no máximo em 0,97).
    j0, j1 = np.searchsorted(z, 0.85), np.searchsorted(z, 1.25)
    z_ponta = z[j0 + int(np.argmax(np.abs(x[j0:j1])))]
    z_fim_ef = min(z_fim, z_ponta - 0.75 * w)
    # a média móvel começa em 1·w (fim do impacto) e a busca em inicio·w: um início
    # mais tardio evita que a cauda do impacto vire "reflexão", mas aumenta a zona cega
    ia = np.searchsorted(z, 1.0 * w)
    i0 = max(np.searchsorted(z, inicio * w), ia)
    i1 = np.searchsorted(z, z_fim_ef)
    if i1 - i0 < 8:
        return dict(grupo="integra", beta=1.0, zrel=np.nan, amplitude=0.0, largura_pulso=w,
                    janela=(i0, max(i1, i0)), r=np.zeros(0))
    zz = z[i0:i1]
    # 3. remoção de tendência só depois do impacto (o pico não contamina a média)
    r = remover_tendencia(x[ia:i1], z[ia:i1], w, tendencia)[i0 - ia:]
    # 4. primeiro lobo acima do limiar
    acima = np.nonzero(np.abs(r) > limiar)[0]
    if len(acima) == 0:
        return dict(grupo="integra", beta=1.0, zrel=np.nan, amplitude=0.0, largura_pulso=w,
                    janela=(i0, i1), r=r)
    k = int(acima[0])
    sinal = np.sign(r[k])
    # 5. extremo do lobo: até o sinal trocar
    troca = np.nonzero(np.sign(r[k:]) != sinal)[0]
    k_fim = k + (int(troca[0]) if len(troca) else len(r) - k)
    kp = k + int(np.argmax(sinal * r[k:k_fim]))
    a = float(r[kp])
    Rv = float(np.clip(a / 2.0, -0.95, 0.95))
    beta = (1 - Rv) / (1 + Rv)
    # 6. profundidade (topo aproximado do defeito)
    zrel = float(max(zz[kp] - w / 2, 0.0))
    return dict(grupo="reducao" if sinal > 0 else "aumento", beta=beta, zrel=zrel,  # zrel = topo
                amplitude=a, largura_pulso=w, janela=(i0, i1), r=r)


def aplicar(X, limiar, tendencia, inicio=1.5, guardar_sinal=False):
    out = []
    for x in X:
        p = ler_refletograma(x, limiar, tendencia, inicio)
        if not guardar_sinal:
            p.pop("r", None)                 # economiza memória em conjuntos grandes
        out.append(p)
    return out


# ===========================================================================
# 2. MÉTRICAS
# ===========================================================================
def metricas(rot, pred, rotulo):
    g_real = [GRUPO_DA_CLASSE[r["classe"]] for r in rot]
    g_prev = [p["grupo"] for p in pred]
    mat = np.zeros((3, 3), int)
    for a, b in zip(g_real, g_prev):
        mat[GRUPOS.index(a), GRUPOS.index(b)] += 1
    rec = {g: (mat[i, i] / mat[i].sum() if mat[i].sum() else 0.0) for i, g in enumerate(GRUPOS)}
    prec = {g: (mat[i, i] / mat[:, i].sum() if mat[:, i].sum() else 0.0) for i, g in enumerate(GRUPOS)}
    beta_r = np.array([float(r["beta_RG"]) for r in rot])
    beta_p = np.array([p["beta"] for p in pred])
    defeito = np.array([r["classe"] != "integra" for r in rot])
    faixa_r = [r["faixa_beta_RG"] for r in rot]
    faixa_p = [sp.faixa_beta(b) if abs(b - 1) > 0.05 else "uniforme" for b in beta_p]
    L = np.array([sp_float(r.get("L")) for r in rot])
    # o método estima o TOPO do defeito: é comparado com o topo real
    zr = np.array([sp_float(r.get("z_topo_defeito")) for r in rot]) / L
    zp = np.array([p["zrel"] for p in pred])
    ok_z = defeito & (np.array(g_real) == np.array(g_prev)) & ~np.isnan(zp)
    # recall por classe original: "detectado no grupo certo"
    det_classe = {}
    for c in sp.CLASSES:
        m = [i for i, r in enumerate(rot) if r["classe"] == c]
        if m:
            det_classe[c] = float(np.mean([g_prev[i] == GRUPO_DA_CLASSE[c] for i in m]))
    return dict(
        conjunto=rotulo, n=len(rot), acuracia_3grupos=float(np.trace(mat) / mat.sum()),
        recall_grupo=rec, precisao_grupo=prec, matriz_3grupos=mat.tolist(),
        acerto_por_classe_original=det_classe,
        falso_alarme_integras=float(1 - rec["integra"]),
        mae_beta_defeitos=float(np.mean(np.abs(beta_p[defeito] - beta_r[defeito]))),
        acerto_faixa_beta=float(np.mean([a == b for a, b in zip(faixa_r, faixa_p)])),
        mae_zrel_detectados=float(np.mean(np.abs(zp[ok_z] - zr[ok_z]))) if ok_z.any() else None,
        mae_z_m_detectados=float(np.mean(np.abs(zp[ok_z] - zr[ok_z]) * L[ok_z])) if ok_z.any() else None,
    )


def sp_float(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return np.nan


def texto(m):
    l = [f"=== {m['conjunto']} — {m['n']} sinais ===",
         f"acurácia em 3 grupos {m['acuracia_3grupos']:.3f} | falso alarme em íntegras "
         f"{m['falso_alarme_integras']:.3f}",
         f"{'grupo':>9s} {'precisão':>9s} {'recall':>7s}"]
    for g in GRUPOS:
        l.append(f"{g:>9s} {m['precisao_grupo'][g]:9.3f} {m['recall_grupo'][g]:7.3f}")
    l.append("matriz (linhas = real, colunas = prevista): " + " | ".join(GRUPOS))
    for g, li in zip(GRUPOS, m["matriz_3grupos"]):
        l.append(f"{g:>9s} " + " ".join(f"{x:>8d}" for x in li))
    l.append("acerto do grupo por classe original: " +
             ", ".join(f"{c} {v:.3f}" for c, v in m["acerto_por_classe_original"].items()))
    l.append(f"β: MAE nos defeitos {m['mae_beta_defeitos']:.3f} | acerto da faixa de β {m['acerto_faixa_beta']:.3f}")
    if m["mae_zrel_detectados"] is not None:
        l.append(f"profundidade (defeitos detectados no grupo certo): MAE {m['mae_zrel_detectados']:.3f} "
                 f"em z/L ≈ {m['mae_z_m_detectados']:.2f} m")
    return "\n".join(l)


def gravar_predicoes(arq, rot, pred):
    with open(arq, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["id", "grupo", "classe_real", "grupo_real", "grupo_previsto", "beta_real",
                    "beta_previsto", "zrel_topo_real", "zrel_previsto", "amplitude_lobo", "largura_pulso"])
        for r, p in zip(rot, pred):
            zt = sp_float(r.get("z_topo_defeito")) / sp_float(r.get("L"))
            w.writerow([r["id"], r.get("grupo", ""), r["classe"], GRUPO_DA_CLASSE[r["classe"]],
                        p["grupo"], r["beta_RG"], f"{p['beta']:.4f}", "" if np.isnan(zt) else f"{zt:.4f}",
                        "" if np.isnan(p["zrel"]) else f"{p['zrel']:.4f}", f"{p['amplitude']:.4f}",
                        f"{p['largura_pulso']:.4f}"])


# ===========================================================================
# 3. CALIBRAÇÃO, AVALIAÇÃO E FIGURA
# ===========================================================================
LIMIARES = (0.05, 0.07, 0.10, 0.13, 0.16, 0.20, 0.25, 0.30, 0.40)
INICIOS = (1.25, 1.5, 1.75)       # início da busca, em larguras de pulso
K_TENDENCIA = (0, 2, 3, 5, 8)     # largura da média móvel removida, em larguras de pulso


def calibrar(X, rot):
    """Escolhe (limiar, tendência) com a maior acurácia em 3 grupos no conjunto de calibração."""
    g_real = [GRUPO_DA_CLASSE[r["classe"]] for r in rot]
    tabela = []
    for ini in INICIOS:
        for k in K_TENDENCIA:
            linha = []
            for lim in LIMIARES:
                pred = aplicar(X, lim, k, ini)
                acc = float(np.mean([p["grupo"] == g for p, g in zip(pred, g_real)]))
                tabela.append(dict(limiar=lim, tendencia=k, inicio=ini, acuracia=acc))
                linha.append(f"{acc:.3f}")
            log(f"  início {ini}·w, k = {k}:  " + " ".join(linha))
    melhor = max(tabela, key=lambda t: t["acuracia"])
    return melhor, tabela


def figura_exemplos(X, rot, pred, pasta, limiar, tendencia):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception:
        return
    fig, ax = plt.subplots(5, 1, figsize=(9, 11), sharex=True)
    for k, c in enumerate(sp.CLASSES):
        idx = next((i for i, r in enumerate(rot) if r["classe"] == c), None)
        if idx is None:
            continue
        x, p, r = X[idx], pred[idx], rot[idx]
        ax[k].plot(Z_REL, x, color="0.7", lw=1, label="refletograma")
        i0, i1 = p["janela"]
        if i1 > i0 and len(p["r"]):
            ax[k].plot(Z_REL[i0:i1], p["r"], color=sp.AZUL, lw=1.3, label="lido (sem tendência)")
            ax[k].axvspan(Z_REL[i0], Z_REL[i1 - 1], color="0.93", zorder=0)
        ax[k].axhline(limiar, color="0.5", ls=":", lw=0.8)
        ax[k].axhline(-limiar, color="0.5", ls=":", lw=0.8)
        if not np.isnan(p["zrel"]):
            ax[k].axvline(p["zrel"], color="orange", lw=1.5, label="topo estimado")
        zr = sp_float(r.get("z_topo_defeito")) / sp_float(r.get("L"))
        if not np.isnan(zr):
            ax[k].axvline(zr, color="k", ls="--", lw=1, label="topo real do defeito")
        ax[k].set_title(f"real: {c} (β = {float(r['beta_RG']):.2f})  →  método β: {p['grupo']} "
                        f"(β = {p['beta']:.2f})", fontsize=9, loc="left")
        ax[k].set_ylim(-1.5, 1.5)
        ax[k].legend(fontsize=7, loc="upper right")
    ax[-1].set_xlabel("z / L   (faixa cinza: janela de busca; azul: sinal lido pelo método)")
    fig.suptitle(f"Método β automático — limiar {limiar}, tendência removida com k = {tendencia}"
                 f" (parâmetros calibrados no treino)",
                 fontsize=10)
    fig.tight_layout()
    fig.savefig(os.path.join(pasta, "exemplos.png"), dpi=130)
    plt.close(fig)


def main():
    global _ARQ_LOG
    ap = argparse.ArgumentParser(description="Método β clássico automático nos refletogramas")
    ap.add_argument("--banco", default="banco_pit")
    ap.add_argument("--ood", nargs="*", default=[])
    ap.add_argument("--saida", default="resultados_beta")
    ap.add_argument("--n-calibracao", type=int, default=20000,
                    help="sinais do split treino usados para escolher o limiar")
    a = ap.parse_args()
    os.makedirs(a.saida, exist_ok=True)
    _ARQ_LOG = os.path.join(a.saida, "metodo_beta.log")
    log("=" * 70)
    log("início: python " + " ".join(sys.argv))

    log(f"Calibrando no split 'treino' (até {a.n_calibracao} sinais)...")
    tr = sp.carregar_banco(a.banco, split="treino", colunas=COLUNAS)
    idx = np.random.default_rng(0).permutation(len(tr["y"]))[: a.n_calibracao]
    melhor, tabela = calibrar(tr["X_refl"][idx], [tr["rot"][i] for i in idx])
    del tr
    log(f"  (colunas: limiares {LIMIARES})")
    log(f"Escolhido: limiar {melhor['limiar']}, tendência removida com k = {melhor['tendencia']} "
        f"larguras de pulso, busca a partir de {melhor['inicio']}·w "
        f"(acurácia de calibração {melhor['acuracia']:.3f})")
    with open(os.path.join(a.saida, "parametros.json"), "w", encoding="utf-8") as fh:
        json.dump(dict(escolhido=melhor, tabela=tabela), fh, indent=2, ensure_ascii=False)

    todas, textos = [], []
    conjuntos = [(a.banco, "teste", "teste (mesma distribuição)", "predicoes_teste.csv")]
    for pasta in a.ood:
        nome = os.path.basename(os.path.normpath(pasta))
        conjuntos.append((pasta, None, f"fora da distribuição: {nome}", f"predicoes_{nome}.csv"))
    for pasta, split, rotulo, arq in conjuntos:
        d = sp.carregar_banco(pasta, split=split, colunas=COLUNAS)
        pred = aplicar(d["X_refl"], melhor["limiar"], melhor["tendencia"], melhor["inicio"])
        m = metricas(d["rot"], pred, rotulo)
        todas.append(m)
        textos.append(texto(m))
        gravar_predicoes(os.path.join(a.saida, arq), d["rot"], pred)
        if split == "teste":
            idx = [next(i for i, r in enumerate(d["rot"]) if r["classe"] == c) for c in sp.CLASSES
                   if any(r["classe"] == c for r in d["rot"])]
            Xe = d["X_refl"][idx]
            pe = aplicar(Xe, melhor["limiar"], melhor["tendencia"], melhor["inicio"], guardar_sinal=True)
            figura_exemplos(Xe, [d["rot"][i] for i in idx], pe, a.saida, melhor["limiar"], melhor["tendencia"])
    rel = "\n\n".join(textos)
    log(rel)
    with open(os.path.join(a.saida, "relatorio.txt"), "w", encoding="utf-8") as fh:
        fh.write(rel + "\n")
    with open(os.path.join(a.saida, "metricas.json"), "w", encoding="utf-8") as fh:
        json.dump(dict(parametros=melhor, conjuntos=todas), fh, indent=2, ensure_ascii=False)
    log(f"resultados em {a.saida}\nfim: OK")


if __name__ == "__main__":
    main()
