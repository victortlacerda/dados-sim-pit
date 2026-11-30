#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
treinar_cnn.py — Treino de uma rede neural convolucional 1D (CNN) nos refletogramas
=================================================================================

O QUE ESTE PROGRAMA FAZ
-----------------------
Lê o banco gerado por `simulador_pit.py gerar`, treina uma CNN 1D e avalia:
  * no split "teste" do próprio banco (mesma distribuição do treino);
  * nos bancos fora da distribuição (OOD), se informados.

A rede aprende TRÊS coisas ao mesmo tempo (aprendizado multitarefa):
  1. a CLASSE da estaca (íntegra, estricção, bulbo, trinca, junta fria);
  2. o β de Rausche e Goble (razão de impedâncias do defeito; 1,0 na íntegra);
  3. a PROFUNDIDADE do defeito, z/L (só nas estacas com defeito).

A teoria de cada escolha está em docs/12_treino_cnn.md.

COMANDOS
--------
  python treinar_cnn.py --banco banco_pit                      # treino completo
  python treinar_cnn.py --banco banco_pit --epocas 3 --max-treino 20000   # teste rápido
  python treinar_cnn.py --banco banco_pit --ood banco_ood_ruido banco_ood_solo
  python treinar_cnn.py --avaliar resultados_cnn/modelo.pt --banco banco_pit   # só avaliar
  python treinar_cnn.py --banco banco_pit --recomecar          # ignora treino salvo e começa do zero

Se o treino parar no meio, rode o MESMO comando de novo: ele continua de onde
parou (estado_treino.pt), com resultado idêntico ao de um treino sem interrupção.

SAÍDAS (pasta --saida, padrão resultados_cnn/)
----------------------------------------------
  modelo.pt               pesos da melhor época + normalização + configuração
  estado_treino.pt        estado completo da última época (para retomar)
  treino.log              registro, com data e hora, de cada época e de qualquer erro
  historico.csv           perda e métricas de treino/validação por época
  curvas_treino.png       gráfico do histórico
  relatorio.txt           relatório completo (teste e OOD)
  metricas.json           as mesmas métricas em formato de máquina
  matriz_confusao.png     matriz de confusão normalizada do teste
  detectabilidade.png     recall por h/λ e por severidade
  predicoes_teste.csv     uma linha por sinal de teste: real × previsto

DEPENDÊNCIAS: torch (CPU basta), numpy, matplotlib, simulador_pit.py na mesma pasta.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import sys
import time

import numpy as np

try:
    import torch
    import torch.nn as nn
    import torch.nn.functional as Fnn
except ImportError:  # pragma: no cover
    sys.exit("[ERRO] PyTorch não instalado. Rode 00_instalar.bat (ou: pip install torch).")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import simulador_pit as sp  # noqa: E402

CLASSES = sp.CLASSES
AZUL = sp.AZUL
# colunas do rotulos.csv usadas no treino e na avaliação
COLUNAS = ("id", "grupo", "realizacao", "split", "classe", "severidade", "perfil",
           "beta_RG", "faixa_beta_RG", "z_rel_defeito", "L", "comp_sobre_lambda")


# ===========================================================================
# 0. REGISTRO EM ARQUIVO E PROTEÇÃO CONTRA SUSPENSÃO
# ===========================================================================
_ARQ_LOG = None


def log(msg=""):
    """Escreve na tela E no arquivo <saida>/treino.log (com data e hora no arquivo)."""
    print(msg, flush=True)
    if _ARQ_LOG:
        with open(_ARQ_LOG, "a", encoding="utf-8") as fh:
            for linha in str(msg).splitlines() or [""]:
                fh.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}  {linha}\n")


def impedir_suspensao(ativo):
    """
    No Windows, pede ao sistema para NÃO suspender enquanto o treino roda
    (SetThreadExecutionState). É desfeito ao terminar. Não impede a suspensão
    por fechar a tampa do notebook, nem o desligamento manual.
    Em outros sistemas, não faz nada.
    """
    if os.name != "nt":
        return
    try:
        import ctypes
        ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001
        flags = ES_CONTINUOUS | (ES_SYSTEM_REQUIRED if ativo else 0)
        ctypes.windll.kernel32.SetThreadExecutionState(flags)
    except Exception:
        pass


