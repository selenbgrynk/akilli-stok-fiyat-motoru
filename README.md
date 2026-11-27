# Akıllı Talep Tahmini ve Dinamik Fiyatlandırma Motoru

E-ticaret mağazalarının geçmiş satış verilerindeki mevsimselliği, hafta sonu döngülerini ve kampanya kaynaklı aykırı sıçramaları analiz ederek gelecek 30 günün stok ve fiyat stratejisini oluşturan istatistiksel karar destek uygulaması.

**Canlı Uygulama Linki:** [Uygulamayı Tarayıcıda Aç](https://akilli-stok-fiyat-motoru.streamlit.app/#akilli-talep-tahmini-ve-dinamik-fiyatlandirma-motoru)

## Öne Çıkan Özellikler
* **Aykırı Değer Korumalı Tahmin (RLM):** Kampanya günlerindeki tekil satış sıçramalarının modeli saptırmasını önlemek için klasik OLS yerine **Huber T ağırlıklı Robust Linear Model (RLM)** kullanır.
* **Kademeli Dinamik Fiyatlama:** Talebi hızlanan ürünlerde kâr marjını artırmak için %5–%20 arası fiyat artışı; talep yavaşlaması görülen ürünlerde ise ölü stoğu önlemek için stok eritme indirimi önerir.
* **Otomatik Regresyon Diagnostikleri:** Otokorelasyon (**Durbin-Watson**), değişen varyans (**Breusch-Pagan**), normallik (**Jarque-Bera**) ve çoklu doğrusal bağlantı (**VIF**) testlerini arka planda çalıştırarak model varsayımlarını raporlar.

## Kullanılan Teknolojiler
* **Python:** `pandas`, `numpy`, `statsmodels`, `plotly`, `openpyxl`
* **Arayüz & Dağıtım:** `Streamlit`, `Streamlit Community Cloud`
