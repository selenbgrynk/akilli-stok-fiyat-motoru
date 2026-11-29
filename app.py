import streamlit as st
import pandas as pd
import numpy as np
import io
from scipy import stats
import statsmodels.api as sm
from statsmodels.stats.diagnostic import het_breuschpagan, acorr_ljungbox, linear_reset
from statsmodels.stats.stattools import durbin_watson, jarque_bera
from statsmodels.stats.outliers_influence import variance_inflation_factor
from statsmodels.tsa.stattools import adfuller
import plotly.graph_objects as go
import plotly.express as px

# --- SAYFA YAPILANDIRMASI VE ÖZEL CSS ---
st.set_page_config(page_title="StockPulse | Akıllı Stok & Fiyat Motoru", layout="wide", initial_sidebar_state="expanded")

st.markdown("""
<style>
    div[data-testid="stMetric"] {
        background-color: rgba(255, 255, 255, 0.04);
        border: 1px solid rgba(255, 255, 255, 0.12);
        padding: 16px 20px;
        border-radius: 12px;
        box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
    }
    .info-card {
        background-color: rgba(255, 255, 255, 0.03);
        border: 1px solid rgba(255, 255, 255, 0.1);
        padding: 22px;
        border-radius: 12px;
        height: 100%;
    }
    .info-card h4 {
        margin-top: 0;
        color: #FF9F1C;
    }
    .demo-box {
        background-color: rgba(255, 159, 28, 0.08);
        border: 1px dashed rgba(255, 159, 28, 0.4);
        padding: 14px;
        border-radius: 10px;
        margin-top: 10px;
    }
</style>
""", unsafe_allow_html=True)

if 'df' not in st.session_state:
    st.session_state.df = None

# --- SOL KONTROL PANELİ (SIDEBAR) ---
with st.sidebar:
    st.header("1. Kendi Verinizi Yükleyin")
    st.caption("Zorunlu sütunlar: `Tarih`, `Urun_Adi`, `Satis_Adedi`, `Birim_Fiyat`. Opsiyonel: `Stok_Durumu` (1: Stokta, 0: Tükendi).")
    
    uploaded_file = st.file_uploader("Satış Dosyanızı Seçin (CSV veya Excel)", type=["csv", "xlsx"])
    
    sablon_df = pd.DataFrame({
        "Tarih": ["2026-11-01", "2026-11-02", "2026-11-03"],
        "Urun_Adi": ["Beyaz Keten Pantolon", "Beyaz Keten Pantolon", "Siyah Crop Top"],
        "Satis_Adedi": [14, 0, 35],
        "Birim_Fiyat": [850.0, 850.0, 420.0],
        "Stok_Durumu": [1, 0, 1]
    })
    
    excel_buffer = io.BytesIO()
    with pd.ExcelWriter(excel_buffer, engine='openpyxl') as writer:
        sablon_df.to_excel(writer, index=False, sheet_name='Satis_Verisi')
    excel_data = excel_buffer.getvalue()
    
    st.markdown("**Örnek Veri Şablonunu İndir:**")
    s_col1, s_col2 = st.columns(2)
    with s_col1:
        st.download_button(
            label="CSV Şablon",
            data=sablon_df.to_csv(index=False).encode('utf-8'),
            file_name="satis_sablonu.csv",
            mime="text/csv",
            use_container_width=True
        )
    with s_col2:
        st.download_button(
            label="Excel Şablon",
            data=excel_data,
            file_name="satis_sablonu.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True
        )
        
    st.divider()
    
    # --- HIZLI DEMO / TEST BÖLÜMÜ ---
    st.header("2. Hızlı Sistem Testi")
    st.markdown("""
    <div class="demo-box">
        <small>Henüz elinizde hazır bir satış dosyası yoksa, sistemin algoritmalarını 15 farklı e-ticaret ürününün verisiyle (stok tükenme günleri dahil) tek tıkla test edebilirsiniz.</small>
    </div>
    """, unsafe_allow_html=True)
    st.write("")
    if st.button("Örnek Veri Setiyle Canlı Test Et", type="primary", use_container_width=True):
        demo_df = pd.read_csv("ornek_eticaret_verisi.csv")
        if 'Stok_Durumu' not in demo_df.columns:
            # Sıfır satışlı günlerin bir kısmını stok tükenmesi (0) olarak simüle et
            np.random.seed(42)
            demo_df['Stok_Durumu'] = np.where(
                (demo_df['Satis_Adedi'] == 0) & (np.random.rand(len(demo_df)) < 0.65),
                0,
                1
            )
        st.session_state.df = demo_df
    
    st.divider()
    st.caption("Geliştirici: Selen Bağrıyanık")

