"""Calibração dos limiares do plano carregar-sessao-analise-fastf1 (passo 13).

Varre o limiar de 107 % (validade das voltas de qualificação) e o de consistência (70 %)
nas três sessões de teste e imprime duas tabelas em Markdown.

Uso:  .venv/bin/python ferramentas/calibrar_limiares.py > docs/calibracao_limiares.md
"""
import os
import sys

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, RAIZ)

import analise  # noqa: E402
import config  # noqa: E402
from formato_dados import referencia_sessao  # noqa: E402

PARES = {"qualificacao": ("VER", "LEC"), "corrida": ("GAS", "ANT"), "circuito_rapido": ("GAS", "LEC")}
LIMIARES_107 = [1.05, 1.07, 1.10]
LIMIARES_CONS = [0.60, 0.70, 0.80]


def main() -> None:
    print("## Limiar de 107 % (validade das voltas)\n")
    print("| Sessão | Limiar | Voltas válidas | Excluídas pelo 107 % | Padrões (de 0,70) |")
    print("|---|---|---|---|---|")
    for nome, (pasta, ano, gp, ses) in config.SESSOES_TESTE.items():
        ref, comp = PARES[nome]
        for lim in LIMIARES_107:
            an = analise.carregar_fastf1(ano, gp, ses)
            an = analise.aplicar_validade(an, ses, limiar_107=lim)
            n_107 = int((an.laps["Motivo"] == "acima_107pct").sum())
            an = analise.analisar(an, ref, comp, analise.Filtros(so_padroes=False))
            padroes = int((an.consistencia["Estado"] == "padrao").sum())
            print(f"| {nome} | {lim:.2f} | {int(an.laps['Valida'].sum())} | {n_107} | {padroes} de {len(an.consistencia)} |")

    print("\n## Limiar de consistência (70 %)\n")
    print("| Sessão | Limiar | Padrões | Curvas que mudam face a 0,70 |")
    print("|---|---|---|---|")
    for nome, (pasta, ano, gp, ses) in config.SESSOES_TESTE.items():
        ref, comp = PARES[nome]
        an = analise.carregar_sessao(ano, gp, ses, ref, comp, analise.Filtros(so_padroes=False))
        base = an.consistencia.set_index("Curva")["Estado"]
        for lim in LIMIARES_CONS:
            c = analise.consistencia(an, ref, comp, analise.Filtros(consistencia_min=lim))
            estados = c.set_index("Curva")["Estado"]
            mudam = int((estados != base.reindex(estados.index)).sum())
            print(f"| {nome} | {lim:.2f} | {int((estados == 'padrao').sum())} de {len(estados)} | {mudam} |")


if __name__ == "__main__":
    main()