# ===========================================================================
# 1. DADOS
# ===========================================================================
def _float(x, nan=np.nan):
    try:
        return float(x)
    except (TypeError, ValueError):
        return nan


def preparar(banco, split, max_n=None, seed=0):
    """
    Carrega um split do banco e devolve (X, y, beta, zrel, rot):
      X    (n, 512)  refletograma (float32)
      y    (n,)      classe 0..4
      beta (n,)      β de Rausche e Goble
      zrel (n,)      z/L do centro do defeito (NaN na estaca íntegra)
    max_n limita o nº de sinais (sorteio fixo pela semente), útil para testes rápidos.
    """
    d = sp.carregar_banco(banco, split=split, colunas=COLUNAS)
    X, y, rot = d["X_refl"], d["y"], d["rot"]
    if max_n and len(y) > max_n:
        idx = np.sort(np.random.default_rng(seed).choice(len(y), max_n, replace=False))
        X, y, rot = X[idx], y[idx], [rot[i] for i in idx]
    beta = np.array([_float(r.get("beta_RG"), 1.0) for r in rot], np.float32)
    zrel = np.array([_float(r.get("z_rel_defeito")) for r in rot], np.float32)
    return X.astype(np.float32), y.astype(np.int64), beta, zrel, rot


class Normalizador:
    """
    Padronização global da amplitude: x' = clip(x, ±LIM) / desvio.
    O desvio é calculado SÓ no treino e gravado junto com o modelo, para que
    validação, teste e uso futuro recebam exatamente a mesma transformação.
    O corte em ±LIM evita que raros picos amplificados dominem o treino.
    """
    LIM = 8.0

    def __init__(self, desvio=None):
        self.desvio = desvio

    def ajustar(self, X, n_max=50000):
        """Desvio-padrão (após o corte) estimado em até n_max sinais do treino."""
        Xa = X[:n_max] if len(X) > n_max else X
        self.desvio = float(np.std(np.clip(Xa, -self.LIM, self.LIM))) + 1e-6
        return self

    def __call__(self, X):
        """Aplica no próprio array (sem cópia extra, para economizar memória)."""
        np.clip(X, -self.LIM, self.LIM, out=X)
        X /= self.desvio
        return X


def tensor_sinais(Xn):
    """Sinais normalizados como tensor (n, 512), compartilhando a memória do array."""
    return torch.from_numpy(np.ascontiguousarray(Xn, dtype=np.float32))


_POS = {}


def com_posicao(xb):
    """
    Monta a entrada da rede para um LOTE, com 2 canais:
      canal 0: refletograma normalizado
      canal 1: posição z/L de cada ponto (0 → 1,30)
    O canal de posição informa à rede ONDE está cada ponto, o que uma
    convolução sozinha não sabe (ela é invariante à translação).
    É montado lote a lote para não duplicar o banco inteiro na memória.
    """
    m = xb.shape[1]
    if m not in _POS:
        _POS[m] = torch.linspace(0, 1.3, m)
    return torch.stack([xb, _POS[m].expand_as(xb)], dim=1)


def tensor_entrada(Xn):
    """Entrada completa (n, 2, 512) — usada só em testes e conjuntos pequenos."""
    return com_posicao(tensor_sinais(np.array(Xn, dtype=np.float32)))