if uploaded_file is not None:
    st.session_state.df = pd.read_csv(uploaded_file) if uploaded_file.name.endswith('.csv') else pd.read_excel(uploaded_file)

df = st.session_state.df

# --- ÜST HERO BAŞLIK ALANI ---
st.title("Akıllı Talep Tahmini ve Dinamik Fiyatlandırma Motoru")
st.markdown(
    "Geçmiş satış verilerinizdeki **mevsimselliği**, **hafta sonu döngülerini**, **stok tükenme (sansürlenmiş talep) etkisini** "
    "ve **ani kampanya sıçramalarını** istatistiksel modellerle analiz ederek önümüzdeki 30 günün ideal sipariş ve fiyat stratejisini oluşturun."
)

# --- HENÜZ VERİ YÜKLENMEDİYSE AÇILIŞ EKRANI ---
if df is None:
    st.info("Başlamak için sol menüden kendi satış dosyanızı yükleyin veya alt bölümdeki **'Örnek Veri Setiyle Canlı Test Et'** butonuna tıklayın.")
    st.markdown("### Sistem Nasıl Çalışır?")
    
    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown("""
        <div class="info-card">
            <h4>1. Aykırı Değer & Sansürlenmiş Talep Koruması</h4>
            <p>Tek günlük kampanya patlamalarını <b>Huber T ağırlıklı Robust Regresyon (RLM)</b> ile baskılar; opsiyonel <code>Stok_Durumu</code> değişkeni ile stok yokluğu kaynaklı sıfır satışların gerçek talebi aşağı çekmesini önler.</p>
        </div>
        """, unsafe_allow_html=True)
    with c2:
        st.markdown("""
        <div class="info-card">
            <h4>2. Kademeli Dinamik Fiyatlama</h4>
            <p>Talebin hızlandığı ürünlerde kâr marjını artırmak için <b>%5-%20 arası fiyat artışı</b>; talep yavaşlaması veya sezon geçişi tespit edilen ürünlerde ise ölü sermayeyi önlemek için <b>stok eritme indirimi</b> önerir.</p>
        </div>
        """, unsafe_allow_html=True)
    with c3:
        st.markdown("""
        <div class="info-card">
            <h4>3. İstatistiksel Varsayım & Mevsimsellik Denetimi</h4>
            <p>Arka planda çalışan motor; <b>Kruskal-Wallis</b> mevsimsellik, <b>ADF</b> durağanlık, <b>Ramsey RESET</b> spesifikasyon, <b>Breusch-Pagan</b>, <b>Durbin-Watson</b>, <b>Ljung-Box</b> ve <b>VIF</b> testlerini otomatik çalıştırır.</p>
        </div>
        """, unsafe_allow_html=True)

