"""Fase 4, achado 9 e tempo de doca no frio (entrada 21 do diário).

Uso (da raiz do projeto, com data/sdc.db gerado):  python src/dock_time.py
Só lê o banco (modo somente leitura); não abre gabarito, simulator nem parameters.
Saídas em reports/phase4/doca/ e uma linha no log reports/phase4/transform_log.md.

O QUE O SCRIPT RESPONDE
1. Chegadas: quando os caminhões chegam e quando estavam agendados; turnos e operadores da guarda.
2. Por que o palete frio fica na doca: ritmo da descarga contra ritmo da guarda, e tempo na doca
   pela posição do palete na fila do caminhão.
3. Tempo na doca e perda por quebra do frio: por faixa de tempo, por temperatura do caminhão, e
   comparando lotes do MESMO caminhão (mesmo dia, fornecedor e temperatura).
4. Cenário (estimativa): descarregar no ritmo da guarda. Perda estimada pela taxa de perda de cada
   faixa de tempo; fila na porta (uma porta por zona fria, fila por ordem de chegada) com as chegadas
   reais e com os caminhões espalhados de 6h a 17h.
Valores a custo do produto, escala 10%. Premissa: a relação entre tempo na doca e perda vem dos dados
gerados; não foi possível verificar se ela é uma regra do gerador.
"""
import os
import sqlite3
from datetime import datetime

import numpy as np
import pandas as pd

DB = "data/sdc.db"
OUT = "reports/phase4/doca"
os.makedirs(OUT, exist_ok=True)
c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
LIMITE = {"chilled": 30, "frozen": 15}          # POP-01: tempo máximo na doca (descarga -> guarda)
FAIXAS = [0, 10, 15, 20, 30, 45, 60, 999]       # faixas de tempo na doca (min)


def salvar(df, nome):
    """CSV no padrão do projeto (ponto e vírgula, vírgula decimal)."""
    df.to_csv(f"{OUT}/{nome}.csv", sep=";", decimal=",", index=False, encoding="utf-8-sig")


# --- 1. Chegadas, turnos e operadores (todas as zonas) ---------------------------------------
todos = pd.read_sql("""SELECT zone, truck_id, scheduled_ts, arrival_ts, unload_ts, putaway_shift AS turno,
                              putaway_operator_id AS op
                       FROM fact_receipt WHERE status = 'ACCEPTED'""", c)
for k in ["scheduled_ts", "arrival_ts", "unload_ts"]:
    todos[k] = pd.to_datetime(todos[k])
h = todos.arrival_ts.dt.hour
print(f"1. Paletes que chegam entre 7h e 11h59: {h.between(7, 11).mean():.0%}; "
      f"agendados nessa janela: {todos.scheduled_ts.dt.hour.between(7, 11).mean():.0%}")
print(f"   Guardados por turno: {todos.turno.value_counts(normalize=True).sort_index().round(2).to_dict()}; "
      f"operadores distintos: {todos.op.nunique()}; zonas por operador: {todos.groupby('op').zone.nunique().to_dict()}")
po = pd.read_sql("SELECT order_date FROM fact_purchase_order", c)
cam_dia = todos.drop_duplicates("truck_id").arrival_ts.dt.dayofweek
print(f"   Pedidos de compra por dia da semana (0 = segunda): "
      f"{pd.to_datetime(po.order_date).dt.dayofweek.value_counts(normalize=True).sort_index().round(2).to_dict()}")
print(f"   Caminhões por dia da semana: {cam_dia.value_counts(normalize=True).sort_index().round(2).to_dict()}")
por_hora = todos.groupby(h).size().rename("paletes").reset_index().rename(columns={"arrival_ts": "hora"})
salvar(por_hora, "chegadas_por_hora")

# --- 2. Por que o palete frio fica na doca ---------------------------------------------------
r = pd.read_sql("""SELECT lpn, truck_id, lot_id, zone, qty_units AS q, arrival_ts, unload_ts, stored_ts,
                          dock_exposure_min AS e, truck_temp_c AS t, arrival_date
                   FROM fact_receipt WHERE status = 'ACCEPTED' AND zone != 'dry'""", c)
for k in ["arrival_ts", "unload_ts", "stored_ts"]:
    r[k] = pd.to_datetime(r[k])
