"""
Testes da rede neural (treinar_cnn.py). São pulados se o PyTorch não estiver instalado.
Ver docs/12_treino_cnn.md.
"""
import os
import sys

import numpy as np
import pytest

torch = pytest.importorskip("torch")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import treinar_cnn as tc  # noqa: E402


def test_formato_das_saidas():
    """Entrada (n, 2, 512) → logits (n, 5), β (n,), z/L (n,)."""
    m = tc.PITNet()
    lg, b, z = m(torch.randn(4, 2, 512))
    assert lg.shape == (4, 5) and b.shape == (4,) and z.shape == (4,)


def test_entrada_tem_canal_de_posicao():
    """O 2º canal é a posição z/L, de 0 a 1,30."""
    T = tc.tensor_entrada(np.zeros((3, 512), np.float32))
    assert T.shape == (3, 2, 512)
    assert abs(float(T[0, 1, 0])) < 1e-6 and abs(float(T[0, 1, -1]) - 1.3) < 1e-5


def test_perda_ignora_z_da_estaca_integra():
    """z/L = NaN (íntegra) não entra na perda e não gera NaN."""
    m = tc.PITNet()
    saida = m(torch.randn(2, 2, 512))
    y = torch.tensor([0, 1])
    beta = torch.tensor([1.0, 0.5])
    z = torch.tensor([float("nan"), 0.4])
    L, partes = tc.perda_total(saida, y, beta, z, (2.0, 2.0))
    assert torch.isfinite(L)


def test_normalizador_usa_so_o_treino():
    """O desvio é ajustado no treino e aplicado igual em outros conjuntos."""
    rng = np.random.default_rng(0)
    n = tc.Normalizador().ajustar(rng.normal(0, 2, (100, 512)))
    assert 1.8 < n.desvio < 2.2
    assert np.allclose(n(np.full((1, 512), 2.0)), 2.0 / n.desvio)


def test_um_passo_de_treino_reduz_a_perda():
    """Sanidade: alguns passos num lote fixo reduzem a perda (a rede aprende)."""
    torch.manual_seed(0)
    m = tc.PITNet(dropout=0.0)
    x = torch.randn(32, 2, 512)
    y = torch.randint(0, 5, (32,))
    beta = torch.rand(32)
    z = torch.rand(32)
    opt = torch.optim.Adam(m.parameters(), 1e-3)
    l0 = None
    for _ in range(15):
        L, _ = tc.perda_total(m(x), y, beta, z, (2.0, 2.0))
        l0 = L.item() if l0 is None else l0
        opt.zero_grad(); L.backward(); opt.step()
    assert L.item() < l0


def _rodar(*args):
    import subprocess
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    r = subprocess.run([sys.executable, *args], cwd=raiz, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    return r.stdout


def test_retomada_e_arquivamento(tmp_path):
    """
    1) treino concluído + rodar de novo → retoma o estado e vai direto à avaliação;
    2) pasta só com modelo.pt + historico.csv (versão antiga) → guardada em _v1.
    """
    banco, saida = str(tmp_path / "b"), str(tmp_path / "r")
    _rodar("simulador_pit.py", "gerar", "--n", "100", "--realizacoes", "1", "--saida", banco,
           "--nproc", "1", "--sem-tempo", "--tam-parte", "100")
    comuns = ["treinar_cnn.py", "--banco", banco, "--epocas", "1", "--saida", saida, "--threads", "1"]
    _rodar(*comuns)
    assert os.path.exists(os.path.join(saida, "estado_treino.pt"))
    out = _rodar(*comuns)
    assert "RETOMANDO" in out and "já estava concluído" in out
    os.remove(os.path.join(saida, "estado_treino.pt"))          # simula a versão antiga
    out = _rodar(*comuns)
    assert "guardados em" in out
    assert os.path.exists(os.path.join(str(tmp_path / "r_v1"), "modelo.pt"))