# ===========================================================================
# 2. REDE
# ===========================================================================
class BlocoResidual(nn.Module):
    """
    Conv(k) → BN → ReLU → Conv(k) → BN, somado à entrada (atalho), → ReLU → MaxPool(2).
    O atalho ("residual") facilita o treino de redes mais profundas.
    O MaxPool divide o comprimento por 2: cada bloco "enxerga" trechos maiores do sinal.
    """
    def __init__(self, c_in, c_out, k=5):
        super().__init__()
        self.c1 = nn.Conv1d(c_in, c_out, k, padding=k // 2, bias=False)
        self.b1 = nn.BatchNorm1d(c_out)
        self.c2 = nn.Conv1d(c_out, c_out, k, padding=k // 2, bias=False)
        self.b2 = nn.BatchNorm1d(c_out)
        self.atalho = (nn.Identity() if c_in == c_out else
                       nn.Sequential(nn.Conv1d(c_in, c_out, 1, bias=False), nn.BatchNorm1d(c_out)))
        self.pool = nn.MaxPool1d(2)

    def forward(self, x):
        h = Fnn.relu(self.b1(self.c1(x)))
        h = self.b2(self.c2(h))
        return self.pool(Fnn.relu(h + self.atalho(x)))


class PITNet(nn.Module):
    """
    CNN 1D multitarefa para refletogramas de 512 pontos.

      entrada (2 × 512)
      → convolução inicial k=7, passo 2, 24 canais          (comprimento 512 → 256)
      → 4 blocos residuais: 24→32→48→64→96 canais           (256 → 128 → 64 → 32 → 16)
      → pooling global (média e máximo, concatenados: 192 valores)
      → camada densa de 128 com dropout
      → três cabeças: classe (5 logits), β (1 valor), z/L (1 valor)

    O passo 2 na entrada e as larguras moderadas deixam a rede ~3x mais rápida
    em CPU que a versão (32, 48, 64, 96, 128) sem passo (medido: docs/12, seção 12.3).
    Cada ponto após o passo 2 vale 0,5 % de L, muito menor que o pulso (~25 % de L).
    """
    def __init__(self, n_classes=5, largura=(24, 32, 48, 64, 96), dropout=0.2, passo=2):
        super().__init__()
        c0 = largura[0]
        self.entrada = nn.Sequential(nn.Conv1d(2, c0, 7, stride=passo, padding=3, bias=False),
                                     nn.BatchNorm1d(c0), nn.ReLU())
        blocos = []
        for a, b in zip(largura[:-1], largura[1:]):
            blocos.append(BlocoResidual(a, b))
        self.blocos = nn.Sequential(*blocos)
        self.denso = nn.Sequential(nn.Dropout(dropout), nn.Linear(2 * largura[-1], 128), nn.ReLU(),
                                   nn.Dropout(dropout))
        self.cab_classe = nn.Linear(128, n_classes)
        self.cab_beta = nn.Linear(128, 1)
        self.cab_z = nn.Linear(128, 1)

    def forward(self, x):
        h = self.blocos(self.entrada(x))
        h = torch.cat([h.mean(dim=2), h.amax(dim=2)], dim=1)
        h = self.denso(h)
        return self.cab_classe(h), self.cab_beta(h).squeeze(1), self.cab_z(h).squeeze(1)


def n_parametros(modelo):
    return sum(p.numel() for p in modelo.parameters())


# ===========================================================================
# 3. PERDA, TREINO E PREVISÃO
# ===========================================================================
def perda_total(saida, y, beta, zrel, pesos):
    """
    L = CE(classe) + w_β · MSE(β) + w_z · MSE(z/L, só estacas com defeito)
    CE com label smoothing 0,05 (a rede não fica "certa demais" em sinais ambíguos).
    """
    logit, b_hat, z_hat = saida
    l_cls = Fnn.cross_entropy(logit, y, label_smoothing=0.05)
    l_beta = Fnn.mse_loss(b_hat, beta)
    m = ~torch.isnan(zrel)
    l_z = Fnn.mse_loss(z_hat[m], zrel[m]) if m.any() else torch.zeros((), device=logit.device)
    return l_cls + pesos[0] * l_beta + pesos[1] * l_z, (l_cls.item(), l_beta.item(), l_z.item())


@torch.no_grad()
def prever(modelo, Xt, lote=1024):
    """Previsões em lotes a partir dos sinais (n, 512): (classe, probabilidades, β, z/L)."""
    modelo.eval()
    ps, bs, zs = [], [], []
    for i in range(0, len(Xt), lote):
        lg, b, z = modelo(com_posicao(Xt[i:i + lote]))
        ps.append(torch.softmax(lg, 1)); bs.append(b); zs.append(z)
    P = torch.cat(ps).numpy()
    return P.argmax(1), P, torch.cat(bs).numpy(), torch.cat(zs).numpy()


# argumentos que precisam ser iguais para continuar um treino interrompido
CHAVES_RETOMADA = ("epocas", "lote", "lr", "weight_decay", "dropout", "peso_beta", "peso_z",
                   "ruido_aug", "max_treino", "seed")


def _compativel(args_antigos, a):
    """O treino salvo foi feito com os mesmos parâmetros e no mesmo banco?"""
    if os.path.normcase(os.path.abspath(args_antigos.get("banco", ""))) != \
            os.path.normcase(os.path.abspath(a.banco)):
        return False, "banco diferente"
    for k in CHAVES_RETOMADA:
        if k in args_antigos and args_antigos[k] != getattr(a, k):
            return False, f"parâmetro '{k}' diferente ({args_antigos[k]} → {getattr(a, k)})"
    return True, ""


def _salvar_estado(arq, **dados):
    """Grava o estado completo do treino de forma atômica (nunca fica arquivo pela metade)."""
    tmp = arq + ".tmp"
    torch.save(dados, tmp)
    os.replace(tmp, arq)


def treinar(a):
    """
    Treina a rede (docs/12, seção 12.9).
      - Se a pasta --saida tem estado_treino.pt de um treino interrompido com os
        mesmos parâmetros, CONTINUA de onde parou, de forma exata: pesos,
        otimizador, agenda da taxa de aprendizado, histórico e gerador aleatório.
        O resultado é idêntico ao de um treino sem interrupção.
      - Se a pasta tem resultados sem esse estado (versão anterior do script),
        eles são guardados em <saida>_v1 (ou _v2, ...) e o treino começa do zero.
      - --recomecar faz o mesmo de propósito: guarda o que existe e começa do zero.
    """
    torch.manual_seed(a.seed)
    np.random.seed(a.seed)
    torch.set_num_threads(a.threads)
    os.makedirs(a.saida, exist_ok=True)
    t_ini = time.time()
    arq_modelo = os.path.join(a.saida, "modelo.pt")
    arq_estado = os.path.join(a.saida, "estado_treino.pt")

    log("Carregando dados...")
    Xtr, ytr, btr, ztr, _ = preparar(a.banco, "treino", a.max_treino, a.seed)
    Xva, yva, bva, zva, _ = preparar(a.banco, "val", a.max_val, a.seed)
    if len(yva) == 0:
        sys.exit("[ERRO] banco sem split 'val'. Gere com a versão atual do simulador (03_gerar_banco.bat).")

    modelo = PITNet(dropout=a.dropout)
    otim = torch.optim.AdamW(modelo.parameters(), lr=a.lr, weight_decay=a.weight_decay)
    passos_ep = math.ceil(len(ytr) / a.lote)
    sched = torch.optim.lr_scheduler.OneCycleLR(otim, max_lr=a.lr, total_steps=a.epocas * passos_ep,
                                                pct_start=0.15)
    hist, melhor, sem_melhora, inicio, desvio = [], -1.0, 0, 1, None

    # ---- retomada ou começo do zero ---------------------------------------
    retomou = False
    if not a.recomecar and os.path.exists(arq_estado):
        est = torch.load(arq_estado, map_location="cpu", weights_only=False)
        ok, motivo = _compativel(est["args"], a)
        if ok:
            modelo.load_state_dict(est["modelo"]); otim.load_state_dict(est["otim"])
            sched.load_state_dict(est["sched"]); torch.set_rng_state(est["rng"])
            hist, melhor, sem_melhora = est["hist"], est["melhor"], est["sem_melhora"]
            desvio, inicio = est["desvio"], est["epoca"] + 1
            if est.get("concluido"):
                inicio = a.epocas + 1
            retomou = True
            log(f"RETOMANDO o treino salvo: {est['epoca']} épocas feitas, melhor validação {melhor:.3f}.")
        else:
            log(f"[AVISO] o treino salvo em {a.saida} usou outros parâmetros ({motivo}).")
    existentes = [n for n in ("modelo.pt", "historico.csv", "estado_treino.pt")
                  if os.path.exists(os.path.join(a.saida, n))]
    if not retomou and existentes:
        # resultados que não serão continuados (versão anterior do script, parâmetros
        # diferentes ou --recomecar): guardados em <saida>_v1, _v2, ... — nada é apagado
        k = 1
        while os.path.exists(f"{os.path.normpath(a.saida)}_v{k}"):
            k += 1
        destino = f"{os.path.normpath(a.saida)}_v{k}"
        os.makedirs(destino)
        for nome in os.listdir(a.saida):
            if nome != os.path.basename(_ARQ_LOG or ""):
                os.replace(os.path.join(a.saida, nome), os.path.join(destino, nome))
        log(f"Resultados anteriores guardados em {destino} (nada foi apagado). Treinando do zero.")

    norm = Normalizador(desvio) if desvio else Normalizador().ajustar(Xtr)
    Ttr, Tva = tensor_sinais(norm(Xtr)), tensor_sinais(norm(Xva))   # mesma memória, sem cópia
    ytr_t, btr_t, ztr_t = map(torch.from_numpy, (ytr, btr, ztr))
    log(f"treino: {len(ytr)} sinais | validação: {len(yva)} | parâmetros da rede: "
        f"{n_parametros(modelo):,} | threads: {a.threads} | épocas {inicio} a {a.epocas}")
    pesos = (a.peso_beta, a.peso_z)

    def salvar(ep, concluido=False):
        _salvar_estado(arq_estado, modelo=modelo.state_dict(), otim=otim.state_dict(),
                       sched=sched.state_dict(), rng=torch.get_rng_state(), hist=hist,
                       melhor=melhor, sem_melhora=sem_melhora, desvio=norm.desvio, epoca=ep,
                       args=vars(a), concluido=concluido)

    impedir_suspensao(True)
    try:
        for ep in range(inicio, a.epocas + 1):
            t0 = time.time()
            modelo.train()
            perm = torch.randperm(len(ytr_t))
            soma, n_lotes = np.zeros(4), 0
            for i in range(0, len(perm), a.lote):
                j = perm[i:i + a.lote]
                xb = Ttr[j]                  # indexação cria uma cópia só do lote
                if a.ruido_aug > 0:          # aumento de dados: ruído extra só no treino
                    xb += a.ruido_aug * torch.randn_like(xb)
                saida = modelo(com_posicao(xb))
                L, partes = perda_total(saida, ytr_t[j], btr_t[j], ztr_t[j], pesos)
                otim.zero_grad(set_to_none=True)
                L.backward()
                nn.utils.clip_grad_norm_(modelo.parameters(), 5.0)
                otim.step()
                sched.step()
                soma += [L.item(), *partes]
                n_lotes += 1
            # validação
            cls_va, _, b_va, z_va = prever(modelo, Tva)
            acc_va = float(np.mean(cls_va == yva))
            mae_b = float(np.mean(np.abs(b_va - bva)))
            mz = ~np.isnan(zva)
            mae_z = float(np.mean(np.abs(z_va[mz] - zva[mz]))) if mz.any() else np.nan
            lt = soma / n_lotes
            hist.append(dict(epoca=ep, perda=lt[0], perda_classe=lt[1], perda_beta=lt[2], perda_z=lt[3],
                             acc_val=acc_va, mae_beta_val=mae_b, mae_zrel_val=mae_z,
                             lr=sched.get_last_lr()[0], seg=time.time() - t0))
            marca = ""
            if acc_va > melhor:
                melhor, sem_melhora, marca = acc_va, 0, "  ← melhor (salvo)"
                torch.save(dict(estado=modelo.state_dict(), desvio=norm.desvio, dropout=a.dropout,
                                epoca=ep, acc_val=acc_va, args=vars(a), classes=CLASSES), arq_modelo)
            else:
                sem_melhora += 1
            parar = sem_melhora >= a.paciencia
            salvar(ep, concluido=parar or ep == a.epocas)
            _gravar_historico(hist, a.saida)
            log(f"época {ep:>3d}/{a.epocas}  perda {lt[0]:.3f}  | val: acurácia {acc_va:.3f}  "
                f"MAE β {mae_b:.3f}  MAE z/L {mae_z:.3f}  | {(time.time() - t0) / 60:.1f} min{marca}")
            if parar:
                log(f"Parada antecipada: {a.paciencia} épocas sem melhorar na validação.")
                break
    finally:
        impedir_suspensao(False)
    if inicio > a.epocas:
        log("Treino já estava concluído; indo direto para a avaliação.")
    log(f"Treino concluído ({(time.time() - t_ini) / 60:.1f} min nesta execução). "
        f"Melhor acurácia de validação: {melhor:.3f}")
    if hist:
        _grafico_historico(hist, a.saida)
    return arq_modelo


def _gravar_historico(hist, pasta):
    with open(os.path.join(pasta, "historico.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(hist[0].keys()))
        w.writeheader()
        w.writerows(hist)


def _grafico_historico(hist, pasta):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception:
        return
    ep = [h["epoca"] for h in hist]
    fig, ax = plt.subplots(1, 3, figsize=(13, 3.6))
    ax[0].plot(ep, [h["perda"] for h in hist], "o-", color=AZUL, label="total")
    ax[0].plot(ep, [h["perda_classe"] for h in hist], ":", color="0.4", label="classe (CE)")
    ax[0].set_title("Perda de treino", loc="left"); ax[0].legend(fontsize=8)
    ax[1].plot(ep, [h["acc_val"] for h in hist], "o-", color=AZUL)
    ax[1].set_title("Acurácia na validação", loc="left"); ax[1].set_ylim(0, 1)
    ax[2].plot(ep, [h["mae_beta_val"] for h in hist], "o-", color=AZUL, label="β")
    ax[2].plot(ep, [h["mae_zrel_val"] for h in hist], "s--", color="0.4", label="z/L")
    ax[2].set_title("Erro médio absoluto na validação", loc="left"); ax[2].legend(fontsize=8)
    for x in ax:
        x.set_xlabel("época"); x.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(os.path.join(pasta, "curvas_treino.png"), dpi=130)
    plt.close(fig)


# ===========================================================================
# 4. AVALIAÇÃO
# ===========================================================================
def carregar_modelo(arq):
    ck = torch.load(arq, map_location="cpu", weights_only=False)
    modelo = PITNet(dropout=ck.get("dropout", 0.2))
    modelo.load_state_dict(ck["estado"])
    modelo.eval()
    return modelo, Normalizador(ck["desvio"]), ck


def avaliar_conjunto(modelo, norm, banco, split, rotulo):
    """Métricas de classificação, de β e de profundidade num conjunto."""
    X, y, beta, zrel, rot = preparar(banco, split)
    if len(y) == 0:
        return None
    cls, P, b_hat, z_hat = prever(modelo, tensor_sinais(norm(X)))
    m_def = ~np.isnan(zrel)
    L = np.array([_float(r.get("L")) for r in rot])
    mat = np.zeros((len(CLASSES), len(CLASSES)), int)
    for yi, pi in zip(y, cls):
        mat[yi, pi] += 1
    por_classe = {}
    for k, c in enumerate(CLASSES):
        tp = mat[k, k]
        prec = tp / mat[:, k].sum() if mat[:, k].sum() else 0.0
        rec = tp / mat[k].sum() if mat[k].sum() else 0.0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
        por_classe[c] = dict(precisao=prec, recall=rec, f1=f1, n=int(mat[k].sum()))
    # faixa de β (Rausche e Goble) prevista a partir do β estimado
    faixa_real = [r.get("faixa_beta_RG", "") for r in rot]
    faixa_prev = [sp.faixa_beta(float(b)) if abs(b - 1) > 0.05 else "uniforme" for b in b_hat]
    met = dict(
        conjunto=rotulo, n=int(len(y)), acuracia=float(np.mean(cls == y)),
        f1_macro=float(np.mean([v["f1"] for v in por_classe.values()])),
        por_classe=por_classe, matriz_confusao=mat.tolist(),
        mae_beta=float(np.mean(np.abs(b_hat - beta))),
        mae_beta_defeitos=float(np.mean(np.abs(b_hat[m_def] - beta[m_def]))) if m_def.any() else None,
        acerto_faixa_beta=float(np.mean([a == b for a, b in zip(faixa_real, faixa_prev)])),
        mae_zrel=float(np.mean(np.abs(z_hat[m_def] - zrel[m_def]))) if m_def.any() else None,
        mae_z_m=float(np.mean(np.abs(z_hat[m_def] - zrel[m_def]) * L[m_def])) if m_def.any() else None,
    )
    extra = dict(y=y, cls=cls, P=P, b_hat=b_hat, z_hat=z_hat, beta=beta, zrel=zrel, rot=rot)
    return met, extra


def texto_metricas(met):
    l = [f"=== {met['conjunto']} — {met['n']} sinais ===",
         f"acurácia {met['acuracia']:.3f} | F1 macro {met['f1_macro']:.3f}",
         f"{'classe':>11s} {'precisão':>9s} {'recall':>7s} {'F1':>6s} {'n':>7s}"]
    for c, v in met["por_classe"].items():
        l.append(f"{c:>11s} {v['precisao']:9.3f} {v['recall']:7.3f} {v['f1']:6.3f} {v['n']:7d}")
    l.append("matriz de confusão (linhas = real, colunas = prevista):")
    l.append("            " + " ".join(f"{c[:10]:>10s}" for c in CLASSES))
    for c, li in zip(CLASSES, met["matriz_confusao"]):
        l.append(f"{c[:10]:>11s} " + " ".join(f"{x:>10d}" for x in li))
    l.append(f"β (Rausche-Goble): MAE {met['mae_beta']:.3f} em todos"
             + (f", {met['mae_beta_defeitos']:.3f} só nos defeitos" if met["mae_beta_defeitos"] is not None else "")
             + f" | acerto da faixa de β: {met['acerto_faixa_beta']:.3f}")
    if met["mae_zrel"] is not None:
        l.append(f"profundidade do defeito: MAE {met['mae_zrel']:.3f} em z/L ≈ {met['mae_z_m']:.2f} m")
    return "\n".join(l)


def avaliar(a, arq_modelo):
    modelo, norm, ck = carregar_modelo(arq_modelo)
    os.makedirs(a.saida, exist_ok=True)
    log(f"\nAvaliando {arq_modelo} (época {ck['epoca']}, acurácia de validação {ck['acc_val']:.3f})")
    textos, todas = [], []
    res = avaliar_conjunto(modelo, norm, a.banco, "teste", "teste (mesma distribuição)")
    if res is None:
        sys.exit("[ERRO] banco sem split 'teste'.")
    met_te, ex_te = res
    textos.append(texto_metricas(met_te)); todas.append(met_te)
    for pasta in a.ood:
        r = avaliar_conjunto(modelo, norm, pasta, None, f"fora da distribuição: {os.path.basename(os.path.normpath(pasta))}")
        if r:
            textos.append(texto_metricas(r[0])); todas.append(r[0])
    texto = "\n\n".join(textos)
    log(texto)
    with open(os.path.join(a.saida, "relatorio.txt"), "w", encoding="utf-8") as fh:
        fh.write(texto + "\n")
    with open(os.path.join(a.saida, "metricas.json"), "w", encoding="utf-8") as fh:
        json.dump(todas, fh, indent=2, ensure_ascii=False)
    with open(os.path.join(a.saida, "predicoes_teste.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["id", "grupo", "classe_real", "classe_prevista", "prob_prevista",
                    "beta_real", "beta_previsto", "zrel_real", "zrel_previsto"])
        for r, yi, ci, p, b, bh, z, zh in zip(ex_te["rot"], ex_te["y"], ex_te["cls"], ex_te["P"],
                                              ex_te["beta"], ex_te["b_hat"], ex_te["zrel"], ex_te["z_hat"]):
            w.writerow([r.get("id"), r.get("grupo"), CLASSES[yi], CLASSES[ci], f"{p[ci]:.3f}",
                        f"{b:.3f}", f"{bh:.3f}", "" if np.isnan(z) else f"{z:.3f}", f"{zh:.3f}"])
    _graficos_avaliacao(met_te, ex_te, a.saida)
    log(f"\nresultados em {a.saida}")


def _graficos_avaliacao(met, ex, pasta):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception:
        return
    # matriz de confusão normalizada por linha
    M = np.array(met["matriz_confusao"], float)
    Mn = M / np.maximum(M.sum(1, keepdims=True), 1)
    fig, ax = plt.subplots(figsize=(5.6, 4.8))
    im = ax.imshow(Mn, cmap="Blues", vmin=0, vmax=1)
    for i in range(len(CLASSES)):
        for j in range(len(CLASSES)):
            ax.text(j, i, f"{Mn[i, j]:.2f}", ha="center", va="center",
                    color="white" if Mn[i, j] > 0.55 else "black", fontsize=9)
    ax.set_xticks(range(len(CLASSES)), CLASSES, rotation=30, ha="right")
    ax.set_yticks(range(len(CLASSES)), CLASSES)
    ax.set_xlabel("prevista"); ax.set_ylabel("real")
    ax.set_title(f"CNN — teste (acurácia {met['acuracia']:.3f})", loc="left")
    fig.colorbar(im, fraction=0.046)
    fig.tight_layout()
    fig.savefig(os.path.join(pasta, "matriz_confusao.png"), dpi=130)
    plt.close(fig)

    # detectabilidade: recall por h/λ (log) e por severidade
    y, cls, rot = ex["y"], ex["cls"], ex["rot"]
    hl = np.array([_float(r.get("comp_sobre_lambda")) for r in rot])
    sev = np.array([_float(r.get("severidade")) for r in rot])
    ok = cls == y
    fig, ax = plt.subplots(1, 2, figsize=(12, 4))
    cmap = plt.get_cmap("Blues")
    for k, nome in enumerate(CLASSES[1:], start=1):
        m = y == k
        if m.sum() < 20:
            continue
        cor = cmap(0.35 + 0.15 * k)
        for eixo, var in ((0, hl), (1, sev)):
            q = np.quantile(var[m], np.linspace(0, 1, 6))
            xs, ys = [], []
            for i in range(5):
                mm = m & (var >= q[i]) & (var <= q[i + 1])
                if mm.sum():
                    xs.append(np.median(var[mm])); ys.append(ok[mm].mean())
            ax[eixo].plot(xs, ys, "o-", color=cor, label=nome)
    ax[0].set_xscale("log"); ax[0].set_xlabel("comprimento do defeito / comprimento de onda (h/λ)")
    ax[1].set_xlabel("severidade (significado por tipo: docs/03)")
    for x in ax:
        x.set_ylabel("recall"); x.set_ylim(0, 1.02); x.grid(alpha=0.3); x.legend(fontsize=8)
        x.axhline(0.2, color="k", ls=":", lw=0.8)
    ax[0].set_title("Detectabilidade × h/λ (quintis)", loc="left")
    ax[1].set_title("Detectabilidade × severidade (quintis)", loc="left")
    fig.tight_layout()
    fig.savefig(os.path.join(pasta, "detectabilidade.png"), dpi=130)
    plt.close(fig)


# ===========================================================================
# 5. LINHA DE COMANDO
# ===========================================================================
def main():
    global _ARQ_LOG
    ap = argparse.ArgumentParser(description="Treino de CNN 1D multitarefa nos refletogramas do PIT")
    ap.add_argument("--banco", default="banco_pit", help="banco principal (com splits)")
    ap.add_argument("--ood", nargs="*", default=[], help="bancos fora da distribuição para avaliar")
    ap.add_argument("--saida", default="resultados_cnn", help="pasta de resultados")
    ap.add_argument("--avaliar", default="", help="só avalia este modelo.pt (não treina)")
    ap.add_argument("--recomecar", action="store_true",
                    help="ignora treino interrompido na pasta --saida e treina do zero")
    ap.add_argument("--epocas", type=int, default=30)
    ap.add_argument("--paciencia", type=int, default=6, help="épocas sem melhora até parar")
    ap.add_argument("--lote", type=int, default=256, help="sinais por passo de otimização")
    ap.add_argument("--lr", type=float, default=3e-3, help="taxa de aprendizado máxima (OneCycle)")
    ap.add_argument("--weight-decay", type=float, default=1e-4)
    ap.add_argument("--dropout", type=float, default=0.2)
    ap.add_argument("--peso-beta", type=float, default=2.0, help="peso da perda de β")
    ap.add_argument("--peso-z", type=float, default=2.0, help="peso da perda de z/L")
    ap.add_argument("--ruido-aug", type=float, default=0.02, help="ruído extra de aumento de dados (0 = desliga)")
    ap.add_argument("--max-treino", type=int, default=0, help="limita os sinais de treino (0 = todos)")
    ap.add_argument("--max-val", type=int, default=20000, help="limita os sinais de validação")
    ap.add_argument("--threads", type=int, default=max(1, os.cpu_count() or 1))
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    os.makedirs(a.saida, exist_ok=True)
    _ARQ_LOG = os.path.join(a.saida, "avaliacao.log" if a.avaliar else "treino.log")
    log("=" * 70)
    log("início: python " + " ".join(sys.argv))
    try:
        arq = a.avaliar or treinar(a)
        avaliar(a, arq)
        log("fim: OK")
    except KeyboardInterrupt:
        log("[INTERROMPIDO] pelo usuário (Ctrl+C ou janela fechada). "
            "Rode de novo para continuar de onde parou.")
        raise
    except SystemExit:
        raise
    except Exception:
        import traceback
        log("[ERRO] o programa parou com este erro:\n" + traceback.format_exc())
        raise


if __name__ == "__main__":
    main()