r = r.sort_values(["truck_id", "unload_ts"])
r["pos"] = r.groupby("truck_id").cumcount() + 1                     # ordem de descarga no caminhão
r["gap_descarga"] = r.groupby("truck_id").unload_ts.diff().dt.total_seconds() / 60
r = r.sort_values(["truck_id", "stored_ts"])
r["gap_guarda"] = r.groupby("truck_id").stored_ts.diff().dt.total_seconds() / 60
pos_tab = []
for z, g in r.groupby("zone"):
    print(f"2. {z}: 1 palete descarregado a cada {g.gap_descarga.median():.0f} min; guardado a cada "
          f"{g.gap_guarda.median():.0f} min; tempo na doca mediano {g.e.median():.1f} min; "
          f"acima do limite {(g.e > LIMITE[z]).mean():.0%}")
    t = g.groupby(pd.cut(g.pos, [0, 3, 6, 10, 15, 30])).agg(
        paletes=("e", "size"), doca_mediana=("e", "median"),
        acima_limite=("e", lambda x: (x > LIMITE[z]).mean()))
    t = t.reset_index().assign(zona=z, posicao=lambda d: d.pos.astype(str)).drop(columns="pos")
    pos_tab.append(t)
pos_tab = pd.concat(pos_tab).round(3)
print(pos_tab.to_string(index=False))
salvar(pos_tab, "doca_por_posicao")

# --- 3. Tempo na doca e perda ----------------------------------------------------------------
perda = pd.read_sql("""SELECT m.lot_id, SUM(m.qty_units) AS cq, SUM(m.qty_units * s.unit_cost) AS cv
                       FROM fact_movement m JOIN dim_sku s USING (sku_id)
                       WHERE m.movement_type = 'WRITE_OFF_COLD_CHAIN' GROUP BY 1""", c)
lote = (r.groupby(["truck_id", "lot_id"])
        .agg(zone=("zone", "first"), e=("e", "mean"), t=("t", "max"), q=("q", "sum"), d=("arrival_date", "first"))
        .reset_index().merge(perda, on="lot_id", how="left").fillna({"cq": 0, "cv": 0}))
# Um lote pode chegar em mais de um caminhão: a perda do lote é repartida pelas unidades de cada caminhão
parte = lote.q / lote.groupby("lot_id").q.transform("sum")
lote["cq"], lote["cv"] = lote.cq * parte, lote.cv * parte
lote["acima"] = lote.e > lote.zone.map(LIMITE)
lote["janeiro"] = lote.d.between("2026-01-05", "2026-01-20")         # falha de janeiro (entrada 10)
print(f"3. Perda no frio: R$ {lote.cv.sum():,.0f}; de lotes acima do limite: {lote[lote.acima].cv.sum() / lote.cv.sum():.1%}; "
      f"da janela de janeiro: {lote[lote.janeiro].cv.sum() / lote.cv.sum():.1%}")
faixa_tab = []
for z, g in lote.groupby("zone"):
    f = g.groupby(pd.cut(g.e, FAIXAS)).apply(lambda x: pd.Series({"lotes": len(x), "perda_pct": 100 * x.cq.sum() / x.q.sum()}))
    faixa_tab.append(f.reset_index().assign(zona=z, faixa=lambda d: d.e.astype(str)).drop(columns="e"))
    fora_jan = g[~g.janeiro].groupby("acima").apply(lambda x: 100 * x.cq.sum() / x.q.sum()).round(2).to_dict()
    temp = g.groupby(pd.cut(g.t, [-99, -18, -15, 0, 4, 8, 99])).apply(
        lambda x: 100 * x.cq.sum() / x.q.sum() if len(x) else np.nan).dropna().round(2).to_dict()
    # Mesmo caminhão: desvio de cada lote em relação à média do caminhão
    m = g[g.groupby("truck_id").lot_id.transform("size") > 1].copy()
    m["e_dev"] = m.e - m.groupby("truck_id").e.transform("mean")
    m["perda_pct"] = 100 * m.cq / m.q
    print(f"   {z}: fora de janeiro, perda % (acima do limite?) {fora_jan}; por temperatura do caminhão {temp}")
    print(f"   {z}: mesmo caminhão, lotes 10+ min depois da média perdem {m[m.e_dev > 10].perda_pct.mean():.1f}% "
          f"contra {m[m.e_dev < -10].perda_pct.mean():.1f}% dos 10+ min antes ({m.truck_id.nunique()} caminhões)")