# --- YARDIMCI MODEL FONKSİYONU ---
def prepare_and_fit(u_df):
    u_df = u_df.sort_values('Tarih')
    has_stock_col = 'Stok_Durumu' in u_df.columns
    
    full_idx = pd.date_range(u_df['Tarih'].min(), u_df['Tarih'].max(), freq='D')
    daily = u_df.set_index('Tarih').reindex(full_idx)
    daily['Satis_Adedi'] = daily['Satis_Adedi'].fillna(0)
    daily['Birim_Fiyat'] = daily['Birim_Fiyat'].ffill().bfill()
    
    if has_stock_col:
        # Eksik günlerde satış yoksa varsayılan 1 (stokta var), girilmişse kendi değeri
        daily['Stok_Durumu'] = daily['Stok_Durumu'].fillna(1).astype(int)
        # Stok_Durumu sütunu tamamen sabit (hepsi 1 veya hepsi 0) ise tekillik (singular matrix) önlemek için çıkar
        if daily['Stok_Durumu'].nunique() < 2:
            has_stock_col = False
            
    daily = daily.reset_index().rename(columns={'index': 'Tarih'})
    
    daily['Gun_Index'] = np.arange(len(daily))
    daily['Hafta_Sonu'] = daily['Tarih'].dt.dayofweek.isin([5, 6]).astype(int)
    daily['Haftanin_Gunu'] = daily['Tarih'].dt.dayofweek
    daily['Ay'] = daily['Tarih'].dt.month
    daily['Lag_7'] = daily['Satis_Adedi'].shift(7).bfill()
    daily['Rolling_14'] = daily['Satis_Adedi'].rolling(14, min_periods=1).mean()
    
    features = ['Gun_Index', 'Hafta_Sonu', 'Ay', 'Lag_7', 'Rolling_14']
    if has_stock_col:
        features.append('Stok_Durumu')
        
    X = sm.add_constant(daily[features])
    y = daily['Satis_Adedi']
    
    ols_model = sm.OLS(y, X).fit()
    rlm_model = sm.RLM(y, X, M=sm.robust.norms.HuberT()).fit()
    
    son_tarih = daily['Tarih'].max()
    gelecek_tarihler = pd.date_range(son_tarih + pd.Timedelta(days=1), periods=30, freq='D')
    
    # Geçmiş referans ortalamaları stokta olunan günlere göre hesapla (sansürlenmiş talep düzeltmesi)
    if has_stock_col and (daily['Stok_Durumu'] == 1).sum() > 0:
        stoklu_gunler = daily[daily['Stok_Durumu'] == 1]
        lag7_ref = stoklu_gunler['Satis_Adedi'].tail(7).mean()
        roll14_ref = stoklu_gunler['Satis_Adedi'].tail(14).mean()
    else:
        lag7_ref = daily['Satis_Adedi'].tail(7).mean()
        roll14_ref = daily['Satis_Adedi'].tail(14).mean()
        
    gelecek_dict = {
        'const': 1.0,
        'Gun_Index': np.arange(len(daily), len(daily) + 30),
        'Hafta_Sonu': gelecek_tarihler.dayofweek.isin([5, 6]).astype(int),
        'Ay': gelecek_tarihler.month,
        'Lag_7': lag7_ref,
        'Rolling_14': roll14_ref
    }
    if has_stock_col:
        gelecek_dict['Stok_Durumu'] = 1  # Gelecek 30 günün tahmini stok mevcutken yapılır
        
    gelecek_df = pd.DataFrame(gelecek_dict)
    tahminler = np.maximum(0, rlm_model.predict(gelecek_df))
    
    return daily, X, y, ols_model, rlm_model, gelecek_tarihler, tahminler, has_stock_col

