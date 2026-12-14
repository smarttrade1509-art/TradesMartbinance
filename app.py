import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st

st.set_page_config(page_title="Painel Cripto", layout="wide")
st.title("Monitor de Indicadores (Binance)")

st.sidebar.header("Configurações")
simbolo = st.sidebar.selectbox("Par", ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT"])
intervalo = st.sidebar.selectbox("Tempo Gráfico", ["15m", "1h", "4h", "1d"], index=1)
limite = st.sidebar.slider("Velas", min_value=100, max_value=1000, value=300)

@st.cache_data(ttl=60)
def carregar_dados(simbolo, intervalo, limite):
    url = "https://binance.com"
    params = {"symbol": simbolo, "interval": intervalo, "limit": limite}
    resposta = requests.get(url, params=params)
    resposta.raise_for_status()
    dados = resposta.json()

    colunas = [
        "tempo_abertura", "abertura", "maxima", "minima", "fechamento",
        "volume", "tempo_fechamento", "volume_cotacao", "num_trades",
        "taker_buy_base", "taker_buy_quote", "ignorar"
    ]
    df = pd.DataFrame(dados, columns=colunas)
    df["tempo_abertura"] = pd.to_datetime(df["tempo_abertura"], unit="ms")
    for col in ["abertura", "maxima", "minima", "fechamento", "volume"]:
        df[col] = df[col].astype(float)

    # Cálculo do RSI (14 períodos) direto no Pandas
    delta = df["fechamento"].diff()
    ganho = delta.where(delta > 0, 0).rolling(window=14).mean()
    perda = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
    rs = ganho / perda
    df["RSI_14"] = 100 - (100 / (1 + rs))

    # Cálculo das Bandas de Bollinger (20 períodos, 2 desvios)
    df["BBM"] = df["fechamento"].rolling(window=20).mean()
    desvio = df["fechamento"].rolling(window=20).std()
    df["BBU"] = df["BBM"] + (desvio * 2)
    df["BBL"] = df["BBM"] - (desvio * 2)

    return df

try:
    df = carregar_dados(simbolo, intervalo, limite)
    sinais_compra = df[(df["fechamento"] < df["BBL"]) & (df["RSI_14"] < 30)]

    ultimo_preco = df["fechamento"].iloc[-1]
    ultimo_rsi = df["RSI_14"].iloc[-1]

    col1, col2, col3 = st.columns(3)
    col1.metric("Preço Atual", f"${ultimo_preco:,.2f}")
    col2.metric("RSI (14)", f"{ultimo_rsi:.2f}")
    col3.metric("Sinais no Período", len(sinais_compra))

    fig = go.Figure()
    fig.add_trace(go.Candlestick(
        x=df["tempo_abertura"], open=df["abertura"], high=df["maxima"],
        low=df["minima"], close=df["fechamento"], name="Preço"
    ))
    fig.add_trace(go.Scatter(x=df["tempo_abertura"], y=df["BBU"], line=dict(color="gray", width=1, dash="dot"), name="Banda Sup"))
    fig.add_trace(go.Scatter(x=df["tempo_abertura"], y=df["BBL"], line=dict(color="gray", width=1, dash="dot"), name="Banda Inf"))
    fig.add_trace(go.Scatter(
        x=sinais_compra["tempo_abertura"], y=sinais_compra["minima"] * 0.995,
        mode="markers", marker=dict(symbol="triangle-up", size=12, color="green"),
        name="Sinal Compra"
    ))

    fig.update_layout(xaxis_rangeslider_visible=False, height=500, template="plotly_dark")
    st.plotly_chart(fig, use_container_width=True)
    st.caption("Aviso: Ferramenta educacional. Não representa recomendação financeira.")

except Exception as e:
    st.error(f"Erro ao carregar dados: {e}")