faixa_tab = pd.concat(faixa_tab).round(2)
print(faixa_tab.to_string(index=False))
salvar(faixa_tab, "perda_por_faixa_doca")

# --- 4. Cenário: descarregar no ritmo da guarda ---------------------------------------------


def fila(chegadas, servico_min):
    """Uma porta, ordem de chegada: espera de cada caminhão até encostar (min)."""
    livre, esperas = None, []
    for a, s in zip(chegadas, servico_min):
        inicio = a if livre is None or a >= livre else livre
        esperas.append((inicio - a).total_seconds() / 60)
        livre = inicio + pd.Timedelta(minutes=s)
    return np.array(esperas)


rng = np.random.default_rng(42)
cen = []
for z, g in r.groupby("zone"):
    gl = lote[lote.zone == z].copy()
    gl["faixa"] = pd.cut(gl.e, FAIXAS)
    taxa = gl.groupby("faixa").cq.sum() / gl.groupby("faixa").q.sum()   # perda por unidade em cada faixa
    valor_un = gl.cv.sum() / gl.cq.sum()                                # R$ por unidade perdida
    # Com a descarga no ritmo da guarda, cada palete espera como o primeiro da fila hoje (sorteio)
    gl["e_novo"] = rng.choice(g[g.pos == 1].e.values, len(gl))
    perda_nova = (pd.cut(gl.e_novo, FAIXAS).map(taxa).astype(float) * gl.q).sum()
    # Porta: hoje o caminhão sai ao fim da descarga; no ritmo da guarda, sai com o último palete guardado
    cam = (g.groupby("truck_id").agg(chegada=("arrival_ts", "min"), u0=("unload_ts", "min"), u1=("unload_ts", "max"),
                                     n=("lpn", "size"), d=("arrival_date", "first")).sort_values("chegada"))
    ritmo = g.gap_guarda.median()
    cam["porta_hoje"] = (cam.u1 - cam.u0).dt.total_seconds() / 60 + g.gap_descarga.median()
    cam["porta_ritmo"] = cam.n * ritmo
    espalhado = []
    for d, gg in cam.groupby("d"):                                      # mesma ordem, de 6h a 17h
        espalhado += [pd.Timestamp(d) + pd.Timedelta(hours=6, minutes=660 * i / len(gg)) for i in range(len(gg))]
    cam2 = cam.assign(chegada2=espalhado).sort_values("chegada2")
    for nome, ch, sv in [("hoje", cam.chegada, cam.porta_hoje), ("ritmo da guarda", cam.chegada, cam.porta_ritmo),
                         ("ritmo da guarda + espalhado 6h-17h", cam2.chegada2, cam2.porta_ritmo)]:
        w = fila(ch, sv)
        cen.append({"zona": z, "cenario": nome, "porta_min_mediana": sv.median(),
                    "espera_p90_min": np.percentile(w, 90),
                    "acima_limite_pct": 100 * ((gl.e if nome == "hoje" else gl.e_novo) > LIMITE[z]).mean(),
                    "perda_valor": gl.cv.sum() if nome == "hoje" else perda_nova * valor_un})
cen = pd.DataFrame(cen).round(1)
print("4. Cenários (estimativa):"); print(cen.to_string(index=False))
salvar(cen, "cenario_ritmo_da_guarda")

with open("reports/phase4/transform_log.md", "a", encoding="utf-8") as f:
    f.write(f"- {datetime.now():%Y-%m-%d %H:%M} | 04j | doca fria: posição do palete na descarga do caminhão; perda por "
            "quebra do frio por lote x tempo na doca (média dos paletes do lote) e x temperatura do caminhão; "
            "comparação dentro do mesmo caminhão; cenário de descarga no ritmo da guarda (tempo na doca sorteado "
            "do primeiro palete de cada caminhão, perda pela taxa de cada faixa) e fila de uma porta por zona com "
            "chegadas reais e espalhadas de 6h a 17h; valores a custo; relação doca x perda vem dos dados gerados\n")