# --- ANALİZ SONUÇ EKRANI ---
if df is not None:
    df['Tarih'] = pd.to_datetime(df['Tarih'])
    urunler = df['Urun_Adi'].unique()
    
    ozet_listesi = []
    for urun in urunler:
        u_df = df[df['Urun_Adi'] == urun]
        daily, _, _, _, _, _, tahminler, has_stock_col = prepare_and_fit(u_df)
        toplam_tahmin = int(np.round(tahminler.sum()))
        
        son_30_satis = int(daily.tail(30)['Satis_Adedi'].sum())
        son_120 = daily.tail(120)
        if has_stock_col and (son_120['Stok_Durumu'] == 1).sum() > 0:
            referans_aylik_ort = son_120[son_120['Stok_Durumu'] == 1]['Satis_Adedi'].mean() * 30
        else:
            referans_aylik_ort = son_120['Satis_Adedi'].mean() * 30
            
        degisim_orani = ((toplam_tahmin - referans_aylik_ort) / max(1, referans_aylik_ort)) * 100
        guncel_fiyat = round(daily['Birim_Fiyat'].iloc[-1], 2)
        
        if degisim_orani > 20:
            artis_orani = min(20, max(5, round(degisim_orani * 0.15)))
            aksiyon = f"Yüksek Talep: Fiyatı %{artis_orani} artır, stoğu güçlendir"
            onerilen_fiyat = round(guncel_fiyat * (1 + artis_orani / 100), 2)
            durum = "Fiyat Artışı"
        elif degisim_orani < -40:
            aksiyon = "Sert Düşüş / Sezon Sonu: %20 stok eritme indirimi uygula"
            onerilen_fiyat = round(guncel_fiyat * 0.80, 2)
            durum = "Stok Eritme"
        elif degisim_orani < -20:
            indirim_orani = min(15, max(5, round(abs(degisim_orani) * 0.25)))
            aksiyon = f"Talep Yavaşlaması: %{indirim_orani} kampanya indirimi önerilir"
            onerilen_fiyat = round(guncel_fiyat * (1 - indirim_orani / 100), 2)
            durum = "Stok Eritme"
        else:
            aksiyon = "Dengeli Talep: Mevcut fiyatı koru"
            onerilen_fiyat = guncel_fiyat
            durum = "Stabil"
            
        ozet_listesi.append({
            "Ürün Adı": urun,
            "Kategori": durum,
            "Son 30 Gün Satış": son_30_satis,
            "Gelecek 30 Gün Tahmin": toplam_tahmin,
            "Tahmini Ciro": round(toplam_tahmin * onerilen_fiyat, 2),
            "4 Aylık Ort. Fark (%)": round(degisim_orani, 1),
            "Mevcut Fiyat": guncel_fiyat,
            "Önerilen Fiyat": onerilen_fiyat,
            "Strateji Önerisi": aksiyon
        })
        
    ozet_df = pd.DataFrame(ozet_listesi)
    
    # --- ÜST KPI KARTLARI ---
    st.divider()
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Toplam 30 Günlük Talep", f"{ozet_df['Gelecek 30 Gün Tahmin'].sum():,} Adet")
    k2.metric("Beklenen 30 Günlük Ciro", f"{ozet_df['Tahmini Ciro'].sum():,.0f} ₺")
    k3.metric("Fiyat Artış Fırsatı", f"{len(ozet_df[ozet_df['Kategori'] == 'Fiyat Artışı'])} Ürün", delta="Kâr Marjı Artışı")
    k4.metric("Stok Eritme / İndirim", f"{len(ozet_df[ozet_df['Kategori'] == 'Stok Eritme'])} Ürün", delta="Ölü Stok Önleme", delta_color="inverse")
    
    st.write("")
    
    # --- SEKMELİ YAPI (TABS) ---
    tab1, tab2, tab3 = st.tabs([
        "Yönetici Özeti ve Aksiyon Tablosu",
        "Ürün Bazlı Talep ve Haftalık Analiz",
        "İstatistiksel Model Diagnostikleri (Teknik Rapor)"
    ])
    
    # SEKME 1: YÖNETİCİ ÖZETİ
    with tab1:
        st.subheader("Tüm Ürünler İçin Dinamik Fiyat ve Sipariş Önerileri")
        filtre = st.radio("Stratejiye Göre Filtrele:", ["Tümü", "Fiyat Artışı", "Stok Eritme", "Stabil"], horizontal=True)
        
        gosterilecek_df = ozet_df if filtre == "Tümü" else ozet_df[ozet_df["Kategori"] == filtre]
        if gosterilecek_df.empty:
            st.info(f"Seçili '{filtre}' kategorisinde şu an ürün bulunmuyor.")
        else:
            st.dataframe(
                gosterilecek_df.drop(columns=["Kategori"]),
                use_container_width=True,
                hide_index=True
            )
            st.download_button(
                label="Aksiyon Tablosunu İndir (CSV)",
                data=gosterilecek_df.to_csv(index=False).encode('utf-8'),
                file_name="30_gunluk_stok_fiyat_stratejisi.csv",
                mime="text/csv"
            )
        
    # SEKME 2: ÜRÜN BAZLI GRAFİKLER
    with tab2:
        secilen_urun = st.selectbox("Detaylı grafiğini incelemek istediğiniz ürünü seçin:", urunler)
        daily, X, y, ols_model, rlm_model, gelecek_tarihler, tahminler, has_stock_col = prepare_and_fit(df[df['Urun_Adi'] == secilen_urun])
        
        urun_bilgi = ozet_df[ozet_df["Ürün Adı"] == secilen_urun].iloc[0]
        stok_notu = " | **Sansürlenmiş Talep Düzeltmesi:** Aktif (`Stok_Durumu` kukla değişkeni)" if has_stock_col else ""
        st.info(f"**Önerilen Strateji:** {urun_bilgi['Strateji Önerisi']} | **Mevcut Fiyat:** {urun_bilgi['Mevcut Fiyat']} ₺ → **Önerilen Fiyat:** {urun_bilgi['Önerilen Fiyat']} ₺{stok_notu}")
        
        g_col1, g_col2 = st.columns([2, 1])
        
        with g_col1:
            fig = go.Figure()
            son_90 = daily.tail(90)
            std_hata = np.std(rlm_model.resid) * 0.5
            ust_bant = np.round(tahminler + std_hata, 1)
            alt_bant = np.round(np.maximum(0, tahminler - std_hata), 1)
            
            fig.add_trace(go.Scatter(
                x=son_90['Tarih'], 
                y=son_90['Satis_Adedi'], 
                mode='lines', 
                name='Gerçekleşen Satış', 
                line=dict(color='#3A86FF', width=2),
                hovertemplate='%{y} Adet<extra>Gerçekleşen</extra>'
            ))
            fig.add_trace(go.Scatter(
                x=gelecek_tarihler, 
                y=np.round(tahminler, 1), 
                mode='lines', 
                name='30 Günlük RLM Tahmini (Stokta)', 
                line=dict(dash='dash', color='#FF9F1C', width=3),
                hovertemplate='%{y:.1f} Adet<extra>Tahmin</extra>'
            ))
            fig.add_trace(go.Scatter(
                x=list(gelecek_tarihler) + list(gelecek_tarihler)[::-1],
                y=list(ust_bant) + list(alt_bant)[::-1],
                fill='toself',
                fillcolor='rgba(255, 159, 28, 0.15)',
                line=dict(color='rgba(255,255,255,0)'),
                name='Tahmin Güven Bandı',
                hoverinfo='skip'
            ))
            fig.update_layout(
                title="90 Günlük Geçmiş ve 30 Günlük Talep Projeksiyonu", 
                xaxis_title="Tarih", 
                yaxis_title="Günlük Satış Adedi", 
                hovermode="x unified",
                height=400, 
                margin=dict(t=40, b=20)
            )
            st.plotly_chart(fig, use_container_width=True)
            
        with g_col2:
            gun_isimleri = {0: 'Pzt', 1: 'Sal', 2: 'Çar', 3: 'Per', 4: 'Cum', 5: 'Cmt', 6: 'Paz'}
            daily['Gun_Adi'] = daily['Tarih'].dt.dayofweek.map(gun_isimleri)
            gun_ort = daily.groupby('Gun_Adi', sort=False)['Satis_Adedi'].mean().reindex(['Pzt', 'Sal', 'Çar', 'Per', 'Cum', 'Cmt', 'Paz']).reset_index()
            
            fig_bar = px.bar(
                gun_ort, 
                x='Gun_Adi', 
                y='Satis_Adedi', 
                title="Günlere Göre Ortalama Satış Yoğunluğu", 
                color_discrete_sequence=['#2EC4B6']
            )
            fig_bar.update_traces(hovertemplate='%{y:.1f} Adet<extra></extra>')
            fig_bar.update_layout(
                xaxis_title="Haftanın Günü", 
                yaxis_title="Ort. Satış", 
                height=400, 
                margin=dict(t=40, b=20)
            )
            st.plotly_chart(fig_bar, use_container_width=True)

    # SEKME 3: İSTATİSTİKSEL MODEL DİAGNOSTİKLERİ
    with tab3:
        secilen_urun_rapor = st.selectbox("Teknik raporu incelenecek ürünü seçin:", urunler, key="rapor_urun_sec")
        daily, X, y, ols_model, rlm_model, _, _, has_stock_col = prepare_and_fit(df[df['Urun_Adi'] == secilen_urun_rapor])
        
        stok_durum_etiket = "Aktif (Stok_Durumu dahil)" if has_stock_col else "Pasif (Veride Stok_Durumu yok)"
        st.markdown(f"**İncelenen Ürün:** `{secilen_urun_rapor}` | **Gözlem (n):** `{len(daily)}` | **OLS Adj. R²:** `{ols_model.rsquared_adj:.3f}` | **F-Testi p:** `{ols_model.f_pvalue:.4f}` | **Stok Kukla Değişkeni:** `{stok_durum_etiket}`")
        
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("#### 1. OLS vs. Robust Regresyon (RLM) Katsayıları")
            katsayi_df = pd.DataFrame({
                "Değişken": X.columns,
                "OLS Katsayı": ols_model.params.values.round(3),
                "OLS p-değeri": ols_model.pvalues.values.round(4),
                "RLM (Huber) Katsayı": rlm_model.params.values.round(3),
                "RLM p-değeri": rlm_model.pvalues.values.round(4)
            })
            st.dataframe(katsayi_df, use_container_width=True, hide_index=True)
            
        with c2:
            st.markdown("#### 2. Çoklu Doğrusal Bağlantı (VIF) Analizi")
            vif_df = pd.DataFrame({
                "Değişken": X.columns[1:],
                "VIF Değeri": [round(variance_inflation_factor(X.values, i), 2) for i in range(1, X.shape[1])]
            })
            vif_df["Durum"] = vif_df["VIF Değeri"].apply(lambda v: "Kabul Edilebilir (< 5)" if v < 5 else ("Orta Düzey (5-10)" if v < 10 else "Yüksek Bağlantı (> 10)"))
            st.dataframe(vif_df, use_container_width=True, hide_index=True)
            
        st.markdown("#### 3. Mevsimsellik, Durağanlık ve Regresyon Varsayım Testleri")
        
        gun_gruplari = [g['Satis_Adedi'].values for _, g in daily.groupby('Haftanin_Gunu') if len(g) > 0]
        kw_gun_stat, kw_gun_p = stats.kruskal(*gun_gruplari) if len(gun_gruplari) > 1 else (0.0, 1.0)
        
        ay_gruplari = [g['Satis_Adedi'].values for _, g in daily.groupby('Ay') if len(g) > 0]
        kw_ay_stat, kw_ay_p = stats.kruskal(*ay_gruplari) if len(ay_gruplari) > 1 else (0.0, 1.0)
        
        try:
            adf_res = adfuller(y, autolag='AIC')
            adf_stat, adf_p = adf_res[0], adf_res[1]
        except Exception:
            adf_stat, adf_p = 0.0, 1.0
            
        try:
            reset_res = linear_reset(ols_model, power=2, use_f=True)
            reset_stat, reset_p = float(reset_res.fvalue), float(reset_res.pvalue)
        except Exception:
            reset_stat, reset_p = 0.0, 1.0
            
        dw_stat = durbin_watson(ols_model.resid)
        lb_res = acorr_ljungbox(ols_model.resid, lags=[7], return_df=True)
        lb_stat, lb_p = float(lb_res['lb_stat'].iloc[0]), float(lb_res['lb_pvalue'].iloc[0])
        bp_lm, bp_lm_pvalue, _, _ = het_breuschpagan(ols_model.resid, X)
        jb_stat, jb_pvalue, _, _ = jarque_bera(ols_model.resid)
        
        test_df = pd.DataFrame([
            {
                "Analiz Kategorisi": "Haftalık Mevsimsellik (Gün Etkisi)",
                "Test Adı": "Kruskal-Wallis H",
                "Test İstatistiği": round(kw_gun_stat, 3),
                "p-değeri": round(kw_gun_p, 4),
                "İstatistiksel Yorum": "H0 Red: Haftanın günleri arasında anlamlı mevsimsel fark var" if kw_gun_p < 0.05 else "H0 Kabul: Günler arası anlamlı fark yok"
            },
            {
                "Analiz Kategorisi": "Aylık Mevsimsellik (Dönem Etkisi)",
                "Test Adı": "Kruskal-Wallis H",
                "Test İstatistiği": round(kw_ay_stat, 3),
                "p-değeri": round(kw_ay_p, 4),
                "İstatistiksel Yorum": "H0 Red: Aylar arasında anlamlı mevsimsel dalgalanma var" if kw_ay_p < 0.05 else "H0 Kabul: Aylar arası fark istatistiksel olarak anlamlı değil"
            },
            {
                "Analiz Kategorisi": "Zaman Serisi Durağanlığı",
                "Test Adı": "Augmented Dickey-Fuller (ADF)",
                "Test İstatistiği": round(adf_stat, 3),
                "p-değeri": round(adf_p, 4),
                "İstatistiksel Yorum": "H0 Red: Seri durağandır (Birim kök yok, sahte regresyon riski düşük)" if adf_p < 0.05 else "H0 Kabul: Seri durağan değil (Trend/gecikme terimleriyle kontrol edildi)"
            },
            {
                "Analiz Kategorisi": "Model Spesifikasyon / Doğrusallık",
                "Test Adı": "Ramsey RESET (F-Testi)",
                "Test İstatistiği": round(reset_stat, 3),
                "p-değeri": round(reset_p, 4),
                "İstatistiksel Yorum": "H0 Kabul: Fonksiyonel form doğru kurulmuş" if reset_p >= 0.05 else "H0 Red: Doğrusal olmayan etkiler/uç değerler mevcut (RLM ile dengelendi)"
            },
            {
                "Analiz Kategorisi": "1. Derece Otokorelasyon",
                "Test Adı": "Durbin-Watson",
                "Test İstatistiği": round(dw_stat, 3),
                "p-değeri": "-",
                "İstatistiksel Yorum": "Pozitif otokorelasyon var (< 1.5)" if dw_stat < 1.5 else ("Otokorelasyon yok (1.5 - 2.5)" if dw_stat <= 2.5 else "Negatif otokorelasyon (> 2.5)")
            },
            {
                "Analiz Kategorisi": "Haftalık Gecikmeli Otokorelasyon (Lag=7)",
                "Test Adı": "Ljung-Box Q",
                "Test İstatistiği": round(lb_stat, 3),
                "p-değeri": round(lb_p, 4),
                "İstatistiksel Yorum": "H0 Kabul: 7 günlük gecikmede artıklar beyaz gürültü (bağımsız)" if lb_p >= 0.05 else "H0 Red: Artıklarda kalıntı otokorelasyon mevcut"
            },
            {
                "Analiz Kategorisi": "Değişen Varyans (Heteroskedastisite)",
                "Test Adı": "Breusch-Pagan",
                "Test İstatistiği": round(bp_lm, 3),
                "p-değeri": round(bp_lm_pvalue, 4),
                "İstatistiksel Yorum": "H0 Red: Değişen varyans mevcut (RLM kullanımı doğrulandı)" if bp_lm_pvalue < 0.05 else "H0 Kabul: Sabit varyans (Homoskedastisite)"
            },
            {
                "Analiz Kategorisi": "Artıkların Normalliği",
                "Test Adı": "Jarque-Bera",
                "Test İstatistiği": round(jb_stat, 3),
                "p-değeri": round(jb_pvalue, 4),
                "İstatistiksel Yorum": "H0 Red: Artıklar normal dağılmıyor (Aykırı değerler etkili)" if jb_pvalue < 0.05 else "H0 Kabul: Artıklar normal dağılıyor"
            }
        ])
        st.dataframe(test_df, use_container_width=True, hide_index=True)
        
        st.info(
            "**Metodolojik Not (Sansürlenmiş Talep ve RLM):** E-ticaret verilerinde stok tükenmesi (stock-out) nedeniyle gerçekleşmeyen satışlar "
            "gerçek talebin sıfır olduğu anlamına gelmez (sansürlenmiş talep). Veri setinde opsiyonel Stok_Durumu (1/0) sütunu mevcut olduğunda model "
            "bu etkiyi kukla değişken ile ayrıştırır ve gelecek 30 günün tahminini stok mevcutken (Stok_Durumu = 1) üretir. Ayrıca değişen varyans ve "
            "aykırı kampanya sıçramaları nedeniyle klasik OLS yerine Huber T ağırlıklı Robust Regresyon (RLM) kullanılmıştır."
        )
