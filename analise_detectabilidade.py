#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
analise_detectabilidade.py — Comparação dos métodos e limite de detecção do PIT
================================================================================

PARA QUE SERVE
--------------
Responde, no MESMO conjunto de teste, às duas perguntas centrais do artigo:

  1. A rede neural é melhor que a prática?  Compara três métodos:
       • método β clássico automático (metodo_beta.py)
       • Random Forest (simulador_pit.py baseline)
       • CNN 1D (treinar_cnn.py)
  2. O que é limite FÍSICO do ensaio e o que é limite do MODELO?
       • tarefa em 3 grupos (íntegra / redução de Z / aumento de Z): a confusão
         entre estricção, trinca e junta fria some ao agrupar?
       • probabilidade de detecção em função de h/λ, |R|, ruído, solo, profundidade, L/D
       • mapa h/λ × |R| e regressão logística → limiar de detecção (h/λ com 50 %)

"Detectado" = defeito classificado no GRUPO certo (redução ou aumento de impedância).
"Falso alarme" = estaca íntegra classificada como defeituosa.

USO
---
  python analise_detectabilidade.py --banco banco_pit
     (procura sozinho resultados_cnn/, resultados_beta/ e banco_pit/resultados_baseline/)
Saídas em --saida (padrão resultados_analise/): relatorio_analise.md, metricas_analise.json,
comparacao_metodos.png, detectabilidade_variaveis.png, mapa_hl_R.png, analise.log
Teoria e leitura: docs/13_metodo_beta_e_detectabilidade.md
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

AZUL = sp.AZUL
GRUPOS = ["integra", "reducao", "aumento"]
GRUPO_DA_CLASSE = {"integra": "integra", "estriccao": "reducao", "trinca": "reducao",
                   "junta_fria": "reducao", "bulbo": "aumento"}
VARIAVEIS = [  # (coluna, rótulo, escala log?)
    ("comp_sobre_lambda", "h/λ (comprimento do defeito / comprimento de onda)", True),
    ("R_abs", "|R| teórico (reflexão de onda longa)", False),
    ("snr_db", "relação sinal-ruído (dB)", False),
    ("C_fuste_Z0", "amortecimento do solo C_fuste/Z0", False),
    ("z_rel_defeito", "profundidade do defeito z/L", False),
    ("L_D", "esbeltez L/D", False),
]
_ARQ_LOG = None


def log(msg=""):
    print(msg, flush=True)
    if _ARQ_LOG:
        with open(_ARQ_LOG, "a", encoding="utf-8") as fh:
            for linha in str(msg).splitlines() or [""]:
                fh.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}  {linha}\n")


def f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return np.nan


