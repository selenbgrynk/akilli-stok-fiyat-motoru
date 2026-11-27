# Akıllı Talep Tahmini ve Dinamik Fiyatlandırma Motoru

E-ticaret mağazalarının geçmiş satış verilerindeki mevsimselliği, durağanlık yapısını, otokorelasyonu ve kampanya kaynaklı aykırı sıçramaları istatistiksel testlerle analiz ederek gelecek 30 günün stok ve fiyat stratejisini oluşturan karar destek uygulaması.

**Canlı Uygulama Linki:** [Uygulamayı Tarayıcıda Aç]([https://senin-linkin.streamlit.app](https://akilli-stok-fiyat-motoru.streamlit.app/#akilli-talep-tahmini-ve-dinamik-fiyatlandirma-motoru))

## Öne Çıkan Özellikler
* **Aykırı Değer Korumalı Tahmin (RLM):** Kampanya günlerindeki tekil satış sıçramalarının modeli saptırmasını önlemek için klasik OLS yerine **Huber T ağırlıklı Robust Linear Model (RLM)** kullanır.
* **Kademeli Dinamik Fiyatlama:** Talebi hızlanan ürünlerde kâr marjını artırmak için %5–%20 arası fiyat artışı; talep yavaşlaması görülen ürünlerde ise ölü stoğu önlemek için stok eritme indirimi önerir.
* **Kapsamlı Ekonometrik ve İstatistiksel Teşhisler:** 
  * **Mevsimsellik Analizi:** Haftalık ve aylık satış farklılıkları için parametrik olmayan **Kruskal-Wallis H-Testi**
  * **Durağanlık & Spesifikasyon:** **Augmented Dickey-Fuller (ADF)** birim kök testi ve **Ramsey RESET** fonksiyonel form testi
  * **Varsayım Kontrolleri:** **Breusch-Pagan** (değişen varyans), **Jarque-Bera** (normallik), **Durbin-Watson**, **Ljung-Box Q** (çoklu gecikmeli otokorelasyon) ve **VIF** analizleri

## Kullanılan Teknolojiler
* **Python:** `pandas`, `numpy`, `statsmodels`, `scipy`, `plotly`, `openpyxl`
* **Arayüz & Dağıtım:** `Streamlit`, `Streamlit Community Cloud`