# ===========================================================================
# 1. LEITURA
# ===========================================================================
def ler_rotulos_teste(banco):
    """Rótulos do split 'teste' (só as colunas usadas), indexados por id."""
    cols = ("id", "split", "classe", "comp_sobre_lambda", "R_teorico", "severidade", "snr_db",
            "C_fuste_Z0", "z_rel_defeito", "z_topo_defeito", "L_D", "L", "solo_dominante", "beta_RG")
    out = {}
    with open(os.path.join(banco, "rotulos.csv"), encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r.get("split") == "teste":
                d = {k: r.get(k) for k in cols}
                d["R_abs"] = abs(f(d["R_teorico"]))
                out[d["id"]] = d
    return out


def ler_predicoes(arq, tipo):
    """
    Lê o CSV de previsões de um método e devolve {id: dict(grupo, classe, beta, zrel)}.
    tipo: "cnn", "rf" ou "beta" (cada um grava colunas um pouco diferentes).
    """
    if not arq or not os.path.exists(arq):
        return None
    out = {}
    with open(arq, encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if tipo == "beta":
                out[r["id"]] = dict(grupo=r["grupo_previsto"], classe=None,
                                    beta=f(r["beta_previsto"]), zrel=f(r["zrel_previsto"]))
            else:
                c = r["classe_prevista"]
                out[r["id"]] = dict(grupo=GRUPO_DA_CLASSE[c], classe=c,
                                    beta=f(r.get("beta_previsto")), zrel=f(r.get("zrel_previsto")))
    return out


# ===========================================================================
# 2. MÉTRICAS DE COMPARAÇÃO
# ===========================================================================
def comparar(rot, pred, nome):
    ids = [i for i in rot if i in pred]
    if not ids:
        return None
    cls = [rot[i]["classe"] for i in ids]
    g_real = [GRUPO_DA_CLASSE[c] for c in cls]
    g_prev = [pred[i]["grupo"] for i in ids]
    m = dict(metodo=nome, n=len(ids))
    if pred[ids[0]]["classe"] is not None:
        m["acuracia_5classes"] = float(np.mean([pred[i]["classe"] == c for i, c in zip(ids, cls)]))
    m["acuracia_3grupos"] = float(np.mean([a == b for a, b in zip(g_real, g_prev)]))
    integ = [k for k, c in enumerate(cls) if c == "integra"]
    m["falso_alarme_integras"] = float(np.mean([g_prev[k] != "integra" for k in integ]))
    defe = [k for k, c in enumerate(cls) if c != "integra"]
    m["defeito_detectado_como_defeito"] = float(np.mean([g_prev[k] != "integra" for k in defe]))
    # índice de Youden: detecção de defeito (qualquer grupo) − falso alarme; 0 = acaso, 1 = perfeito.
    # Penaliza quem "detecta" muito à custa de muitos falsos alarmes.
    m["youden"] = m["defeito_detectado_como_defeito"] - m["falso_alarme_integras"]
    for g in ("reducao", "aumento"):
        kk = [k for k, x in enumerate(g_real) if x == g]
        m[f"deteccao_{g}"] = float(np.mean([g_prev[k] == g for k in kk]))
    m["deteccao_por_classe"] = {c: float(np.mean([g_prev[k] == GRUPO_DA_CLASSE[c]
                                                  for k, x in enumerate(cls) if x == c]))
                                for c in sp.CLASSES}
    beta_p = np.array([pred[i]["beta"] for i in ids])
    if np.isfinite(beta_p).any():
        beta_r = np.array([f(rot[i]["beta_RG"]) for i in ids])
        d = np.array([c != "integra" for c in cls])
        m["mae_beta_defeitos"] = float(np.nanmean(np.abs(beta_p[d] - beta_r[d])))
        # β estimado ≈ 1 (± 0,05) conta como "uniforme", igual nos dois métodos
        faixa_p = [sp.faixa_beta(b) if abs(b - 1) > 0.05 else "uniforme" for b in beta_p]
        faixa_r = [sp.faixa_beta(b) for b in beta_r]
        m["acerto_faixa_beta"] = float(np.mean([a == b for a, b in zip(faixa_p, faixa_r)]))
        L = np.array([f(rot[i]["L"]) for i in ids])
        # método β estima o TOPO do defeito; a CNN aprendeu o CENTRO: cada um contra o seu alvo
        alvo = "z_topo_defeito" if nome == "Método β" else "z_rel_defeito"
        zr = np.array([f(rot[i][alvo]) for i in ids])
        if alvo == "z_topo_defeito":
            zr = zr / L
        zp = np.array([pred[i]["zrel"] for i in ids])
        ok = d & (np.array(g_real) == np.array(g_prev)) & np.isfinite(zp)
        if ok.any():
            m["mae_z_m_detectados"] = float(np.mean(np.abs(zp[ok] - zr[ok]) * L[ok]))
    return m


def tabela_md(comps):
    linhas = [("Acurácia em 5 classes", "acuracia_5classes", "{:.3f}"),
              ("Acurácia em 3 grupos (íntegra / redução / aumento)", "acuracia_3grupos", "{:.3f}"),
              ("Falso alarme em estacas íntegras", "falso_alarme_integras", "{:.3f}"),
              ("Defeitos apontados como defeito (qualquer tipo)", "defeito_detectado_como_defeito", "{:.3f}"),
              ("**Índice de Youden** (linha acima − falso alarme; 0 = acaso)", "youden", "{:.3f}"),
              ("Detecção de redução de Z (estricção, trinca, junta)", "deteccao_reducao", "{:.3f}"),
              ("Detecção de aumento de Z (bulbo)", "deteccao_aumento", "{:.3f}"),
              ("MAE de β nos defeitos", "mae_beta_defeitos", "{:.3f}"),
              ("Acerto da faixa de β (Rausche e Goble)", "acerto_faixa_beta", "{:.3f}"),
              ("MAE da profundidade, defeitos detectados (m)¹", "mae_z_m_detectados", "{:.2f}")]
    cab = "| Métrica | " + " | ".join(c["metodo"] for c in comps) + " |"
    sep = "|---|" + "---|" * len(comps)
    out = [cab, sep]
    for rot, k, fmt in linhas:
        out.append(f"| {rot} | " + " | ".join(fmt.format(c[k]) if c.get(k) is not None else "—"
                                              for c in comps) + " |")
    out.append("")
    out.append("¹ Método β: comparado ao topo real do defeito (é o que a regra estima); "
               "CNN: comparada ao centro real (é o que ela aprendeu).")
    out.append("")
    out.append("**Detecção no grupo certo, por classe original:**")
    out.append("")
    out.append("| Classe | " + " | ".join(c["metodo"] for c in comps) + " |")
    out.append("|---|" + "---|" * len(comps))
    for cl in sp.CLASSES:
        out.append(f"| {cl} | " + " | ".join(f"{c['deteccao_por_classe'][cl]:.3f}" for c in comps) + " |")
    return "\n".join(out)


# ===========================================================================
# 3. DETECTABILIDADE
# ===========================================================================
def amostras_defeito(rot, pred):
    """Defeitos do teste: variáveis físicas e se cada um foi detectado no grupo certo."""
    ids = [i for i in rot if i in pred and rot[i]["classe"] != "integra"]
    V = {v: np.array([f(rot[i][v]) if v != "R_abs" else rot[i]["R_abs"] for i in ids])
         for v, _, _ in VARIAVEIS}
    det = np.array([pred[i]["grupo"] == GRUPO_DA_CLASSE[rot[i]["classe"]] for i in ids])
    cls = np.array([rot[i]["classe"] for i in ids])
    return V, det, cls


def curva_binada(x, det, nb=8, log=False):
    m = np.isfinite(x) & (x > 0 if log else True)
    x, det = x[m], det[m]
    if len(x) < nb * 10:
        return [], [], []
    q = np.quantile(np.log10(x) if log else x, np.linspace(0, 1, nb + 1))
    xs, ys, ns = [], [], []
    xv = np.log10(x) if log else x
    for i in range(nb):
        mm = (xv >= q[i]) & (xv <= q[i + 1])
        if mm.sum():
            xs.append(np.median(x[mm])); ys.append(det[mm].mean()); ns.append(int(mm.sum()))
    return xs, ys, ns


def logistica(V, det):
    """
    Regressão logística P(detecção) com variáveis padronizadas.
    Devolve coeficientes, AUC e o h/λ com 50 % de detecção (demais variáveis na mediana).
    """
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import roc_auc_score
    nomes = ["log10(h/λ)", "|R|", "SNR (dB)", "C_fuste/Z0", "z/L"]
    X = np.column_stack([np.log10(np.maximum(V["comp_sobre_lambda"], 1e-6)), V["R_abs"],
                         V["snr_db"], V["C_fuste_Z0"], V["z_rel_defeito"]])
    ok = np.all(np.isfinite(X), axis=1)
    X, y = X[ok], det[ok]
    mu, sd = X.mean(0), X.std(0) + 1e-12
    clf = LogisticRegression(max_iter=1000).fit((X - mu) / sd, y)
    auc = float(roc_auc_score(y, clf.predict_proba((X - mu) / sd)[:, 1]))
    b = clf.coef_[0]
    # logit = b0 + Σ b_i (x_i − mu_i)/sd_i ; outras variáveis na mediana; resolve para x_0
    med = np.median(X, axis=0)
    resto = clf.intercept_[0] + sum(b[i] * (med[i] - mu[i]) / sd[i] for i in range(1, len(b)))
    log_hl50 = mu[0] - resto * sd[0] / b[0] if b[0] != 0 else np.nan
    return dict(coeficientes_padronizados={n: float(c) for n, c in zip(nomes, b)},
                auc=auc, hl_50=float(10 ** log_hl50) if np.isfinite(log_hl50) else None,
                n=int(len(y)))


def figuras(rot, preds, pasta):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    cores = {"Método β": "0.55", "Random Forest": "#7fa7d9", "CNN": AZUL}
    estilos = {"Método β": "s--", "Random Forest": "^:", "CNN": "o-"}
    # (a) detecção × variáveis, por método
    fig, axs = plt.subplots(2, 3, figsize=(14, 7.5))
    for ax, (v, rotulo, lg) in zip(axs.ravel(), VARIAVEIS):
        for nome, pred in preds.items():
            V, det, _ = amostras_defeito(rot, pred)
            xs, ys, _ = curva_binada(V[v], det, log=lg)
            if xs:
                ax.plot(xs, ys, estilos[nome], color=cores[nome], label=nome, lw=1.6)
        if lg:
            ax.set_xscale("log")
        ax.set_xlabel(rotulo, fontsize=9); ax.set_ylabel("P(detecção)")
        ax.set_ylim(0, 1.02); ax.grid(alpha=0.3)
    axs[0, 0].legend(fontsize=8)
    fig.suptitle("Probabilidade de detectar o defeito (no grupo certo) — conjunto de teste", fontsize=11)
    fig.tight_layout()
    fig.savefig(os.path.join(pasta, "detectabilidade_variaveis.png"), dpi=130)
    plt.close(fig)

    # (b) mapa h/λ × |R|, para cada método com β ou CNN
    nomes = [n for n in ("Método β", "CNN") if n in preds]
    fig, axs = plt.subplots(1, len(nomes), figsize=(6.2 * len(nomes), 4.8), squeeze=False)
    bx = np.logspace(-3, 0, 10)
    by = np.linspace(0, 0.6, 7)
    for ax, nome in zip(axs[0], nomes):
        V, det, _ = amostras_defeito(rot, preds[nome])
        H = np.full((len(by) - 1, len(bx) - 1), np.nan)
        for i in range(len(by) - 1):
            for j in range(len(bx) - 1):
                m = ((V["R_abs"] >= by[i]) & (V["R_abs"] < by[i + 1]) &
                     (V["comp_sobre_lambda"] >= bx[j]) & (V["comp_sobre_lambda"] < bx[j + 1]))
                if m.sum() >= 15:
                    H[i, j] = det[m].mean()
        im = ax.pcolormesh(bx, by, H, cmap="Blues", vmin=0, vmax=1, shading="flat")
        for i in range(len(by) - 1):
            for j in range(len(bx) - 1):
                if np.isfinite(H[i, j]):
                    ax.text(np.sqrt(bx[j] * bx[j + 1]), (by[i] + by[i + 1]) / 2, f"{H[i, j]:.2f}",
                            ha="center", va="center", fontsize=7,
                            color="white" if H[i, j] > 0.6 else "black")
        ax.set_xscale("log")
        ax.set_xlabel("h/λ"); ax.set_ylabel("|R| teórico")
        ax.set_title(f"{nome}: P(detecção)", loc="left")
        fig.colorbar(im, ax=ax, fraction=0.046)
    fig.tight_layout()
    fig.savefig(os.path.join(pasta, "mapa_hl_R.png"), dpi=130)
    plt.close(fig)


def figura_comparacao(comps, pasta):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    itens = [("acuracia_3grupos", "acurácia\n3 grupos"), ("falso_alarme_integras", "falso alarme\níntegras"),
             ("deteccao_reducao", "detecção\nredução de Z"), ("deteccao_aumento", "detecção\naumento de Z")]
    cores = ["0.6", "#7fa7d9", AZUL]
    fig, ax = plt.subplots(figsize=(9, 4))
    w = 0.8 / len(comps)
    for k, c in enumerate(comps):
        vals = [c.get(i, np.nan) for i, _ in itens]
        xs = np.arange(len(itens)) + (k - (len(comps) - 1) / 2) * w
        ax.bar(xs, vals, w, label=c["metodo"], color=cores[k % 3])
        for x, v in zip(xs, vals):
            ax.text(x, v + 0.01, f"{v:.2f}", ha="center", fontsize=7)
    ax.set_xticks(range(len(itens)), [r for _, r in itens])
    ax.set_ylim(0, 1.05); ax.legend(fontsize=8); ax.grid(axis="y", alpha=0.3)
    ax.set_title("Comparação dos métodos — conjunto de teste (falso alarme: quanto menor, melhor)",
                 loc="left", fontsize=10)
    fig.tight_layout()
    fig.savefig(os.path.join(pasta, "comparacao_metodos.png"), dpi=130)
    plt.close(fig)


# ===========================================================================
# 4. PROGRAMA
# ===========================================================================
def main():
    global _ARQ_LOG
    ap = argparse.ArgumentParser(description="Comparação dos métodos e limite de detecção")
    ap.add_argument("--banco", default="banco_pit")
    ap.add_argument("--cnn", default="resultados_cnn/predicoes_teste.csv")
    ap.add_argument("--rf", default="", help="padrão: <banco>/resultados_baseline/predicoes_teste.csv")
    ap.add_argument("--beta", default="resultados_beta/predicoes_teste.csv")
    ap.add_argument("--saida", default="resultados_analise")
    a = ap.parse_args()
    os.makedirs(a.saida, exist_ok=True)
    _ARQ_LOG = os.path.join(a.saida, "analise.log")
    log("=" * 70)
    log("início: python " + " ".join(sys.argv))
    rf_arq = a.rf or os.path.join(a.banco, "resultados_baseline", "predicoes_teste.csv")

    rot = ler_rotulos_teste(a.banco)
    log(f"teste: {len(rot)} sinais")
    preds = {}
    for nome, arq, tipo in (("Método β", a.beta, "beta"), ("Random Forest", rf_arq, "rf"),
                            ("CNN", a.cnn, "cnn")):
        p = ler_predicoes(arq, tipo)
        if p is None:
            log(f"[AVISO] {nome}: {arq} não encontrado — fica fora da comparação.")
            continue
        comuns = sum(1 for i in rot if i in p)
        if comuns < 0.9 * len(rot):
            log(f"[AVISO] {nome}: só {comuns} de {len(rot)} sinais de teste em {arq} "
                f"(previsões de outro banco?). Fica fora da comparação.")
            continue
        preds[nome] = p
    if not preds:
        sys.exit("[ERRO] nenhuma previsão encontrada. Rode antes 04, 08 e 10.")

    comps = [comparar(rot, p, n) for n, p in preds.items()]
    md = ["# Comparação dos métodos e limite de detecção", "",
          f"Banco: `{a.banco}` — split de teste, {len(rot)} sinais. "
          "Gerado por `analise_detectabilidade.py` (ver docs/13).", "",
          "## 1. Comparação dos métodos", "", tabela_md(comps), "",
          "![Comparação](comparacao_metodos.png)", ""]

    # regressões logísticas
    md += ["## 2. Limite de detecção (regressão logística)", "",
           "P(detecção) ajustada com variáveis padronizadas. Coeficiente maior em módulo indica "
           "variável mais influente. h/λ₅₀ é o h/λ com 50 % de chance de detecção, com as demais "
           "variáveis na mediana.", "",
           "| Método | AUC | h/λ₅₀ | log10(h/λ) | \\|R\\| | SNR | C_fuste/Z0 | z/L |",
           "|---|---|---|---|---|---|---|---|"]
    logs_ = {}
    for nome, p in preds.items():
        V, det, _ = amostras_defeito(rot, p)
        try:
            r = logistica(V, det)
        except Exception as e:  # pragma: no cover
            log(f"[AVISO] regressão logística de {nome}: {e}")
            continue
        logs_[nome] = r
        c = r["coeficientes_padronizados"]
        hl = f"{r['hl_50']:.3f}" if r["hl_50"] else "—"
        md.append(f"| {nome} | {r['auc']:.3f} | {hl} | " +
                  " | ".join(f"{c[k]:+.2f}" for k in c) + " |")
    md += ["", "![Detecção × variáveis](detectabilidade_variaveis.png)", "",
           "![Mapa h/λ × |R|](mapa_hl_R.png)", ""]

    # física × modelo: defeitos finos
    if "CNN" in preds:
        V, det, cls = amostras_defeito(rot, preds["CNN"])
        hl = V["comp_sobre_lambda"]
        md += ["## 3. Limite físico × limite do modelo (CNN)", "",
               "| Faixa de h/λ | Defeitos | Detectados pela CNN | Detectados pelo método β |",
               "|---|---|---|---|"]
        Vb = detb = None
        if "Método β" in preds:
            Vb, detb, _ = amostras_defeito(rot, preds["Método β"])
        for lo, hi in ((0, 0.01), (0.01, 0.03), (0.03, 0.1), (0.1, 0.3), (0.3, 10)):
            m = (hl >= lo) & (hl < hi)
            if m.sum():
                tb = "—"
                if Vb is not None:
                    mb = (Vb["comp_sobre_lambda"] >= lo) & (Vb["comp_sobre_lambda"] < hi)
                    tb = f"{detb[mb].mean():.3f}" if mb.sum() else "—"
                md.append(f"| {lo:g} – {hi:g} | {int(m.sum())} | {det[m].mean():.3f} | {tb} |")
        md.append("")
        # confusão dentro do grupo "redução" (5 classes)
        ids = [i for i in rot if i in preds["CNN"] and GRUPO_DA_CLASSE[rot[i]["classe"]] == "reducao"
               and preds["CNN"][i]["grupo"] == "reducao"]
        if ids:
            red = ["estriccao", "trinca", "junta_fria"]
            M = np.zeros((3, 3), int)
            for i in ids:
                pc = preds["CNN"][i]["classe"]
                if pc in red:
                    M[red.index(rot[i]["classe"]), red.index(pc)] += 1
            md += ["**Dentro do grupo \"redução\" (defeitos detectados como redução pela CNN), "
                   "qual tipo ela atribui?** Linhas: tipo real; colunas: tipo previsto.", "",
                   "| | estricção | trinca | junta fria |", "|---|---|---|---|"]
            for k, c in enumerate(red):
                tot = max(M[k].sum(), 1)
                md.append(f"| {c} | " + " | ".join(f"{M[k, j] / tot:.2f}" for j in range(3)) + " |")
            md.append("")

    texto = "\n".join(md)
    with open(os.path.join(a.saida, "relatorio_analise.md"), "w", encoding="utf-8") as fh:
        fh.write(texto + "\n")
    with open(os.path.join(a.saida, "metricas_analise.json"), "w", encoding="utf-8") as fh:
        json.dump(dict(comparacao=comps, logistica=logs_), fh, indent=2, ensure_ascii=False)
    try:
        figura_comparacao(comps, a.saida)
        figuras(rot, preds, a.saida)
    except Exception as e:  # pragma: no cover
        log(f"[AVISO] figuras não geradas: {e}")
    log(texto)
    log(f"\nresultados em {a.saida}\nfim: OK")


if __name__ == "__main__":
    main()
